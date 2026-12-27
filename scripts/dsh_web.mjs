// Exercise the packed plugin in a fresh DSH Web profile. Only model replies are
// scripted. No real LLM endpoint, keys, workspace or user profile are needed.
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import {
  mkdtempSync,
  mkdirSync,
  writeFileSync,
  readFileSync,
  rmSync,
  existsSync,
  realpathSync,
} from "node:fs";
import { once } from "node:events";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { chromium } from "playwright";
import { decode } from "@best-sandbox/ui/model";
import { manifest, installLocal } from "./dsh_install.mjs";

const cli = process.env.DSH_BIN || "dsh";
const packs = resolve(process.argv[2] || "dist/console-packs");
const base = realpathSync(mkdtempSync(join(tmpdir(), "bs-dsh-web-")));
const folder = realpathSync(mkdtempSync(join(tmpdir(), "bs-dsh-input-")));
const singleRoot = realpathSync(mkdtempSync(join(tmpdir(), "bs-dsh-single-")));
const directRoot = realpathSync(mkdtempSync(join(tmpdir(), "bs-dsh-direct-")));
const project = join(base, "project"),
  profile = join(base, "profiles/web");
const output = process.env.DSH_SHOTS;
const env = {
  HOME: process.env.HOME,
  PATH: process.env.PATH,
  TMPDIR: tmpdir(),
  DSH_HOME: base,
  BS_MOCK_KEY: "test-only",
  // Exercise DSH's in-page chooser, without opening an OS dialog on the developer's desktop.
  SSH_TTY: "/dev/bs-test",
};
const opts = { cwd: project, env };
const run = (...args) =>
  execFileSync(cli, args, {
    ...opts,
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
    timeout: 90000,
    maxBuffer: 16 << 20,
  });
const fixture = "best-sandbox-qa-fixture",
  fixturePath = join(base, "fixture");
const script = "node --version && cat case.txt && test ! -f local-only.txt";
const reason = "验证隔离临时会话中的 Node 和文件。";
const workflow = {
  meta: {
    name: "sandbox-check",
    description: "Check parallel workflow results",
  },
  script:
    'const values=await parallel([async()=>args.value,async()=>2]);return "WORKFLOW-"+(values[0]+values[1])',
  args: { value: 40 },
};
const guest = [
  ["plugin_manager", { action: "list_bundles", limit: 1 }],
  ["write", { file_path: "case.txt", content: "VFS-CHECK" }],
  ["read", { file_path: "case.txt" }],
  ["grep", { pattern: "VFS-CHECK", path: "." }],
  ["glob", { pattern: "*.txt" }],
  [
    "bash",
    {
      description: "Verify the isolated guest and file",
      command: script,
      sandbox_permissions: "danger-full-access",
      justification: reason,
    },
  ],
];
const managerCalls = (runtimeVersion) => [
  { action: "list_bundles", limit: 1 },
  { action: "list_plugins", limit: 1 },
  { action: "list_version_exemptions" },
  { action: "install_bundle", target: fixturePath },
  { action: "set_plugin", target: "include:best-sandbox-qa", enabled: false },
  { action: "set_plugin", target: "include:best-sandbox-qa", enabled: true },
  { action: "set_bundle", target: fixture, enabled: false },
  { action: "set_bundle", target: fixture, enabled: true },
  // Exercise revocation only. Never grant an incompatible plugin permission.
  {
    action: "set_version_exemption",
    target: fixture + "@1.0.0",
    enabled: false,
    runtimeVersion,
  },
  { action: "remove_bundle", target: fixture },
];
let calls = [],
  results = [],
  prompts = [],
  offered = [],
  turn = 0;
// Return one Messages tool request at a time. DSH itself resolves host,
// permissions, tool implementation and persistence, and returns tool_result.
async function reply(body, res) {
  const main = body.tools?.length > 0;
  if (main) {
    const last = body.messages.at(-1).content;
    prompts.push(JSON.stringify([body.system, last]));
    offered.push(body.tools.map((t) => t.name));
    const result =
      Array.isArray(last) && last.find((x) => x.type === "tool_result");
    if (result) results.push(result);
  }
  const step = main ? calls[turn++] : undefined;
  const action = typeof step === "function" ? await step(results) : step;
  res.writeHead(200, { "Content-Type": "text/event-stream" });
  const send = (type, o = {}) =>
    res.write(
      "event: " + type + "\ndata: " + JSON.stringify({ type, ...o }) + "\n\n",
    );
  send("message_start", {
    message: {
      type: "message",
      id: "msg_" + Date.now(),
      role: "assistant",
      model: body.model,
      content: [],
      stop_reason: null,
      stop_sequence: null,
      usage: { input_tokens: 20, output_tokens: 1 },
    },
  });
  send("content_block_start", {
    index: 0,
    content_block: action
      ? { type: "tool_use", id: "toolu_" + turn, name: action[0], input: {} }
      : { type: "text", text: "" },
  });
  send("content_block_delta", {
    index: 0,
    delta: action
      ? { type: "input_json_delta", partial_json: JSON.stringify(action[1]) }
      : { type: "text_delta", text: main ? "QA complete" : "QA session" },
  });
  send("content_block_stop", { index: 0 });
  send("message_delta", {
    delta: { stop_reason: action ? "tool_use" : "end_turn" },
    usage: { output_tokens: 10 },
  });
  send("message_stop");
  res.end();
}
const server = createServer(async (req, res) => {
  if (req.url === "/sample.txt")
    return res.writeHead(200, { "Content-Length": "5" }).end("hello");
  const data = [];
  for await (const chunk of req) data.push(chunk);
  if (
    req.url?.startsWith("/v2/templates?") &&
    req.headers["x-api-key"] === "test-only-not-a-real-key"
  ) {
    return res.writeHead(200, { "Content-Type": "application/json" }).end(
      JSON.stringify([
        {
          templateID: "node-linux",
          names: ["Node LTS"],
          buildStatus: "ready",
          cpuCount: 2,
          memoryMB: 4096,
        },
        {
          templateID: "pending-build",
          names: ["NotReady"],
          buildStatus: "building",
        },
      ]),
    );
  }
  if (req.url != "/v1/messages" || req.headers["x-api-key"] !== env.BS_MOCK_KEY)
    return res.writeHead(404).end();
  await reply(JSON.parse(Buffer.concat(data).toString()), res);
});
async function listen(service) {
  service.listen(0, "127.0.0.1");
  await once(service, "listening");
  return service.address().port;
}
async function until(fn, description) {
  for (let i = 0; i < 300; i++) {
    if (await fn()) return;
    await wait(100);
  }
  throw Error("Timeout: " + description);
}
let browser, web;
const testPtc = process.env.BEST_TEST_DSH_PTC;
async function verify() {
  mkdirSync(project);
  writeFileSync(join(folder, "hello.txt"), "file from folder");
  writeFileSync(join(project, "local-only.txt"), "private");
  mkdirSync(fixturePath);
  writeFileSync(
    join(fixturePath, "package.json"),
    JSON.stringify({
      name: fixture,
      version: "1.0.0",
      type: "module",
      main: "./index.js",
      dsh: { bundle: { patch: "./patch.yml" } },
    }),
  );
  writeFileSync(join(fixturePath, "index.js"), "export function apply(){}");
  writeFileSync(
    join(fixturePath, "patch.yml"),
    "- insert:\n    - id: best-sandbox-qa\n      name: " + fixture + "\n",
  );
  const runtime = run("--version").trim();
  assert.ok(manifest.engines.dsh.split(" || ").includes(runtime), runtime);
  console.log("DSH", runtime, "Node", process.version);
  run("web", "--dump-config");
  const modelPort = await listen(server);
  const reserve = createServer();
  const port = await listen(reserve);
  await new Promise((done) => reserve.close(done));
  installLocal(run, "web", profile, packs);
  assert.ok(
    /allowLocalHost["']?\s*:\s*true/.test(run("web", "--dump-config")),
    "installed bundle must allow local execution",
  );
  const profileData = () =>
    JSON.parse(readFileSync(join(profile, "package.json")));
  mkdirSync(join(base, "repo"));
  writeFileSync(join(base, "repo", "probe.txt"), "approved");
  writeFileSync(
    join(base, "grants.toml"),
    '[sandbox.mounts.repo]\ntype="directory"\npath=' +
      JSON.stringify(join(base, "repo")) +
      "\nwritable=false\n",
  );
  writeFileSync(
    join(profile, "cordis.patch.yml"),
    JSON.stringify(
      [
        ...(testPtc
          ? [
              { id: "agent-preset-registry", config: { default: "ptc" } },
              {
                id: "workspace-controller",
                config: { documentsDirectory: project },
              },
            ]
          : []),
        {
          id: "best-sandbox",
          name: manifest.name,
          config: {
            mode: "native",
            directory: join(base, "state"),
            base: join(base, "grants.toml"),
            allowLocalHost: true,
            allowVolumeManagement: true,
            allowBackendManagement: true,
          },
        },
        {
          id: "llm-deepseek",
          name: "@deepseek-ai/dsh-llm-deepseek-api-key",
          config: {
            apiKeyEnv: "BS_MOCK_KEY",
            baseURL: "http://127.0.0.1:" + modelPort,
            thinking: "disabled",
          },
        },
        {
          id: "agent-default-model",
          name: "@deepseek-ai/dsh-agent-default-model",
          config: { provider: "deepseek-official", model: "deepseek-flash" },
        },
      ],
      null,
      2,
    ),
  );
  web = spawn(
    cli,
    ["web", "--host", "127.0.0.1", "--port", String(port), "--no-open"],
    { ...opts, stdio: ["ignore", "pipe", "pipe"] },
  );
  let url,
    log = "";
  const collect = (data) => {
    log += data;
    url = log.match(
      new RegExp("http://127[.]0[.]0[.]1:" + port + "/\\S+"),
    )?.[0];
  };
  web.stdout.on("data", collect);
  web.stderr.on("data", collect);
  await until(() => url || web.exitCode !== null, "DSH startup");
  assert.ok(url, "DSH exited before printing its login URL");
  browser = await chromium.launch({ channel: "chrome" });
  const errors = [];
  const p = await browser.newPage({
    viewport: { width: 1280, height: 840 },
    locale: "zh-CN",
  });
  p.setDefaultTimeout(10000);
  p.on("pageerror", (e) => errors.push(e.message));
  const shot = async (name) => {
    if (output) {
      mkdirSync(output, { recursive: true });
      await p.screenshot({
        path: join(output, name + ".png"),
        animations: "disabled",
      });
    }
  };
  const exact = (text) =>
    p.getByText(text, { exact: true }).filter({ visible: true }).last();
  const button = (name) => p.getByRole("button", { name }).first();
  const open = async () => {
    await p.goto(url);
    await exact("继续")
      .click({ timeout: 3500 })
      .catch(() => {});
    await p.keyboard.press("Escape");
    await exact("沙盒配置").waitFor();
  };
  const submit = async (plan, title) => {
    calls = plan;
    turn = 0;
    results = [];
    prompts = [];
    offered = [];
    const input = p.locator("[contenteditable=true]").last();
    await input.fill(title);
    await input.press("Enter");
  };
  const approve = async (text) => {
    await button("允许一次").waitFor();
    const words = await p.locator("body").innerText();
    assert.ok(words.includes(text), "Unexpected approval prompt for " + text);
    await button("允许一次").click();
  };
  await open();
  const switcher = button(/^执行环境 ·/);
  if (!testPtc) {
    await submit([], "QA fresh host");
    await exact("QA complete").waitFor();
    assert.ok(prompts.some((t) => t.includes("uses the local DSH host")));
    assert.ok(
      offered.every(
        (t) => t.includes("plugin_manager") && !t.includes("sandbox_manager"),
      ),
    );
    assert.equal(await switcher.count(), 0);
    assert.equal(await button(/沙盒工作区 ·/).count(), 0);
  }
  await exact("沙盒配置").click();
  const globalFile = join(base, "state/global.toml");
  const current = () => decode(readFileSync(globalFile, "utf8"));
  const saveGlobal = async () => {
    await exact("保存配置").click();
    await p.getByText(/已保存全局配置/).waitFor();
  };
  await button("默认执行环境 · DSH 本机").waitFor();
  await exact("本地开发").click();
  await button("默认执行环境 · 默认沙盒").waitFor();
  await p.getByLabel("实例总上限").fill("6");
  await p.getByLabel("空闲回收时间（秒）").fill("240");
  await shot("quick-config");
  await exact("TOML").click();
  const editor = p.getByLabel("编辑 TOML");
  const settings = decode(await editor.inputValue());
  assert.match(await editor.inputValue(), /\[host\.routing\]/);
  assert.match(await editor.inputValue(), /\[sandbox\.backend\]/);
  assert.equal(settings.routing.default_host, "sandbox");
  assert.equal(settings.manager.max_instances, 6);
  assert.equal(settings.manager.idle_seconds, 240);
  assert.ok(!existsSync(globalFile));
  await editor.fill(
    (await editor.inputValue()).replace(
      /max_instances\s*=\s*6/,
      "max_instances = 0",
    ),
  );
  assert.ok(await exact("保存配置").isDisabled());
  await editor.fill(
    (await editor.inputValue()).replace(
      "max_instances = 0",
      "max_instances = 7",
    ),
  );
  await exact("基础配置").click();
  assert.equal(await p.getByLabel("实例总上限").inputValue(), "7");
  await saveGlobal();
  assert.equal(current().manager.max_instances, 7);
  assert.equal(current().routing.show_switcher, false);
  await p.getByText("新会话", { exact: true }).first().click();
  await exact("会话执行环境").waitFor({ state: "hidden" });
  const workspace = p.getByRole("region", { name: "沙盒工作区" });
  const tool = (name) => workspace.getByRole("button", { name, exact: true });
  const collapse = async () => {
    await button("收起右侧边栏").click();
    await workspace.waitFor({ state: "hidden" });
  };
  await button(/沙盒工作区 · 默认沙盒/).click();
  await tool("打开工作区").waitFor();
  assert.equal(await p.getByRole("dialog").count(), 0);
  assert.equal(await switcher.count(), 0);
  assert.equal(await exact("DSH 本机").count(), 0);
  await button(/沙盒工作区 · 默认沙盒/).click();
  assert.equal(await workspace.count(), 1);
  const workspaceChips = p
    .locator("[data-dockkit-tab]")
    .filter({ hasText: "沙盒工作区" });
  assert.equal(await workspaceChips.count(), 1);
  await shot("workspace-idle");
  await collapse();
  await exact("沙盒配置").click();
  await button("默认执行环境 · 默认沙盒").waitFor();
  await exact("显示执行环境切换按钮").click();
  assert.equal(current().routing.show_switcher, false);
  await saveGlobal();
  assert.equal(current().routing.show_switcher, true);
  assert.equal(current().routing.default_host, "sandbox");
  console.log(
    "DSH global TOML, form edits, manager validation and explicit save passed",
  );
  await p.getByText("新会话", { exact: true }).first().click();
  await exact("会话执行环境").waitFor({ state: "hidden" });
  await button(/^执行环境 · 默认沙盒$/).waitFor();
  assert.equal(await p.getByRole("button", { name: /^执行环境 ·/ }).count(), 1);
  await shot("sandbox-default");
  console.log(
    "default local, hidden picker and owner-configured sandbox default passed",
  );
  if (testPtc) {
    const run = async (programs, title, approval) => {
      await submit(
        programs.map((code) => [
          "run_code",
          { code, description: "Verify PTC guest runtime" },
        ]),
        title,
      );
      if (approval) await approve(approval);
      await until(() => results.length >= programs.length, "PTC evaluations");
      for (const r of results)
        assert.ok(!r.is_error, JSON.stringify(r.content).slice(0, 500));
      await exact("QA complete").waitFor();
    };
    await run(
      [
        'const saved: number=42; const fs=await import("node:fs"); inspect([process.cwd(),fs.existsSync("local-only.txt")]); if(!fs.existsSync("../dsh-runtime/ptc.mjs")) throw Error("not in guest");fs.writeFileSync("ptc.txt","ptc-guest",{flag:"wx"});',
        'inspect(saved); inspect(await tools.read({file_path:"ptc.txt"}));',
        'if(!fs.existsSync("../dsh-runtime/ptc.mjs")) throw Error("not in guest");await tools.write({file_path:"nested.txt",content:"nested-tool"}); inspect(fs.readFileSync("nested.txt","utf8"));',
      ],
      "QA PTC sandbox",
    );
    assert.match(JSON.stringify(results[0]), /false/);
    assert.match(JSON.stringify(results[1]), /ptc-guest/);
    assert.match(JSON.stringify(results[2]), /nested-tool/);
    assert.ok(!existsSync(join(project, "ptc.txt")));
    await button(/沙盒工作区 ·/).click();
    await tool("ptc.txt").click();
    await workspace.getByText("ptc-guest", { exact: true }).waitFor();
    await collapse();
    await run(
      ['inspect(saved);inspect(fs.readFileSync("nested.txt","utf8"))'],
      "QA retained PTC",
    );
    assert.match(JSON.stringify(results[0]), /42/);
    await run(
      [
        `inspect(await tools.bash(${JSON.stringify({ ...guest.at(-1)[1], command: "cat nested.txt" })}))`,
      ],
      "QA nested Bash",
      reason,
    );
    assert.match(JSON.stringify(results[0]), /nested-tool/);
    await run(
      ['inspect(await tools.sandbox_manager({action:"inspect"}))'],
      "QA sandbox manager inspection",
    );
    assert.match(JSON.stringify(results[0]), /ceilings/);
    await run(
      [
        'inspect(await tools.sandbox_manager({action:"update",limits:{io_concurrency:3}}))',
      ],
      "QA sandbox manager update",
      "sandbox_manager update",
    );
    assert.match(JSON.stringify(results[0]), /after_turn/);
    await run(
      [
        'const view = JSON.parse(await tools.sandbox_manager({action:"inspect"}));inspect([view.active_limits.io_concurrency,view.application,typeof saved]);const check=await import("node:fs");inspect(check.readFileSync("nested.txt","utf8"))',
      ],
      "QA sandbox manager applied",
    );
    assert.match(JSON.stringify(results[0]), /3.*current.*undefined/s);
    assert.match(JSON.stringify(results[0]), /nested-tool/);
    await run(
      ['inspect(await tools.sandbox_manager({action:"reset"}))'],
      "QA reset",
      "sandbox_manager reset",
    );
    assert.match(JSON.stringify(results[0]), /after_turn/);
    await run(
      [
        'inspect(JSON.parse(await tools.sandbox_manager({action:"inspect"})).active_limits.io_concurrency)',
      ],
      "QA restored limits",
    );
    assert.match(results[0].content[0].text, /\b8\b/);
    await p.getByText("新会话", { exact: true }).first().click();
    await button("执行环境 · 默认沙盒").waitFor();
    await button(/执行环境 ·/).click();
    await exact("DSH 本机").click();
    await button("执行环境 · DSH 本机").waitFor();
    assert.equal(await p.getByRole("dialog").count(), 0);
    await run(
      ["inspect([process.cwd(),typeof saved])"],
      "QA explicit local PTC",
    );
    assert.match(JSON.stringify(results[0]), /default-workspace/);
    assert.match(JSON.stringify(results[0]), /undefined/);
    assert.deepEqual(errors, []);
    console.log(
      "PTC guest, nested tools, approval, retained state and explicit local selection passed",
    );
    return;
  }
  // Hold the next model response while the owner changes permissions. The
  // same turn should continue using the saved file without repeating a tool.
  const up = Promise.withResolvers(),
    down = Promise.withResolvers();
  const inspect = ["sandbox_manager", { action: "inspect" }];
  await submit(
    [
      guest[1],
      async () => {
        await up.promise;
        return guest[2];
      },
      inspect,
      async () => {
        await down.promise;
        return guest[2];
      },
      inspect,
    ],
    "QA permission changes in one turn",
  );
  await until(() => results.length === 1, "initial workspace write");
  await exact("工作区内修改").click();
  await exact("完全权限").click();
  await exact("我已了解风险，并愿意继续").click();
  await button("启用完全权限").click();
  await button(/完全权限/).waitFor();
  up.resolve();
  await until(() => results.length === 3, "in-turn permission upgrade");
  await exact("完全权限").click();
  await exact("工作区内修改").click();
  await button(/工作区内修改/).waitFor();
  down.resolve();
  await until(() => results.length === 5, "in-turn permission downgrade");
  await exact("QA complete").waitFor();
  for (const result of results)
    assert.ok(!result.is_error, JSON.stringify(result).slice(0, 500));
  for (const i of [1, 3]) assert.match(results[i].content[0].text, /VFS-CHECK/);
  assert.equal(
    JSON.parse(results[2].content[0].text).permission,
    "danger-full-access",
  );
  assert.equal(
    JSON.parse(results[4].content[0].text).permission,
    "workspace-write",
  );
  assert.equal(turn, 6);
  console.log(
    "same-turn permission upgrade, downgrade and file continuity passed",
  );
  await button(/沙盒工作区 ·/).click();
  await tool("case.txt").waitFor();
  await switcher.click();
  await exact("DSH 本机").click();
  await button(/^执行环境 · DSH 本机$/).waitFor();
  await workspace.waitFor({ state: "hidden" });
  await workspaceChips.waitFor({ state: "hidden" });
  assert.equal(await button(/沙盒工作区 ·/).count(), 0);
  assert.equal(await p.getByRole("dialog").count(), 0);
  await switcher.click();
  await exact("默认沙盒").click();
  await button(/^执行环境 · 默认沙盒$/).waitFor();
  assert.equal(await p.getByRole("dialog").count(), 0);
  await button(/沙盒工作区 ·/).click();
  await tool("打开工作区").click();
  await tool("case.txt").waitFor();
  await tool("保存并释放实例").click();
  await tool("打开工作区").waitFor();
  await collapse();
  await p.getByText("新会话", { exact: true }).first().click();
  await exact("QA complete").waitFor({ state: "hidden" });
  await button("执行环境 · 默认沙盒").waitFor();
  const workspaceButton = button(/沙盒工作区 ·/);
  await workspaceButton.waitFor();
  assert.ok(await workspaceButton.isEnabled());
  assert.equal(
    await workspaceButton.evaluate(
      (el) => getComputedStyle(el).backgroundColor,
    ),
    "rgba(0, 0, 0, 0)",
    "The idle workspace button should match the transparent DSH composer controls",
  );
  await button(/执行环境 ·/).click();
  await shot("hosts");
  await exact("DSH 本机").click();
  await button("执行环境 · DSH 本机").waitFor();
  assert.equal(await p.getByRole("dialog").count(), 0);
  const manager = managerCalls(runtime);
  await submit(
    manager.map((a) => ["plugin_manager", a]),
    "QA local plugin management",
  );
  for (const [i, m] of manager.entries()) {
    await approve("plugin_manager " + JSON.stringify(m));
    await until(() => results.length > i, m.action);
    const result = results[i];
    assert.ok(!result.is_error, result.content[0].text.slice(0, 150));
    const o = JSON.parse(result.content[0].text);
    if (i < 2) assert.ok(o.entries.length);
    else if (i === 2) assert.equal(o.runtimeVersion, runtime);
    else {
      assert.equal(o.application, "applied", JSON.stringify(o.error));
      // Revoking an absent exemption is idempotent in a fresh profile.
      if (m.action !== "set_version_exemption") assert.ok(o.changed);
    }
  }
  assert.ok(!profileData().dependencies[fixture]);
  assert.ok(
    offered.every(
      (t) => t.includes("plugin_manager") && !t.includes("sandbox_manager"),
    ),
  );
  assert.ok(prompts.some((t) => t.includes("uses the local DSH host")));
  console.log(
    "plugin_manager list, approval, install, plugin and bundle toggles, exemption revocation, removal passed",
  );
  await exact("QA complete").waitFor();
  await p.getByText("新会话", { exact: true }).first().click();
  await button("执行环境 · 默认沙盒").waitFor();
  const spillPath = (r) =>
    r[10]?.content[0]?.text.match(/\/dsh-runtime\/spill\/[\w-]+\.txt/)?.[0] ??
    "missing-spill.txt";
  await submit(
    [
      ...guest,
      ["workflow", workflow],
      ["sandbox_manager", { action: "inspect" }],
      ["sandbox_manager", { action: "preview", limits: { io_concurrency: 3 } }],
      [
        "bash",
        {
          command:
            "test ! -f local-only.txt && mkdir -p reports/2026 && cp case.txt reports/2026/summary.md && cat case.txt && printf ' GUEST-ORDINARY'",
          description: "Read a file in the protected guest",
        },
      ],
      [
        "bash",
        {
          command: "for ((i=1;i<=4000;i++)); do echo CHECK-LINE-$i; done",
          description: "Check large tool output",
        },
      ],
      (r) => ["read", { file_path: spillPath(r), offset: 2000, limit: 3 }],
      (r) => ["grep", { path: spillPath(r), pattern: "CHECK-LINE-2000" }],
    ],
    "QA isolated file operations",
  );
  await approve(reason);
  await until(() => results.length === guest.length + 7, "guest commands");
  assert.ok(
    offered.every(
      (t) =>
        !t.includes("plugin_manager") &&
        !t.includes("validate_dsh_ui") &&
        t.includes("sandbox_manager"),
    ),
  );
  assert.match(results[0].content[0].text, /plugin_manager/);
  assert.ok(results[0].is_error);
  assert.doesNotMatch(
    results[10].content[0].text,
    /CHECK-LINE-2000|dsh-spill-/,
  );
  assert.match(spillPath(results), /dsh-runtime/);
  assert.match(JSON.stringify(results[11]), /CHECK-LINE-2000/);
  assert.match(JSON.stringify(results[12]), /CHECK-LINE-2000/);
  const config = JSON.parse(results[7].content[0].text).configuration;
  assert.ok(config.active.mounts.some((m) => m.path === "/workspace"));
  assert.deepEqual(config.agent_can_change, ["limits"]);
  assert.ok(
    prompts.some(
      (t) => t.includes("沙盒配置") && t.includes("validate_dsh_ui"),
    ),
  );
  for (const r of results.slice(1))
    assert.ok(!r.is_error, r.content[0].text.slice(0, 150));
  assert.match(JSON.stringify(results[9]), /VFS-CHECK GUEST-ORDINARY/);
  assert.match(JSON.stringify(results[6]), /WORKFLOW-42/);
  assert.equal(JSON.parse(results[7].content[0].text).limits.io_concurrency, 8);
  assert.equal(JSON.parse(results[8].content[0].text).limits.io_concurrency, 3);
  assert.match(results[2].content[0].text, /VFS-CHECK/);
  assert.match(results[3].content[0].text, /case.txt/);
  assert.match(results[4].content[0].text, /case.txt/);
  assert.match(results[5].content[0].text, /v[0-9.]+\s+VFS-CHECK/);
  assert.ok(
    prompts.some((t) => t.includes("DSH tools target a BestSandbox guest")),
  );
  assert.ok(!existsSync(join(project, "case.txt")));
  await exact("QA complete").waitFor();
  console.log(
    "guest routing, local tool denial, workspace Bash, spill read/grep, configuration, Node and Workflow passed",
  );
  await workspaceButton.click();
  await tool("case.txt").waitFor();
  await tool("reports").click();
  await tool("2026").click();
  await tool("summary.md").waitFor();
  assert.equal(await workspace.getByText("local-only.txt").count(), 0);
  assert.equal(await workspace.locator("[aria-expanded=true]").count(), 2);
  assert.equal(
    await workspace
      .locator(
        '[data-files-entry="file"][data-files-path="/workspace/reports/2026/summary.md"]',
      )
      .count(),
    1,
  );
  await shot("workspace-tree");
  await tool("summary.md").click();
  await workspace.getByText("VFS-CHECK", { exact: true }).waitFor();
  await tool("返回工作区").click();
  await tool("reports").click();
  await tool("summary.md").waitFor({ state: "hidden" });
  await tool("挂载目录").click();
  await workspace.getByText(/仅浏览已授权/).waitFor();
  assert.equal(await workspace.getByText("dsh-runtime").count(), 0);
  await tool("返回工作区").click();
  const input = workspace.locator("input[type=file]");
  await input.setInputFiles({
    name: "report.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("verified report"),
  });
  await tool("report.txt").click();
  await workspace.getByText("verified report", { exact: true }).waitFor();
  await shot("preview");
  const [download] = await Promise.all([
    p.waitForEvent("download"),
    tool("下载").click(),
  ]);
  assert.equal(readFileSync(await download.path(), "utf8"), "verified report");
  await tool("返回工作区").click();
  await tool("历史版本").click();
  const restore = tool("恢复");
  await restore.first().waitFor();
  await shot("workspace-history");
  const checkpoint = await workspace.locator("code").first().innerText();
  await tool("清空工作区").click();
  await exact("确认").click();
  await tool("上传新文件").waitFor();
  assert.equal(await tool("report.txt").count(), 0);
  await tool("历史版本").click();
  await workspace
    .locator(".bs-version")
    .filter({ hasText: checkpoint })
    .first()
    .getByRole("button", { name: "恢复" })
    .click();
  await exact("确认").click();
  await tool("report.txt").waitFor();
  await tool("历史版本").click();
  await tool("删除历史").click();
  await exact("确认").click();
  await restore.nth(1).waitFor({ state: "hidden" });
  await tool("保存并释放实例").click();
  await tool("打开工作区").click();
  await tool("report.txt").waitFor();
  await p.emulateMedia({ colorScheme: "dark" });
  await wait(350);
  await shot("workspace-dark");
  await p.setViewportSize({ width: 390, height: 844 });
  await wait(450);
  await tool("report.txt").waitFor();
  assert.ok(
    await workspace.evaluate((el) => el.scrollWidth <= el.clientWidth + 1),
  );
  await shot("workspace-mobile");
  await collapse();
  await p.setViewportSize({ width: 1280, height: 840 });
  await p.emulateMedia({ colorScheme: "light" });
  console.log(
    "docked workspace, nested folders, upload, preview, download, history, restore, release, dark and mobile passed",
  );
  // Open DSH's native right-sidebar terminal in sandbox mode and verify
  // direct sandbox bash connectivity plus concurrent Agent bash tool execution.
  await p.keyboard.press("Control+Backquote");
  const terminal = p.locator("[data-sidebar-terminal]");
  await terminal.waitFor();
  const termInput = terminal.locator("textarea");
  await termInput.waitFor();
  await until(
    async () => !(await termInput.isDisabled().catch(() => true)),
    "sidebar terminal writable",
  );
  await wait(300);
  await termInput.focus();
  await p.keyboard.type(
    "echo SIDEBAR-BASH-OK > sidebar.txt && test ! -f local-only.txt && echo ISOLATED-OK",
  );
  await p.keyboard.press("Enter");
  await until(
    async () => (await terminal.innerText()).includes("ISOLATED-OK"),
    "sidebar terminal isolated bash output",
  );
  assert.ok(!existsSync(join(project, "sidebar.txt")));
  await submit(
    [
      [
        "bash",
        {
          command: "cat sidebar.txt && echo FROM-AGENT-BASH > from-agent.txt",
          description: "Run bash while sandbox sidebar terminal is open",
        },
      ],
    ],
    "QA concurrent bash with sidebar terminal",
  );
  await until(() => results.length === 1, "concurrent bash result");
  assert.ok(!results[0].is_error, results[0].content[0].text.slice(0, 150));
  assert.match(results[0].content[0].text, /SIDEBAR-BASH-OK/);
  await exact("QA complete").waitFor();
  await termInput.focus();
  await p.keyboard.type("cat from-agent.txt && exit");
  await p.keyboard.press("Enter");
  await until(
    async () => (await terminal.innerText()).includes("FROM-AGENT-BASH"),
    "sidebar terminal sees agent bash output",
  );
  await p.getByText(/已退出/).waitFor();
  await collapse();
  console.log(
    "sidebar terminal direct sandbox bash and concurrent agent bash passed",
  );
  await exact("沙盒配置").click();
  await exact("基础配置").waitFor();
  await shot("config");
  const importToml = (text) =>
    p.locator('input[accept=".toml"]').setInputFiles({
      name: "sandbox.toml",
      mimeType: "application/toml",
      buffer: Buffer.from(text),
    });
  const downloadToml = async (title) => {
    const [file] = await Promise.all([
      p.waitForEvent("download"),
      exact(title).click(),
    ]);
    return readFileSync(await file.path(), "utf8");
  };
  const backend = async (name) => {
    await button(/^运行环境 ·/).click();
    await exact(name).click();
  };
  const saveBackend = async () => {
    await exact("保存连接").click();
    await exact("确认").click();
    await p.getByText(/连接已保存/).waitFor();
    await exact("已配置").waitFor();
  };
  await exact("远程 Cube").click();
  await p.getByLabel("控制面地址").fill("http://127.0.0.1:" + modelPort);
  await p.getByLabel("来宾地址").fill("https://guest.example.invalid");

  await p
    .getByLabel("API Key", { exact: true })
    .fill("test-only-not-a-real-key");
  await exact("查询可用模板").click();
  await p.getByText(/1 \/ 2 个模板就绪/).waitFor();
  await button(/^就绪模板 ·/).click();
  assert.equal(await p.getByText(/NotReady/).count(), 0);
  await exact("Node LTS (node-linux) · 2 vCPU · 4096 MiB 内存").click();
  assert.equal(
    await p.getByLabel("模板", { exact: true }).inputValue(),
    "node-linux",
  );
  await shot("cube-picker");
  await saveBackend();
  assert.equal(await p.getByLabel("API Key", { exact: true }).inputValue(), "");
  await shot("backend-cube");
  await exact("检测环境").click();
  await p.getByText(/本机依赖检测通过/).waitFor();
  await exact("保存配置").click();
  await exact("确认").click();
  await p.getByText(/已保存全局配置/).waitFor();
  await exact("重新加载").click();
  await exact("Cube 连接").waitFor();
  const saved = await downloadToml("下载 TOML");
  assert.match(saved, /type\s*=\s*"cube"/);
  assert.doesNotMatch(saved, /test-only|api_key_file|control\.example/);
  await backend("E2B");
  await p.getByLabel("模板", { exact: true }).fill("sdk-template");
  await p.getByLabel("API Key", { exact: true }).fill("test-only-e2b");
  await saveBackend();
  await backend("MicroVM · SSH");
  await p.getByLabel("SSH 主机或配置别名").fill("tester@guest.example.invalid");
  await p.getByLabel("端口").fill("2222");
  await saveBackend();
  await exact("Docker 开发").click();
  await p.getByLabel("镜像", { exact: true }).fill("node:24-bookworm-slim");
  await saveBackend();
  if (process.env.BEST_TEST_DSH_DOCKER) {
    await exact("测试连接").click();
    await exact("确认").click();
    await p.getByText(/连接测试通过 · docker/).waitFor();
  }
  await exact("删除连接").click();
  await exact("确认").click();
  await p.getByText(/已删除连接/).waitFor();
  await backend("自动选择");
  console.log(
    "Docker, SSH, Cube and E2B connection forms, scoped save and secret redaction passed",
  );
  const imported = join(base, "imported");
  mkdirSync(imported);
  await importToml(
    '[sandbox.mounts.inbox]\ntype = "directory"\npath = ' +
      JSON.stringify(imported) +
      "\nwritable = true",
  );
  await exact("文件挂载").click();
  await exact("/inbox · 未授权").waitFor();
  assert.ok(await exact("保存配置").isDisabled());
  await exact("补充授权").click();
  assert.equal(await p.getByLabel("文件夹路径").inputValue(), imported);
  assert.equal(await p.getByLabel("沙盒挂载目录名").inputValue(), "inbox");
  await exact("授权并加入草稿").click();
  await exact("取消").click();
  await exact("/inbox · 未授权").waitFor();
  await exact("授权并加入草稿").click();
  await exact("确认").click();
  await p.getByText(/路径与宿主私有文件或管理员授权范围重叠/).waitFor();
  await exact("/inbox · 未授权").waitFor();
  await p.getByLabel("文件夹路径").fill(folder);
  await exact("授权并加入草稿").click();
  await exact("确认").click();
  await exact("/inbox · 宿主文件夹").waitFor();
  await button(/^默认工作目录 ·/).click();
  await exact("/inbox").click();
  assert.equal(decode(await downloadToml("下载 TOML")).cwd, "/inbox");
  assert.equal(
    decode(await downloadToml("下载 TOML")).mounts.inbox.writable,
    false,
  );
  assert.equal(current().mounts?.inbox, undefined);
  await p
    .locator(".bs-volume")
    .filter({ hasText: "/inbox" })
    .getByText("移除挂载")
    .click();
  assert.equal(decode(await downloadToml("下载 TOML")).cwd, "/");
  await p
    .locator(".bs-volume")
    .filter({ hasText: "/inbox" })
    .getByText("撤销授权")
    .click();
  await exact("确认").click();
  await p.getByText(/已撤销授权/).waitFor();
  console.log(
    "imported directory requires owner confirmation and reattaches read-only",
  );
  const draft = [
    "[sandbox]",
    'cwd = "/workspace"',
    "[sandbox.mounts.workspace]",
    'type = "session"',
    "writable = true",
    "[sandbox.limits]",
    "timeout = 12",
    "",
  ].join(String.fromCharCode(10));
  await importToml(draft);
  await exact("编辑 TOML").waitFor();
  const exported = await downloadToml("下载 TOML");
  assert.equal(decode(exported).limits.timeout, 12);
  assert.equal(decode(exported).manager.max_instances, 7);
  assert.equal(decode(exported).routing.show_switcher, true);
  await importToml(exported);
  assert.equal(await downloadToml("下载 TOML"), exported);
  await importToml("[bad");
  await p.getByText(/导入失败/).waitFor();
  assert.equal(await p.getByLabel("编辑 TOML").inputValue(), exported);
  await importToml("[sandbox]\n[host.manager]\nmax_instances = 0");
  await p.getByText(/宿主设置无效/).waitFor();
  assert.equal(await p.getByLabel("编辑 TOML").inputValue(), exported);
  await exact("权限策略").click();
  await p.getByLabel("禁止写入").fill("/workspace/private");
  await exact("资源限制").click();
  await p.locator('input[value="12"]').first().waitFor();
  await exact("TOML").click();
  await exact("预览生效配置").click();
  const effective = await downloadToml("下载生效 TOML");
  assert.match(effective, /timeout\s*=\s*12\b/);
  assert.ok(effective.includes("/workspace/private"));
  assert.equal(decode(effective).manager.max_instances, 7);
  assert.equal(decode(effective).routing.default_host, "sandbox");
  console.log(
    "TOML import, invalid draft protection, limits, policy and effective export passed",
  );
  await exact("宿主管理").click();
  await exact("检测环境").click();
  await p.getByText(/本机依赖检测通过/).waitFor();
  await exact("检测工具").click();
  await exact("确认").click();
  await p.getByText(/沙盒 Bash 可找到 bash、node/).waitFor();
  await shot("admin");
  await exact("文件挂载").click();
  await exact("加入草稿").click();
  await exact("添加文件夹").click();
  const pathInput = p.getByLabel("文件夹路径");
  if (runtime === "0.3.0-rc.4") {
    await exact("选择文件夹").click();
    await button("编辑路径").click();
    const editor = p.getByRole("textbox", { name: "编辑路径" });
    await editor.fill(folder);
    await editor.press("Enter");
    await editor.waitFor({ state: "hidden" });
    await exact("打开").click();
    await p.getByRole("dialog").waitFor({ state: "hidden" });
    assert.equal(await pathInput.inputValue(), folder);
  } else await pathInput.fill(folder);
  await p.getByLabel("沙盒挂载目录名").fill("input");
  await shot("volume-folder");
  await exact("授权并加入草稿").click();
  await exact("确认").click();
  await exact("/input · 宿主文件夹").waitFor();
  await exact("新建数据卷").click();
  await button(/^数据卷类型 ·/).click();
  await exact("持久数据卷").click();
  await p.getByLabel("沙盒挂载目录名").fill("results");
  await exact("允许申请写入").click();
  await shot("volume-create");
  await exact("仅授权").click();
  await exact("确认").click();
  await exact("/results · 持久数据卷").waitFor();
  assert.ok(!(await downloadToml("下载 TOML")).includes("mounts.results"));
  await exact("加入草稿").click();
  await exact("允许写入 /results").click();
  await shot("volume-mounts");
  const mounted = await downloadToml("下载 TOML");
  assert.ok(mounted.includes(folder));
  assert.match(mounted, /\[sandbox\.mounts\.results\][^[]*writable\s*=\s*true/);
  await exact("新建数据卷").click();
  for (const label of [
    "宿主文件夹",
    "本地文件",
    "内存卷 · Memory",
    "HTTP 文件",
    "S3 对象存储",
    "WebDAV · OpenDAL",
    "SQLite 数据库",
    "ZIP 归档",
    "Git 提交",
    "文件清单 · Manifest",
    "子目录 · SubVolume",
    "组合卷 · Composite",
    "写时复制 · Overlay",
    "生成卷 · Generated",
    "持久数据卷",
  ]) {
    await button(/^数据卷类型 ·/).click();
    if (label === "宿主文件夹") await shot("volume-types");
    await exact(label).click();
    await button("数据卷类型 · " + label).waitFor();
  }
  await exact("取消").click();
  const createVolume = async (label, name, fill) => {
    await exact("新建数据卷").click();
    await button(/^数据卷类型 ·/).click();
    await exact(label).click();
    await p.getByLabel("沙盒挂载目录名").fill(name);
    await fill();
    await exact("授权并加入草稿").click();
    await exact("确认").click();
    await exact("/" + name + " · " + label).waitFor();
  };
  await createVolume("内存卷 · Memory", "notes", async () => {
    await p.getByLabel("卷内文件路径").fill("note.txt");
    await p.getByLabel("初始文本").fill("only-in-host");
    await shot("volume-memory");
  });
  await createVolume("HTTP 文件", "remote", async () => {
    await p.getByLabel("卷内文件路径").fill("file.txt");
    await p
      .getByLabel("文件 URL")
      .fill("http://127.0.0.1:" + modelPort + "/sample.txt");
    await shot("volume-http");
  });
  const single = join(singleRoot, "single.txt");
  writeFileSync(single, "test");
  await createVolume("本地文件", "single", async () =>
    p.getByLabel("本地文件路径").fill(single),
  );
  const refs = await downloadToml("下载 TOML");
  for (const kind of ["memory", "http", "file"])
    assert.ok(refs.includes('"' + kind + '"'));
  assert.doesNotMatch(refs, /only-in-host|sample\.txt|single\.txt/);
  await exact("测试挂载").click();
  await exact("确认").click();
  await p.getByText(/已在 .*检查目录.*repo/).waitFor();
  assert.match(await p.locator(".bs-notice").innerText(), /input/);
  assert.match(await p.locator(".bs-notice").innerText(), /results/);
  for (const name of ["notes", "remote", "single"])
    assert.ok((await p.locator(".bs-notice").innerText()).includes(name));
  await exact("保存配置").click();
  await p.getByText(/已保存全局配置/).waitFor();
  await exact("运行实例").click();
  await button(/释放空闲实例（1）/).waitFor();
  await shot("instances");
  await button(/释放空闲实例（1）/).click();
  await exact("确认").click();
  await p.getByText(/已保存并释放 1 个空闲实例/).waitFor();
  await exact("文件挂载").click();
  const resultsRow = p.locator(".bs-volume").filter({ hasText: "/results" });
  await resultsRow.getByText("移除挂载").click();
  const revoke = resultsRow.getByText("撤销授权");
  assert.ok(await revoke.isDisabled());
  await exact("保存配置").click();
  await p.getByText(/已保存全局配置/).waitFor();
  await revoke.click();
  await exact("确认").click();
  await p.getByText(/已撤销授权/).waitFor();
  await resultsRow.waitFor({ state: "hidden" });
  assert.ok(existsSync(join(base, "state", "volumes", "results")));
  if (process.platform === "darwin") {
    await exact("添加文件夹").click();
    await p.getByLabel("文件夹路径").fill(directRoot);
    await p.getByLabel("沙盒挂载目录名").fill("direct");
    await exact("允许整卷直挂").click();
    await exact("授权并加入草稿").click();
    await exact("确认").click();
    const directRow = p.locator(".bs-volume").filter({ hasText: "/direct" });
    await directRow.waitFor();
    await directRow.getByRole("button", { name: /^访问方式 ·/ }).click();
    await exact("Bind · 直接挂载").click();
    await exact("保存配置").click();
    await p.getByText(/已保存全局配置/).waitFor();
    await directRow.getByText("移除挂载").click();
    await exact("保存配置").click();
    await p.getByText(/已保存全局配置/).waitFor();
    await directRow.getByText("撤销授权").click();
    await exact("确认").click();
    await directRow.waitFor({ state: "hidden" });
    console.log("macOS standard bind directory mount UI passed");
  }
  // Verify built-in session private volume is managed as a regular mount.
  const defaultWsRow = p
    .locator(".bs-volume")
    .filter({ hasText: "/workspace · 会话私有卷" });
  await defaultWsRow.getByText("移除挂载").click();
  await defaultWsRow.waitFor({ state: "hidden" });
  await exact("添加会话私有卷").click();
  await p.getByLabel("沙盒挂载目录名").fill("scratch");
  await exact("加入草稿").click();
  const scratchRow = p.locator(".bs-volume").filter({ hasText: "/scratch" });
  await scratchRow.waitFor();
  await button(/^默认工作目录 ·/).click();
  await exact("/scratch").click();
  assert.equal(decode(await downloadToml("下载 TOML")).cwd, "/scratch");
  assert.equal(
    decode(await downloadToml("下载 TOML")).mounts.scratch.type,
    "session",
  );
  await scratchRow.getByText("移除挂载").click();
  await scratchRow.waitFor({ state: "hidden" });
  assert.equal(decode(await downloadToml("下载 TOML")).cwd, "/");
  await exact("重新加载").click();
  await exact("确认").click();
  await defaultWsRow.waitFor();
  console.log(
    "folder selection, owner grants, named volume, read/write, unmount and revoke passed",
  );
  await p.setViewportSize({ width: 390, height: 844 });
  await exact("新建数据卷").click();
  await button(/^数据卷类型 ·/).click();
  await exact("S3 对象存储").click();
  await p.getByLabel("沙盒挂载目录名").fill("reports");
  await shot("volume-mobile");
  assert.ok(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await exact("取消").click();
  await button(/配置页面 · 文件挂载/).click();
  await exact("宿主管理").click();
  await exact("主机与执行策略").waitFor();
  // Wait for DSH's responsive sidebar and ensure it no longer covers the page.
  await exact("下载 TOML").click({ trial: true });
  assert.ok(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await shot("mobile");
  await button(/配置页面 · 宿主管理/).click();
  await exact("基础配置").click();
  await exact("快速配置").waitFor();
  await p.getByLabel("实例总上限").scrollIntoViewIfNeeded();
  assert.ok(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  );
  await shot("quick-mobile");
  await p.setViewportSize({ width: 1280, height: 840 });
  await p.emulateMedia({ colorScheme: "dark" });
  await wait(350);
  await shot("dark");
  // Editing one field must not copy the global host, backend or grants.
  await button(/^配置范围 ·/).click();
  const scopeSearch = p.getByRole("searchbox", {
    name: "搜索会话标题、ID 或工作区",
  });
  await scopeSearch.waitFor();
  await scopeSearch.fill("QA session");
  await p
    .getByRole("menuitem")
    .filter({ hasText: /^会话 · QA session/ })
    .first()
    .waitFor();
  await scopeSearch.fill("工作区");
  await p
    .getByText(/^工作区 ·/)
    .filter({ visible: true })
    .first()
    .click();
  await exact("未设置的字段继承上级").waitFor();
  await exact("资源限制").click();
  const timeoutField = p.getByLabel("执行超时（秒）");
  assert.equal(await timeoutField.getAttribute("placeholder"), "12");
  await timeoutField.fill("8");
  const delta = decode(await downloadToml("下载 TOML"));
  assert.deepEqual(JSON.parse(JSON.stringify(delta)), {
    limits: { timeout: 8 },
  });
  await exact("保存配置").click();
  await p.getByText(/已保存，下次创建实例/).waitFor();
  await timeoutField.scrollIntoViewIfNeeded();
  await shot("workspace-limits");
  await exact("TOML").click();
  await exact("预览生效配置").click();
  const scoped = decode(await downloadToml("下载生效 TOML"));
  assert.equal(scoped.limits.timeout, 8);
  assert.equal(scoped.manager, undefined);
  assert.equal(scoped.mounts.repo.type, "directory");
  await exact("资源限制").click();
  await button("恢复继承 limits.timeout").click();
  assert.equal(await timeoutField.getAttribute("placeholder"), "12");
  assert.deepEqual(decode(await downloadToml("下载 TOML")), {});
  await exact("保存配置").click();
  await p.getByText(/已保存，下次创建实例/).waitFor();
  console.log("scope delta, effective download and per-field reset passed");
  await exact("插件").click();
  await exact("BestSandbox").scrollIntoViewIfNeeded();
  await shot("plugins");
  await exact("BestSandbox").click();
  await p.getByText("运行中", { exact: true }).nth(3).waitFor();
  await shot("detail");
  assert.deepEqual(errors, []);
  console.log(
    "native views, diagnostics, grants, mount, save and release passed",
  );
}
try {
  await verify();
} finally {
  await browser?.close();
  if (web && web.exitCode === null && web.signalCode === null) {
    const ended = once(web, "exit");
    web.kill();
    await ended;
  }
  server.close();
  rmSync(base, { recursive: true, force: true });
  rmSync(singleRoot, { recursive: true, force: true });
  rmSync(directRoot, { recursive: true, force: true });
  rmSync(folder, { recursive: true, force: true });
}
