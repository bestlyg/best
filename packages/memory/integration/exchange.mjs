// Executed only by the cross-SDK test. Each engine owns its own semantic store.
import { DirectoryVolume, VolumeCapabilities } from "best-vfs";
import {
  AccessContext,
  SourceRef,
  SpaceRef,
  VolumeMemoryFileStore,
  BestMemory,
} from "best-memory";

const [root, key, digest, input] = process.argv.slice(2);
const files = new VolumeMemoryFileStore(
  new DirectoryVolume(root, {
    capabilities: new VolumeCapabilities({ create: true }),
  }),
);
const pyBody = await files.read(key, digest);
const duplicate = await files.putImmutable(pyBody);
const nodeBody = await files.putImmutable("Node → Python\n" + pyBody);
const c = JSON.parse(input);
const space = new SpaceRef(c.tenant, c.space);
const grant = new AccessContext(c.tenant, c.principal, [space], [space]);
const app = await new BestMemory({ formation: true }).start();
const engine = app.engine;
try {
  const [receipt, episode] = await engine.observe(grant, space, [
    {
      ref: new SourceRef(space, "inline", c.sourceId, "1"),
      speaker: "user",
      text: c.text,
    },
  ]);
  const evidence = await engine.readEvidence(grant, episode.ref);
  console.log(
    JSON.stringify({
      duplicate,
      nodeBody,
      sourceOp: receipt.operationId,
      sourceSeq: receipt.seq,
      episodeId: episode.ref.memoryId,
      episodeSeq: episode.seq,
      episodeText: evidence.text,
    }),
  );
} finally {
  await app.close();
}
