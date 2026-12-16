import { withBase } from "@rspress/core/runtime";
import "./diagrams.css";
export default function ArchitectureDiagram() {
  return (
    <figure className="bs-figure architecture">
      <figcaption>
        <span>架构图</span>从宿主应用到脚本进程
      </figcaption>
      <div className="canvas">
        <div className="zone">宿主应用</div>
        <a className="node" href={withBase("/harness")}>
          应用 / Agent 工具
          <small>身份、审批与工具参数</small>
        </a>
        <div className="stem" aria-hidden="true"></div>
        <a className="node" href={withBase("/concepts/session")}>
          Python 或 TypeScript SDK
          <small>SandboxSession 管理工作区与执行队列</small>
        </a>
        <div className="branches">
          <a className="node" href={withBase("/volumes/vfs")}>
            VFS / Volume<small>文件与权限</small>
          </a>
          <a className="node" href={withBase("/backends")}>
            Backend<small>分配与传输</small>
          </a>
          <a className="node" href={withBase("/plugins/command")}>
            Command<small>宿主函数</small>
          </a>
        </div>
        <div className="bridge">
          <span>执行请求 ↓</span>
          <span>↑ 结果与回调</span>
        </div>
        <div className="zone blue">执行环境</div>
        <a className="node blue" href={withBase("/concepts/protocol")}>
          Rust Runner<small>准备文件视图，启动隔离进程</small>
        </a>
        <div className="stem blue" aria-hidden="true"></div>
        <a className="node blue" href={withBase("/concepts/runtime")}>
          Bash / Python / Node.js
          <small>执行本次脚本</small>
        </a>
      </div>
    </figure>
  );
}
