import { spawn } from "node:child_process";
import { once } from "node:events";
import { access, readFile, readdir } from "node:fs/promises";
import { createInterface } from "node:readline";
import { chromium, request } from "playwright";
import assert from "node:assert/strict";
import { apiCatalog } from "../scripts/api_catalog.mjs";

// These entry points live outside Rspress, so its link checks miss them.
const agents = await readFile("AGENTS.md", "utf8");
for (const [, target] of agents.matchAll(/\]\(([^\s)#]+)(?:#[^)]*)?\)/g)) {
  if (!/^[a-z]+:/i.test(target)) await access(target);
}
const readme = await readFile("packages/sandbox/README.md", "utf8");
for (const path of [
  "packages/sandbox/python/README.md",
  "packages/sandbox/typescript/README.md",
]) {
  assert.equal(
    await readFile(path, "utf8"),
    readme,
    path + " differs from README.md",
  );
}

for (const sdk of ["python","typescript"]) {
  assert.equal(await readFile("packages/store/"+sdk+"/README.md","utf8"),
    await readFile("packages/store/README.md","utf8"),"Stale BestStore README");
}

const sources = (await readdir("docs", { recursive: true }))
  .map((file) => file.replaceAll("\\", "/"))
  .filter(
    (file) =>
      /\.mdx?$/.test(file) &&
      !file.split("/").some((part) => part.startsWith(".")),
  )
  .map((file) => [
    file === "index.mdx" ? "" : file.replace(/\.mdx?$/, ""),
    file,
  ]);
const files = new Map(sources);
const pages = [...files.keys()].sort();
const catalog = JSON.parse(await readFile("theme/memory-catalog.json", "utf8"));
const pluginPaths = catalog.rows.map(p => "memory/plugins/" + p.slug).sort();
assert.deepEqual(pages.filter(p => p.startsWith("memory/plugins/")), pluginPaths);
const vfsApiCatalog = JSON.parse(await readFile("theme/vfs-api-catalog.json", "utf8"));
const vfsApiPaths = vfsApiCatalog.groups.flatMap(g => g.items.map(i => "vfs/api/" + i.slug)).sort();
assert.deepEqual(pages.filter(p => p.startsWith("vfs/api/")), vfsApiPaths);
const memoryApiCatalog = JSON.parse(await readFile("theme/memory-api-catalog.json", "utf8"));
const memoryApiPaths = memoryApiCatalog.groups.flatMap(g => g.items.map(i => "memory/api/" + i.slug)).sort();
assert.deepEqual(pages.filter(p => p.startsWith("memory/api/")), memoryApiPaths);
const storeApiCatalog = JSON.parse(await readFile("theme/store-api-catalog.json", "utf8"));
const storeApiPaths = storeApiCatalog.groups.flatMap(g => g.items.map(i => "store/api/" + i.slug)).sort();
assert.deepEqual(pages.filter(p => p.startsWith("store/api/")), storeApiPaths);
const isStore = (path) => path === "store" || path.startsWith("store/");
const isVfs = (path) => path === "vfs" || path.startsWith("vfs/");
const isMemory = (path) => path === "memory" || path.startsWith("memory/");
const isBlog = (path) => path === "blog" || path.startsWith("blog/");
const diagramPages = {
  architecture: ["decision", "architecture", "sequence"],
  "backend/cube": ["sequence"],
  "backend/pool": ["decision"],
  "blog/ai-file-view": ["sequence"],
  "blog/fuse-and-open": ["sequence"],
  "blog/fuse-in-vm": ["sequence"],
  "blog/webdav-on-macos": ["sequence"],
  concepts: ["objects"],
  "concepts/bridge": ["overview"],
  "concepts/protocol": ["decision"],
  "concepts/workspace": ["decision"],
  harness: ["sequence"],
  "memory/architecture": ["sequence"],
  "memory/code": ["objects", "sequence"],
  "memory/presets/qwen38-27b": ["sequence"],
  "memory/integration": ["decision"],
  "plugins/command": ["sequence"],
  "volumes/http": ["sequence"],
  "volumes/modes": ["decision"],
};

// Check the rendered geometry, including wrapped labels on narrow screens.
function inspectDiagrams(figures) {
  return figures.map((figure) => {
    const bounds = figure.getBoundingClientRect();
    const caption = figure.querySelector("figcaption")?.innerText;
    if (!caption || !bounds.width) throw Error("Missing diagram or caption");
    for (const element of figure.querySelectorAll(
      ".node, .label, .edge span, .relation span, .create",
    )) {
      // Connector pseudo-elements intentionally reach beyond the text box.
      const range = document.createRange();
      range.selectNodeContents(element);
      const rect = range.getBoundingClientRect();
      const box = element.getBoundingClientRect();
      if (
        !element.innerText.trim() ||
        !rect.width ||
        rect.left < bounds.left ||
        rect.right > bounds.right ||
        rect.left < box.left - 1 ||
        rect.right > box.right + 1
      )
        throw Error("Clipped label in " + caption + " " + element.innerText);
    }
    if (figure.matches(".overview")) {
      const view = figure.querySelector("a.view[href]");
      if (!view?.innerText.includes("/assets/orders.csv"))
        throw Error("Missing shared path in " + caption);
      const forks = figure.querySelectorAll(".fork");
      if (forks.length !== 2) throw Error(caption);
      for (const [i, fork] of forks.entries()) {
        const box = fork.getBoundingClientRect();
        const choices = i
          ? fork.nextElementSibling
          : fork.previousElementSibling;
        const nodes = choices.querySelectorAll("a.node[href]");
        if (nodes.length !== 3) throw Error(caption);
        const shared = view.getBoundingClientRect();
        if (Math.abs(i ? shared.bottom - box.top : shared.top - box.bottom) > 1)
          throw Error("Detached VFS in " + caption);
        for (const [j, node] of nodes.entries()) {
          const r = node.getBoundingClientRect();
          const x = box.left + (j * box.width) / 2;
          if (
            Math.abs(r.left + r.width / 2 - x) > 1 ||
            Math.abs(i ? r.top - box.bottom : r.bottom - box.top) > 1
          )
            throw Error("Detached branch in " + caption);
        }
      }
      return "overview";
    }
    if (figure.matches(".objects")) {
      const pairs = figure.querySelectorAll(".pair");
      if (pairs.length !== 4) throw Error(caption);
      for (const pair of pairs) {
        const [from, to] = pair.querySelectorAll("a.node[href]");
        const edge = pair.querySelector(".relation").getBoundingClientRect();
        if (
          Math.abs(from.getBoundingClientRect().right - edge.left) > 1 ||
          Math.abs(to.getBoundingClientRect().left - edge.right) > 1
        )
          throw Error("Detached relationship in " + caption);
      }
      return "objects";
    }
    if (figure.matches(".architecture")) {
      if (figure.querySelectorAll("a.node[href]").length !== 7)
        throw Error("Missing architecture links");
      return "architecture";
    }
    if (figure.matches(".sequence")) {
      const lines = [...figure.querySelectorAll(".lifelines i")].map(
        (line) => line.getBoundingClientRect().x,
      );
      const messages = figure.querySelectorAll(".message");
      if (lines.length !== 3 || !messages.length) throw Error(caption);
      for (const message of messages) {
        const { left, right } = message.getBoundingClientRect();
        if (
          left >= right ||
          ![left, right].every((x) =>
            lines.some((line) => Math.abs(line - x) < 2),
          )
        )
          throw Error("Detached arrow in " + caption);
      }
      return "sequence";
    }
    const arrows = figure.querySelectorAll(".down");
    if (!arrows.length) throw Error(caption);
    const nodes = figure.querySelectorAll(
      ".node:not(.blue), .canvas > :last-child",
    );
    for (const [i, arrow] of arrows.entries()) {
      const { top, bottom } = arrow.getBoundingClientRect();
      const from = nodes[i];
      const to = nodes[i + 1];
      if (
        Math.abs(from.getBoundingClientRect().bottom - top) > 1 ||
        Math.abs(to.getBoundingClientRect().top - bottom) > 1
      )
        throw Error("Detached branch in " + caption);
    }
    return "decision";
  });
}

const comparisonGuides = {
  extensions: pages.filter((name) => name.startsWith("plugins/")),
  harness: pages.filter((name) => name.startsWith("agents/")),
  "volumes/volume": ["memory", "directory", "http", "opendal", "custom"].map(
    (name) => "volumes/" + name,
  ),
  "volumes/writes": [
    ...pages.filter((name) => name.startsWith("backend/")),
    ...["memory", "directory", "http", "opendal", "custom"].map(
      (name) => "volumes/" + name,
    ),
  ],
  "volumes/modes": [
    "volumes/sync",
    "volumes/bind",
    "volumes/webdav",
    "volumes/fuse",
    "backend/macos",
    "backend/projfs",
    "backend/winfsp",
  ],
  "concepts/runtime": ["bash", "python", "typescript", "javascript"].map(
    (id) => "concepts/execution#" + id,
  ),
};
// Include an implementation even if only one SDK has exported it so far.
const implementations = new Set(
  ["python", "typescript"].flatMap((language) =>
    apiCatalog(language).flatMap(({ items }) => items.map(({ key }) => key)),
  ),
);

function incompleteRows(tables) {
  return tables.flatMap((table) => {
    const rows = [...table.querySelectorAll("tbody tr")];
    if (!rows.length) return ["empty table"];
    const labels = table.matches(".write-modes, .write-volumes, .mount-modes")
      ? [...table.querySelectorAll("thead th")]
          .slice(1)
          .map((th) => th.textContent)
      : table.classList.contains("choice-table")
        ? ["优势", "限制"]
        : ["服务卷", "命令回调"];
    return rows
      .filter(({ cells }) => {
        if (cells.length !== labels.length + 1) return true;
        return [...cells].some((cell, i) => {
          if (
            !cell.innerText.trim() ||
            !cell.clientWidth ||
            cell.scrollWidth > cell.clientWidth + 1
          )
            return true;
          if (innerWidth >= 640 || i === 0) return false;
          return (
            getComputedStyle(cell, "::before").content !==
            JSON.stringify(labels[i - 1])
          );
        });
      })
      .map((row) => row.innerText);
  });
}

const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});
let base = process.env.DOCS_BASE ?? "http://127.0.0.1:4281/best/";
let preview;
try {
  if (process.argv.includes("--offline")) {
    // Exercise the downloadable file as-is, including its loopback web server.
    const bundle = "dist/site/best-docs.zip";
    preview = spawn(process.env.PYTHON ?? "python3", [bundle, "--no-browser"], {
      stdio: ["ignore", "pipe", "inherit"],
    });
    const lines = createInterface({ input: preview.stdout });
    [base] = await once(lines, "line", { signal: AbortSignal.timeout(10000) });
    assert.match(base, /^http:\/\/127\.0\.0\.1:\d+\/best\/$/);
    const client = await request.newContext({ baseURL: base });
    try {
      const response = await client.get("best-docs.zip");
      assert.equal(response.status(), 200);
      assert.deepEqual(await response.body(), await readFile(bundle));
      assert.equal((await client.get("__main__.py")).status(), 404);
      assert.equal((await client.get("absent")).status(), 404);
      assert.equal((await client.get("guide")).status(), 200);
      for (const file of ["dsh-global.toml", "dsh-settings.schema.json"]) {
        const resource = await client.get(file);
        assert.equal(resource.status(), 200);
        assert.deepEqual(
          await resource.body(),
          await readFile("docs/public/" + file),
        );
        if (file.endsWith(".toml"))
          assert.match(
            resource.headers()["content-type"],
            /^application\/toml/,
          );
      }
      const memoryGuide = await (await client.get("memory/guide.md")).text();
      for (const suffix of ["-py/main.py", "-ts/main.ts"]) {
        const src = "packages/memory/examples/quickstart" + suffix;
        assert.ok(
          memoryGuide.includes((await readFile(src, "utf8")).trim()),
          "Stale Memory example " + src,
        );
      }
      const storeGuide = await (await client.get("store/guide.md")).text();
      for (const suffix of [".py", ".mjs"]) {
        const file = "packages/store/examples/quickstart" + suffix;
        assert.ok(storeGuide.includes((await readFile(file, "utf8")).trim()), "Stale store quickstart " + file);
      }
      const vfsGuide = await (await client.get("vfs/guide.md")).text();
      assert.doesNotMatch(vfsGuide, /best[-_]sandbox/);
      for (const suffix of ["-py/main.py", "-ts/main.ts"]) {
        const src = "packages/vfs/examples/quickstart" + suffix;
        assert.ok(
          vfsGuide.includes((await readFile(src, "utf8")).trim()),
          "Stale VFS quickstart " + src,
        );
      }
      const markdown = await client.get("guide.md");
      assert.match(markdown.headers()["content-type"], /^text\/markdown/);
      const quickstart = await markdown.text();
      for (const file of ["quickstart-py/main.py", "quickstart-ts/main.ts"]) {
        const sample = await readFile(
          "packages/sandbox/examples/" + file,
          "utf8",
        );
        assert.ok(
          quickstart.includes(sample.trim()),
          "Missing Markdown example " + file,
        );
      }
      for (const [guide, example] of [
        ["sync", "bridge"],
        ["custom", "backend"],
      ]) {
        const article = await (
          await client.get("backend/" + guide + ".md")
        ).text();
        for (const suffix of ["-py/main.py", "-ts/main.ts"]) {
          const file = "packages/sandbox/examples/" + example + suffix;
          assert.ok(
            article.includes((await readFile(file, "utf8")).trim()),
            "Stale backend example " + file,
          );
        }
      }
      const full = await (await client.get("llms-full.txt")).text();
      const sources = [
        ...full.matchAll(
          /^url: https:\/\/bestlyg\.github\.io\/best\/(.+)\.md$/gm,
        ),
      ];
      assert.deepEqual(
        sources.map(([, path]) => path).sort(),
        pages.map((path) => path || "index").sort(),
        "Full AI guide coverage",
      );
    } finally {
      await client.dispose();
    }
  }
  // AI tools should be able to fetch this resource without executing the site.
  const plain = await browser.newPage();
  const guides = {};
  for (const product of ["", "vfs/", "sandbox/", "memory/", "store/"]) {
    const guide = await plain.goto(base + product + "llms.txt");
    assert.equal(guide.status(), 200);
    assert.match(guide.headers()["content-type"], /^text\/plain\b/);
    const text = await plain.locator("body").textContent();
    assert.equal(
      text.trim(),
      (await readFile("docs/public/" + product + "llms.txt", "utf8")).trim(),
    );
    guides[product] = text;
    assert.ok(!text.includes("�"), "UTF-8 text");
    for (const [, path] of text.matchAll(
      /https:\/\/bestlyg\.github\.io\/best\/([a-z0-9/-]+)(?:\.md)?(?=[\s)#]|$)/gm,
    )) {
      assert.ok(pages.includes(path), "Missing AI guide target " + path);
    }
  }
  for (const product of ["vfs/", "sandbox/", "memory/", "store/"]) {
    assert.ok(guides[""].includes("/best/" + product + "llms.txt"));
  }
  assert.match(guides["vfs/"], /^# BestVFS/);
  assert.match(guides["vfs/"], /from best_vfs import/);
  assert.match(guides["vfs/"], /from "best-vfs"/);
  assert.doesNotMatch(guides["vfs/"], /best[-_]sandbox/);
  const text = guides["sandbox/"];
  assert.match(text, /^# BestSandbox/);
  assert.ok(text.includes("安装与导入") && !text.includes("�"), "UTF-8 text");
  for (const snippet of [
    "uv add best-sandbox",
    "pnpm add best-sandbox",
    "from best_sandbox import",
    'from "best-sandbox"',
    'import type { VolumeCapability, VolumeOptions } from "best-vfs"',
    "await box.close()",
    "quote --quantity 2",
  ]) {
    assert.ok(text.includes(snippet), "Missing AI guide example " + snippet);
  }
  const { version } = JSON.parse(
    await readFile("packages/sandbox/typescript/package.json", "utf8"),
  );
  assert.ok(text.includes("源码版本 " + version));
  await plain.close();

  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    page.setDefaultTimeout(6000);
    const errors = [];
    if (preview) {
      await page.route("**/*", (route) => {
        if (new URL(route.request().url()).origin === new URL(base).origin)
          return route.continue();
        errors.push("External request " + route.request().url());
        return route.abort();
      });
    }
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(r.url());
    });
    const anchors = new Map();
    const links = [];
    const choicePages = new Set();
    const implementationIndex = new Set();
    const apiMembers = new Set();
    const tomlIndex = [];
    const prefix = new URL(base).pathname;
    const routeName = (path) => path.slice(prefix.length);
    // Leave the interactive page open for the Playground checks below.
    for (const path of [
      ...pages.filter((p) => p !== "playground"),
      "playground",
    ]) {
      const response = await page.goto(base + path, {
        waitUntil: /^(api|toml|memory\/plugins)\//.test(path) ? "load" : "networkidle",
      });
      assert.equal(response.status(), 200, path);
      try {
        await page.locator("h1").first().waitFor();
      } catch (cause) {
        throw new Error(
          `${width}px: missing heading at ${page.url()} (${await page.title()}). ${errors.join(", ")}`,
          { cause },
        );
      }
      if (isBlog(path)) {
        assert.equal(
          await page.locator(".rp-doc-layout__sidebar").count(),
          0,
          path,
        );
        assert.equal(
          await page
            .locator('.rp-nav-menu__item--active a[href$="/blog"]')
            .count(),
          1,
          path + " active blog navigation",
        );
        if (path === "blog") {
          const posts = await page
            .locator("main article")
            .evaluateAll((items) =>
              items.map((item) => ({
                path: item.querySelector("h2 a").pathname,
                date: item.querySelector("time").dateTime,
              })),
            );
          assert.deepEqual(
            posts.map(({ path }) => routeName(path)).sort(),
            pages.filter((p) => p.startsWith("blog/")),
            "blog index must list every post exactly once",
          );
          const dates = posts.map(({ date }) => date);
          assert.deepEqual(
            dates,
            [...dates].sort().reverse(),
            "newest post first",
          );
        } else {
          assert.equal(
            await page
              .locator('main a[href$="/blog"]')
              .evaluate((a) => a.pathname),
            prefix + "blog",
            path + " return to blog",
          );
        }
      } else if (path === "configurator") {
        const form = page.locator(".bs-console");
        const click = (name) =>
          form.getByRole("button", { name, exact: true }).click();
        const preview = form.locator("pre");
        const download = form.getByRole("button", { name: "下载 TOML" });
        await form.getByLabel("运行环境").selectOption("docker");
        assert.ok(await download.isDisabled());
        await form.getByPlaceholder("image", { exact: true }).fill("demo:1");
        assert.ok(await download.isEnabled());
        await click("文件挂载");
        await click("＋ 添加目录");
        await form.getByLabel("挂载名称").fill("reports");
        await form.getByLabel("宿主目录").fill("/srv/demo");
        await click("权限策略");
        await form.getByLabel("禁止写入").fill("/reports");
        await click("资源限制");
        await form.getByLabel("执行超时（秒）").fill("25");
        assert.ok(await download.isEnabled());
        const toml = await preview.innerText();
        for (const key of [
          "demo:1",
          "sandbox.mounts.reports",
          "/srv/demo",
          "deny_write",
          "timeout = 25",
        ])
          assert.ok(toml.includes(key), key);
        const saved = page.waitForEvent("download");
        await download.click();
        const file = await saved;
        assert.equal(file.suggestedFilename(), "sandbox.toml");
        assert.equal(
          (await readFile(await file.path(), "utf8")).trim(),
          toml.trim(),
        );
        await click("TOML");
        await form.getByLabel("编辑 TOML").fill("[bad");
        assert.ok(await download.isDisabled());
        await form.locator("input[type=file]").setInputFiles({
          name: "sandbox.toml",
          mimeType: "application/toml",
          buffer: Buffer.from(toml),
        });
        await form.locator(".bs-ok").waitFor();
        await click("基础配置");
        assert.equal(await form.getByLabel("运行环境").inputValue(), "docker");
      } else if (path === "store") {
        const demo = page.locator("main.store-home .store-demo");
        const result = demo.locator("output");
        assert.match(await result.innerText(), /双方修改/);
        await demo.getByRole("button", {name: /采用草稿/}).click();
        assert.match(await result.innerText(), /v2/);
        await demo.getByRole("button", {name: /保留主分支/}).click();
        assert.match(await result.innerText(), /review/);
        await demo.getByRole("button", {name: /重置演示/}).click();
        assert.match(await result.innerText(), /双方修改/);
      } else if (path === "memory") {
        const home = page.locator("main.memory-home");
        assert.equal(await page.locator(".rp-doc-layout__sidebar").count(), 0);
        assert.deepEqual(
          await home.locator(".product-links a").evaluateAll((links) =>
            links.map((a) => a.pathname),
          ),
          [prefix + "memory/philosophy", prefix + "memory/guide"],
        );
        assert.equal(await home.locator(".ph-pillars-grid > a").count(), 3);
        const preview = home.locator(".memory-preview");
        const answer = () => preview.locator(".memory-result strong").innerText();
        assert.equal(await answer(), "按财务月汇总");
        await preview.getByRole("button", { name: /记录/ }).click();
        assert.equal(await answer(), "按自然月汇总");
        await preview.getByRole("button", { name: "同事" }).click();
        assert.equal(await answer(), "暂无可用依据");
        await preview.getByRole("button", { name: "本人" }).click();
        await preview.getByRole("button", { name: /撤回/ }).click();
        assert.match(await preview.locator(".memory-result").innerText(), /不回退/);
        const destinations = [
          "overview", "presets/qwen38-27b", "plugins", "benchmarks#scores",
          "api", "layers", "injection", "views", "plugin-system", "llms.txt",
        ];
        const directory = home.locator(".memory-guide a");
        assert.deepEqual(
          (await directory.evaluateAll(links => links.map(a => a.pathname))).sort(),
          pages.filter(
            p =>
              p.startsWith("memory/") &&
              !p.startsWith("memory/plugins/") &&
              !p.startsWith("memory/api/"),
          )
            .map(p => prefix + p),
          "Product directory covers each Memory guide once",
        );
        const links = home.locator(".product-intro a:not(.rp-header-anchor)");
        assert.equal(await links.count(), destinations.length);
        for (const [i, target] of destinations.entries()) {
          const link = links.nth(i);
          // Click the description, not just the heading, on each chapter card.
          const hit = i < 4 ? link.locator("p") : link;
          await hit.click();
          await page.waitForURL(base + "memory/" + target);
          if (target === "llms.txt") {
            assert.match(await page.locator("body").innerText(), /^# BestMemory/);
          } else {
            await page.locator(".rp-doc-layout__sidebar a.rp-sidebar-item--active").waitFor({ state: "attached" });
            if (target.includes("#")) await page.locator("#" + target.split("#")[1]).waitFor();
          }
          await page.goto(base + "memory", { waitUntil: "load" });
        }
      } else if (path && !["playground", "vfs", "sandbox"].includes(path)) {
        // Wait for hydration to scroll the selected item into the sidebar viewport.
        const current = await page
          .waitForFunction(() => {
            const row = document.querySelector(
              ".rp-doc-layout__sidebar a.rp-sidebar-item--active",
            );
            if (!row) return false;
            const { y, bottom } = row.getBoundingClientRect();
            if (
              y >= (innerWidth >= 960 ? 64 : 0) &&
              bottom <= innerHeight &&
              bottom > y
            )
              return row.pathname;
            return false;
          })
          .catch((error) => {
            throw Error(
              path + " sidebar did not reveal the current item at " + width,
              { cause: error },
            );
          });
        assert.equal(
          routeName(await current.jsonValue()),
          path,
          "current sidebar page",
        );
        await current.dispose();
      }
      const info = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth > innerWidth + 1,
        ids: [...document.querySelectorAll("main [id]")].map((el) => el.id),
        links: [...document.querySelectorAll("main a[href]")].map(
          (el) => el.href,
        ),
      }));
      assert.ok(!info.overflow, path + " horizontal overflow");
      if (path === "blog/chart-handoff") {
        const chart = page.locator("main .chart-revision");
        const rows = chart.locator(".region");
        const values = () =>
          rows.evaluateAll((items) => items.map((row) => row.textContent));
        assert.deepEqual(await values(), [
          "海湾42",
          "西岭68",
          "江城0",
          "松林未上报",
        ]);
        await chart.getByLabel("按销量降序").check();
        assert.deepEqual(await values(), [
          "西岭68",
          "海湾42",
          "江城0",
          "松林未上报",
        ]);
        assert.match(await chart.locator(".source").innerText(), /110 台/);
        await chart.getByLabel("使用更新后的表").check();
        assert.deepEqual(await values(), [
          "海湾85",
          "西岭68",
          "江城0",
          "松林未上报",
        ]);
        assert.match(await chart.locator(".source").innerText(), /153 台/);
      }
      if (path === "blog/webdav-on-macos") {
        const table = page.locator("main .blog-metrics table");
        assert.ok(
          await table.evaluate(
            (t) => t.offsetWidth <= t.parentElement.clientWidth,
          ),
          "GET counts and response bytes should fit together at " + width,
        );
      }
      if (path === "memory/benchmarks") {
        const mainRows = page.locator("main table").first().locator("tbody tr");
        for (const framework of ["OmniMemEval", "AgentMemoryBench", "MemoryAgentBench", "MemoryArena"]) {
          assert.ok(await mainRows.filter({ hasText: framework }).count(), framework);
        }
        const counts = await page.locator("main table").evaluateAll(tables =>
          tables.flatMap(table => {
            const index = [...table.querySelectorAll("thead th")].findIndex(
              th => th.textContent.trim() === "共同有效 / 计划",
            );
            return index < 0 ? [] : [...table.querySelectorAll("tbody tr")].map(
              row => [row.cells[1].textContent, row.cells[index].textContent.trim()],
            );
          }),
        );
        assert.ok(counts.length && counts.every(([, count]) => count.includes("/")));
        for (const [task, expected] of [["Travel", "1/1 组 · 8/8 位旅客"], ["Shopping", "6/6 组 · 36/36 步"]]) {
          const metrics = counts.filter(([name]) => name.startsWith(task + " ·"));
          assert.equal(metrics.length, task === "Travel" ? 3 : 2);
          assert.ok(metrics.every(([, count]) => count === expected));
        }
      }
      if (path === "memory/philosophy") {
        const atlas = page.locator(".ph-atlas");
        await atlas.getByRole("button", { name: /业务数据库/ }).click();
        assert.match(await atlas.innerText(), /request_only/);
        await atlas.getByRole("tab", { name: /记忆语义跃迁/ }).click();
        assert.equal(await atlas.locator(".ph-stage").count(), 4);
        await atlas.getByRole("tab", { name: /AI 迭代冲击 SOTA/ }).click();
        assert.match(await atlas.innerText(), /qwen38-27b/);
        assert.equal(await atlas.locator(".ph-audit-item").count(), 4);
        assert.equal(await page.locator("#evidence").count(), 1);
        assert.equal(await page.locator("#discipline").count(), 1);
      }
      if (path === "memory/plugin-system") {
        const diagram = page.locator(".mp-diagram[data-mode='contracts']");
        assert.equal(await diagram.locator(".mp-tier").count(), 4);
        await diagram.locator('.mp-feature-card[data-block="app-views"]').click();
        assert.match(await diagram.locator(".mp-inspector").innerText(), /ViewStrategy/);
        const ports = page.locator(".mc-ports");
        assert.match(await ports.innerText(), /DirectoryProvider/);
        assert.match(await ports.innerText(), /语义存储目录提供方[\s\S]*sql\.directory[\s\S]*SQLDirectoryProvider/);
        await ports.getByRole("button", { name: /融合与排序/ }).click();
        assert.match(await ports.innerText(), /CandidateFusion/);
      }
      if (path === "memory/views") {
        const view = page.locator(".mc-view");
        await view.getByText("/personal/", { exact: true }).click();
        assert.match(await view.innerText(), /我习惯先看摘要/);
        await view.getByText("同事", { exact: true }).click();
        assert.doesNotMatch(await view.innerText(), /personal|我习惯先看摘要/);
        assert.match(await view.innerText(), /团队周五提交报表/);
        await view.getByText("无权限", { exact: true }).click();
        assert.equal(await view.locator(".mc-view-files button").count(), 0);
      }
      if (path === "memory/layers") {
        const layers = page.locator(".mc-layers");
        assert.deepEqual(await layers.locator(".mc-step code").allTextContents(), ["Source", "episode", "knowledge", "skill"]);
        await layers.getByText("事实与画像", { exact: true }).click();
        await layers.getByText("撤回周五发言").click();
        assert.match(await layers.innerText(), /周一发言仍可见/);
        await layers.getByText("行动与反馈").click();
        assert.match(await layers.innerText(), /action_trace/);
      }
      if (path === "memory/architecture") {
        const diagram = page.locator(".mp-diagram[data-mode]");
        assert.equal(await diagram.locator(".mp-tier").count(), 4);
        assert.equal(await diagram.locator(".mp-infra-columns > .mp-subgroup").count(), 3);
        for (const id of ["tier-app", "tier-plugins", "tier-engine", "tier-infra"]) {
          assert.equal(await page.locator("#" + id).count(), 1, "missing " + id);
        }
        assert.equal(await page.locator("#events").count(), 1, "missing #events");
        await diagram.locator(".mp-view-switch").getByRole("button", { name: "default" }).click();
        assert.equal(await diagram.locator('.mp-feature-card[data-block="cap-vector"]').getAttribute("data-enabled"), "false");
        await diagram.locator(".mp-view-switch").getByRole("button", { name: "qwen38-27b" }).click();
        assert.equal(await diagram.locator('.mp-feature-card[data-block="cap-vector"]').getAttribute("data-enabled"), "true");
        await diagram.locator(".mp-view-switch").getByRole("button", { name: "全能力全景" }).click();
        const overview = page.locator(".mc-overview");
        await overview.getByRole("button", {name: /上下文组装/}).click();
        assert.equal(await overview.locator(".mc-strip a").count(), catalog.rows.filter(p => p.group === "上下文组装").length);
      }
      if (path === "memory/presets") {
        const diagram = page.locator(".mp-diagram");
        assert.equal(await diagram.locator(".mp-tier").count(), 4);
        await diagram.locator(".mp-view-switch").getByRole("button", { name: "recommended" }).click();
        assert.equal(await diagram.locator('.mp-feature-card[data-block="cap-profile"]').getAttribute("data-enabled"), "false");
      }
      if (path.startsWith("memory/presets/")) {
        const preset = catalog.profiles.find(p => path === "memory/presets/" + p.slug);
        assert.ok(preset, path);
        const diagram = page.locator(".mp-diagram[data-profile]");
        assert.equal(await diagram.locator(".mp-tier").count(), 4);
        assert.equal(await page.locator(".mp-paths .mp-band").count() > 1, true);
        assert.ok(await page.locator(".mp-flow li").count() >= 3);
        const inventory = page.locator(".mp-inventory");
        const coveredBindings = (
          await inventory
            .locator("article")
            .evaluateAll((nodes) =>
              nodes.flatMap((n) => (n.dataset.bindings || "").split(",")).filter(Boolean),
            )
        ).sort();
        assert.deepEqual(
          coveredBindings,
          preset.bindings.map((b) => b.name).sort(),
        );
        await diagram.locator('.mp-feature-card[data-block="store-semantic"]').click();
        assert.ok((await diagram.locator(".mp-inspector").innerText()).includes("memory.store"));
        if (preset.slug === "qwen38-27b") {
          await diagram.locator('.mp-feature-card[data-block="cap-profile"]').click();
          assert.match(await diagram.locator(".mp-inspector").innerText(), /profile\.review/);
          const search = inventory.getByRole("searchbox");
          await search.fill("query_timeout_seconds");
          assert.match(await inventory.locator('[data-card="vector"] details[open]').innerText(), /query_timeout_seconds/);
          await search.fill("");
          await inventory.getByRole("button", { name: "写入自动运行" }).click();
          assert.deepEqual(await inventory.locator("article .mp-cap-head strong").allTextContents(), ["用户画像提取"]);
          await inventory.getByRole("button", { name: "外部模型" }).click();
          assert.equal(await inventory.locator("article").count(), 3);
        }
      }
      if (path === "memory/plugins") {
        const list = page.locator(".mc-catalog");
        assert.equal(await list.locator(".mc-list details[open]").count(), 0);
        await list.locator("summary").filter({hasText: "目录与视图"}).click();
        await list.getByText("view.service", {exact:true}).waitFor();
        assert.deepEqual((await list.locator(".mc-entry a").evaluateAll(as => as.map(a => a.pathname))).sort(), pluginPaths.map(p => prefix + p));
        await list.getByLabel("扩展端口").selectOption("fusion");
        await list.getByLabel("已绑定到").selectOption("recommended");
        assert.deepEqual(await list.locator(".mc-entry a").evaluateAll(as => as.map(a => a.dataset.pluginKey)), ["rrf.fusion"]);
        assert.deepEqual(await list.locator(".mc-entry a").allTextContents(), ["倒数排名融合器（RRF）"]);
        await list.getByText("清除筛选").click();
        await list.getByRole("searchbox").fill("candidate_multiplier");
        assert.ok((await list.locator(".mc-entry a").evaluateAll(as => as.map(a => a.dataset.pluginKey))).includes("recall.pipeline"));
        await list.getByRole("searchbox").fill("memory.published");
        assert.ok((await list.locator(".mc-entry a").evaluateAll(as => as.map(a => a.dataset.pluginKey))).includes("curate.processor"));
        const compare = page.locator(".mc-presets");
        assert.ok(await compare.getByLabel("只看变化").isChecked());
        assert.match(await compare.innerText(), /search · 替换/);
        await compare.getByLabel("基准预设").selectOption("qwen38-27b");
        assert.equal(await compare.locator(".mc-binding").count(), 0);
      }
      if (path.startsWith("memory/plugins/")) {
        const plugin = catalog.rows.find(p => path === "memory/plugins/" + p.slug);
        assert.ok((await page.locator("main h1").first().innerText()).includes(plugin.title));
        assert.ok((await page.locator("main").innerText()).includes(plugin.id));
        assert.match(await page.locator("main").innerText(), /事件与触发机制/);
        if (plugin.id === "review.processor") {
          const body = await page.locator("main").innerText();
          assert.match(body, /source\.observed/);
          assert.match(body, /reviewer\.completed/);
        }
        assert.deepEqual(await page.locator("main tbody tr td:first-child code").allTextContents(), plugin.fields);
        assert.equal(await page.locator("main .language-json").count(), 1);
      }
      if (path === "") {
        const map = page.locator("main figure.layer-map");
        const targets = ["memory/architecture#layers", "architecture#layers", "vfs/architecture", "store/architecture"];
        assert.deepEqual(
          await map.locator("a.node").evaluateAll((nodes) =>
            nodes.map((a) => a.pathname + a.hash),
          ),
          targets.map((p) => prefix + p),
        );
        await map.evaluate((figure) => {
          for (const node of figure.querySelectorAll("a.node")) {
            if (!node.offsetWidth || node.scrollWidth > node.clientWidth + 1)
              throw Error("Clipped architecture node: " + node.innerText);
          }
          const arrows = figure.querySelectorAll(".map-cell i");
          if (!arrows.length) throw Error("Missing architecture connectors");
          for (const arrow of arrows) {
            const row = arrow.closest(".map-layer");
            const node = arrow.parentElement.querySelector("a.node");
            const incoming = arrow.classList.contains("map-in");
            const from = incoming ? row.previousElementSibling : node;
            const to = incoming ? node : row.nextElementSibling;
            const { top, bottom } = arrow.getBoundingClientRect();
            if (bottom <= top || Math.abs(from.getBoundingClientRect().bottom - top) > 1 ||
                Math.abs(to.getBoundingClientRect().top - bottom) > 1)
              throw Error("Detached connector: " + node.innerText);
          }
        });
      }
      if (diagramPages[path]) {
        const figures = page.locator("main figure.bs-figure");
        assert.deepEqual(
          await figures.evaluateAll(inspectDiagrams),
          diagramPages[path],
          path + " diagrams at " + width,
        );
      }
      if (path === "architecture") {
        const routes = page.locator("main figure.decision a.node");
        assert.deepEqual(
          await routes.evaluateAll((nodes) =>
            nodes.map((n) => n.pathname + n.hash),
          ),
          [
            prefix + "volumes/vfs",
            prefix + "backend/sync",
            prefix + "architecture#layers",
          ],
        );
      }
      if (!path) {
        assert.deepEqual(
          await page.locator(".best-products h2 a").allTextContents(),
          ["BestVFS", "BestSandbox", "BestMemory", "BestStore"],
        );
        assert.deepEqual(
          await page
            .locator(".product-links a")
            .evaluateAll((links) => links.map((a) => a.pathname)),
          [
            "vfs",
            "vfs/guide",
            "sandbox",
            "guide",
            "memory",
            "memory/guide",
            "store",
            "store/guide",
          ].map((p) => prefix + p),
        );
        const switcher = page.locator(".best-switcher");
        await switcher.locator(".best-switcher__trigger").click();
        assert.deepEqual(
          await switcher
            .locator(".best-switcher__item strong")
            .allTextContents(),
          ["BestVFS", "BestSandbox", "BestMemory", "BestStore"],
        );
        await page.keyboard.press("Escape");
        assert.ok(
          await page
            .locator(".product-art img")
            .evaluateAll((images) =>
              images.every(
                (img) =>
                  img.naturalWidth && img.getBoundingClientRect().height > 0,
              ),
            ),
        );
      } else if (!isBlog(path)) {
        const expectedProduct = isStore(path) ? "BestStore" : isMemory(path)
          ? "BestMemory"
          : isVfs(path)
            ? "BestVFS"
            : "BestSandbox";
        assert.equal(
          await page.locator(".best-switcher__name").textContent(),
          expectedProduct,
          path + " product switcher",
        );
        if (width === 1280) {
          const navTexts = await page
            .locator(".best-nav .rp-nav-menu > li")
            .allTextContents();
          if (isStore(path)) {
            assert.ok(navTexts.includes("版本与合并") && navTexts.includes("API 手册"), path + " store nav");
          } else if (isMemory(path)) {
            assert.ok(navTexts[0] === "设计理念" && navTexts.includes("预设方案") && navTexts.includes("基准成绩"), path + " memory nav");
          } else if (isVfs(path)) {
            assert.ok(navTexts[0] === "设计理念" && navTexts.includes("卷与权限") && navTexts.includes("API 手册"), path + " vfs nav");
          } else {
            assert.ok(navTexts[0] === "设计理念" && navTexts.includes("执行后端") && navTexts.includes("Playground"), path + " sandbox nav");
          }
        }
      }
      if (path === "vfs") {
        assert.equal(
          await page.locator(".vfs-home .rp-header-anchor:visible").count(),
          0,
        );
        assert.equal(await page.locator(".vfs-home .pg-pillars-grid > a").count(), 3);
        assert.equal(await page.locator(".vfs-home .vfs-focus-grid > a").count(), 4);
        assert.equal(await page.locator(".vfs-home .pg-grid > section").count(), 4);
        const view = page.locator(".vfs-preview");
        await view.getByRole("button", { name: "TypeScript" }).click();
        await view.getByRole("button", { name: /report.txt/ }).click();
        assert.match(
          await view.locator(".vfs-read code").textContent(),
          /readFile\("\/drafts\/report.txt"\)/,
        );
        assert.match(await view.locator(".vfs-read pre").textContent(), /42/);
        await view.getByRole("button", { name: "Python" }).click();
        assert.match(
          await view.locator(".vfs-read code").textContent(),
          /read_file/,
        );
      }
      if (path === "sandbox") {
        const home = page.locator("main.bridge-home");
        assert.equal(await home.locator(".pg-pillars-grid > a").count(), 3);
        assert.equal(await home.locator(".pg-grid > section").count(), 6);
        const columns = home.locator(".bh-columns > div");
        assert.equal(await columns.count(), 3);
        const columnBounds = await columns.evaluateAll((items) =>
          items.map((node) => node.getBoundingClientRect().y),
        );
        if (width === 1280) assert.equal(new Set(columnBounds).size, 1);
        else
          assert.ok(
            columnBounds[0] < columnBounds[1] &&
              columnBounds[1] < columnBounds[2],
          );
        const nodes = home.locator(".bh-nodes button");
        assert.equal(await nodes.count(), 6);
        const button = (name) =>
          home.getByRole("button", { name, exact: true });
        await button("Git").click();
        await button("自有服务").click();
        assert.match(
          await home.locator(".bh-detail").innerText(),
          /GitVolume[\s\S]*自有服务/,
        );
        assert.match(
          await home.locator(".bh-route h2").innerText(),
          /Git\s*VFS\s*自有服务/,
        );
        await button("S3").click();
        await button("Docker").click();
        assert.match(
          await home.locator(".bh-detail").innerText(),
          /OpenDALVolume[\s\S]*容器执行/,
        );
        assert.equal(
          await home.locator(".bh-path code").textContent(),
          "cat /assets/orders.csv",
        );
        await button("TypeScript").click();
        assert.equal(
          await home.locator(".bh-shell code").textContent(),
          "pnpm add best-sandbox",
        );
        await button("Python").click();
        assert.equal(
          await home.locator(".bh-shell code").textContent(),
          "uv add best-sandbox",
        );
        assert.ok(
          await home
            .locator("a")
            .evaluateAll(
              (links, prefix) =>
                links.every((a) => a.pathname.startsWith(prefix)),
              prefix,
            ),
          "Home links must respect the site base",
        );
        const bounds = await nodes.evaluateAll((items) =>
          items.map(
            (item) =>
              item.scrollWidth <= item.clientWidth + 1 &&
              item.getBoundingClientRect().height >= 32,
          ),
        );
        assert.ok(bounds.every(Boolean), "Bridge selector must fit " + width);
      }
      if (path === "guide" || path === "store/guide" || path === "vfs/guide" || path === "memory/guide") {
        const product = isStore(path) ? "store/" : isMemory(path)
          ? "memory/"
          : isVfs(path)
            ? "vfs/"
            : "sandbox/";
        const samples = page.locator("main .rp-tabs").last();
        for (const [language, needle] of [
          [
            "TypeScript",
            isStore(path) ? 'from "best-store"' : isMemory(path)
              ? 'from "best-memory"'
              : isVfs(path)
                ? 'from "best-vfs"'
                : 'from "best-sandbox"',
          ],
          [
            "Python",
            isStore(path) ? "from best_store import" : isMemory(path)
              ? "from best_memory import"
              : isVfs(path)
                ? "from best_vfs import"
                : "from best_sandbox import",
          ],
        ]) {
          await samples.getByText(language, { exact: true }).first().click();
          const sample = samples.locator(
            '.rp-tabs__content__item[aria-hidden="false"] pre code',
          );
          assert.ok(
            (await sample.textContent()).includes(needle),
            language + " tab did not switch",
          );
        }
        const ai = page.locator('main a[href$="/llms.txt"]');
        assert.equal(
          await ai.getAttribute("href"),
          prefix + product + "llms.txt",
        );
        // Test the copy action without touching the machine's clipboard.
        await page.evaluate(() => {
          Object.defineProperty(navigator, "clipboard", {
            value: {
              writeText: async (value) => {
                window.copiedGuide = value;
              },
            },
          });
        });
        await page.getByRole("button", { name: "复制给 AI" }).click();
        await page.getByText("已复制指南", { exact: true }).waitFor();
        assert.equal(
          await page.evaluate(() => window.copiedGuide.trim()),
          guides[product].trim(),
        );
        if (width === 1280) {
          for (const w of [769, 860, 960, 1024, 1160, 1200, 1280]) {
            await page.setViewportSize({ width: w, height: 850 });
            const fits = await page.evaluate(() => {
              const nav = document.querySelector(".rp-nav");
              const left = nav
                .querySelector(".rp-nav__left")
                .getBoundingClientRect();
              const right = nav
                .querySelector(".rp-nav__right")
                .getBoundingClientRect();
              const items = [...nav.querySelectorAll(".rp-nav-menu > li")];
              const menuVisible =
                items.length > 0 &&
                items.every((el) => el.getBoundingClientRect().width > 0);
              const hamburgerVisible =
                (nav
                  .querySelector(".best-mobile-trigger")
                  ?.getBoundingClientRect().width ?? 0) > 0;
              return (
                left.right <= right.left + 1 &&
                right.right <= innerWidth + 1 &&
                nav.scrollWidth <= nav.clientWidth + 1 &&
                (innerWidth >= 1024 ? menuVisible : hamburgerVisible)
              );
            });
            assert.ok(fits, "Navigation clipped at " + w + " on " + path);
          }
          await page.setViewportSize({ width: 1280, height: 850 });
        }
      }
      if (path === "concepts") {
        const entries = await page
          .locator("main #implementations ~ ul a")
          .evaluateAll((links) => links.map((link) => link.pathname));
        for (const entry of entries) implementationIndex.add(routeName(entry));
      }
      const tables = page.locator("main :is(.choice-table, .backend-modes)");
      if (await tables.count()) {
        choicePages.add(path);
        const invalid = await tables.evaluateAll(incompleteRows);

        assert.deepEqual(
          invalid,
          [],
          path + " incomplete comparison at " + width,
        );
      }
      if (path === "volumes/modes") {
        const modes = page.locator("main .mount-modes");
        assert.equal(
          await modes.locator("th:nth-child(2)").textContent(),
          "写入支持",
        );
        const writes = await modes
          .locator("tbody tr")
          .evaluateAll((rows) =>
            Object.fromEntries(
              rows.map((row) => [
                row.cells[0].querySelector("a").textContent,
                row.cells[1].textContent,
              ]),
            ),
          );
        assert.deepEqual(writes, {
          同步: "同步回写",
          原生目录: "只读或实时写入",
          WebDAV: "只读挂载，可写卷自动同步回写",
          "Linux FUSE": "实时写入",
          macFUSE: "只读挂载，拒绝可写卷",
          ProjFS: "只读挂载，可写卷自动同步回写",
          WinFsp: "实时写入",
        });
      }
      if (path === "backends") {
        for (const section of ["choice-table", "backend-modes"]) {
          const targets = await page
            .locator(`main .${section} tbody td:first-child a`)
            .evaluateAll((links) => links.map((a) => a.pathname));
          assert.deepEqual(
            targets.map(routeName).sort(),
            pages.filter((name) => name.startsWith("backend/")),
            section + " must link to every backend guide",
          );
        }
      }
      if (comparisonGuides[path]) {
        const targets = await tables
          .locator("td:first-child a")
          .evaluateAll((items) =>
            items.map((item) => [item.pathname, item.hash]),
          );
        for (const guide of comparisonGuides[path]) {
          assert.ok(
            targets.some(([name, hash]) => {
              const target = routeName(name);
              return target === guide || target + hash === guide;
            }),
            path + " missing " + guide,
          );
        }
      }
      if (path === "concepts/runtime" || path === "volumes/volume") {
        const documented = new Set(
          await tables.locator("td code").allTextContents(),
        );
        const expected =
          path === "concepts/runtime"
            ? ["bash", "python", "js", "ts"]
            : [...implementations].filter((key) => key.endsWith("Volume"));
        for (const key of expected)
          assert.ok(documented.has(key), path + " missing " + key);
      }

      if (path === "concepts/execution") {
        assert.ok(
          await page
            .locator("main table")
            .first()
            .evaluate((table) => table.scrollWidth <= table.clientWidth),
          "Runtime overview requires horizontal scrolling",
        );
        const languages = await page
          .locator("main h3")
          .evaluateAll((items) => items.slice(0, 4).map((item) => item.id));
        assert.deepEqual(languages, [
          "bash",
          "python",
          "typescript",
          "javascript",
        ]);
        for (const id of languages) {
          assert.equal(
            await page.locator(`main table a[href="#${id}"]`).count(),
            1,
          );
        }
      }
      if (/^(api\/\w+|toml)\//.test(path)) {
        const source = await readFile("docs/" + files.get(path), "utf8");
        const expected = [
          ...source.matchAll(/class(?:Name)?="api-member" id="([^"]+)"/g),
        ].map((m) => m[1]);
        const members = await page
          .locator("main .api-member")
          .evaluateAll((items) =>
            items.map((item) => {
              const row = item.closest("tr");
              const type = row?.querySelector(".api-type")?.textContent;
              const description = row?.cells[1]?.textContent?.trim();
              if (
                !row ||
                row.cells.length !== 2 ||
                row.scrollWidth > row.offsetWidth + 2 ||
                !type ||
                !description ||
                item.hash !== "#" + item.id ||
                item.closest("details")
              )
                throw Error("Incomplete or clipped API row " + item.id);
              // A sticky header inside Rspress's scroll container can cover
              // the first parameter even when the table fits horizontally.
              if (row.sectionRowIndex === 0) {
                const header = row.closest("table").tHead;
                if (
                  !header ||
                  header.getBoundingClientRect().bottom >
                    row.getBoundingClientRect().top + 1
                )
                  throw Error(
                    "Missing or overlapping table header: " + item.id,
                  );
              }
              return item.id;
            }),
          );
        if (path === "api/python/sandbox") {
          assert.equal(
            await page.locator("#sandbox-init").textContent(),
            "__init__()",
          );
        }
        if (path.endsWith("/volumemounts")) {
          const type = await page.locator("main .api-type").textContent();
          assert.equal(
            type,
            path === "api/python/volumemounts"
              ? "Mapping[str, Volume]"
              : "Readonly<Record<`/${string}`, Volume>>",
          );
        }
        assert.deepEqual(
          members,
          expected,
          path + " missing rendered API entries",
        );
        assert.equal(
          new Set(info.ids).size,
          info.ids.length,
          path + " duplicate anchors",
        );
        for (const id of members) apiMembers.add(path + "#" + id);
        if (path.startsWith("toml/")) {
          assert.ok(members.length);
          assert.equal(
            await page.locator("main tbody small").count(),
            members.length,
          );
          await page.locator("main .language-toml pre code").first().waitFor();
        } else if (source.includes("## 定义与源码注释")) {
          assert.ok(members.length > 0, path + " has no rendered members");
          await page
            .locator("main pre code")
            .first()
            .waitFor({ state: "visible" });
        } else {
          assert.ok(
            source.includes("## 模块成员"),
            path + " missing module links",
          );
        }
      }
      anchors.set(path, new Set(info.ids));
      for (const href of info.links) {
        if (href.startsWith(base)) links.push({ path, href });
      }
      const sectionSidebars = {
        "store/guide": ["store/architecture", "store/backends", "store/guide", "store/integration"],
        "store/api": ["store/api", ...storeApiPaths].sort(),
        // BestVFS: 4 independent top-nav sections (including the shared and TypeScript API pages)
        "vfs/philosophy": ["vfs/philosophy"],
        "vfs/guide": ["vfs/architecture", "vfs/guide", "vfs/sandbox"],
        "vfs/volumes": ["vfs/io", "vfs/permissions", "vfs/union", "vfs/volumes"],
        "vfs/api": ["vfs/api", ...vfsApiPaths].sort(),
        // BestMemory: 7 independent top-nav sections
        "memory/philosophy": ["memory/philosophy"],
        "memory/guide": [
          "memory/dsh",
          "memory/guide",
          "memory/http",
          "memory/integration",
          "memory/pi",
          "memory/sandbox",
          "memory/sdk",
          "memory/vfs",
        ],
        "memory/architecture": [
          "memory/access",
          "memory/architecture",
          "memory/concepts",
          "memory/injection",
          "memory/layers",
          "memory/overview",
          "memory/views",
        ],
        "memory/presets/qwen38-27b": [
          "memory/presets",
          "memory/presets/advanced-offline",
          "memory/presets/advanced-online",
          "memory/presets/default",
          "memory/presets/qwen38-27b",
          "memory/presets/recommended",
        ],
        "memory/plugins": [
          "memory/extensions",
          "memory/plugin-system",
          "memory/plugins",
          "memory/retrieval",
          "memory/typescript-registry",
          ...pluginPaths,
        ].sort(),
        "memory/api": [
          "memory/api",
          ...memoryApiPaths,
          "memory/code",
          "memory/configuration",
          "memory/deployment",
          "memory/structures",
        ].sort(),
        "memory/benchmarks": ["memory/benchmarks", "memory/parity"],
        // BestSandbox: 6 independent doc top-nav sections (+ 3 reference manuals below)
        "concepts/bridge": ["concepts/bridge"],
        guide: [
          "advanced",
          "architecture",
          "configuration",
          "dependencies",
          "development",
          "extensions",
          "guide",
          ...pages.filter((p) => p.startsWith("plugins/")),
          "release",
          "testing",
        ].sort(),
        concepts: pages
          .filter((p) => p === "concepts" || (p.startsWith("concepts/") && p !== "concepts/bridge"))
          .sort(),
        "volumes/vfs": pages.filter((p) => p.startsWith("volumes/")).sort(),
        harness: pages.filter((p) => p === "harness" || p.startsWith("agents/")).sort(),
        backends: pages.filter((p) => p === "backends" || p.startsWith("backend/")).sort(),
      };
      if (
        path in sectionSidebars ||
        ["api/python", "api/typescript", "toml"].includes(path)
      ) {
        const sidebar = await page
          .locator(".rp-doc-layout__sidebar a.rp-sidebar-item")
          .evaluateAll((items) => items.map((a) => a.pathname));
        const api = path.startsWith("api/");
        const details = pages.filter((p) => p.startsWith(path + "/"));
        const expected =
          path in sectionSidebars
            ? sectionSidebars[path]
            : [path, ...details].sort();
        assert.deepEqual(
          sidebar.map(routeName).sort(),
          expected,
          path + " independent sidebar",
        );
        if (api || path === "toml") {
          const tabs = page.locator(".reference-tabs a");
          assert.deepEqual(
            await tabs
              .evaluateAll((as) => as.map((a) => a.pathname))
              .then((paths) => paths.map(routeName)),
            ["api/python", "api/typescript", "toml"],
          );
          assert.equal(
            await page
              .locator(".rp-prev-next-page__next")
              .evaluate((a) => a.pathname),
            sidebar[1],
          );
        }
        if (path === "toml") {
          const entries = await page
            .locator("main .toml-links a")
            .evaluateAll((items) => items.map((a) => [a.pathname, a.hash]));
          for (const [pathname, hash] of entries)
            tomlIndex.push(routeName(pathname) + hash);
        }
        if (api) {
          const index = await page
            .locator("main li a")
            .evaluateAll((items) => items.map((a) => a.pathname));
          assert.deepEqual(
            index.map(routeName).sort(),
            details,
            path + " symbol index",
          );
          assert.equal(await page.locator("main .api-member").count(), 0);
        }
      }
    }
    for (const path of choicePages)
      assert.ok(
        implementationIndex.has(path),
        "Missing comparison in concept index: " + path,
      );

    assert.deepEqual(
      tomlIndex.sort(),
      [...apiMembers].filter((key) => key.startsWith("toml/")).sort(),
      "TOML index must link to each field exactly once",
    );
    for (const member of [
      "python/sandboxresult#sandboxresult-exit-code",
      "python/sandboxsession#sandboxsession-run-max-output-bytes",
      "python/sandboxsession#sandboxsession-python-timeout",
      "python/command#command-handler-input",
      "python/command#command-invoke-input",
      "typescript/command#command-constructor-options-handler-input",
      "typescript/command#command-invoke-input",
      "python/wslbackend#wslbackend-init-distribution",
      "python/projfsbackend#projfsbackend-init-volume-mode",
      "python/winfspbackend#winfspbackend-init-python",
      "typescript/wslbackend#wslbackend-constructor-opts-volumemode",
      "typescript/projfsbackend#projfsbackend-constructor-opts-volumemode",
      "typescript/winfspbackend#winfspbackend-constructor-opts-python",
      "python/sandboxplugin#sandboxplugin-on-execution-end",
      "python/executionendevent#executionendevent-elapsed-ms",
      "python/logger-plugin#logger-plugin-logger",
      "typescript/sandboxplugin#sandboxplugin-onexecutionend-event",
      "typescript/executionendevent#executionendevent-elapsedms",
      "typescript/loggerplugin#loggerplugin-logger-info-message",
      "python/cubesandboxbackend#cubesandboxbackend-init-api-key",
      "python/runtimeexecutor#runtimeexecutor-call-cancel-event",
      "typescript/sandboxresult#sandboxresult-exitcode",
      "typescript/sandboxoptions#sandboxoptions-env",
      "typescript/sandboxsession#sandboxsession-call-k",
      "typescript/backendframe#backendframe-kind",
      "typescript/sandboxspawnoptions#sandboxspawnoptions-env",
      "typescript/cloudvm#cloudvm-commands-run-opts-timeoutms",
      "typescript/runtimeexecutor#runtimeexecutor-context-signal",
      "typescript/sandboxsession#sandboxsession-bindruntime-maxoutputbytes",
    ])
      assert.ok(apiMembers.has("api/" + member), "missing member " + member);
    for (const [route, anchor] of [
      ["volumeoptions", "volumeoptions-capabilities"],
      ["volumecapability", "volumecapability-listdir"],
      ["volumecommitoptions", "volumecommitoptions-version"],
      ["volumereadoptions", "volumereadoptions-maxbytes"],
    ]) {
      assert.ok(anchors.get("vfs/api/" + route)?.has(anchor), "missing VFS member " + anchor);
    }
    for (const file of ["dsh-global.toml", "dsh-settings.schema.json"])
      assert.ok(
        links.some(({ href }) => href === base + file),
        "Missing DSH resource " + file,
      );
    for (const { path, href } of links) {
      const { pathname, hash } = new URL(href);
      if (
        /\.(json|zip)$/.test(pathname) ||
        [
          "llms.txt",
          "sandbox/llms.txt",
          "vfs/llms.txt",
          "memory/llms.txt",
          "store/llms.txt",
        ].includes(routeName(pathname)) ||
        pathname === prefix + "dsh-global.toml" ||
        pathname === prefix + "memory-dsh-global.toml"
      )
        continue;
      const target = anchors.get(routeName(pathname));
      assert.ok(
        target && (!hash || target.has(decodeURIComponent(hash.slice(1)))),
        path + " broken link: " + href,
      );
    }
    assert.deepEqual(errors, []);
    const download = page.getByRole("link", { name: "下载离线版" });
    assert.equal(await download.getAttribute("href"), "/best/best-docs.zip");
    const run = () => page.locator(".run").click();
    await run();
    await page.locator(".preview").getByText("20", { exact: true }).waitFor();
    await page.getByRole("button", { name: "工作区 B" }).click();
    assert.equal(await page.locator(".entry").count(), 1);
    await page.getByRole("checkbox", { name: "只读策略" }).check();
    await run();
    await page.getByText("写入被当前只读策略拒绝").waitFor();
    await page.getByRole("button", { name: "TypeScript" }).click();
    assert.ok(
      (await page.locator(".snippet").textContent()).includes("denyWrite"),
    );
    const reset = () => page.getByRole("button", { name: "重置" }).click();
    const editor = page.getByRole("textbox", { name: "编辑指令" });
    await reset();
    const initial = await editor.inputValue();
    await editor.fill("echo offline > test.txt\nls\ncat test.txt");
    await editor.press("Control+Enter");
    await page
      .locator(".preview")
      .getByText("offline", { exact: true })
      .waitFor();
    await editor.fill(Array(25).fill("ls").join("\n"));
    await run();
    await page.getByText("一次最多运行 24 行指令").waitFor();
    await reset();
    assert.equal(await editor.inputValue(), initial);
    assert.equal(await page.locator(".entry").count(), 1);
    await page
      .locator(".rp-search-button:visible, .rp-search-button--mobile:visible")
      .click();
    for (const [term, target] of [
      ["核心概念", "concepts"],
      ["挂载模式", "volumes/modes"],
      ["哪些挂载支持写入", "volumes/writes"],
      ["博客", "blog"],
      ["统一的文件视图", "blog/ai-file-view"],
      ["统一视图", "blog/ai-file-view"],
      ["文件视图", "blog/ai-file-view"],
      ["为什么选 FUSE", "blog/fuse-and-open"],
      ["macFUSE 装好了", "blog/macfuse-on-desktop"],
      ["读一个字节", "blog/webdav-on-macos"],
      ["just-bash", "blog/vbash-and-just-bash"],
      ["搬进虚拟机", "blog/fuse-in-vm"],
      ["搜索结果和文件路径", "blog/assets-uri"],
      ["为什么销量也变了", "blog/chart-handoff"],
      ["LangChain", "agents/langchain"],
      ["DeepSeek", "agents/dsh"],
      ["Pi Agent", "agents/piagent"],
      ["Pi Coding Agent 沙盒扩展", "agents/pi"],
      ["Pi Coding Agent 记忆扩展", "memory/pi"],
      ["FreeHand", "agents/freehand"],
      ["SandboxIdentity", "concepts/identity"],
      ["环境变量", "concepts/environment"],
      ["RuntimeExecutor", "api/typescript/runtimeexecutor"],
      ["SandboxPlugin", "plugins/plugin"],
      ["ProjFS", "backend/projfs"],
      ["WinFsp", "backend/winfsp"],
      ["WSL2", "backend/wsl"],
      ["RxPY", "plugins/reactive"],
      ["RuntimeKind", "api/python/runtimekind"],
      ["执行脚本", "concepts/execution"],
      ["取消调用", "concepts/cancellation"],
      ["自定义卷", "volumes/custom"],
      ["实例池", "backend/pool"],
    ]) {
      await page.locator(".rp-search-panel__input").fill(term);
      await page
        .locator('.rp-search-panel__results a[href*="' + target + '"]')
        .first()
        .waitFor();
    }
    await page.keyboard.press("Escape");
    await page.goto(base + "concepts", { waitUntil: "networkidle" });
    if (width < 960) await page.locator(".rp-sidebar-menu__left").click();
    const group = page
      .locator(".rp-doc-layout__sidebar .rp-sidebar-group")
      .filter({ hasText: "脚本执行" });
    await group.click();
    await page
      .locator(".rp-doc-layout__sidebar")
      .getByRole("link", { name: "运行时与执行环境" })
      .click();
    await page.waitForURL(base + "concepts/runtime");
    await page
      .locator(
        '.rp-doc-layout__sidebar a.rp-sidebar-item--active[href$="/concepts/runtime"]',
      )
      .waitFor({ state: "attached" });
    if (width < 960) await page.locator(".rp-nav-hamburger:visible").click();
    const nav = width < 960 ? ".rp-nav-screen" : ".rp-nav";
    const raw = page.locator(nav + ' a[href$="/llms.txt"]');
    assert.equal(await raw.getAttribute("href"), prefix + "sandbox/llms.txt");
    assert.ok(await raw.isVisible());
    await page
      .locator(nav)
      .getByRole("link", { name: "博客", exact: true })
      .click();
    await page.waitForURL(base + "blog");
    await page.locator('main a[href$="/blog/ai-file-view"]').click();
    await page.waitForURL(base + "blog/ai-file-view");
    await page.locator('main a[href$="/blog"]').click();
    await page.waitForURL(base + "blog");
    await page.goto(base + "toml", { waitUntil: "networkidle" });
    const search = page.getByRole("searchbox", {
      name: "搜索 TOML 字段或路径",
    });
    await search.fill("volume_mode");
    const results = page.locator(".api-lookup .results a");
    assert.equal(await results.count(), 8);
    await search.fill("env.APP_ENV");
    assert.equal(await results.first().textContent(), "sandbox.env.*");
    await search.fill("requirements.toml.network.mode");
    assert.equal(
      await results.first().textContent(),
      "requirements.toml · network.mode",
    );
    await search.fill("permissions.reports.network.allowed_domains");
    assert.equal(
      await results.first().textContent(),
      "sandbox.permissions.*.network.allowed_domains",
    );
    await search.fill("backend.cube.idle_seconds");
    await search.press("Enter");
    await page.waitForURL(base + "toml/cube#backend-cube-idle-seconds");
    await page.waitForFunction(() => {
      const row = document.querySelector("#backend-cube-idle-seconds:focus");
      const y = row?.getBoundingClientRect().top;
      return y >= 60 && y < innerHeight;
    });
    for (const [language, term, target, anchor] of [
      [
        "python",
        "run.max_output_bytes",
        "sandboxsession",
        "sandboxsession-run-max-output-bytes",
      ],
      [
        "typescript",
        "maxOutputBytes",
        "sandboxrunoptions",
        "sandboxrunoptions-maxoutputbytes",
      ],
    ]) {
      const root = base + "api/" + language;
      const detail = root + "/" + target + "#" + anchor;
      await page.goto(root, { waitUntil: "networkidle" });
      const lookup = page.getByRole("searchbox", {
        name: "搜索符号、方法或字段",
      });
      const method = language === "python" ? "bind_runtime" : "bindRuntime";
      await lookup.fill(method);
      const firstMatch = page.locator(".api-lookup .results a").first();
      await page
        .locator('.api-lookup .results a[href*="sandboxsession-bind"]')
        .first()
        .waitFor();
      assert.equal(await firstMatch.textContent(), "SandboxSession." + method);
      if (language === "typescript") {
        for (const name of ["SandboxOptions", "SandboxPolicy"]) {
          await lookup.fill(name);
          await page
            .locator(`.api-lookup .results a[href$="/${name.toLowerCase()}"]`)
            .first()
            .waitFor();
          assert.equal(await firstMatch.textContent(), name);
        }
      }
      const jobField =
        language === "python" ? "max_output_bytes" : "maxOutputBytes";
      await lookup.fill("SyncRequest." + jobField);
      assert.equal(await firstMatch.textContent(), "SyncRequest." + jobField);
      await lookup.fill(term);
      await page.locator(".api-lookup .results a").first().click();
      await page.waitForURL(detail);
      const field = page.locator("#" + anchor);
      await field.waitFor();
      await page.waitForFunction(
        (id) => {
          const y = document.getElementById(id)?.getBoundingClientRect().top;
          return y >= 60 && y < window.innerHeight;
        },
        anchor,
        { timeout: 5000 },
      );
      await page.goto(root + "/sandbox", { waitUntil: "commit" });
      await page.locator("main #sandbox").waitFor();
      const other = language === "python" ? "typescript" : "python";
      await page.locator(`main a[href$="/${other}/sandbox"]`).first().click();
      await page.waitForURL(base + "api/" + other + "/sandbox");
      await page.locator("main #sandbox").waitFor();
    }
    assert.deepEqual(errors, []);
    console.log(
      width,
      "px:",
      pages.length,
      "pages, sidebar, links, search and Playground verified",
    );
    await page.close();
  }
} finally {
  preview?.kill();
  await browser.close();
}
