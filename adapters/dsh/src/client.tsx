import { SandboxConfigurator, type ConsoleHost } from "@best-sandbox/ui";
import type { Context } from "@deepseek-ai/cordis";
import { SessionPanel } from "./panel.js";
import { remote } from "./wire.js";
export const inject = ["slots", "remote"];
const panel = "best-sandbox";
type Client = {
  inject(names: string[], fn: (scope: Client) => void): unknown;
  remote: {
    $mount(descriptor: typeof remote): Promise<() => Promise<void>>;
    bestSandbox: {
      control(
        body: string,
      ): Promise<
        { ok: true; value: string } | { ok: false; error: { message: string } }
      >;
    };
  };
  slots: {
    inject(slot: string, register: () => unknown): unknown;
    register(
      options: object,
      component: (props: { sessionId?: string }) => React.ReactElement | null,
    ): unknown;
  };
};
export async function apply(context: Context) {
  const ctx = context as unknown as Client;
  const dispose = await ctx.remote.$mount(remote);
  try {
    ctx.inject(["remote.bestSandbox"], (scope) => {
      const control = async (req: object) => {
        const response = await scope.remote.bestSandbox.control(
          JSON.stringify(req),
        );
        if (!response.ok) throw Error(response.error.message);
        const data = JSON.parse(response.value);
        if (data.error) throw Error(data.error);
        return data.value;
      };
      const host: ConsoleHost = control;
      for (const name of [
        "conversation.hero.options",
        "conversation.session.panel.environment.row",
        "conversation.input.left",
      ]) {
        scope.slots.inject(name, () =>
          scope.slots.register(
            { name, id: "best-sandbox", order: 15 },
            ({ sessionId }) => (
              <SessionPanel
                key={sessionId}
                sessionId={sessionId}
                control={control}
                compact={name === "conversation.hero.options"}
              />
            ),
          ),
        );
      }
      function Page() {
        return (
          <div
            style={{
              height: "100%",
              width: "100%",
              minHeight: 0,
              overflow: "auto",
            }}
          >
            <SandboxConfigurator host={host} />
          </div>
        );
      }
      function Icon() {
        return (
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.65"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5" />
          </svg>
        );
      }
      scope.slots.inject("main", () =>
        scope.slots.register({ name: "main", key: panel }, Page),
      );
      scope.slots.inject("sidebar.panellist", () =>
        scope.slots.register(
          {
            name: "sidebar.panellist",
            id: panel,
            order: 15,
            label: "沙盒配置",
          },
          Icon,
        ),
      );
    });
    return dispose;
  } catch (e) {
    await dispose();
    throw e;
  }
}
