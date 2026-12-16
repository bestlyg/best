import "./diagrams.css";
type Lane = 1 | 2 | 3;
interface Props {
  title: string;
  actors: [string, string, string];
  steps: [from: Lane, to: Lane, label: string, kind?: "reply"][];
}

export default function SequenceDiagram({ title, actors, steps }: Props) {
  return (
    <figure className="bs-figure sequence">
      <figcaption>
        <span>时序图</span>
        {title}
      </figcaption>
      <div className="canvas">
        <div className="actors">
          {actors.map((actor) => (
            <div key={actor} className="node">
              {actor}
            </div>
          ))}
        </div>
        <div className="messages">
          <div aria-hidden="true" className="lifelines">
            {actors.map((actor) => (
              <i key={actor} />
            ))}
          </div>
          {steps.map(([from, to, label, kind], i) => (
            <div
              key={i}
              className={["message", from > to ? "reverse" : "", kind]
                .filter(Boolean)
                .join(" ")}
              style={{
                gridColumn:
                  Math.min(from, to) * 2 + " / " + Math.max(from, to) * 2,
                gridRow: i + 1,
              }}
            >
              <span className="sr-only">
                {actors[from - 1]} 到 {actors[to - 1]}，
              </span>
              <span className="label">{label}</span>
              <i className="tip" aria-hidden="true" />
            </div>
          ))}
        </div>
      </div>
    </figure>
  );
}
