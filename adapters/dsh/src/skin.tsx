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
import type { Controls } from "@best-sandbox/ui";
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
}: ComponentProps<Controls["choice"]>) {
  const [open, set] = useState(false);
  const title = (v: string) => (Object.hasOwn(names, v) ? names[v] : v);
  return (
    <div className="bs-choice">
      <span>{label}</span>
      <Menu
        open={open}
        portal
        minWidthFromAnchor
        selectedId={value}
        items={choices.map((id) => ({ id, label: title(id) }))}
        onSelect={(id) => {
          set(false);
          change(id);
        }}
        onClose={() => set(false)}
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
  input: Input,
  checkbox: Checkbox,
  action: ({ className, "data-action": action, ...props }) => (
    <Button
      {...props}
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
          id="sandbox-page"
          value={String(current)}
          options={pages.map((label, i) => ({ value: String(i), label }))}
          onChange={(id) => change(Number(id))}
          label="沙盒配置"
          disabled={disabled}
        />
      </div>
    </>
  ),
};
