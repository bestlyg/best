import { MemoryVolume, VolumeCapabilities } from "best-vfs";

export function workMounts() {
  return {
    "/workspace": new MemoryVolume(
      {},
      { capabilities: VolumeCapabilities.readWrite() },
    ),
  };
}
