import { useState } from "react";
import { withBase } from "@rspress/core/runtime";
import "./home.css";

const sources = [
  {
    name: "HTTP",
    icon: "globe",
    volume: "HttpVolume",
    link: "/volumes/http",
    text: "把应用授权的 URL 映射成订单表，访问令牌留在宿主。",
  },
  {
    name: "S3",
    icon: "db",
    volume: "OpenDALVolume",
    link: "/volumes/opendal",
    text: "用 OpenDAL 将 S3 对象挂到同一路径，脚本无需配置存储客户端。",
  },
  {
    name: "Git",
    icon: "git",
    volume: "GitVolume",
    link: "/volumes/git",
    text: "从指定提交读取订单表，固定输入版本，便于复现实验。",
  },
] as const;
const targets = [
  {
    name: "Cube",
    icon: "cube",
    mode: "FUSE",
    runner: true,
    link: "/backend/cube",
    text: "在 Linux 虚拟机内按需打开文件，Runner 把读取请求转回宿主。",
  },
  {
    name: "Docker",
    icon: "box",
    mode: "Sync",
    runner: true,
    link: "/backend/docker",
    text: "先同步授权文件，再由 Runner 启动容器。脚本完成后按提交策略回写。",
  },
  {
    name: "自有服务",
    icon: "server",
    mode: "SyncBackend",
    runner: false,
    link: "/backend/sync",
    text: "向已有隔离服务交付文件字节，取回它返回的变更。服务自行隔离和回收任务。",
  },
] as const;
const paths = {
  globe:
    "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3c-5 4-5 14 0 18 5-4 5-14 0-18Z",
  db: "M3 6c0-5 18-5 18 0s-18 5-18 0v12c0 5 18 5 18 0V6M3 12c0 5 18 5 18 0",
  git: "M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 0 0 0-6Zm12-6a3 3 0 1 0 0-6 3 3 0 1 0 0 6Zm0 0c0 6-9 3-9 9",
  cube: "M12 2 3 7v10l9 5 9-5V7L12 2Zm0 10L3 7m9 5 9-5m-9 5v10",
  box: "M2 6h20v12H2zM6 10v4m4-4v4m4-4v4m4-4v4",
  server: "M3 3h18v7H3zM3 14h18v7H3zM7 6.5h.2m-.2 11h.2",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  copy: "M9 9h11v12H9zM15 6V3H4v12h2",
  ok: "m4 12 5 5L20 6",
  prompt: "m4 6 6 6-6 6m8 0h8",
};
function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      aria-hidden="true"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <path d={paths[name]} />
    </svg>
  );
}

function Stack({ source, target }: { source: number; target: number }) {
  return (
    <svg
      className="bh-stack"
      aria-hidden="true"
      viewBox="0 0 600 400"
      fill="none"
    >
      <defs>
        <linearGradient id="bh-side">
          <stop stopColor="#1772f6" />
          <stop offset=".5" stopColor="#2245c9" />
          <stop offset="1" stopColor="#009de8" />
        </linearGradient>
        <linearGradient id="bh-glass" x2="0.9" y2="0.8">
          <stop stopColor="#aaf4ff" />
          <stop offset=".6" stopColor="#448aff" />
          <stop offset="1" stopColor="#2251e9" />
        </linearGradient>
        <linearGradient id="bh-folder" x2=".25" y2="1">
          <stop stopColor="#58c9ff" />
          <stop offset=".48" stopColor="#1984ff" />
          <stop offset="1" stopColor="#314ce8" />
        </linearGradient>
        <linearGradient id="bh-edge">
          <stop stopColor="#4e83ff" />
          <stop offset=".48" stopColor="#a2edff" />
          <stop offset="1" stopColor="#0dc0fe" />
        </linearGradient>
        <path
          id="bh-plate"
          d="M188 194 286 144Q300 137 314 144L412 194Q424 200 412 206L314 256Q300 263 286 256L188 206Q176 200 188 194Z"
        />
        <path
          id="bh-rim"
          d="M182 200v13q0 3 6 6l98 50q14 7 28 0l98-50q6-3 6-6v-13l-118 59Z"
        />
        <pattern
          id="bh-grid"
          width="60"
          height="30"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="m0 0 60 30M60 0 0 30"
            stroke="currentColor"
            strokeWidth=".8"
            opacity=".16"
          />
        </pattern>
        <radialGradient id="bh-fade">
          <stop offset="0.48" stopColor="white" />
          <stop offset="1" stopColor="black" />
        </radialGradient>
        <mask id="bh-mask">
          <ellipse cx="300" cy="220" rx="300" ry="176" fill="url(#bh-fade)" />
        </mask>
      </defs>
      <path d="M0 0h600v400H0z" fill="url(#bh-grid)" mask="url(#bh-mask)" />
      <g transform="translate(0,82)">
        <use
          href="#bh-plate"
          fill="#466ceb"
          opacity=".2"
          style={{ filter: "blur(13px)" }}
        />
      </g>
      {[source, target].map((selected, side) => (
        <g
          key={side}
          transform={side ? "translate(600) scale(-1 1)" : undefined}
        >
          {[
            "M108 115H137Q148 115 158 125L204 171Q214 181 228 181H266",
            "M108 200H247",
            "M108 285H137Q148 285 158 275L204 229Q214 219 228 219H266",
          ].map((d, i) => (
            <g key={d}>
              <path
                d={d}
                stroke="currentColor"
                opacity=".34"
                strokeWidth="1.6"
              />
              {i === selected && (
                <path
                  className={side ? "bh-pulse out" : "bh-pulse"}
                  d={d}
                  stroke="url(#bh-edge)"
                  strokeWidth="3.5"
                  strokeLinecap="round"
                />
              )}
            </g>
          ))}
        </g>
      ))}
      {[48, 10, -28].map((dy, i) => (
        <g key={dy} transform={"translate(0," + dy + ")"}>
          <use
            href="#bh-rim"
            fill="url(#bh-side)"
            opacity={i === 1 ? 0.7 : 1}
            stroke="#477aff"
            strokeWidth="1.5"
          />
          <use
            href="#bh-plate"
            fill={i === 2 ? "url(#bh-glass)" : "url(#bh-side)"}
            stroke="url(#bh-edge)"
            strokeWidth="2"
          />
          <use
            href="#bh-plate"
            transform="translate(30 20) scale(.9)"
            stroke="#c4ffff"
            opacity=".68"
            strokeDasharray={i === 2 ? "4 4" : undefined}
          />
          <path
            d="m200 220 77 39M322 260l76-39"
            stroke="#81ecff"
            strokeWidth="2"
            opacity=".75"
          />
        </g>
      ))}
      <g className="bh-folder">
        <path
          d="M239 174V84q0-7 7-7h31l14 13h65q7 0 7 7v77Z"
          fill="#234ee9"
          stroke="#287dfd"
          strokeWidth="3"
          strokeLinejoin="round"
        />
        <rect x="248" y="96" width="104" height="65" rx="6" fill="#d2efff" />
        <rect x="244" y="104" width="112" height="68" rx="5" fill="white" />
        <path
          d="M232 121q-1-8 8-8h120q9 0 8 8l-9 57q-1 7-9 7H250q-8 0-9-7Z"
          fill="url(#bh-folder)"
          stroke="#a5edff"
          strokeWidth="2"
        />
        <path
          d="m279 137 13 12-13 12m22 0h18"
          stroke="white"
          strokeWidth="5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
      <text
        x="300"
        y="351"
        fontSize="17"
        fontWeight="700"
        textAnchor="middle"
        letterSpacing="3"
        fill="currentColor"
      >
        VFS
      </text>
    </svg>
  );
}
function Install() {
  const [language, select] = useState("Python");
  const [status, setStatus] = useState("");
  const command =
    language === "Python" ? "uv add best-sandbox" : "pnpm add best-sandbox";
  async function copy() {
    try {
      await navigator.clipboard.writeText(command);
      setStatus("已复制");
    } catch {
      setStatus("请手动复制");
    }
  }
  return (
    <div className="bh-install">
      <div role="group" aria-label="选择安装命令">
        {["Python", "TypeScript"].map((l) => (
          <button
            key={l}
            aria-pressed={language === l}
            onClick={() => {
              select(l);
              setStatus("");
            }}
          >
            {l}
          </button>
        ))}
      </div>
      <div className="bh-shell">
        <span aria-hidden="true">$</span>
        <code>{command}</code>
        <button aria-label="复制安装命令" onClick={copy}>
          <span aria-live="polite">{status}</span>
          <Icon name={status === "已复制" ? "ok" : "copy"} />
        </button>
      </div>
    </div>
  );
}

export default function BridgeHome() {
  const [source, pickSource] = useState(0);
  const [target, pickTarget] = useState(0);
  const volume = sources[source],
    backend = targets[target];
  return (
    <div className="bh-root">
      <section className="bh-hero">
        <div className="bh-copy">
          <div className="bh-eyebrow">
            <span />
            BestSandbox <b>/</b> Sandbox Bridge
          </div>
          <h1>
            一套文件视图
            <br />
            <em>连接多种执行环境</em>
          </h1>
          <p>
            用 Python 或 TypeScript 把数据挂成目录。让 Agent
            沿用熟悉的命令，在本机、容器或远程虚拟机里读写文件。
          </p>
          <div className="bh-actions">
            <a href={withBase("/guide")}>
              快速接入 <Icon name="arrow" />
            </a>
            <a href={withBase("/playground")}>
              <Icon name="prompt" /> Playground
            </a>
          </div>
          <Install />
        </div>
        <div className="bh-demo">
          <div className="bh-mesh">
            <Stack source={source} target={target} />
            {([sources, targets] as const).map((group, i) => (
              <div
                key={i}
                className={"bh-nodes " + (i ? "bh-right" : "")}
                role="group"
                aria-label={i ? "执行后端" : "文件来源"}
              >
                <strong>{i ? "Backend" : "Volume"}</strong>
                {group.map((item, j) => (
                  <button
                    key={item.name}
                    aria-pressed={j === (i ? target : source)}
                    onClick={() => (i ? pickTarget(j) : pickSource(j))}
                  >
                    <Icon name={item.icon} />
                    {item.name}
                  </button>
                ))}
              </div>
            ))}
          </div>
          <div className="bh-path">
            <Icon name="prompt" />
            <code>cat /assets/orders.csv</code>
          </div>
        </div>
      </section>
      <section
        aria-label="文件访问路径示意"
        className="bh-detail"
        aria-live="polite"
      >
        <div className="bh-route">
          <span>交互示意 · 选择上方两侧节点</span>
          <h2>
            {volume.name} <Icon name="arrow" /> {backend.name}
          </h2>
        </div>
        <div>
          <a href={withBase(volume.link)}>
            {volume.volume} <Icon name="arrow" />
          </a>
          <p>{volume.text}</p>
        </div>
        <div>
          <a href={withBase(backend.link)}>
            {backend.mode}{" "}
            <b>{backend.runner ? "Rust Runner" : "无需 Runner"}</b>
            <Icon name="arrow" />
          </a>
          <p>{backend.text}</p>
        </div>
      </section>
    </div>
  );
}
