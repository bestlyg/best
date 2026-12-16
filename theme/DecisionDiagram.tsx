import { Fragment } from "react";
import "./diagrams.css";

interface Props {
  title: string;
  steps: [question: string, branch: string, outcome: string, next: string][];
  end: string;
}

export default function DecisionDiagram({ title, steps, end }: Props) {
  return (
    <figure className="bs-figure decision">
      <figcaption>
        <span>流程图</span>
        {title}
      </figcaption>
      <div className="canvas">
        {steps.map(([question, branch, outcome, next]) => (
          <Fragment key={question}>
            <div className="node">{question}</div>
            <div className="edge across">
              <span>{branch}</span>
              <i className="tip" aria-hidden="true" />
            </div>
            <div className="node blue">{outcome}</div>
            <div className="edge down">
              <span>{next}</span>
              <i className="tip" aria-hidden="true" />
            </div>
          </Fragment>
        ))}
        <div className="node blue">{end}</div>
      </div>
    </figure>
  );
}
