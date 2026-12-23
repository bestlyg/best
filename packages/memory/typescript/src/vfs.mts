import {
  Volume,
  VOLUME_MAX_BYTES,
  validateVolumePath,
  sha256Digest,
  type VolumeEntry,
  type VolumeReadOptions,
} from "best-vfs";
import { positive } from "./models.mjs";
import type { MemoryFileStore } from "./ports.mjs";
import type { MemoryView } from "./views.mjs";

/** Use a dedicated, trusted volume. Never expose the body namespace as a user view. */
export class VolumeMemoryFileStore implements MemoryFileStore {
  constructor(
    readonly volume: Volume,
    readonly maxBytes = VOLUME_MAX_BYTES,
  ) {
    positive(maxBytes);
    if (!volume.capabilities.create || !volume.capabilities.read)
      throw Error("Memory body volume requires read and create");
  }
  async putImmutable(content: string) {
    const bytes = Buffer.from(content);
    if (bytes.length > this.maxBytes) throw Error("Memory body exceeds limit");
    const digest = await sha256Digest(bytes),
      key = digest + ".md";
    try {
      await this.volume.commit(key, bytes, { version: null });
    } catch (err) {
      if (
        !(err instanceof Error) ||
        (err.message !== "Version conflict" &&
          (err as NodeJS.ErrnoException).code !== "EEXIST")
      )
        throw err;
      await this.read(key, digest);
    }
    return [key, digest] as const;
  }
  async read(key: string, digest: string) {
    if (!/^[a-f0-9]{64}$/.test(digest) || key !== digest + ".md")
      throw Error("Invalid immutable file key");
    const bytes = await this.volume.read(key, { maxBytes: this.maxBytes });
    if (bytes.length > this.maxBytes || (await sha256Digest(bytes)) !== digest)
      throw Error("Memory body digest mismatch");
    return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(
      bytes,
    );
  }
}
export class MemoryViewVolume extends Volume {
  readonly #view: MemoryView;
  constructor(view: MemoryView) {
    super();
    this.#view = view;
  }
  async listDir(path: string): Promise<VolumeEntry[]> {
    return (
      await this.#view.list(path ? "/" + validateVolumePath(path) : "/")
    ).map(({ name, type }) => ({ name, type }));
  }
  async read(
    path: string,
    { maxBytes }: VolumeReadOptions = { maxBytes: VOLUME_MAX_BYTES },
  ) {
    const bytes = Buffer.from(
      await this.#view.read("/" + validateVolumePath(path)),
    );
    if (bytes.length > maxBytes) throw Error("File exceeds limit");
    return bytes;
  }
}
