/** Keep imports literal for bundlers. Preserve failures inside installed packages. */
export async function importPeer<T>(
  spec: string,
  load: () => Promise<T>,
): Promise<T> {
  try {
    return await load();
  } catch (error) {
    const name = spec.slice(0, spec.lastIndexOf("@"));
    if (
      error instanceof Error &&
      (error as NodeJS.ErrnoException).code === "ERR_MODULE_NOT_FOUND" &&
      error.message.includes("'" + name + "'")
    )
      throw Error("Install this optional dependency with pnpm add " + spec, {
        cause: error,
      });
    throw error;
  }
}
