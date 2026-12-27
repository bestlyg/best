import { useMemo } from "react";
import { MemoryConfigurator, type MemoryHostClient } from "@best-memory/ui";
import type { Context } from "@deepseek-ai/cordis";
import { Button } from "@deepseek-ai/dsh-client-ui-primitives/client";
import { controls } from "./skin.js";
import styles from "./native.css";
import { MemorySidebarTab, type MemoryTabProps } from "./memory-tab.js";
import type {
  ISidebarRight,
  SidebarRightTabDefinition,
} from "@deepseek-ai/dsh-client-ui-sidebar-right/client";
import { remote } from "./wire.js";

export const inject = ["slots", "remote"];
const panel = "best-memory";
const inspectorTab: SidebarRightTabDefinition = {
  id: "@best-memory/dsh/inspector",
  kind: "best-memory-inspector",
  title: () => "记忆视图",
};

type SessionRow = {
  id?: string;
  title?: string;
  displayTitle?: string;
};

type PageProps = {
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
    bestMemory: {
      control(
        body: string,
      ): Promise<
        { ok: true; value: string } | { ok: false; error: { message: string } }
      >;
    };
  };
  slots: {
    inject(slot: string, register: () => unknown): unknown;
    register<P = PageProps>(
      options: object,
      component: (props: P) => React.ReactElement | null,
    ): unknown;
  };
};

function MemoryIcon({ size = 18 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="7.5" cy="7.5" r="2.2" />
      <circle cx="16.5" cy="7.5" r="2.2" />
      <circle cx="12" cy="16.5" r="2.5" />
      <path d="M9.4 8.7 11.1 14.2M14.6 8.7 12.9 14.2M9.7 7.5h4.6" />
    </svg>
  );
}

export async function apply(context: Context) {
  const ctx = context as unknown as Client;
  const dispose = await ctx.remote.$mount(remote);
  try {
    ctx.inject(["remote.bestMemory"], (scope) => {
      const host: MemoryHostClient = async (req) => {
        const response = await scope.remote.bestMemory.control(
          JSON.stringify(req),
        );
        if (!response.ok) throw Error(response.error.message);
        const data = JSON.parse(response.value);
        if (data.error) throw Error(data.error);
        return data.value;
      };

      scope.inject(["sidebarRight", "sidebarRightTabs"], (rightCtx) => {
        rightCtx.effect(() => rightCtx.sidebarRightTabs.register(inspectorTab));
        rightCtx.slots.inject("sidebar.right.pane.tab", () =>
          rightCtx.slots.register<Omit<MemoryTabProps, "host">>(
            { name: "sidebar.right.pane.tab", key: inspectorTab.id },
            (props) => (
              <MemorySidebarTab
                key={props.sessionId}
                sessionId={props.sessionId}
                host={host}
              />
            ),
          ),
        );
        rightCtx.slots.inject("sidebar.right.pane.tab.title", () =>
          rightCtx.slots.register(
            { name: "sidebar.right.pane.tab.title", key: inspectorTab.id },
            () => (
              <>
                <MemoryIcon size={16} />
                <span style={{ paddingInlineEnd: 24 }}>记忆视图</span>
              </>
            ),
          ),
        );
        rightCtx.slots.inject("conversation.input.left", () =>
          rightCtx.slots.register(
            { name: "conversation.input.left", id: "best-memory", order: 16 },
            () => (
              <Button
                size="sm"
                variant="ghost"
                aria-label="打开记忆视图"
                title="打开右侧记忆视图（查看 AI 视角与文件视图）"
                icon={<MemoryIcon size={15} />}
                onClick={() => rightCtx.sidebarRight.openTab(inspectorTab.kind)}
              >
                <span>记忆视图</span>
              </Button>
            ),
          ),
        );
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

      function Page({ useSessions }: PageProps = {}) {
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
            <MemoryConfigurator
              host={host}
              controls={controls}
              sessionTitles={sessionTitles}
            />
          </div>
        );
        return useSessions ? (
          <SessionTitles useSessions={useSessions} render={content} />
        ) : (
          content()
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
            order: 16,
            label: "记忆配置",
          },
          MemoryIcon,
        ),
      );
    });
    return dispose;
  } catch (e) {
    await dispose();
    throw e;
  }
}
