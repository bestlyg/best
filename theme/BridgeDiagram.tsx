import { withBase } from "@rspress/core/runtime";
import { sources, targets } from "./bridgeExamples";
import DiagramNode from "./DiagramNode";
import "./diagrams.css";

export default function BridgeDiagram() {
  return (
    <figure className="bs-figure overview">
      <figcaption>
        <span>架构图</span> 同一份订单表，独立选择来源和执行环境
      </figcaption>
      <div className="canvas">
        <a className="layer" href={withBase("/volumes/volume")}>
          Volume · 选择文件来源
        </a>
        <div className="choices">
          {sources.map(({ name, volume, link }) => (
            <DiagramNode key={name} label={name} detail={volume} href={link} />
          ))}
        </div>
        <div className="fork" aria-hidden="true" />
        <a className="node view" href={withBase("/volumes/vfs")}>
          VFS · 解析路径，检查权限 <span>/assets/orders.csv</span>
        </a>
        <div className="fork blue" aria-hidden="true" />
        <div className="choices blue">
          {targets.map(({ name, mode, link }) => (
            <DiagramNode key={name} label={name} detail={mode} href={link} />
          ))}
        </div>
        <a className="layer blue" href={withBase("/backends")}>
          Backend · 选择执行环境
        </a>
      </div>
    </figure>
  );
}
