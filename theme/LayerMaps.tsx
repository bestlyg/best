import DiagramNode, { type DiagramLink } from "./DiagramNode";
import "./layer-maps.css";

type Block = DiagramLink & { tone?: "memory" | "files" | "execution" };

// Each column owns its connectors, so the arrows stay centered as text wraps.
function Layer({ blocks, incoming, outgoing }: {
  blocks: Block[];
  incoming?: boolean;
  outgoing?: boolean;
}) {
  return (
    <div className="map-layer">
      {blocks.map(({ tone, ...link }) => (
        <div key={link.href} className="map-cell" data-tone={tone}>
          {incoming && <i className="map-in" aria-hidden="true" />}
          <DiagramNode {...link} />
          {outgoing && <i className="map-out" aria-hidden="true" />}
        </div>
      ))}
    </div>
  );
}

export function ProductMap() {
  return (
    <figure className="layer-map" id="architecture">
      <figcaption>Best 产品全景架构图</figcaption>
      <div className="map-surface">
        <div className="map-host">宿主应用 / Agent <small>认证用户，决定空间、文件和执行权限</small></div>
        <Layer incoming outgoing blocks={[
          { label: "BestMemory", detail: "管理来源、版本与证据", href: "/memory/architecture#layers", tone: "memory" },
          { label: "BestSandbox", detail: "管理会话、执行与写回", href: "/architecture#layers", tone: "execution" },
        ]} />
        <Layer blocks={[
          { label: "BestVFS", detail: "统一文件路径、卷与读写权限，可单独使用", href: "/vfs/architecture", tone: "files" },
        ]} />
        <div className="map-options">
          <Layer blocks={[
            { label: "BestStore", detail: "可选版本卷 · 分支、合并与增量复制", href: "/store/architecture", tone: "files" },
          ]} />
        </div>
      </div>
      <div className="map-note">虚线下方的 BestStore 可单独使用，也能通过 VersionedVolume 接入文件树。箭头表示调用或依赖。BestMemory 和 BestSandbox 可以分别使用。需要脚本读取记忆时，由宿主把授权后的只读视图挂到沙箱。</div>
    </figure>
  );
}

export function MemoryMap() {
  return (
    <figure className="layer-map">
      <figcaption>BestMemory 分层架构图</figcaption>
      <div className="map-surface">
        <Layer outgoing blocks={[
          { label: "进程内 SDK", detail: "Python / TypeScript", href: "/memory/api" },
          { label: "HTTP 服务", detail: "服务端解析身份", href: "/memory/http" },
        ]} />
        <Layer blocks={[
          { label: "MemoryEngine", detail: "检查读写权限、版本条件与证据依赖", href: "/memory/code#call-paths", tone: "memory" },
        ]} />
        <Layer incoming outgoing blocks={[
          { label: "写入与形成", detail: "观察来源，按需生成修订", href: "/memory/retrieval#formation", tone: "memory" },
          { label: "召回与交付", detail: "检索、重排、组装与复核", href: "/memory/retrieval#ranking", tone: "execution" },
        ]} />
        <div className="map-store">
          <Layer blocks={[
            { label: "语义存储", detail: "版本与关系", href: "/memory/code#storage" },
            { label: "检索索引", detail: "全文与向量", href: "/memory/retrieval#indexing" },
            { label: "正文卷", detail: "BestVFS", href: "/memory/vfs", tone: "files" },
          ]} />
        </div>
        <div className="map-options">
          <Layer blocks={[
            { label: "视图层", detail: "ViewPlan → 授权目录 → MemoryView", href: "/memory/views", tone: "files" },
          ]} />
          <Layer blocks={[
            { label: "插件全景", detail: "按模块展开内置实现", href: "#plugins" },
            { label: "宿主模型", detail: "生成、嵌入与重排", href: "/memory/presets" },
          ]} />
        </div>
      </div>
      <div className="map-note">实线表示层间调用，虚线下方是可选依赖。默认离线查询可直接检索来源，无需生成派生记忆或调用外部模型。</div>
    </figure>
  );
}
