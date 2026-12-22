import { MemoryVolume, VolumeCapabilities } from "../dist/index.mjs";

export function workMounts() {
  return {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  };
}
