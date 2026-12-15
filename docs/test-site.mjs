import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFile, readdir } from "node:fs/promises";
import { createInterface } from "node:readline";
import { chromium, request } from "playwright";
import assert from "node:assert/strict";
const pages = (await readdir("docs", { recursive: true }))
  .map((file) => file.replaceAll("\\", "/"))
  .filter(
    (file) =>
      file.endsWith(".md") &&
      !file.split("/").some((part) => part.startsWith(".")),
  )
  .map((file) => (file === "index.md" ? "" : file.slice(0, -3)))
  .sort();
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});
let base = process.env.DOCS_BASE ?? "http://127.0.0.1:4281/best-sandbox/";
let preview;
try {
  if (process.argv.includes("--offline")) {
    // Exercise the downloadable file as-is, including its loopback web server.
    const bundle = "docs/.vitepress/dist/best-sandbox-docs.zip";
    preview = spawn(process.env.PYTHON ?? "python3", [bundle, "--no-browser"], {
      stdio: ["ignore", "pipe", "inherit"],
    });
    const lines = createInterface({ input: preview.stdout });
    [base] = await once(lines, "line", { signal: AbortSignal.timeout(10000) });
    assert.match(base, /^http:\/\/127\.0\.0\.1:\d+\/best-sandbox\/$/);
    const client = await request.newContext({ baseURL: base });
    try {
      const response = await client.get("best-sandbox-docs.zip");
      assert.equal(response.status(), 200);
      assert.deepEqual(await response.body(), await readFile(bundle));
      assert.equal((await client.get("__main__.py")).status(), 404);
      assert.equal((await client.get("absent")).status(), 404);
      assert.equal((await client.get("guide.html")).status(), 200);
    } finally {
      await client.dispose();
    }
  }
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
    const prefix = new URL(base).pathname;
    const routeName = (path) =>
      path.slice(prefix.length).replace(/\.html$/, "");
    // Leave the interactive page open for the Playground checks below.
    for (const path of [
      ...pages.filter((p) => p !== "playground"),
      "playground",
    ]) {
      const response = await page.goto(base + path, {
        waitUntil: "networkidle",
      });
      assert.equal(response.status(), 200, path);
      await page.locator("h1").first().waitFor();
      const info = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth > innerWidth + 1,
        ids: [...document.querySelectorAll("main [id]")].map((el) => el.id),
        links: [...document.querySelectorAll("main a[href]")].map(
          (el) => el.href,
        ),
      }));
      assert.ok(!info.overflow, path + " horizontal overflow");
      if (!path && width === 390) {
        const image = await page.locator(".VPHero .image-src").boundingBox();
        const title = await page.locator(".VPHero h1").boundingBox();
        assert.ok(
          image.y + image.height < title.y,
          "Hero image overlaps title",
        );
      }
      if (path.startsWith("api/")) {
        const missing = await page.locator("main").evaluate((main) => {
          const links = new Set(
            [...main.querySelectorAll("li a[href^='#']")].map((a) =>
              a.hash.slice(1),
            ),
          );
          return [...main.querySelectorAll("h3")]
            .map((h) => h.id)
            .filter((id) => !links.has(id));
        });
        assert.deepEqual(missing, [], path + " incomplete symbol index");
        const source = await readFile("docs/" + path + ".md", "utf8");
        const expected = [
          ...source.matchAll(/class="api-member" id="([^"]+)"/g),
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
              return item.id;
            }),
          );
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
        const samples =
          path === "api/python"
            ? [
                "sandboxresult-exit-code",
                "sandboxsession-run-max-output-bytes",
                "sandboxsession-python-timeout",
                "command-handler-args",
                "cubesandboxbackend-init-api-key",
                "dsh-plugin-config-return-config-command",
              ]
            : [
                "sandboxresult-exitcode",
                "sandboxoptions-env",
                "sandboxsession-call-k",
                "frame-kind",
                "cloudvm-commands-run-opts-timeoutms",
                "runner-js",
                "dsh-sandboxplugin-return-apply-ctx-tools",
              ];
        for (const name of samples)
          assert.ok(members.includes(name), path + " missing " + name);
        const details = page.locator("main details");
        assert.equal(
          await details.count(),
          source.split("::: details 完整定义与源码注释").length - 1,
        );
        await details.first().locator("summary").click();
        await details.first().locator("pre code").waitFor({ state: "visible" });
      }
      anchors.set(path, new Set(info.ids));
      for (const href of info.links) {
        if (href.startsWith(base)) links.push({ path, href });
      }
      if (path === "guide") {
        const sidebar = await page
          .locator("#VPSidebarNav a")
          .evaluateAll((items) => items.map((a) => a.pathname));
        assert.deepEqual(
          sidebar.map(routeName).sort(),
          pages.filter(Boolean),
          "Sidebar must include each document once",
        );
      }
    }
    for (const { path, href } of links) {
      const { pathname, hash } = new URL(href);
      if (/\.(json|zip)$/.test(pathname)) continue;
      const target = anchors.get(routeName(pathname));
      assert.ok(
        target && (!hash || target.has(decodeURIComponent(hash.slice(1)))),
        path + " broken link: " + href,
      );
    }
    assert.deepEqual(errors, []);
    const download = page.getByRole("link", { name: "下载离线版" });
    assert.equal(
      await download.getAttribute("href"),
      "/best-sandbox/best-sandbox-docs.zip",
    );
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
    await page.locator("#local-search button").click();
    for (const [term, target] of [
      ["LangChain", "agents/langchain"],
      ["DeepSeek", "agents/dsh"],
      ["Pi Agent", "agents/piagent"],
      ["SandboxStorage", "concepts/storage"],
      ["环境变量", "concepts/environment"],
      ["attachSandboxTools", "api/typescript"],
      ["temporary_workspace", "api/python"],
      ["取消调用", "concepts/cancellation"],
      ["自定义卷", "volumes/custom"],
      ["实例池", "backend/pool"],
    ]) {
      await page.locator("#localsearch-input").fill(term);
      await page
        .locator('#localsearch-list a[href*="' + target + '"]')
        .first()
        .waitFor();
    }
    await page.keyboard.press("Escape");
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
