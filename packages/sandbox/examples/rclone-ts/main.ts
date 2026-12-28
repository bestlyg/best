import { realpathSync } from "node:fs";
import { parseArgs } from "node:util";
import { DirectoryVolume, VirtualFileSystem } from "best-sandbox";
import { OpenDALVolume, VolumeCapabilities } from "best-vfs";

function required(name: string) {
  const value = process.env[name];
  if (!value) throw Error("Set " + name);
  return value;
}
const {
  values: { live, mount },
} = parseArgs({
  options: { live: { type: "boolean" }, mount: { type: "string" } },
});
if (live && mount) throw Error("Choose --live or --mount");
function fromGateway() {
  const port = Number(required("BEST_RCLONE_PORT"));
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw Error("Invalid port");
  return new OpenDALVolume("s3", {
    bucket: "reports",
    region: "us-east-1",
    endpoint: "http://127.0.0.1:" + port,
    access_key_id: required("BEST_RCLONE_KEY"),
    secret_access_key: required("BEST_RCLONE_SECRET"),
  });
}
const volume = live
  ? fromGateway()
  : mount
    ? new DirectoryVolume(realpathSync(mount))
    : new OpenDALVolume(
        "memory",
        {},
        { capabilities: new VolumeCapabilities({ create: true }) },
      );
const fs = new VirtualFileSystem({ "/assets": volume });
if (!live && !mount) await fs.writeFile("/assets/orders.csv", "orders,42");
console.log(await fs.readFile("/assets/orders.csv"));
