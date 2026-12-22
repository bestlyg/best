const limitDefaults = {
  processCacheBytes: 134217728,
  executionCacheBytes: 16777216,
  cacheTtlMs: 2000,
  ioConcurrency: 8,
  ioInflightBytes: 33554432,
  ioChunkBytes: 262144,
  volumeFallbackBytes: 8388608,
  directoryPrefetchEntries: 16384,
  directoryPageEntries: 256,
  volumeOperations: 100000,
  volumeEntries: 100000,
};
type ResourceLimits = Partial<typeof limitDefaults>;

export class VolumeLimitError extends Error {}
type RecordEntry = {
  owner: Budget;
  key: string;
  cost: number;
  value: unknown;
  expires?: number;
  dispose?: () => void;
};

// One host LRU. The owner is part of the key, never a way to share user data.
const active = new Set<Budget>();
const lru = new Set<RecordEntry>();
let capacity = limitDefaults.processCacheBytes,
  bytes = 0,
  requests = 0,
  busy = 0;
let concurrency = limitDefaults.ioConcurrency,
  inflight = limitDefaults.ioInflightBytes;
const waiters = new Set<() => void>();
function notify() {
  for (const wake of waiters) wake();
  waiters.clear();
}
function configure() {
  notify();
  capacity = concurrency = inflight = Infinity;
  for (const b of active) {
    capacity = Math.min(capacity, b.process);
    concurrency = Math.min(concurrency, b.concurrency);
    inflight = Math.min(inflight, b.inflight);
  }
  if (!active.size) {
    capacity = limitDefaults.processCacheBytes;
    concurrency = limitDefaults.ioConcurrency;
    inflight = limitDefaults.ioInflightBytes;
  }
}

function evict(amount: number) {
  while (bytes + amount > capacity && lru.size) {
    const first = lru.values().next().value!;
    first.owner.drop(first.key);
  }
  return bytes + amount <= capacity;
}

export class Budget {
  readonly process: number;
  readonly capacity: number;
  readonly concurrency: number;
  readonly inflight: number;
  readonly chunk: number;
  readonly directoryBytes: number;
  readonly fallback: number;
  readonly ttl: number;
  readonly prefetch: number;
  readonly page: number;
  entries: number;
  operations: number;
  error?: VolumeLimitError;
  private closed = false;
  private items = new Map<string, RecordEntry>();
  private recent = new Set<RecordEntry>();
  bytes = 0;
  constructor(
    limits?: ResourceLimits,
    cache?: { maxBytes: number; ttlMs: number },
  ) {
    this.process = limits?.processCacheBytes ?? limitDefaults.processCacheBytes;
    this.capacity =
      cache?.maxBytes ??
      limits?.executionCacheBytes ??
      limitDefaults.executionCacheBytes;
    this.inflight = limits?.ioInflightBytes ?? limitDefaults.ioInflightBytes;
    this.concurrency = limits?.ioConcurrency ?? limitDefaults.ioConcurrency;
    this.chunk = Math.min(
      this.inflight,
      limits?.ioChunkBytes ?? limitDefaults.ioChunkBytes,
    );
    this.fallback = Math.min(
      this.inflight,
      limits?.volumeFallbackBytes ?? limitDefaults.volumeFallbackBytes,
    );
    this.directoryBytes = Math.min(
      this.inflight,
      Math.max(4 << 20, this.fallback, this.chunk),
    );
    this.ttl = cache?.ttlMs ?? limits?.cacheTtlMs ?? limitDefaults.cacheTtlMs;
    this.prefetch =
      limits?.directoryPrefetchEntries ??
      limitDefaults.directoryPrefetchEntries;
    this.page =
      limits?.directoryPageEntries ?? limitDefaults.directoryPageEntries;
    this.operations =
      limits?.volumeOperations ?? limitDefaults.volumeOperations;
    this.entries = limits?.volumeEntries ?? limitDefaults.volumeEntries;
    if (limits) {
      active.add(this);
      configure();
      if (!evict(0)) {
        this.close();
        throw new VolumeLimitError("Process cache occupied by pinned versions");
      }
    }
  }
  get<T>(key: string): T | undefined {
    const item = this.items.get(key);
    if (!item) return;
    if (item.expires !== undefined) {
      if (item.expires <= performance.now()) {
        this.drop(key);
        return;
      }
      this.recent.delete(item);
      this.recent.add(item);
      lru.delete(item);
      lru.add(item);
    }
    return item.value as T;
  }
  /** Pause eviction and TTL for a charged cursor while its page is built. */
  async hold<T>(key: string, ttl: number, work: () => Promise<T>) {
    const item = this.items.get(key);
    if (!item) return work();
    this.recent.delete(item);
    lru.delete(item);
    item.expires = undefined;
    try {
      return await work();
    } finally {
      if (this.items.get(key) === item) {
        item.expires = performance.now() + Math.min(ttl, this.ttl);
        this.recent.add(item);
        lru.add(item);
      }
    }
  }
  /** The page owns one slot. Never wait for nested slots while holding it. */
  async metadata<T>(items: T[], load: (item: T) => Promise<void>) {
    if (!items.length) return;
    const extra = Math.min(
      items.length - 1,
      this.concurrency - 1,
      Math.max(0, concurrency - requests),
    );
    requests += extra;
    const queue = items.values();
    async function worker() {
      for (const item of queue) await load(item);
    }
    try {
      const results = await Promise.allSettled(
        Array.from({ length: extra + 1 }, worker),
      );
      for (const result of results)
        if (result.status === "rejected") throw result.reason;
    } finally {
      requests -= extra;
      notify();
    }
  }
  drop(key: string, replacement?: unknown) {
    const item = this.items.get(key);
    if (!item) return;
    if (item.value !== replacement) item.dispose?.();
    this.items.delete(key);
    this.recent.delete(item);
    lru.delete(item);
    bytes -= item.cost;
    this.bytes -= item.cost;
  }
  put(
    key: string,
    value: unknown,
    cost: number,
    ttl = this.ttl,
    pin = false,
    dispose?: () => void,
  ) {
    if (this.closed) return false;
    this.drop(key, value);
    if (cost <= Math.min(capacity, this.capacity)) {
      while (this.bytes + cost > this.capacity && this.recent.size)
        this.drop(this.recent.values().next().value!.key);
      if (this.bytes + cost <= this.capacity && evict(cost)) {
        const item = {
          owner: this,
          key,
          cost,
          value,
          dispose,
          expires: pin
            ? undefined
            : performance.now() + Math.min(ttl, this.ttl),
        };
        this.items.set(key, item);
        if (!pin) {
          this.recent.add(item);
          lru.add(item);
        }
        this.bytes += cost;
        bytes += cost;
        return true;
      }
    }
    if (pin) this.fail("Insufficient cache for HTTP version");
    return false;
  }
  clear() {
    for (const key of this.items.keys()) this.drop(key);
  }
  close() {
    this.closed = true;
    this.clear();
    active.delete(this);
    configure();
    evict(0);
  }
  fail(message: string): never {
    this.error ??= new VolumeLimitError(message);
    notify();
    throw this.error;
  }
  async io<T>(
    amount: number,
    work: () => Promise<T>,
    count = true,
  ): Promise<T> {
    if (this.error) throw this.error;
    if (count && this.operations-- <= 0)
      this.fail("Volume operation limit exceeded");
    for (;;) {
      if (this.error) throw this.error;
      if (
        this.closed ||
        !Number.isSafeInteger(amount) ||
        amount < 0 ||
        amount > inflight
      )
        this.fail("Volume in-flight byte limit exceeded");
      if (requests < concurrency && busy + amount <= inflight) break;
      await new Promise<void>((resolve) => waiters.add(resolve));
    }
    requests++;
    busy += amount;
    try {
      return await work();
    } finally {
      requests--;
      busy -= amount;
      notify();
    }
  }
}
