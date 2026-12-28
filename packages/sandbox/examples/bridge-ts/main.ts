import { Sandbox, SyncBackend } from "best-sandbox";
import { VolumeCapabilities, MemoryVolume } from "best-vfs";

const backend = new SyncBackend(async (job, signal) => {
  // A fixed test double for an isolated job service. Never eval arbitrary input here.
  signal.throwIfAborted();
  if (
    job.kind !== "bash" ||
    job.code !== "cp /assets/orders.csv /workspace/report.csv"
  )
    throw Error("Unsupported job");
  return {
    exitCode: 0,
    files: { "/workspace/report.csv": job.files["/assets/orders.csv"] },
  };
});

const box = Sandbox.create({
  backend,
  mounts: { "/assets": new MemoryVolume({ "orders.csv": "orders,42" }) },
  runtimes: ["bash"],
});
try {
  const session = await box.spawn({
    mounts: {
      "/workspace": new MemoryVolume(
        {},
        { capabilities: VolumeCapabilities.readWrite() },
      ),
    },
  });
  await session.bash("cp /assets/orders.csv /workspace/report.csv");
  console.log(await session.vfs.readFile("/workspace/report.csv"));
} finally {
  await box.close();
}
