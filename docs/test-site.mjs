import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || "chrome",
});
const base = process.env.DOCS_BASE ?? "http://127.0.0.1:4281/best-sandbox/";
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 850 } });
    page.setDefaultTimeout(6000);
    const errors = [];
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
    await page.getByRole("button", { name: "重置" }).click();
    assert.equal(await page.locator(".entry").count(), 1);
    assert.deepEqual(errors, []);
    console.log(width, "px: routes, interaction and permissions verified");
    await page.close();
  }
} finally {
  await browser.close();
}
