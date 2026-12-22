// The global LRU accounts for entries, never shares content between owners.
type Entry = {
  owner: Budget;
  key: string;
  value: unknown;
  cost: number;
  expires: number;
};
const lru = new Set<Entry>();
const capacity = 128 << 20;
let bytes = 0,
  requests = 0,
  busy = 0;
const waiters = new Set<() => void>();

export class Budget {
  readonly concurrency = 8;
  readonly fallback = 8 << 20;
  readonly chunk = 256 << 10;
  private items = new Map<string, Entry>();
  private used = 0;
  get bytes() {
    return this.used;
  }
  constructor(
    readonly maxBytes = 16 << 20,
    private readonly ttlMs = 2000,
  ) {
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 1 || maxBytes > capacity)
      throw RangeError("Invalid cache size");
    if (!Number.isSafeInteger(ttlMs) || ttlMs < 1 || ttlMs > 86400000)
      throw RangeError("Invalid cache TTL");
  }
  private drop(item: Entry) {
    this.items.delete(item.key);
    lru.delete(item);
    bytes -= item.cost;
    this.used -= item.cost;
  }
  clear() {
    for (const item of this.items.values()) this.drop(item);
  }
  get<T>(key: string): T | undefined {
    const item = this.items.get(key);
    if (!item) return;
    if (item.expires <= performance.now()) {
      this.drop(item);
      return;
    }
    this.items.delete(key);
    this.items.set(key, item);
    lru.delete(item);
    lru.add(item);
    return item.value as T;
  }
  put(key: string, value: unknown, cost: number) {
    const old = this.items.get(key);
    if (old) this.drop(old);
    if (cost > this.maxBytes) return;
    while (this.used + cost > this.maxBytes)
      this.drop(this.items.values().next().value!);
    while (bytes + cost > capacity) {
      const first = lru.values().next().value!;
      first.owner.drop(first);
    }
    const item = {
      owner: this,
      key,
      value,
      cost,
      expires: performance.now() + this.ttlMs,
    };
    this.items.set(key, item);
    lru.add(item);
    this.used += cost;
    bytes += cost;
  }
  async io<T>(amount: number, work: () => Promise<T>): Promise<T> {
    while (requests >= this.concurrency || busy + amount > 32 << 20)
      await new Promise<void>((resolve) => waiters.add(resolve));
    requests++;
    busy += amount;
    try {
      return await work();
    } finally {
      busy -= amount;
      requests--;
      for (const wake of waiters) wake();
      waiters.clear();
    }
  }
}
