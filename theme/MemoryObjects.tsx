import DiagramNode from "./DiagramNode";
import "./diagrams.css";

export default function MemoryObjects() {
  return (
    <figure className="bs-figure objects">
      <figcaption>
        <span>对象关系图</span> Python 引擎的构造与依赖
      </figcaption>
      <div className="canvas">
        <div className="pair optional">
          <DiagramNode label="BestMemory" detail="实例入口" href="/memory/presets" />
          <div className="relation"><span>装配</span></div>
          <DiagramNode label="PluginRuntime" detail="具名组件" href="/memory/extensions" blue />
        </div>
        <div className="create">async with</div>
        <div className="pair optional">
          <DiagramNode label="MemoryEngine" detail="授权与提交" href="/memory/code#call-paths" />
          <div className="relation"><span>通知</span></div>
          <DiagramNode label="EventBus" detail="进程内观察" href="/memory/deployment#trace" blue />
        </div>
        <div className="pair child">
          <DiagramNode label="SpaceProcessor" detail="消费变更" href="/memory/retrieval#formation" />
          <div className="relation"><span>修订</span></div>
          <DiagramNode label="Revision" detail="待提交版本" href="/memory/structures#source" />
        </div>
        <div className="pair child">
          <DiagramNode label="RecallStrategy" detail="组织候选" href="/memory/retrieval#ranking" />
          <div className="relation"><span>使用</span></div>
          <DiagramNode label="RecallSession" detail="请求内校验" href="/memory/code#call-paths" />
        </div>
      </div>
    </figure>
  );
}
