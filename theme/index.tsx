import { useEffect } from "react";
import { useFrontmatter, useLocation, withBase } from "@rspress/core/runtime";
import {
  Layout as RspressLayout,
  type LayoutProps,
} from "@rspress/core/theme-original";
import { ContextualNav } from "./ProductNav";
import "./style.css";
export * from "@rspress/core/theme-original";
export { ContextualNav as Nav };

const references = [
  ["Python", "/api/python"],
  ["TypeScript", "/api/typescript"],
  ["TOML", "/toml"],
] as const;

function ReferenceTabs() {
  const { pathname } = useLocation();
  const current = references.find(([, path]) => pathname.includes(path));
  return (
    current && (
      <nav className="reference-tabs" aria-label="选择参考手册">
        {references.map(([name, path]) => (
          <a
            href={withBase(path)}
            key={path}
            aria-current={current[1] === path ? "page" : undefined}
          >
            {name}
          </a>
        ))}
      </nav>
    )
  );
}

export function Layout(props: LayoutProps) {
  const { frontmatter } = useFrontmatter();
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) return;
    const field = document.getElementById(hash.slice(1));
    if (!field?.classList.contains("api-member")) return;
    const frame = requestAnimationFrame(() => {
      field.focus({ preventScroll: true });
      field.scrollIntoView({ block: "center" });
    });
    return () => cancelAnimationFrame(frame);
  }, [pathname, hash]);
  return (
    <div className={String(frontmatter.pageClass ?? "")}>
      <RspressLayout {...props} beforeSidebar={<ReferenceTabs />} />
    </div>
  );
}
