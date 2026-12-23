import { AccessContext, BestMemory, SourceRef, SpaceRef } from "best-memory";

const space = new SpaceRef("demo", "notes");
const access = new AccessContext("demo", "alice", [space], [space]);
const source = {
  ref: new SourceRef(space, "inline", "message", "1"),
  speaker: "alice",
  text: "Project aurora",
};
const app = await new BestMemory().start();
try {
  await app.engine.observe(access, space, [source]);
  for (const evidence of await app.engine.recall(access, "aurora", 256)) {
    console.log(evidence.text);
  }
} finally {
  await app.close();
}
