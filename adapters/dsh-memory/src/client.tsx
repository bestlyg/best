import { useEffect, useMemo, useState } from "react";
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

type InputSlotProps = {
  sessionId?: string;
};

type SessionMemoryInfo = {
  enabled: boolean;
  sandboxed: boolean;
  mountedInSandbox: boolean;
};

function MemoryInputTrigger({
  sessionId,
  host,
  onOpen,
}: {
  sessionId?: string;
  host: MemoryHostClient;
  onOpen: () => void;
}) {
  const scope = sessionId ? `session:${sessionId}` : "global";
  const [info, setInfo] = useState<SessionMemoryInfo | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = () => {
      void (host({ op: "session/info", scope }) as Promise<SessionMemoryInfo>)
        .then((value) => {
          if (!cancelled) setInfo(value);
        })
        .catch(() => {
          if (!cancelled) setInfo(null);
        });
    };
    load();
    const onChange = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (!detail || detail === "global" || detail === scope) load();
    };
    window.addEventListener("best-sandbox-change", onChange);
    window.addEventListener("best-memory-change", onChange);
    return () => {
      cancelled = true;
      window.removeEventListener("best-sandbox-change", onChange);
      window.removeEventListener("best-memory-change", onChange);
    };
  }, [host, scope]);

  if (!info || !info.enabled || info.mountedInSandbox) return null;

  return (
    <>
      <style>{styles}</style>
      <Button
        size="sm"
        variant="ghost"
        className="bm-memory-trigger"
        aria-label="记忆视图"
        title="打开右侧记忆视图（查看 AI 视角与文件视图）"
        icon={<MemoryIcon size={16} />}
        onClick={onOpen}
      >
        <span className="bm-memory-label">记忆视图</span>
      </Button>
    </>
  );
}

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

function MemoryIcon({ size = 16 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.05"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path
        vectorEffect="non-scaling-stroke"
        d="M8 3.2C7.3 2.1 5.6 2 4.7 3.1C3.3 3.2 2.4 4.4 2.6 5.8C1.9 6.6 1.9 8.1 2.7 8.9C2.3 10.2 3.1 11.7 4.5 11.9C5.1 13.1 6.9 13.5 8 12.6"
      />
      <path
        vectorEffect="non-scaling-stroke"
        d="M8 3.2C8.7 2.1 10.4 2 11.3 3.1C12.7 3.2 13.6 4.4 13.4 5.8C14.1 6.6 14.1 8.1 13.3 8.9C13.7 10.2 12.9 11.7 11.5 11.9C10.9 13.1 9.1 13.5 8 12.6"
      />
      <path vectorEffect="non-scaling-stroke" d="M8 3.2V12.6" />
      <path
        vectorEffect="non-scaling-stroke"
        d="M5.4 5.3C5.4 6.2 6.1 6.8 6.9 6.8M10.6 5.3C10.6 6.2 9.9 6.8 9.1 6.8"
      />
      <path
        vectorEffect="non-scaling-stroke"
        d="M4.8 9.2C5.6 9.2 6.2 9.7 6.4 10.4M11.2 9.2C10.4 9.2 9.8 9.7 9.6 10.4"
      />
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
        if (
          typeof window !== "undefined" &&
          (req.op === "save" || req.op === "reset")
        ) {
          window.dispatchEvent(new CustomEvent("best-memory-change"));
        }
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
          rightCtx.slots.register<InputSlotProps>(
            { name: "conversation.input.left", id: "best-memory", order: 16 },
            ({ sessionId } = {}) => (
              <MemoryInputTrigger
                key={sessionId ?? "global"}
                sessionId={sessionId}
                host={host}
                onOpen={() => rightCtx.sidebarRight.openTab(inspectorTab.kind)}
              />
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
          () => <MemoryIcon size={18} />,
        ),
      );
    });
    return dispose;
  } catch (e) {
    await dispose();
    throw e;
  }
}
