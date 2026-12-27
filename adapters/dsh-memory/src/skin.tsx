import { useState, type ComponentProps } from "react";
import {
  Button,
  Input,
  Checkbox,
  Menu,
  Modal,
  SegmentedControl,
  IconChevronDownOutlineRegular,
  IconRefreshOutlineRegular,
  IconDownloadOutlineRegular,
} from "@deepseek-ai/dsh-client-ui-primitives/client";
import type { Controls } from "@best-memory/ui";

export function Confirm({
  message,
  close,
  run,
}: ComponentProps<Controls["confirm"]>) {
  return (
    <Modal
      open
      title="确认操作"
      closeLabel="关闭"
      onClose={close}
      description={message}
      footer={
        <>
          <Button onClick={close}>取消</Button>
          <Button variant="primary" onClick={run}>
            确认
          </Button>
        </>
      }
    />
  );
}

function Choice({
  label,
  value,
  names,
  change,
  choices,
  searchPlaceholder,
}: ComponentProps<Controls["choice"]>) {
  const [open, set] = useState(false);
  const [query, setQuery] = useState("");
  const title = (v: string) => (Object.hasOwn(names, v) ? names[v] : v);
  const tokens = searchPlaceholder
    ? query.trim().toLowerCase().split(/\s+/).filter(Boolean)
    : [];
  const visible = tokens.length
    ? choices.filter((id) => {
        const haystack = (title(id) + " " + id).toLowerCase();
        return tokens.every((t) => haystack.includes(t));
      })
    : choices;
  return (
    <div className="bs-choice">
      <span>{label}</span>
      <Menu
        open={open}
        portal
        minWidthFromAnchor
        selectedId={value}
        maxVisibleRows={searchPlaceholder ? 12 : undefined}
        search={
          searchPlaceholder
            ? {
                label: searchPlaceholder,
                clearLabel: "清除",
                value: query,
                onChange: setQuery,
                emptyMessage: "没有匹配的配置范围",
              }
            : undefined
        }
        items={visible.map((id) => ({ id, label: title(id) }))}
        onSelect={(id) => {
          set(false);
          setQuery("");
          change(id);
        }}
        onClose={() => {
          set(false);
          setQuery("");
        }}
        anchor={
          <Button
            size="sm"
            variant="outline"
            aria-label={label + " · " + title(value)}
            aria-haspopup="menu"
            aria-expanded={open}
            onClick={() => set(!open)}
          >
            <span>{title(value) || "选择"}</span>
            <IconChevronDownOutlineRegular size={14} />
          </Button>
        }
      />
    </div>
  );
}

export const controls: Controls = {
  input: Input as Controls["input"],
  checkbox: Checkbox as Controls["checkbox"],
  action: ({ className, "data-action": action, ...props }) => (
    <Button
      {...(props as any)}
      icon={
        action === "reload" ? (
          <IconRefreshOutlineRegular size={13} />
        ) : action === "download" ? (
          <IconDownloadOutlineRegular size={13} />
        ) : undefined
      }
      size="sm"
      variant={className === "bs-primary" ? "primary" : "outline"}
    />
  ),
  choice: Choice,
  confirm: Confirm,
  tabs: ({ pages, current, change, disabled }) => (
    <>
      <fieldset className="bs-page-menu" disabled={disabled}>
        <Choice
          label="配置页面"
          value={pages[current]}
          choices={pages}
          names={{}}
          change={(name) => change(pages.indexOf(name))}
        />
      </fieldset>
      <div className="bs-navigation">
        <SegmentedControl
          id="best-memory-page"
          value={String(current)}
          options={pages.map((label, i) => ({ value: String(i), label }))}
          onChange={(id) => change(Number(id))}
          label="记忆配置"
          disabled={disabled}
        />
      </div>
    </>
  ),
};
