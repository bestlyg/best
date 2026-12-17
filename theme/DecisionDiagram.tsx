import { Fragment } from "react";
import DiagramNode, { type DiagramLink } from "./DiagramNode";
import "./diagrams.css";

type Outcome = string | DiagramLink;

function Result({ value }: { value: Outcome }) {
  return typeof value === "string" ? (
    <div className="node blue">{value}</div>
  ) : (
    <DiagramNode {...value} blue />
  );
}

interface Props {
  title: string;
  steps: [question: string, branch: string, outcome: Outcome, next: string][];
  end: Outcome;
}

export default function DecisionDiagram({ title, steps, end }: Props) {
  return (
    <figure className="bs-figure decision">
      <figcaption>
        <span>流程图</span> {title}
      </figcaption>
      <div className="canvas">
        {steps.map(([question, branch, outcome, next]) => (
          <Fragment key={question}>
            <div className="node">{question}</div>
            <div className="edge across">
              <span>{branch}</span>
              <div className="tip" aria-hidden="true" />
            </div>
            <Result value={outcome} />
            <div className="edge down">
              <span>{next}</span>
              <div className="tip" aria-hidden="true" />
            </div>
          </Fragment>
        ))}
        <Result value={end} />
      </div>
    </figure>
  );
}
