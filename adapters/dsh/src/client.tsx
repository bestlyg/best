import { SandboxConfigurator, type ConsoleHost } from "@best-sandbox/ui";
import type { Context } from "@deepseek-ai/cordis";
import { controls } from "./skin.js";
import styles from "./native.css";
import { IconHubOutlineRegular } from "@deepseek-ai/dsh-client-ui-primitives/client";
import { SessionPanel } from "./panel.js";
import { remote } from "./wire.js";
export const inject = ["slots", "remote"];
const panel = "best-sandbox";
type Picker = NonNullable<
  React.ComponentProps<typeof SandboxConfigurator>["directoryPicker"]
>;
type PageProps = {
  renderFactorySlot?: (
    name: "directory.browser",
    props: Parameters<Picker>[0],
    options: { fallback: React.ReactNode },
  ) => React.ReactNode;
};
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
      component: (
        props: PageProps & { sessionId?: string },
      ) => React.ReactElement | null,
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
                seat={
                  name.endsWith("row")
                    ? "row"
                    : name.endsWith("options")
                      ? "hero"
                      : "input"
                }
                key={sessionId}
                sessionId={sessionId}
                control={control}
              />
            ),
          ),
        );
      }
      function Page({ renderFactorySlot }: PageProps = {}) {
        return (
          <div
            style={{
              height: "100%",
              width: "100%",
              minHeight: 0,
              overflow: "auto",
            }}
          >
            <style>{styles}</style>
            <SandboxConfigurator
              host={host}
              controls={controls}
              directoryPicker={
                renderFactorySlot &&
                ((props) =>
                  renderFactorySlot("directory.browser", props, {
                    fallback: (
                      <small>
                        当前宿主没有目录选择器，请手动填写绝对路径。
                      </small>
                    ),
                  }))
              }
            />
          </div>
        );
      }
      function Icon() {
        return <IconHubOutlineRegular size={18} />;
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
