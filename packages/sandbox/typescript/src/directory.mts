import {
  DirectoryVolume as VfsDirectoryVolume,
  type VolumeOptions,
} from "best-vfs";
import { checkOptions } from "./options.mjs";

/** Choose a staged copy or an explicit direct mount for a local directory. */
export class DirectoryVolume extends VfsDirectoryVolume {
  readonly mode: "sync" | "bind";
  constructor(
    root: string,
    opts: VolumeOptions & { mode?: "sync" | "bind" } = {},
  ) {
    checkOptions(opts, ["mode", "capabilities"]);
    super(root, { capabilities: opts.capabilities });
    this.mode = opts.mode ?? "sync";
    if (!["sync", "bind"].includes(this.mode))
      throw Error("Unknown directory mode");
  }
  override get composable() {
    return this.mode !== "bind";
  }
}
