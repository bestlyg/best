import { useState, useEffect, useRef } from "react";
import {
  Button,
  Menu,
  IconChevronDownOutlineRegular,
  IconHubOutlineRegular,
  IconFolderOpenOutlineRegular,
} from "@deepseek-ai/dsh-client-ui-primitives/client";
import styles from "./native.css";
export type Control = (body: Record<string, string>) => Promise<any>;
type Props = {
  sessionId?: string;
  control: Control;
  seat: "row" | "input";
  openWorkspace: () => void;
  started?: boolean;
};
export type Info = {
  presets: string[];
  localAllowed: boolean;
  showSwitcher: boolean;
  instanceId?: string;
  registered: boolean;
  locked: boolean;
  started?: boolean;
  local: boolean;
  cwd?: string;
  privateVolume?: boolean;
  privateMount?: string;
  canUpload?: boolean;
  mounts?: string[];
  preset?: string;
  active: boolean;
  reason?: string;
  network?: string;
  sync?: string;
  uncommitted?: number;
  conflicts?: number;
  backend?: string;
  permission?: string;
  last?: number;
  running?: boolean;
  retained?: boolean;
};
export function useSession(
  sessionId: string | undefined,
  control: Control,
  visible = true,
) {
  const [info, setInfo] = useState<Info>();
  const [error, fail] = useState("");
  const [busy, locking] = useState(false);
  const sequence = useRef(0);
  const scope = "session:" + sessionId;
  const request = (op: string, extra: Record<string, string> = {}) =>
    control({ scope, op: "workspace/" + op, ...extra });
  async function reload() {
    const current = ++sequence.current;
    const value = (await request("info")) as Info;
    if (current === sequence.current) setInfo(value);
    return value;
  }
  const interval = info?.registered && !info.running ? 10000 : 1000;
  useEffect(() => {
    if (!sessionId || !visible) return;
    const update = () => void reload().catch((e) => fail(e.message));
    const listener = (event: Event) => {
      if ([scope, "global"].includes((event as CustomEvent).detail)) update();
    };
    update();
    window.addEventListener("best-sandbox-change", listener);
    return () => {
      ++sequence.current;
      window.removeEventListener("best-sandbox-change", listener);
    };
  }, [scope, visible]);
  // Changing cadence must not take a second snapshot during the directory
  // read that the first snapshot just started.
  useEffect(() => {
    if (!sessionId || !visible || busy) return;
    const timer = setInterval(
      () => void reload().catch((e) => fail(e.message)),
      interval,
    );
    return () => clearInterval(timer);
  }, [scope, visible, interval, busy]);
  async function act(fn: () => Promise<void>, notify = false) {
    if (busy) return;
    locking(true);
    fail("");
    try {
      await fn();
      if (notify)
        window.dispatchEvent(
          new CustomEvent("best-sandbox-change", { detail: scope }),
        );
    } catch (e) {
      fail(e instanceof Error ? e.message : "工作区请求失败");
      void reload().catch(() => {});
    } finally {
      locking(false);
    }
  }
  return { scope, info, request, reload, error, fail, busy, act };
}
export function hostLabel(info: Info) {
  return info.local
    ? "DSH 本机"
    : info.preset ||
        (info.backend === "macos" ? "macOS 沙盒" : info.backend) ||
        "默认沙盒";
}
export function canSwitchEnvironment(info: Info) {
  const choices = 1 + (info.presets?.length ?? 0) + (info.localAllowed ? 1 : 0);
  return info.showSwitcher && !info.started && !info.locked && choices > 1;
}
export function EnvironmentPicker({
  info,
  current,
  busy,
  menu,
  onClose,
  onSelect,
  onToggle,
}: {
  info: Info;
  current: string;
  busy: boolean;
  menu: boolean;
  onClose: () => void;
  onSelect: (key: string) => void;
  onToggle: () => void;
}) {
  if (!canSwitchEnvironment(info)) return null;
  return (
    <Menu
      portal
      open={menu}
      onClose={onClose}
      selectedId={
        info.local
          ? "local"
          : info.preset
            ? "preset:" + info.preset
            : "default"
      }
      items={[
        { id: "default", label: "默认沙盒" },
        ...(info.presets ?? []).map((v) => ({ id: "preset:" + v, label: v })),
        ...(info.localAllowed
          ? [
              { id: "line", type: "separator" as const },
              { id: "local", label: "DSH 本机" },
            ]
          : []),
      ]}
      onSelect={onSelect}
      anchor={
        <button
          type="button"
          className="bs-chooser"
          aria-label={"执行环境 · " + current}
          aria-haspopup="menu"
          aria-expanded={menu}
          disabled={busy}
          title={
            info.active
              ? "切换时会保存并释放当前沙盒实例"
              : "切换执行环境 · " + current
          }
          onClick={onToggle}
        >
          <IconHubOutlineRegular size={15} />
          <span>{current}</span>
          <IconChevronDownOutlineRegular size={12} />
        </button>
      }
    />
  );
}
export function SessionPanel({
  sessionId,
  control,
  seat,
  openWorkspace,
  started = false,
}: Props) {
  const { info, request, reload, error, fail, busy, act } = useSession(
    sessionId,
    control,
  );
  const [menu, setMenu] = useState(false);
  const effective = info
    ? { ...info, started: Boolean(info.started || started) }
    : undefined;
  const canSwitch = !!effective?.registered && canSwitchEnvironment(effective);
  useEffect(() => {
    if (!canSwitch) setMenu(false);
  }, [canSwitch]);
  useEffect(() => {
    if (started && sessionId) void reload().catch(() => {});
  }, [started, sessionId]);
  if (!sessionId || !effective?.registered) return null;
  const current = hostLabel(effective);
  const state = effective.running
    ? "运行中"
    : effective.active
      ? "就绪"
      : "按需启动";
  function choose(key: string) {
    setMenu(false);
    void act(async () => {
      await request("route", {
        text: key === "local" ? "local" : "sandbox",
        ...(key.startsWith("preset:") ? { id: key.slice(7) } : {}),
        ...(effective?.instanceId ? { revision: effective.instanceId } : {}),
      });
    }, true);
  }
  const picker = seat === "input" && effective.showSwitcher && (
    <EnvironmentPicker
      info={effective}
      current={current}
      busy={busy}
      menu={menu}
      onClose={() => setMenu(false)}
      onSelect={choose}
      onToggle={() => {
        if (menu) return setMenu(false);
        void reload().then(
          (latest) =>
            setMenu(
              !!latest &&
                canSwitchEnvironment({
                  ...latest,
                  started: Boolean(latest.started || started),
                }),
            ),
          (e) => fail(e.message),
        );
      }}
    />
  );
  if (effective.local)
    return picker ? (
      <>
        <style>{styles}</style>
        {picker}
        {error && <span role="alert">{error}</span>}
      </>
    ) : null;
  const trigger =
    seat === "row" ? (
      <div data-session-panel-row="">
        <button data-row-part="body" onClick={openWorkspace}>
          <span data-row-part="icon">
            <IconHubOutlineRegular size={16} />
          </span>
          <span data-row-part="content">
            {current} · {state}
          </span>
        </button>
      </div>
    ) : (
      <Button
        size="sm"
        variant="ghost"
        className="bs-workspace-trigger"
        aria-label={"沙盒视图 · " + current + " · " + state}
        title={"沙盒视图 · " + current + " · " + state}
        icon={<IconFolderOpenOutlineRegular size={16} />}
        onClick={openWorkspace}
      >
        <span className="bs-workspace-label">沙盒视图</span>
      </Button>
    );
  return (
    <>
      <style>{styles}</style>
      {picker}
      {trigger}
      {error && <span role="alert">{error}</span>}
    </>
  );
}
