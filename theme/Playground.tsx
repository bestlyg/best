import { useState } from "react";
import { isProduction, withBase } from "@rspress/core/runtime";
import {
  MemoryVolume,
  VolumeCapabilities,
} from "../packages/vfs/typescript/src/volumes.mts";
import { VfsPermissions } from "../packages/vfs/typescript/src/policy.mts";
import "./playground.css";

const seed = "name,count\napple,12\npear,8\n";
function create() {
  return new MemoryVolume(
    { "stock.csv": seed },
    { capabilities: VolumeCapabilities.readWrite() },
  );
}

const initialScript = "cat stock.csv\nsum stock.csv > total.txt\ncat total.txt";
type Line = { text: string; failed: boolean };

export default function Playground() {
  const [spaces, setSpaces] = useState(() => [create(), create()]);
  const [active, setActive] = useState(0);
  const [locked, setLocked] = useState(false);
  const [script, setScript] = useState(initialScript);
  const [files, setFiles] = useState(["stock.csv"]);
  const [selected, setSelected] = useState("stock.csv");
  const [body, setBody] = useState(seed);
  const [out, setOut] = useState<Line[]>([]);
  const [trace, setTrace] = useState<string[]>([]);
  const [lang, setLang] = useState("Python");
  const [busy, setBusy] = useState(false);
  const example =
    lang === "Python"
      ? `import asyncio
from best_sandbox import Sandbox, SandboxPermissions
from best_vfs import MemoryVolume, VolumeCapabilities

async def main():
    p = SandboxPermissions(deny_write=${locked ? '("/workspace",)' : "()"})
    async with Sandbox.create().spawn(permissions=p, mounts={"/workspace": MemoryVolume(capabilities=VolumeCapabilities.read_write())}) as s:
        await s.vfs.write_file("/workspace/stock.csv", ${JSON.stringify(seed)})
        r = await s.python("""
import csv
rows = csv.DictReader(open('workspace/stock.csv'))
print(sum(int(row['count']) for row in rows))
""")
        print(r.stdout, r.stderr)

asyncio.run(main())`
      : `import { Sandbox } from "best-sandbox"
import { MemoryVolume, VolumeCapabilities } from "best-vfs"
const s = await Sandbox.create().spawn({
  mounts: { "/workspace": new MemoryVolume({}, { capabilities: VolumeCapabilities.readWrite() }) },
  permissions: { denyWrite: ${locked ? '["/workspace"]' : "[]"} }
})
try {
  await s.vfs.writeFile("/workspace/stock.csv", ${JSON.stringify(seed)})
  const result = await s.bash(
    "awk -F, 'NR>1 {n+=$2} END {print n}' workspace/stock.csv"
  )
  console.log(result.stdout, result.stderr)
} finally {
  await s.close()
}`;
  const space = spaces[active];
  async function read(name: string, volume = space) {
    return new TextDecoder().decode(
      await volume.read(name, { maxBytes: 65536 }),
    );
  }
  async function select(name: string, volume = space) {
    const contents = await read(name, volume);
    setSelected(name);
    setBody(contents);
  }
  async function fileNames(volume = space) {
    return (await volume.listDir("")).map((entry) => entry.name);
  }
  async function refresh(volume: MemoryVolume, name: string) {
    const next = await fileNames(volume);
    setFiles(next);
    await select(next.includes(name) ? name : next[0], volume);
  }
  async function switchTo(index: number, volumes = spaces) {
    setActive(index);
    setOut([]);
    setTrace([]);
    await refresh(volumes[index], selected);
  }
  async function run() {
    if (busy) return;
    setBusy(true);
    const output: Line[] = [];
    const events = ["session.open  " + (active ? "B" : "A")];
    let focus = selected;
    function log(text: string, failed = false) {
      output.push({ text, failed });
    }
    async function save(name: string, content: string) {
      const path = "/workspace/" + name;
      const v = space;
      if (
        new VfsPermissions({
          denyWrite: locked ? ["/workspace"] : [],
        }).denies(path, true)
      ) {
        events.push("policy.deny  " + path);
        throw Error("写入被当前只读策略拒绝");
      }
      const exists = (await fileNames()).includes(name);
      const version = exists ? (await v.stat(name)).version! : null;
      const next = await v.commit(name, new TextEncoder().encode(content), {
        version,
      });
      events.push("volume.commit  " + name + "  #" + next.slice(0, 8));
      focus = name;
    }
    try {
      const lines = script.trim().split("\n");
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
          events.push("volume.read  " + m[2]);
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
      events.push("run.done");
    } catch (e) {
      log(e instanceof Error ? e.message : String(e), true);
    } finally {
      setOut(output);
      setTrace(events);
      try {
        await refresh(space, focus);
      } finally {
        setBusy(false);
      }
    }
  }
  async function reset() {
    const next = [create(), create()];
    setSpaces(next);
    setLocked(false);
    setScript(initialScript);
    await switchTo(0, next);
  }
  return (
    <main className="lab">
      <p className="eyebrow">BESTSANDBOX &nbsp; / &nbsp; PLAYGROUND</p>
      <h1>试一试工作区隔离</h1>
      <p className="intro">
        先运行库存汇总，再切换到
        B，观察哪些文件被保留。打开只读策略，检查同一条写入命令如何被拒绝。
      </p>
      <div className="bar">
        <div className="switch">
          {[0, 1].map((i) => (
            <button
              key={i}
              aria-pressed={active === i}
              className={active === i ? "chosen" : ""}
              disabled={busy}
              onClick={() => switchTo(i)}
            >
              工作区 {i ? "B" : "A"}
            </button>
          ))}
        </div>
        <label>
          <input
            type="checkbox"
            checked={locked}
            disabled={busy}
            onChange={(event) => setLocked(event.target.checked)}
          />{" "}
          只读策略
        </label>
        <button className="reset" onClick={reset} disabled={busy}>
          重置
        </button>
        <button className="run" onClick={run} disabled={busy}>
          ▶ &nbsp;运行
        </button>
      </div>
      <div className="grid">
        <div className="console">
          <h3>
            指令 <span>ls · cat · echo · sum</span>
          </h3>
          <textarea
            rows={5}
            value={script}
            onChange={(e) => setScript(e.target.value)}
            aria-label="编辑指令"
            spellCheck={false}
            maxLength={4096}
            onKeyDown={(event) => {
              if (event.ctrlKey && event.key === "Enter") {
                event.preventDefault();
                void run();
              }
            }}
          />
          <h3>
            输出 <span>{out.length ? "本次执行" : "等待运行"}</span>
          </h3>
          <div className="output" role="log" aria-live="polite">
            {!out.length && <p className="muted">点击运行或按 Ctrl + Enter</p>}
            {out.map((line, i) => (
              <pre
                key={i}
                className={
                  line.failed ? "error" : line.text.startsWith("❯") ? "cmd" : ""
                }
              >
                {line.text}
              </pre>
            ))}
          </div>
        </div>
        <aside>
          <h3>
            /workspace <span>{files.length} 个文件</span>
          </h3>
          {files.map((file) => (
            <button
              key={file}
              className={"entry" + (file === selected ? " open" : "")}
              disabled={busy}
              onClick={() => select(file)}
            >
              ▤ &nbsp;{file}
            </button>
          ))}
          <pre className="preview">{body}</pre>
          <h3>事件记录</h3>
          <div className="events">
            {!trace.length && <p>运行后可查看文件访问和权限判定。</p>}
            {trace.map((line, i) => (
              <pre key={i}>{line}</pre>
            ))}
          </div>
        </aside>
      </div>
      <p className="note">
        演示在浏览器内使用 SDK 的 MemoryVolume 和
        VfsPermissions。指令由页面解析，仅支持上面列出的四种操作。数据只存于当前页面，不会启动系统
        Shell 或连接云服务。
        {isProduction() && (
          <>
            <a href={withBase("/best-docs.zip")} download>
              下载离线版
            </a>{" "}
            后，直接运行 <code>python3 best-docs.zip</code>{" "}
            即可打开整套文档。
          </>
        )}
      </p>
      <div className="bar">
        <h2>在本地执行等价示例</h2>
        <div className="switch">
          {["Python", "TypeScript"].map((l) => (
            <button
              key={l}
              className={lang === l ? "chosen" : ""}
              aria-pressed={lang === l}
              onClick={() => setLang(l)}
            >
              {l}
            </button>
          ))}
        </div>
      </div>
      <pre className="snippet">{example}</pre>
      <p className="note">
        本地示例从新会话开始。启用只读策略后，第一次写入就会被拒绝。
        <a href={withBase("/guide")}>查看安装说明 →</a>
      </p>
    </main>
  );
}
