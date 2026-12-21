import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
type Entry = {
  key: string;
  slug: string;
  summary: string;
  members: [string, string][];
};
declare const __REFERENCE_DATA__: Record<string, Entry[]>;

export default function ApiLookup({
  language,
}: {
  language: "toml" | "python" | "typescript";
}) {
  const toml = language === "toml";
  const prompt = toml ? "搜索 TOML 字段或路径" : "搜索符号、方法或字段";
  const entries = __REFERENCE_DATA__[language];
  const count = toml
    ? entries.reduce((n, entry) => n + entry.members.length, 0)
    : entries.length;
  const [input, setInput] = useState("");
  const [showAll, setShowAll] = useState(false);
  function url(slug: string, anchor?: string) {
    return (
      withBase(toml ? `/toml/${slug}` : `/api/${language}/${slug}`) +
      (anchor ? "#" + anchor : "")
    );
  }

  const normalize = (text: string) =>
    text.toLowerCase().replace(/[._·\s()-]/g, "");

  let value = input.trim();
  if (toml) {
    value = value
      .replace(/^\[(.+)\]$/, "$1")
      .replace(/^sandbox\.toml[.\s]+/i, "")
      .replace(/^(?:sandbox\.)?permissions\.[^.]+\./i, "permissions.*.")
      .replace(/^(?:sandbox\.)?env\.[^.]+$/i, "env.*");
  }

  const query = normalize(value);
  function search(term: string) {
    if (!term) return [];
    const found: { label: string; href: string; score: number }[] = [];
    for (const { key, slug, members, summary } of entries) {
      const name = normalize(key);
      if (
        ((!toml || key.endsWith(".toml")) && name.includes(term)) ||
        summary.toLowerCase().includes(term)
      )
        found.push({
          label: key,
          href: url(slug),
          score: name === term ? 0 : 2,
        });
      for (const [path, id] of members) {
        if (path === "value") continue;
        const label = toml ? path : key + "." + path;
        if (normalize(label).includes(term))
          found.push({
            label,
            href: url(slug, id),
            score:
              // A bare option is usually a configuration lookup. Keep it ahead
              // of the same field in requests delivered to backend implementers.
              normalize(label) === term ||
              (normalize(path) === term && key.endsWith("Options"))
                ? 0
                : normalize(path) === term
                  ? 1
                  : normalize(path.split(".").at(-1)!) === term
                    ? 2
                    : 3,
          });
      }
    }
    return found.sort((a, b) => a.score - b.score);
  }
  const matches = search(query);
  return (
    <div
      className="api-lookup rp-not-doc"
      role="search"
      aria-label={toml ? "TOML 字段" : "当前语言 API"}
    >
      <div className="search-field">
        <svg
          width="18"
          height="18"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <circle cx="10" cy="10" r="7" />
          <path d="m15 15 6 6" />
        </svg>
        <input
          type="search"
          value={input}
          onChange={(e) => {
            setInput(e.target.value);
            setShowAll(false);
          }}
          aria-label={prompt}
          placeholder={prompt}
          autoComplete="off"
          spellCheck={false}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.nativeEvent.isComposing &&
              matches.length
            )
              window.location.assign(matches[0].href);
          }}
        />
        {!query && (
          <span>
            {count} {toml ? "个字段" : "个定义"}
          </span>
        )}
      </div>
      {query && (
        <div className="results">
          <small role="status">
            {matches.length
              ? "找到 " + matches.length + " 项"
              : "没有匹配项，试试更短的名称"}
          </small>
          {matches.slice(0, showAll ? undefined : 8).map((item) => (
            <a key={item.href} href={item.href}>
              {item.label}
            </a>
          ))}
          {matches.length > 8 && (
            <button type="button" onClick={() => setShowAll(!showAll)}>
              {showAll ? "收起" : "查看全部结果"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
