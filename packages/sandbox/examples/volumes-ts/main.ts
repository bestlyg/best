import { Sandbox, localBackend } from "best-sandbox";
import { CompositeVolume, GeneratedVolume, ManifestVolume, MemoryVolume, OverlayVolume, SubVolume } from "best-vfs";

const source = new MemoryVolume({ "approved/amount": "21", private: "hidden" });
const base = new CompositeVolume({
  data: new SubVolume(source, "approved"),
  output: new ManifestVolume({ report: [source, "approved/amount"] }),
  params: new GeneratedVolume({ factor: () => "2" }),
});
const view = new OverlayVolume(base);
const box = Sandbox.create({
  backend: localBackend({ volumeMode: "sync" }),
  mounts: { "/task": view },
});
const session = await box.spawn();
try {
  await session.bash(
    "echo $(( $(cat task/data/amount) * $(cat task/params/factor) )) > task/output/report",
  );
  console.log(Buffer.from(await source.read("approved/amount")).toString());
  console.log((await session.vfs.readFile("/task/output/report")).trim());
} finally {
  await session.close();
  await box.close();
}
