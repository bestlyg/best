// Exercise the real agent loop without a network model or provider credentials.
import assert from "node:assert/strict";
import { createAgent, AIMessage, ToolMessage } from "langchain";
import type { BaseMessage } from "@langchain/core/messages";
import {
  BaseChatModel,
  type BindToolsInput,
} from "@langchain/core/language_models/chat_models";
import { Sandbox } from "best-sandbox";
import { sandboxMiddleware } from "best-sandbox/langchain";

class OfflineModel extends BaseChatModel {
  _llmType() {
    return "offline";
  }
  bindTools(tools: BindToolsInput[]) {
    assert.deepEqual(
      tools.map((t) => ("name" in t ? t.name : undefined)).sort(),
      ["sandbox_bash", "sandbox_ts"],
    );
    return this;
  }
  async _generate(messages: BaseMessage[]) {
    assert.match(messages[0].text, /Preserve this instruction/);
    assert.match(messages[0].text, /workspace\//);
    const calls = [
      ["sandbox_bash", "echo 21 > workspace/value"],
      [
        "sandbox_ts",
        "import {readFileSync} from 'node:fs'; const n: number = Number(readFileSync('workspace/value','utf8')); console.log(n*2)",
      ],
    ];
    const next =
      calls[messages.filter((m) => ToolMessage.isInstance(m)).length];
    const message = next
      ? new AIMessage({
          content: "",
          tool_calls: [
            {
              type: "tool_call",
              id: next[0],
              name: next[0],
              args: { code: next[1] },
            },
          ],
        })
      : new AIMessage("Done");
    return { generations: [{ text: message.text, message }] };
  }
}

const box = Sandbox.create();
const session = await box.spawn();
try {
  const agent = createAgent({
    model: new OfflineModel({}),
    systemPrompt: "Preserve this instruction",
    middleware: [sandboxMiddleware(session, { timeout: 10 })],
  });
  const result = await agent.invoke({
    messages: [{ role: "user", content: "Double 21" }],
  });
  const outputs = result.messages
    .filter((m) => ToolMessage.isInstance(m))
    .map((m) => JSON.parse(m.text));
  assert.equal(outputs.length, 2);
  for (const output of outputs) assert.equal(output.exitCode, 0, output.stderr);
  assert.equal(outputs[1].stdout.trim(), "42");
  console.log("LangChain middleware", outputs[1].stdout.trim());
} finally {
  await session.close();
  await box.close();
}
