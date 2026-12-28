// Only --live allocates a billable Daytona sandbox.
import { parseArgs } from "node:util";
import { Daytona } from "@daytona/sdk";
import { Sandbox, SyncBackend } from "best-sandbox";
import { VolumeCapabilities, MemoryVolume } from "best-vfs";

const code = "cp /assets/orders.csv /workspace/report.csv";
const {
  values: { live },
} = parseArgs({ options: { live: { type: "boolean" } } });
async function copyInDaytona(
  data: Uint8Array,
  timeout: number,
  signal: AbortSignal,
) {
  const { DAYTONA_API_KEY: apiKey, BEST_DAYTONA_IMAGE: image } = process.env;
  if (!apiKey || !image)
    throw Error("Set DAYTONA_API_KEY and BEST_DAYTONA_IMAGE");
  const client = new Daytona({ apiKey });
  try {
    const remote = await client.v2.create(image, {
      networkPolicy: { blockAll: true },
      waitSeconds: 0,
    });
    try {
      signal.throwIfAborted();
      await remote.wait({ timeoutSeconds: 60 });
      signal.throwIfAborted();
      await remote.fs.writeBytes("/tmp/bs-orders.csv", data);
      signal.throwIfAborted();
      const result = await remote.exec(
        "cp /tmp/bs-orders.csv /tmp/bs-report.csv",
        {
          executionTimeoutSeconds: timeout,
          timeoutSeconds: timeout + 5,
          signal,
        },
      );
      if (result.exitCode !== 0) throw Error("Daytona copy failed");
      signal.throwIfAborted();
      return await remote.fs.readBytes("/tmp/bs-report.csv", {
        maxResponseBytes: 1024,
      });
    } finally {
      await client.v2.delete(remote);
    }
  } finally {
    await client.close();
  }
}
const backend = new SyncBackend(async (job, signal) => {
  signal.throwIfAborted();
  if (
    job.kind !== "bash" ||
    job.code !== code ||
    job.argv.length ||
    job.entry ||
    job.stdin ||
    job.cwd
  )
    throw Error("Unsupported job");
  const data = job.files["/assets/orders.csv"];
  if (!data || data.byteLength > 1024) throw Error("Expected a small file");
  const output = live ? await copyInDaytona(data, job.timeout, signal) : data;
  return { exitCode: 0, files: { "/workspace/report.csv": output } };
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
  await session.bash(code, { timeout: 120 });
  console.log(await session.vfs.readFile("/workspace/report.csv"));
} finally {
  await box.close();
}
