<script setup lang="ts">
import { ref, computed } from "vue";
import {
  MemoryVolume,
  VolumeCapabilities,
} from "../../../typescript/src/volumes.mts";
import { SandboxPermissions } from "../../../typescript/src/policy.mts";
import { withBase } from "vitepress";
const seed = "name,count\napple,12\npear,8\n";
function create() {
  return new MemoryVolume(
    { "stock.csv": seed },
    { capabilities: VolumeCapabilities.readWrite() },
  );
}
let spaces = [create(), create()];
const active = ref(0),
  locked = ref(false),
  files = ref(["stock.csv"]),
  selected = ref("stock.csv"),
  body = ref(seed),
  busy = ref(false);
const bundled = import.meta.env.PROD;
const initialScript = "cat stock.csv\nsum stock.csv > total.txt\ncat total.txt";
const script = ref(initialScript);
const out = ref<{ text: string; failed: boolean }[]>([]);
const trace = ref<string[]>([]);
const lang = ref("Python");
const example = computed(() =>
  lang.value === "Python"
    ? `import asyncio
from best_sandbox import Sandbox, SandboxPermissions

async def main():
    p = SandboxPermissions(deny_write=${locked.value ? '("/workspace",)' : "()"})
    async with Sandbox.create().spawn(permissions=p) as s:
        await s.write_file("/workspace/stock.csv", ${JSON.stringify(seed)})
        r = await s.python("""
import csv
rows = csv.DictReader(open('workspace/stock.csv'))
print(sum(int(row['count']) for row in rows))
""")
        print(r.stdout, r.stderr)

asyncio.run(main())`
    : `import { Sandbox } from "best-sandbox"
const s = await Sandbox.create().spawn({
  permissions: { denyWrite: ${locked.value ? '["/workspace"]' : "[]"} }
})
try {
  await s.writeFile("/workspace/stock.csv", ${JSON.stringify(seed)})
  const result = await s.bash(
    "awk -F, 'NR>1 {n+=$2} END {print n}' workspace/stock.csv"
  )
  console.log(result.stdout, result.stderr)
} finally {
  await s.close()
}`,
);
const workspace = () => spaces[active.value];
async function read(name: string) {
  return new TextDecoder().decode(
    await workspace().read(name, { maxBytes: 65536 }),
  );
}
async function select(name: string) {
  selected.value = name;
  body.value = await read(name);
}
async function fileNames() {
  return (await workspace().listDir("")).map((entry) => entry.name);
}
async function refresh() {
  files.value = await fileNames();
  if (!files.value.includes(selected.value)) selected.value = files.value[0];
  await select(selected.value);
}
async function switchTo(i: number) {
  active.value = i;
  out.value = [];
  trace.value = [];
  await refresh();
}
function log(text: string, failed = false) {
  out.value.push({ text, failed });
}
async function save(name: string, content: string) {
  const path = "/workspace/" + name;
  const v = workspace();
  if (
    new SandboxPermissions({
      denyWrite: locked.value ? ["/workspace"] : [],
    }).denies(path, true)
  ) {
    trace.value.push("policy.deny  " + path);
    throw Error("写入被当前只读策略拒绝");
  }
  const exists = (await fileNames()).includes(name);
  const version = exists ? (await v.stat(name)).version! : null;
  const next = await v.commit(name, new TextEncoder().encode(content), {
    version,
  });
  trace.value.push("volume.commit  " + name + "  #" + next.slice(0, 8));
  selected.value = name;
}
async function run() {
  if (busy.value) return;
  busy.value = true;
  out.value = [];
  trace.value = ["session.open  " + (active.value ? "B" : "A")];
  try {
    const lines = script.value.trim().split("\n");
    if (lines.length > 24) throw Error("一次最多运行 24 行指令");
    for (const line of lines) {
      const cmd = line.trim();
      if (!cmd) continue;
      log("❯ " + cmd);
      const m = cmd.match(/^(cat|sum) ([\w.-]+)(?:\s*>\s*([\w.-]+))?$/);
      const echo = cmd.match(/^echo (.*) > ([\w.-]+)$/);
      if (cmd === "ls") log((await fileNames()).join("  "));
      else if (echo) await save(echo[2], echo[1] + "\n");
      else if (m) {
        const src = await read(m[2]);
        trace.value.push("volume.read  " + m[2]);
        const result =
          m[1] === "sum"
            ? String(
                src
                  .trim()
                  .split("\n")
                  .slice(1)
                  .reduce((n, row) => n + Number(row.split(",")[1]), 0),
              ) + "\n"
            : src;
        if (m[3]) await save(m[3], result);
        else log(result.trimEnd());
      } else
        throw Error("可用指令为 ls、cat、echo 文本 > 文件、sum 文件 > 文件");
    }
    trace.value.push("run.done");
  } catch (e) {
    log(e instanceof Error ? e.message : String(e), true);
  } finally {
    await refresh();
    busy.value = false;
  }
}
async function reset() {
  spaces = [create(), create()];
  locked.value = false;
  script.value = initialScript;
  await switchTo(0);
}
</script>
<template>
  <div class="lab">
    <p class="eyebrow">BESTSANDBOX &nbsp; / &nbsp; PLAYGROUND</p>
    <h1>试一试工作区隔离</h1>
    <p class="intro">
      先运行库存汇总，再切换到
      B，观察哪些文件被保留。打开只读策略，检查同一条写入命令如何被拒绝。
    </p>
    <div class="bar">
      <div class="switch">
        <button
          v-for="i in [0, 1]"
          :class="{ chosen: active === i }"
          :disabled="busy"
          @click="switchTo(i)"
        >
          工作区 {{ i ? "B" : "A" }}
        </button>
      </div>
      <label
        ><input type="checkbox" v-model="locked" :disabled="busy" />
        只读策略</label
      >
      <button class="reset" @click="reset" :disabled="busy">重置</button>
      <button class="run" @click="run" :disabled="busy">▶ &nbsp;运行</button>
    </div>
    <div class="grid">
      <div class="console">
        <h3>指令 <span>ls · cat · echo · sum</span></h3>
        <textarea
          rows="5"
          v-model="script"
          aria-label="编辑指令"
          spellcheck="false"
          maxlength="4096"
          @keydown.ctrl.enter.prevent="run"
        ></textarea>
        <h3>
          输出 <span>{{ out.length ? "本次执行" : "等待运行" }}</span>
        </h3>
        <div class="output" role="log" aria-live="polite">
          <p v-if="!out.length" class="muted">点击运行或按 Ctrl + Enter</p>
          <pre
            v-for="line in out"
            :class="{ error: line.failed, cmd: line.text.startsWith('❯') }"
            >{{ line.text }}</pre>
        </div>
      </div>
      <aside>
        <h3>
          /workspace <span>{{ files.length }} 个文件</span>
        </h3>
        <button
          v-for="file in files"
          class="entry"
          :class="{ open: file === selected }"
          @click="select(file)"
        >
          ▤ &nbsp;{{ file }}
        </button>
        <pre class="preview">{{ body }}</pre>
        <h3>事件记录</h3>
        <div class="events">
          <p v-if="!trace.length">运行后可查看文件访问和权限判定。</p>
          <pre v-for="line in trace">{{ line }}</pre>
        </div>
      </aside>
    </div>
    <p class="note">
      演示在浏览器内使用 SDK 的 MemoryVolume 和
      SandboxPermissions。指令由页面解析，仅支持上面列出的四种操作。数据只存于当前页面，不会启动系统
      Shell 或连接云服务。
      <template v-if="bundled">
        <a :href="withBase('/best-sandbox-docs.zip')" download>下载离线版</a>
        后，直接运行
        <code>python3 best-sandbox-docs.zip</code> 即可打开整套文档。
      </template>
    </p>
    <div class="bar">
      <h2>在本地执行等价示例</h2>
      <div class="switch">
        <button
          v-for="l in ['Python', 'TypeScript']"
          :class="{ chosen: lang === l }"
          @click="lang = l"
        >
          {{ l }}
        </button>
      </div>
    </div>
    <pre class="snippet">{{ example }}</pre>
    <p class="note">
      本地示例从新会话开始。启用只读策略后，第一次写入就会被拒绝。<a
        :href="withBase('/guide')"
        >查看安装说明 →</a
      >
    </p>
  </div>
</template>
<style scoped>
.lab {
  max-width: 1110px;
  padding: 64px 32px 80px;
  margin: auto;
}
.eyebrow {
  font: 600 12px var(--vp-font-family-mono);
  color: var(--vp-c-brand-1);
  letter-spacing: 1.4px;
}
.lab h1 {
  font-size: clamp(30px, 4vw, 46px);
  line-height: 1.35;
  margin: 14px 0;
  letter-spacing: -1.4px;
  font-weight: 700;
}
.intro,
.note {
  color: var(--vp-c-text-2);
  line-height: 1.8;
}
.note {
  font-size: 14px;
  margin: 16px 0 32px;
}
.bar {
  display: flex;
  align-items: center;
  gap: 16px;
  margin: 26px 0 14px;
  flex-wrap: wrap;
}
.switch {
  display: flex;
  gap: 3px;
  background: var(--vp-c-bg-soft);
  padding: 4px;
  border-radius: 10px;
}
.bar button,
.bar label {
  font-size: 14px;
  cursor: pointer;
}
.bar button {
  padding: 6px 14px;
  border-radius: 7px;
  font-weight: 600;
}
.chosen {
  background: var(--vp-c-bg);
  box-shadow: 0 1px 5px #0002;
  color: var(--vp-c-brand-1);
}
.bar label {
  display: flex;
  gap: 7px;
  align-items: center;
}
.bar label input {
  accent-color: #087960;
}
.bar .run {
  background: var(--vp-c-brand-3);
  color: white;
  padding: 9px 24px;
}
.reset {
  margin-left: auto;
}
.grid {
  display: grid;
  grid-template-columns: 1.7fr 1fr;
  gap: 18px;
}
.console,
aside,
.snippet {
  border-radius: 14px;
  overflow: hidden;
  min-width: 0;
}
.console,
.snippet {
  background: #10292d;
  color: #eaf7f5;
}
.grid h3 {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 13px 20px;
  font-weight: 600;
  font-size: 14px;
  border-bottom: 1px solid #8096933d;
}
.console h3 {
  background: #18373a;
}
.grid h3 span {
  font: 12px var(--vp-font-family-mono);
  opacity: 0.65;
}
.console textarea,
.output,
.snippet {
  padding: 18px 20px;
  width: 100%;
  font: 14px/1.7 var(--vp-font-family-mono);
}
textarea {
  resize: vertical;
  outline-offset: -3px;
}
.output {
  min-height: 187px;
  max-height: 334px;
  overflow: auto;
}
.grid pre {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.cmd {
  color: #8be0bf;
}
.error {
  color: #ffa99d;
}
.muted {
  opacity: 0.65;
}
aside {
  border: 1px solid var(--vp-c-divider);
}
.entry {
  display: block;
  font: 14px var(--vp-font-family-mono);
  text-align: left;
  padding: 12px 20px;
  width: 100%;
  overflow-wrap: anywhere;
}
.open {
  color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
}
.preview,
.events {
  font: 13px/1.8 var(--vp-font-family-mono);
  padding: 14px 20px;
  min-height: 92px;
  max-height: 220px;
  overflow: auto;
}
.preview {
  background: var(--vp-c-bg-soft);
  margin: 10px;
  border-radius: 8px;
}
.events {
  color: var(--vp-c-text-2);
}
.lab h2 {
  font-weight: 650;
  font-size: 22px;
  margin-right: auto;
}
.note a {
  color: var(--vp-c-brand-1);
}
.snippet {
  overflow: auto;
}
@media (max-width: 720px) {
  .lab {
    padding: 36px 18px;
  }
  .grid {
    grid-template-columns: 1fr;
  }
  .bar {
    gap: 10px;
  }
  .bar .run {
    flex: 1;
  }
  .reset {
    margin-left: 0;
  }
  .bar button {
    padding: 5px 10px;
  }
  .output {
    min-height: 115px;
  }
}
</style>
