import { useMemo } from "react";
import { SandboxConfigurator, type ConsoleHost } from "@best-sandbox/ui";
import type { Context } from "@deepseek-ai/cordis";
import { controls } from "./skin.js";
import styles from "./native.css";
import { IconHubOutlineRegular } from "@deepseek-ai/dsh-client-ui-primitives/client";
import { SessionPanel } from "./panel.js";
import { WorkspaceTab, type WorkspaceProps } from "./workspace-tab.js";
import type {
  ISidebarRight,
  SidebarRightTabDefinition,
} from "@deepseek-ai/dsh-client-ui-sidebar-right/client";
import { remote } from "./wire.js";
export const inject = ["slots", "remote"];
const panel = "best-sandbox";
const workspace = {
  id: "@best-sandbox/dsh/workspace",
  kind: "best-sandbox-workspace",
  title: () => "沙盒工作区",
};
type Picker = NonNullable<
  React.ComponentProps<typeof SandboxConfigurator>["directoryPicker"]
>;
type SessionRow = {
  id?: string;
  title?: string;
  displayTitle?: string;
};
type PageProps = {
  renderFactorySlot?: (
    name: "directory.browser",
    props: Parameters<Picker>[0],
    options: { fallback: React.ReactNode },
  ) => React.ReactNode;
  useSessions?: <T>(
    selector: (state: { byId: Record<string, SessionRow> }) => T,
  ) => T;
};
type Client = {
  inject(names: string[], fn: (scope: Client) => void): unknown;
  sidebarRight: ISidebarRight;
  sidebarRightTabs: { register(tab: SidebarRightTabDefinition): () => void };
  effect(fn: () => () => void): unknown;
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
    register<P = PageProps & { sessionId?: string }>(
      options: object,
      component: (props: P) => React.ReactElement | null,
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
        if (
          typeof window !== "undefined" &&
          "op" in req &&
          req.op === "save" &&
          "scope" in req &&
          req.scope === "global"
        )
          window.dispatchEvent(
            new CustomEvent("best-sandbox-change", { detail: "global" }),
          );
        return data.value;
      };
      const host: ConsoleHost = control;
      scope.inject(["sidebarRight", "sidebarRightTabs"], (ctx) => {
        ctx.effect(() => ctx.sidebarRightTabs.register(workspace));
        ctx.slots.inject("sidebar.right.pane.tab", () =>
          ctx.slots.register<WorkspaceProps>(
            { name: "sidebar.right.pane.tab", key: workspace.id },
            (props) => (
              <WorkspaceTab
                {...props}
                key={props.sessionId}
                control={control}
              />
            ),
          ),
        );
        ctx.slots.inject("sidebar.right.pane.tab.title", () =>
          ctx.slots.register(
            { name: "sidebar.right.pane.tab.title", key: workspace.id },
            () => (
              <>
                <IconHubOutlineRegular size={16} />
                <span style={{ paddingInlineEnd: 30 }}>
                  {workspace.title()}
                </span>
              </>
            ),
          ),
        );
        for (const name of [
          "conversation.session.panel.environment.row",
          "conversation.input.left",
        ]) {
          ctx.slots.inject(name, () =>
            ctx.slots.register(
              { name, id: "best-sandbox", order: 15 },
              ({ sessionId }) => (
                <SessionPanel
                  seat={name.endsWith("row") ? "row" : "input"}
                  key={sessionId}
                  sessionId={sessionId}
                  control={control}
                  openWorkspace={() => ctx.sidebarRight.openTab(workspace.kind)}
                />
              ),
            ),
          );
        }
      });
      function SessionTitles({
        useSessions,
        render,
      }: {
        useSessions: NonNullable<PageProps["useSessions"]>;
        render: (titles: Record<string, string>) => React.ReactElement;
      }) {
        const byId = useSessions((state) => state.byId);
        const titles = useMemo(() => {
          const map: Record<string, string> = {};
          for (const [id, row] of Object.entries(byId ?? {})) {
            const label = (row?.title || row?.displayTitle || "").trim();
            if (label && label !== id) map[id] = label;
          }
          return map;
        }, [byId]);
        return render(titles);
      }
      function Page({ renderFactorySlot, useSessions }: PageProps = {}) {
        const content = (sessionTitles?: Record<string, string>) => (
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
              sessionTitles={sessionTitles}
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
        return useSessions ? (
          <SessionTitles useSessions={useSessions} render={content} />
        ) : (
          content()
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
