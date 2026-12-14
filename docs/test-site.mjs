import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFile } from "node:fs/promises";
import { createInterface } from "node:readline";
import { chromium } from "playwright";
import assert from "node:assert/strict";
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
    const response = await fetch(base + "best-sandbox-docs.zip");
    assert.deepEqual(
      Buffer.from(await response.arrayBuffer()),
      await readFile(bundle),
    );
    assert.equal((await fetch(base + "__main__.py")).status, 404);
    assert.equal((await fetch(base + "absent")).status, 404);
    assert.equal((await fetch(base + "guide.html")).status, 200);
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
    for (const path of [
      "",
      "guide",
      "architecture",
      "harness",
      "configuration",
      "backends",
      "extensions",
      "testing",
      "playground",
    ]) {
      await page.goto(base + path, { waitUntil: "networkidle" });
      assert.deepEqual(
        errors,
        [],
        path + " resource failures: " + errors.join(", "),
      );
      await page.locator("h1").first().waitFor();
      assert.ok(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        path + " horizontal overflow",
      );
    }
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
    await page.locator("#localsearch-input").fill("LangChain");
    await page
      .locator('a[href*="harness"]')
      .filter({ hasText: "LangChain" })
      .first()
      .waitFor();
    await page.keyboard.press("Escape");
    assert.deepEqual(errors, []);
    console.log(width, "px: routes, interaction and permissions verified");
    await page.close();
  }
} finally {
  preview?.kill();
  await browser.close();
}
