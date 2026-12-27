import { AsyncLocalStorage } from "node:async_hooks";
import { posix } from "node:path";
import type { Context } from "@deepseek-ai/cordis";
import NodePtcRuntime, { type Config } from "@deepseek-ai/dsh-ptc-runtime-node";
import type { PtcRunSpec } from "@deepseek-ai/dsh-ptc-runtime";
import { logical, type SandboxHost } from "./host.js";
import type { Guest } from "./guest-channel.js";

// Keep DSH's evaluators, admission, owner state, RPC and cancellation. Only
// this provider sees the scoped process launcher. Other DSH services remain local.
export class BestSandboxPtcRuntime extends NodePtcRuntime {
  static override inject = [...NodePtcRuntime.inject, "bestSandbox"];
  readonly bestSandboxPtc = true;
  private readonly location = new WeakMap<
    object,
    { id: string; world: string }
  >();
  private readonly sandboxHost: SandboxHost;
  private readonly launches: AsyncLocalStorage<Guest | "local">;
  constructor(ctx: Context, config: Config) {
    const host = (
      ctx.get("bestSandbox" as never) as unknown as { host: SandboxHost }
    )?.host;
    if (!host) throw Error("需要先安装 BestSandbox");
    const launches = new AsyncLocalStorage<Guest | "local">();
    const local = () => launches.getStore() === "local";
    const guestLauncher = {
      resolveExecutable: async () => "node",
      spawn() {
        const guest = launches.getStore();
        if (!guest || guest === "local") throw Error("PTC 缺少沙盒执行上下文");
        return guest.spawn(
          config.maxOldGenerationSizeMb ?? 512,
          config.maxMessageBytes ?? 134217728,
        );
      },
    };
    super(
      ctx.extend({
        get fs() {
          return local()
            ? ctx.fs
            : { processPathFromHostPath: () => "../dsh-runtime/ptc.mjs" };
        },
        get subprocess() {
          return local() ? ctx.subprocess : guestLauncher;
        },
        get sandbox() {
          return local()
            ? ctx.sandbox
            : {
                // The SDK has already applied the session policy around the guest.
                confine: async (argv: string[]) => ({
                  argv,
                  enforcement: "partial",
                  denialSignatures: ["EACCES", "EPERM", "EROFS"],
                  runnerFailureRules: [],
                }),
              };
        },
      }),
      config,
    );
    this.launches = launches;
    this.sandboxHost = host;
  }
  override async release(owner: object) {
    await super.release(owner);
    this.location.delete(owner);
  }
  override async run(spec: PtcRunSpec) {
    const host = this.sandboxHost;
    const policy = spec.sandboxPolicy,
      id = policy?.sessionId;
    if (!id || !policy) throw Error("PTC 需要 DSH 会话和文件权限");
    const owner = this.retainsState ? spec.stateOwner : undefined;
    const bind = async (world: string) => {
      if (!owner) return;
      const previous = this.location.get(owner);
      if (previous && previous.id !== id)
        throw Error("PTC 上下文不可跨会话复用");
      if (previous && previous.world !== world) await this.release(owner);
      this.location.set(owner, { id, world });
    };
    if (host.local(id) && host.localAllowed()) {
      await bind("local");
      return this.launches.run("local", () => super.run(spec));
    }
    return host.withSession(id, async (w) => {
      if (
        w.policy.workspaceRoot !== policy.workspaceRoot ||
        (policy.mode !== w.policy.mode && policy.mode !== "danger-full-access")
      )
        throw Error("PTC 会话权限已变化");
      const guest = await host.guest(w);
      w.busy++;
      try {
        await bind(w.stats.id);
        const root = await guest.ready;
        const guestRoot = await guest.root;
        const path =
          spec.cwd === root ||
          spec.cwd.startsWith(root === "/" ? "/" : root + "/")
            ? logical(w, posix.join(w.cwd, posix.relative(root, spec.cwd)))
            : logical(w, spec.cwd);
        const cwd =
          w.cwd !== "/" && (path === w.cwd || path.startsWith(w.cwd + "/"))
            ? posix.resolve(root, posix.relative(w.cwd, path))
            : posix.resolve(guestRoot, "." + path);
        return await this.launches.run(guest, () =>
          super.run({
            ...spec,
            cwd,
            sandboxPolicy: { ...policy, mode: w.policy.mode },
          }),
        );
      } finally {
        w.busy--;
        w.touched = Date.now();
      }
    });
  }
}
export default BestSandboxPtcRuntime;
