import type { Sandbox, SandboxConfig, SandboxPlugin } from "best-sandbox";

// One SDK owner per immutable configuration while there are sessions using it.
export class Pool {
  private boxes = new Map<string, { box: Promise<Sandbox>; users: number }>();
  private hooks = new Map<string, SandboxPlugin>();
  async acquire(key: string, config: SandboxConfig) {
    let entry = this.boxes.get(key);
    if (!entry) {
      const box = config.create({
        plugins: [
          {
            onBeforeExecute: (scope, signal) => {
              const plugin = this.hooks.get(scope.sandboxId);
              if (!plugin?.onBeforeExecute) throw Error("执行会话尚未绑定");
              return plugin.onBeforeExecute(scope, signal);
            },
            onSessionInvalidated: (e) =>
              this.hooks.get(e.sandboxId)?.onSessionInvalidated?.(e),
            onInstanceOpen: (e) =>
              this.hooks.get(e.sandboxId)?.onInstanceOpen?.(e),
            onExecutionStart: (e) =>
              this.hooks.get(e.sandboxId)?.onExecutionStart?.(e),
            onExecutionEnd: (e) =>
              this.hooks.get(e.sandboxId)?.onExecutionEnd?.(e),
            onWorkspaceTransfer: (e) =>
              this.hooks.get(e.sandboxId)?.onWorkspaceTransfer?.(e),
            onSessionClose: (e) => {
              const plugin = this.hooks.get(e.sandboxId);
              this.hooks.delete(e.sandboxId);
              plugin?.onSessionClose?.(e);
            },
          },
        ],
      });
      entry = { box, users: 0 };
      this.boxes.set(key, entry);
      box.catch(() => this.boxes.delete(key));
    }
    entry.users++;
    return entry.box;
  }
  observe(id: string, plugin: SandboxPlugin) {
    this.hooks.set(id, plugin);
  }
  async release(key: string) {
    const entry = this.boxes.get(key);
    if (entry && !--entry.users) {
      this.boxes.delete(key);
      await (await entry.box).close();
    }
  }
  async close() {
    const entries = [...this.boxes.values()];
    this.boxes.clear();
    await Promise.all(entries.map(async (e) => (await e.box).close()));
    this.hooks.clear();
  }
}
