import { Fragment } from "react";
import { withBase } from "@rspress/core/runtime";

export interface DiagramLink {
  label: string;
  detail: string;
  href: string;
}

// Allow narrow screens to wrap SDK names without changing the copied text.
function wrapName(text: string) {
  return text.split(/(?=[A-Z][a-z])/).map((part, i) => (
    <Fragment key={i}>
      {i > 0 && <wbr />}
      {part}
    </Fragment>
  ));
}

export default function DiagramNode({
  label,
  detail,
  href,
  blue,
}: DiagramLink & { blue?: boolean }) {
  return (
    <a
      className={blue ? "node blue" : "node"}
      href={href.startsWith("#") ? href : withBase(href)}
    >
      <span>{wrapName(label)}</span> <small>{wrapName(detail)}</small>
    </a>
  );
}
