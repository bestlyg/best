/** Optional OpenAI-compatible model, embedding, and reranker adapters. */

import type { Json } from "./models.mjs";
import {
  type EmbeddingModel,
  type Model,
  type PairScorer,
  ModelOutputLimitError,
} from "./ports.mjs";

export class UnexpectedModelError extends Error {}
export class EmptyCompletionError extends Error {}
export class MissingChoicesError extends EmptyCompletionError {}
export class EmptyStopError extends EmptyCompletionError {}
export class EmptyLengthLimitError extends ModelOutputLimitError {}
export class TruncatedJSONError extends ModelOutputLimitError {}
export class TruncatedTextError extends ModelOutputLimitError {}

export interface OpenAIChatCompletionResponse {
  model: string;
  choices: {
    message: { content?: string | null };
    finish_reason?: string | null;
  }[];
}

export interface OpenAIEmbeddingsResponse {
  data: { index: number; embedding: number[] }[];
}

export interface OpenAIClientLike {
  chat: {
    completions: {
      create(
        params: Record<string, unknown>,
        options?: Record<string, unknown>,
      ): Promise<OpenAIChatCompletionResponse>;
    };
  };
  embeddings?: {
    create(params: {
      model: string;
      input: string[];
    }): Promise<OpenAIEmbeddingsResponse>;
  };
}

export function completionContent(
  response: OpenAIChatCompletionResponse,
  model: string,
): string {
  if (response.model !== model) {
    throw new UnexpectedModelError("Unexpected response model");
  }
  if (!response.choices?.length) {
    throw new MissingChoicesError("Missing completion choices");
  }
  const choice = response.choices[0];
  if (choice.message?.content) {
    return choice.message.content;
  }
  if (choice.finish_reason === "length") {
    throw new EmptyLengthLimitError("Length limit reached without content");
  }
  if (choice.finish_reason === "stop") {
    throw new EmptyStopError("Stopped without completion content");
  }
  throw new EmptyCompletionError("Missing completion content");
}

export interface OpenAIModelOptions {
  maxTokens?: number;
  extraBody?: Record<string, unknown>;
  jsonRetryMaxTokens?: number;
  textRetryMaxTokens?: number;
  structuredTimeoutMs?: number;
  allowModelAlias?: boolean;
}

export class OpenAIModel implements Model {
  readonly maxTokens: number;
  readonly extraBody?: Record<string, unknown>;
  readonly jsonRetryMaxTokens?: number;
  readonly textRetryMaxTokens?: number;
  readonly structuredTimeoutMs?: number;
  readonly allowModelAlias: boolean;

  constructor(
    readonly client: OpenAIClientLike,
    readonly model: string,
    options: OpenAIModelOptions = {},
  ) {
    const maxTokens = options.maxTokens ?? 512;
    if (!Number.isSafeInteger(maxTokens) || maxTokens < 1) {
      throw new RangeError("maxTokens must be a positive integer");
    }
    if (
      options.jsonRetryMaxTokens !== undefined &&
      (!Number.isSafeInteger(options.jsonRetryMaxTokens) ||
        options.jsonRetryMaxTokens <= maxTokens)
    ) {
      throw new RangeError(
        "JSON retry token limit must exceed the initial token limit",
      );
    }
    if (
      options.textRetryMaxTokens !== undefined &&
      (!Number.isSafeInteger(options.textRetryMaxTokens) ||
        options.textRetryMaxTokens <= maxTokens)
    ) {
      throw new RangeError(
        "Text retry token limit must exceed the initial token limit",
      );
    }
    if (
      options.structuredTimeoutMs !== undefined &&
      (!Number.isSafeInteger(options.structuredTimeoutMs) ||
        options.structuredTimeoutMs < 1)
    ) {
      throw new RangeError("Structured timeout must be a positive integer");
    }
    this.maxTokens = maxTokens;
    this.extraBody = options.extraBody;
    this.jsonRetryMaxTokens = options.jsonRetryMaxTokens;
    this.textRetryMaxTokens = options.textRetryMaxTokens;
    this.structuredTimeoutMs = options.structuredTimeoutMs;
    this.allowModelAlias = options.allowModelAlias ?? false;
  }

  isTemporarilyUnavailable(error: unknown): boolean {
    if (!error || typeof error !== "object") return false;
    const status =
      (error as { status?: number; statusCode?: number }).status ??
      (error as { statusCode?: number }).statusCode;
    if (typeof status === "number") {
      return status === 408 || status === 429 || (status >= 500 && status < 600);
    }
    const name = (error as { name?: string }).name ?? "";
    return name === "AbortError" || name === "APIConnectionError";
  }

  async complete(system: string, prompt: string): Promise<string> {
    try {
      return await this.#completeText(system, prompt, this.maxTokens);
    } catch (err) {
      if (
        (err instanceof TruncatedTextError ||
          err instanceof EmptyLengthLimitError) &&
        this.textRetryMaxTokens !== undefined
      ) {
        return this.#completeText(system, prompt, this.textRetryMaxTokens);
      }
      throw err;
    }
  }

  async #completeText(
    system: string,
    prompt: string,
    maxTokens: number,
  ): Promise<string> {
    const [text, reason] = await this.#complete(
      system,
      prompt,
      this.extraBody,
      maxTokens,
    );
    if (reason === "length") {
      throw new TruncatedTextError(
        "Length limit reached before text completion",
      );
    }
    return text;
  }

  async completeJson(
    system: string,
    prompt: string,
    schema: Record<string, unknown>,
  ): Promise<Json> {
    const body: Record<string, unknown> = {
      ...(this.extraBody ?? {}),
      response_format: {
        type: "json_schema",
        json_schema: {
          name: "structured_response",
          strict: true,
          schema,
        },
      },
    };
    try {
      return await this.#parseJson(system, prompt, body, this.maxTokens);
    } catch (err) {
      if (
        (err instanceof TruncatedJSONError ||
          err instanceof EmptyLengthLimitError) &&
        this.jsonRetryMaxTokens !== undefined
      ) {
        return this.#parseJson(system, prompt, body, this.jsonRetryMaxTokens);
      }
      throw err;
    }
  }

  async generate(task: string, input: Json): Promise<Json> {
    const system = `You are a BestMemory structured assistant executing task: ${task}. Respond with valid JSON only.`;
    const prompt = JSON.stringify(input);
    const [text] = await this.#complete(
      system,
      prompt,
      this.extraBody,
      this.maxTokens,
    );
    try {
      return JSON.parse(text) as Json;
    } catch {
      return text;
    }
  }

  async #parseJson(
    system: string,
    prompt: string,
    body: Record<string, unknown>,
    maxTokens: number,
  ): Promise<Json> {
    const [text, reason] = await this.#complete(
      system,
      prompt,
      body,
      maxTokens,
    );
    try {
      return JSON.parse(text) as Json;
    } catch {
      if (reason === "length") {
        throw new TruncatedJSONError("Length limit reached with invalid JSON");
      }
      throw new SyntaxError("Model returned invalid JSON");
    }
  }

  async #complete(
    system: string,
    prompt: string,
    body: Record<string, unknown> | undefined,
    maxTokens: number,
  ): Promise<[string, string | null]> {
    const params: Record<string, unknown> = {
      model: this.model,
      messages: [
        { role: "system", content: system },
        { role: "user", content: prompt },
      ],
      temperature: 0,
      max_tokens: maxTokens,
      ...(body ?? {}),
    };
    const options: Record<string, unknown> = {};
    if (
      this.structuredTimeoutMs !== undefined &&
      body &&
      "response_format" in body
    ) {
      options.timeout = this.structuredTimeoutMs;
    }
    const response = await this.client.chat.completions.create(params, options);
    const expectedModel = this.allowModelAlias ? response.model : this.model;
    return [
      completionContent(response, expectedModel),
      response.choices[0]?.finish_reason ?? null,
    ];
  }
}

export class OpenAIEmbeddingModel implements EmbeddingModel {
  constructor(
    readonly client: Required<Pick<OpenAIClientLike, "embeddings">>,
    readonly model: string,
    readonly dimension?: number,
  ) {}

  async embed(
    texts: readonly string[],
  ): Promise<readonly (readonly number[])[]> {
    if (!texts.length) return [];
    const response = await this.client.embeddings.create({
      model: this.model,
      input: [...texts],
    });
    const ordered = [...response.data].sort((a, b) => a.index - b.index);
    if (
      ordered.some((item, i) => item.index !== i) ||
      ordered.length !== texts.length
    ) {
      throw Error("Embedding response indexes do not match input");
    }
    const vectors = ordered.map((item) => item.embedding);
    const dim = this.dimension ?? vectors[0]?.length ?? 0;
    if (!dim || vectors.some((v) => v.length !== dim)) {
      throw Error("Embedding dimensions do not match");
    }
    return vectors;
  }
}

export interface HttpOpenAIClientOptions {
  baseUrl: string;
  apiKey?: string;
  headers?: Record<string, string>;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
}

/** Zero-dependency OpenAI-compatible HTTP client backed by Node's native fetch. */
export function createOpenAIClient(
  options: HttpOpenAIClientOptions,
): Required<OpenAIClientLike> {
  const base = options.baseUrl.replace(/[/]+$/, "");
  const fetcher = options.fetchImpl ?? globalThis.fetch;
  const defaultTimeout = options.timeoutMs ?? 60000;

  async function post<T>(
    path: string,
    body: Record<string, unknown>,
    timeoutMs = defaultTimeout,
  ): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    timer.unref?.();
    try {
      const headers: Record<string, string> = {
        "content-type": "application/json",
        ...(options.headers ?? {}),
      };
      if (options.apiKey) {
        headers.authorization = `Bearer ${options.apiKey}`;
      }
      const res = await fetcher(`${base}${path}`, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      if (!res.ok) {
        const err = new Error(`OpenAI HTTP ${res.status}`) as Error & {
          status?: number;
        };
        err.status = res.status;
        throw err;
      }
      return (await res.json()) as T;
    } finally {
      clearTimeout(timer);
    }
  }

  return {
    chat: {
      completions: {
        create(params, reqOpts) {
          const timeout =
            typeof reqOpts?.timeout === "number"
              ? reqOpts.timeout
              : defaultTimeout;
          return post<OpenAIChatCompletionResponse>(
            "/chat/completions",
            params,
            timeout,
          );
        },
      },
    },
    embeddings: {
      create(params) {
        return post<OpenAIEmbeddingsResponse>("/embeddings", params);
      },
    },
  };
}

export interface HttpRerankerOptions extends HttpOpenAIClientOptions {
  model: string;
  path?: string;
}

/** OpenAI/Cohere/Jina-compatible HTTP reranker implementing PairScorer. */
export class HttpPairScorer implements PairScorer {
  readonly #base: string;
  readonly #path: string;
  readonly #fetcher: typeof fetch;
  readonly #timeoutMs: number;
  readonly #headers: Record<string, string>;

  constructor(readonly options: HttpRerankerOptions) {
    this.#base = options.baseUrl.replace(/[/]+$/, "");
    this.#path = options.path ?? "/rerank";
    this.#fetcher = options.fetchImpl ?? globalThis.fetch;
    this.#timeoutMs = options.timeoutMs ?? 30000;
    this.#headers = {
      "content-type": "application/json",
      ...(options.headers ?? {}),
      ...(options.apiKey ? { authorization: `Bearer ${options.apiKey}` } : {}),
    };
  }

  async score(query: string, texts: readonly string[]): Promise<number[]> {
    if (!texts.length) return [];
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.#timeoutMs);
    timer.unref?.();
    try {
      const res = await this.#fetcher(`${this.#base}${this.#path}`, {
        method: "POST",
        headers: this.#headers,
        body: JSON.stringify({
          model: this.options.model,
          query,
          documents: [...texts],
        }),
        signal: controller.signal,
      });
      if (!res.ok) {
        const err = new Error(`Reranker HTTP ${res.status}`) as Error & {
          status?: number;
        };
        err.status = res.status;
        throw err;
      }
      const data = (await res.json()) as {
        results?: { index: number; relevance_score: number }[];
        data?: { index: number; score?: number; relevance_score?: number }[];
      };
      const rows = data.results ?? data.data ?? [];
      const scores = new Array<number>(texts.length).fill(0);
      for (const row of rows) {
        const value =
          "relevance_score" in row && typeof row.relevance_score === "number"
            ? row.relevance_score
            : "score" in row && typeof row.score === "number"
              ? row.score
              : 0;
        if (row.index >= 0 && row.index < texts.length) {
          scores[row.index] = value;
        }
      }
      return scores;
    } finally {
      clearTimeout(timer);
    }
  }
}
