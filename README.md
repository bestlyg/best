# BestSandbox

[Guide](https://bestlyg.github.io/best-sandbox/guide) · [Playground](https://bestlyg.github.io/best-sandbox/playground) · [PyPI](https://pypi.org/project/best-sandbox/) · [npm](https://www.npmjs.com/package/best-sandbox)

BestSandbox lets an application give a task a private workspace, mount authorized data, expose selected host commands, and observe execution. Python and TypeScript each own their session lifecycle and extension APIs. Both packages include the same small Python runtime helper for process isolation, filesystem projection and guest communication.

**Runtime requirements** — Python 3.11+ for the local helper, macOS with Seatbelt or Linux with Bubblewrap. Node requires 22.19+. Use a preloaded Docker image for a container backend. Install fusepy and the platform FUSE runtime for live service mounts. See [backend prerequisites and security boundaries](https://bestlyg.github.io/best-sandbox/backends) before running untrusted input.

## Python

```sh
pip install best-sandbox
```

```python
import asyncio
from best_sandbox import Sandbox

async def main():
    async with Sandbox.create().spawn() as session:
        result = await session.python("print(sum(range(101)))")
        if result.exit_code:
            raise RuntimeError(result.stderr)
        print(result.stdout.strip())

asyncio.run(main())
```

## TypeScript

```sh
npm install best-sandbox
```

```ts
import { Sandbox } from "best-sandbox"

const session = await Sandbox.create().spawn()
try {
  const result = await session.bash("echo hello > workspace/message")
  if (result.exitCode) throw Error(result.stderr)
  console.log(await session.readFile("/workspace/message"))
} finally {
  await session.close()
}
```

Use logical absolute paths with SDK methods and paths relative to the working directory in scripts. The default memory workspace is discarded on session close. Supply a private writable volume for persistence. Explicitly close a sandbox when using a cloud backend with idle retention.

## Development

```sh
npm ci
npm run build
python3 -m venv .venv
. .venv/bin/activate
pip install -e ./python pytest pytest-asyncio
python -m pytest python/tests
npm test
npm run docs:dev
```

`npm run prepare:runtime` copies the standalone worker into both package trees for builds. Run `npm run docs:build` to generate the static site. Integration switches and the shared test fixtures are documented in [the guide](https://bestlyg.github.io/best-sandbox/testing).

This is an early release. Local implementations constrain filesystem and network access. They do not provide VM-level protection, hard quotas across every backend, or transactional multi-file updates. Review [SECURITY.md](https://github.com/bestlyg/best-sandbox/blob/main/SECURITY.md).
