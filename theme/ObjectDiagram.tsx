import DiagramNode from "./DiagramNode";
import "./diagrams.css";

export default function ObjectDiagram() {
  return (
    <figure className="bs-figure objects">
      <figcaption>
        <span>对象关系图</span> 一个沙箱可以创建多个会话
      </figcaption>
      <div className="canvas">
        <div className="pair optional">
          <DiagramNode
            label="Sandbox"
            detail="共享配置"
            href="/concepts/sandbox"
          />
          <div className="relation">
            <span>事件</span>
          </div>
          <DiagramNode
            label="SandboxPlugin"
            detail="记录与观测"
            href="/plugins/plugin"
            blue
          />
        </div>
        <div className="create">spawn()</div>
        <div className="pair optional">
          <DiagramNode
            label="SandboxSession"
            detail="工作区与执行队列"
            href="/concepts/session"
          />
          <div className="relation">
            <span>回调</span>
          </div>
          <DiagramNode
            label="Command"
            detail="已注册的宿主函数"
            href="/plugins/command"
            blue
          />
        </div>
        <div className="pair child">
          <DiagramNode label="VFS" detail="会话文件视图" href="/volumes/vfs" />
          <div className="relation">
            <span>挂载</span>
          </div>
          <DiagramNode
            label="Volume"
            detail="一个或多个卷"
            href="/volumes/volume"
          />
        </div>
        <div className="pair child">
          <DiagramNode
            label="SandboxBackend"
            detail="共享后端"
            href="/backends"
          />
          <div className="relation">
            <span>open()</span>
          </div>
          <DiagramNode
            label="BackendExecution"
            detail="会话执行句柄"
            href="/backend/custom#session"
          />
        </div>
      </div>
    </figure>
  );
}
