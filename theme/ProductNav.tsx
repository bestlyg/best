import { useEffect, useMemo, useRef, useState } from "react";
import {
  matchNavbar,
  removeBase,
  useLocation,
  useSite,
  withBase,
} from "@rspress/core/runtime";
import {
  IconArrowDown,
  IconSmallMenu,
  Link,
  NavTitle,
  Search,
  SocialLinks,
  SvgWrapper,
  SwitchAppearance,
  useHoverGroup,
} from "@rspress/core/theme-original";
import { createPortal } from "react-dom";
import { products } from "./products";
import "./product-nav.css";

export type ProductKey = "root" | "vfs" | "sandbox" | "memory" | "store" | "blog";

type NavEntry =
  | { text: string; link: string; activeMatch?: string }
  | {
      text: string;
      items: { text: string; link: string; activeMatch?: string }[];
    };

export const SANDBOX_REFERENCES: { text: string; link: string }[] = [
  { text: "Python API", link: "/api/python" },
  { text: "TypeScript API", link: "/api/typescript" },
  { text: "TOML 字段", link: "/toml" },
];

export const PRODUCT_NAV: Record<ProductKey, NavEntry[]> = {
  root: [
    { text: "博客", link: "/blog", activeMatch: "^/blog" },
    { text: "AI 纯文本", link: "/llms.txt" },
  ],
  blog: [
    { text: "博客", link: "/blog", activeMatch: "^/blog" },
    { text: "产品目录", link: "/" },
    { text: "AI 纯文本", link: "/llms.txt" },
  ],
  vfs: [
    {
      text: "设计理念",
      link: "/vfs/philosophy",
      activeMatch: "^/vfs/philosophy",
    },
    {
      text: "快速开始",
      link: "/vfs/guide",
      activeMatch: "^/vfs/(guide|architecture|sandbox)",
    },
    {
      text: "卷与权限",
      link: "/vfs/volumes",
      activeMatch: "^/vfs/(volumes|union|permissions|io)",
    },
    { text: "API 手册", link: "/vfs/api", activeMatch: "^/vfs/api" },
    { text: "AI 纯文本", link: "/vfs/llms.txt" },
  ],
  sandbox: [
    {
      text: "设计理念",
      link: "/concepts/bridge",
      activeMatch: "^/concepts/bridge",
    },
    {
      text: "指南",
      link: "/guide",
      activeMatch:
        "^/(guide|advanced|configuration|extensions|plugins/|architecture|development|dependencies|testing|release)",
    },
    {
      text: "核心概念",
      link: "/concepts",
      activeMatch: "^/concepts(?!/bridge(?:/|$))",
    },
    { text: "文件卷", link: "/volumes/vfs", activeMatch: "^/volumes" },
    {
      text: "Agent 接入",
      link: "/harness",
      activeMatch: "^/(agents/|harness)",
    },
    { text: "执行后端", link: "/backends", activeMatch: "^/backend" },
    { text: "参考手册", items: SANDBOX_REFERENCES },
    { text: "Playground", link: "/playground", activeMatch: "^/playground" },
    {
      text: "配置器",
      link: "/configurator",
      activeMatch: "^/configurator",
    },
    { text: "博客", link: "/blog", activeMatch: "^/blog" },
    { text: "AI 纯文本", link: "/sandbox/llms.txt" },
  ],
  store: [
    { text: "快速开始", link: "/store/guide", activeMatch: "^/store/guide" },
    { text: "版本与合并", link: "/store/architecture", activeMatch: "^/store/architecture" },
    { text: "产品接入", link: "/store/integration", activeMatch: "^/store/integration" },
    { text: "存储与复制", link: "/store/backends", activeMatch: "^/store/backends" },
    { text: "API 手册", link: "/store/api", activeMatch: "^/store/api" },
    { text: "AI 纯文本", link: "/store/llms.txt" },
  ],
  memory: [
    {
      text: "设计理念",
      link: "/memory/philosophy",
      activeMatch: "^/memory/philosophy",
    },
    {
      text: "快速开始",
      link: "/memory/guide",
      activeMatch: "^/memory/(guide|integration|sdk|http|vfs|sandbox)",
    },
    {
      text: "架构与概念",
      link: "/memory/architecture",
      activeMatch: "^/memory/(architecture|concepts|layers|access|views)",
    },
    {
      text: "预设方案",
      link: "/memory/presets/qwen38-27b",
      activeMatch: "^/memory/presets",
    },
    {
      text: "插件全景",
      link: "/memory/plugins",
      activeMatch: "^/memory/(plugins|plugin-system|extensions|retrieval)",
    },
    {
      text: "API 与源码",
      link: "/memory/api",
      activeMatch: "^/memory/(api|structures|configuration|code|deployment)",
    },
    {
      text: "基准成绩",
      link: "/memory/benchmarks",
      activeMatch: "^/memory/(benchmarks|parity)",
    },
    { text: "AI 纯文本", link: "/memory/llms.txt" },
  ],
};

export function detectProduct(rawPathname: string): ProductKey {
  let path = removeBase(rawPathname) || "/";
  while (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);
  if (path === "/") return "root";
  if (path === "/blog" || path.startsWith("/blog/")) return "blog";
  if (path === "/vfs" || path.startsWith("/vfs/")) return "vfs";
  if (path === "/store" || path.startsWith("/store/")) return "store";
  if (path === "/memory" || path.startsWith("/memory/")) return "memory";
  return "sandbox";
}

function ProductSwitcher({ current }: { current: ProductKey }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const closeTimer = useRef<number | null>(null);
  const hoverAt = useRef<number>(0);
  const { pathname } = useLocation();
  const activeProduct = products.find((p) => p.path === "/" + current);
  const label = activeProduct?.name ?? "产品切换";

  const clearTimer = () => {
    if (closeTimer.current !== null) {
      window.clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }
  };

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    return clearTimer;
  }, []);

  useEffect(() => {
    if (!open) return;
    const onOutside = (e: MouseEvent) => {
      if (!wrapRef.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onOutside);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div
      className="best-switcher"
      ref={wrapRef}
      data-product={current}
      onMouseEnter={() => {
        clearTimer();
        if (!open) hoverAt.current = Date.now();
        setOpen(true);
      }}
      onMouseLeave={() => {
        clearTimer();
        closeTimer.current = window.setTimeout(() => setOpen(false), 160);
      }}
    >
      <button
        type="button"
        className="best-switcher__trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="切换产品文档"
        onClick={() => {
          clearTimer();
          if (Date.now() - hoverAt.current < 400) {
            setOpen(true);
            return;
          }
          setOpen((v) => !v);
        }}
      >
        <span className="best-switcher__dot" aria-hidden="true" />
        <span className="best-switcher__name">{label}</span>
        <SvgWrapper icon={IconArrowDown} className="best-switcher__arrow" />
      </button>
      {open && (
        <div className="best-switcher__menu" role="menu">
          <div className="best-switcher__header">切换产品文档</div>
          {products.map((item) => {
            const key = item.path.slice(1);
            const isCurrent = key === current;
            return (
              <a
                key={item.path}
                href={withBase(item.path)}
                role="menuitem"
                aria-current={isCurrent ? "page" : undefined}
                className="best-switcher__item"
                data-tone={key}
                data-active={isCurrent}
              >
                <span className="best-switcher__item-top">
                  <strong>{item.name}</strong>
                  <small>{item.type}</small>
                </span>
                <span className="best-switcher__item-desc">
                  {item.description}
                </span>
              </a>
            );
          })}
          <a
            href={withBase("/")}
            role="menuitem"
            className="best-switcher__all"
          >
            查看 Best 产品全景首页 →
          </a>
        </div>
      )}
    </div>
  );
}

function DesktopNavItem({
  item,
  pathname,
}: {
  item: NavEntry;
  pathname: string;
}) {
  if ("items" in item && Array.isArray(item.items) && item.items.length > 0) {
    const childActive = item.items.some(
      (sub) => "link" in sub && matchNavbar(sub, pathname),
    );
    const { handleMouseEnter, handleMouseLeave, hoverGroup } = useHoverGroup({
      items: item.items,
      activeMatcher: (sub) => "link" in sub && matchNavbar(sub, pathname),
    });
    return (
      <li
        className={
          "rp-nav-menu__item" +
          (childActive ? " rp-nav-menu__item--active" : "")
        }
        onMouseEnter={handleMouseEnter}
        onMouseLeave={handleMouseLeave}
        onClick={handleMouseEnter}
      >
        <div className="rp-nav-menu__item__container">
          {item.text}
          <SvgWrapper
            icon={IconArrowDown}
            className="rp-nav-menu__item__icon"
          />
        </div>
        {hoverGroup}
      </li>
    );
  }
  if ("link" in item && typeof item.link === "string") {
    const active = matchNavbar(item, pathname);
    return (
      <li
        className={
          "rp-nav-menu__item" + (active ? " rp-nav-menu__item--active" : "")
        }
      >
        <Link href={item.link} className="rp-nav-menu__item__container">
          {item.text}
        </Link>
      </li>
    );
  }
  return null;
}

function MobileMenuItem({
  item,
  pathname,
  onNavigate,
}: {
  item: NavEntry;
  pathname: string;
  onNavigate: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  if ("items" in item && Array.isArray(item.items) && item.items.length > 0) {
    return (
      <div className="best-mobile-group">
        <button
          type="button"
          className="rp-nav-screen-menu-item"
          aria-expanded={expanded}
          onClick={() => setExpanded((v) => !v)}
        >
          <span className="rp-nav-screen-menu-item__left">{item.text}</span>
          <SvgWrapper
            icon={IconArrowDown}
            className="rp-nav-screen-menu-item__arrow"
          />
        </button>
        {expanded && (
          <div className="best-mobile-sub">
            {item.items.map(
              (sub) =>
                "link" in sub && (
                  <Link
                    key={sub.link}
                    href={sub.link}
                    className={
                      "rp-nav-screen-menu-item" +
                      (matchNavbar(sub, pathname)
                        ? " rp-nav-screen-menu-item--active"
                        : "")
                    }
                    onClick={onNavigate}
                  >
                    <span className="rp-nav-screen-menu-item__left">
                      {sub.text}
                    </span>
                  </Link>
                ),
            )}
          </div>
        )}
      </div>
    );
  }
  if ("link" in item && typeof item.link === "string") {
    const active = matchNavbar(item, pathname);
    return (
      <Link
        href={item.link}
        className={
          "rp-nav-screen-menu-item" +
          (active ? " rp-nav-screen-menu-item--active" : "")
        }
        onClick={onNavigate}
      >
        <span className="rp-nav-screen-menu-item__left">{item.text}</span>
      </Link>
    );
  }
  return null;
}

export function ContextualNav() {
  const { pathname } = useLocation();
  const { site } = useSite();
  const product = useMemo(() => detectProduct(pathname), [pathname]);
  const items = PRODUCT_NAV[product];
  const hasAppearanceSwitch = site.themeConfig.darkMode !== false;
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const modalRoot =
    typeof document !== "undefined"
      ? document.getElementById("__rspress_modal_container") || document.body
      : null;

  return (
    <header className="rp-nav best-nav" data-product={product}>
      <div className="rp-nav__left">
        <NavTitle />
        <span className="best-nav__sep" aria-hidden="true">
          /
        </span>
        <ProductSwitcher current={product} />
      </div>
      <div className="rp-nav__right">
        <Search />
        <ul className="rp-nav-menu rp-nav-menu--right">
          {items.map((item, idx) => (
            <DesktopNavItem
              key={item.text + idx}
              item={item}
              pathname={pathname}
            />
          ))}
        </ul>
        <div className="rp-nav__others">
          <div className="rp-nav-menu__divider" />
          {hasAppearanceSwitch && <SwitchAppearance />}
          <SocialLinks />
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen((v) => !v)}
          aria-label="mobile hamburger"
          aria-expanded={mobileOpen}
          className={
            "rp-nav-hamburger best-mobile-trigger" +
            (mobileOpen ? " rp-nav-hamburger--active" : "")
          }
        >
          <SvgWrapper icon={IconSmallMenu} width={20} height={20} />
        </button>
      </div>
      {mobileOpen &&
        modalRoot &&
        createPortal(
          <div
            className="rp-nav-screen rp-nav-screen--open best-mobile-screen"
            onClick={() => setMobileOpen(false)}
          >
            <div
              className="rp-nav-screen__container"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="best-mobile-products">
                <div className="best-switcher__header">切换产品</div>
                <div className="best-mobile-product-pills">
                  {products.map((p) => {
                    const key = p.path.slice(1);
                    return (
                      <a
                        key={p.path}
                        href={withBase(p.path)}
                        data-tone={key}
                        data-active={key === product}
                        onClick={() => setMobileOpen(false)}
                      >
                        {p.name}
                      </a>
                    );
                  })}
                </div>
              </div>
              <div className="rp-nav-screen-divider" />
              <div className="best-mobile-links">
                {items.map((item, idx) => (
                  <MobileMenuItem
                    key={item.text + idx}
                    item={item}
                    pathname={pathname}
                    onNavigate={() => setMobileOpen(false)}
                  />
                ))}
              </div>
              <div className="rp-nav-screen-divider" />
              <div className="best-mobile-footer">
                {hasAppearanceSwitch && <SwitchAppearance />}
                <SocialLinks />
              </div>
            </div>
          </div>,
          modalRoot,
        )}
    </header>
  );
}
