# BestSandbox

[Guide](https://bestlyg.github.io/best-sandbox/guide) · [Playground](https://bestlyg.github.io/best-sandbox/playground) · [PyPI](https://pypi.org/project/best-sandbox/) · [npm](https://www.npmjs.com/package/best-sandbox)

BestSandbox lets an application give a task a private workspace, mount authorized data, expose selected host commands, and observe execution. Python and TypeScript each own their session lifecycle and extension APIs. Both packages include the same small Python runtime helper for process isolation, filesystem projection and guest communication.

**Runtime requirements** — Python 3.11+ for the local helper, macOS with Seatbelt or Linux with Bubblewrap. Node requires 22.19+. Use a preloaded Docker image for a container backend. Install fusepy and the platform FUSE runtime for live service mounts. See [backend prerequisites and security boundaries](https://bestlyg.github.io/best-sandbox/backends) before running untrusted input.

## Try the source checkout

The integration examples require both SDKs at 0.2.0 or later. Use 0.2.1 or later for private Cube traffic. To test the checked-out version, build from the repository root and use the local packages in a separate environment. The unversioned registry commands below install the latest published versions, which may be older.

```sh
npm ci --ignore-scripts
npm run build
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e './python[langchain,dsh,piagent,cloud]'
npm run examples
```

For a Python-only installation from a source checkout, use `python -m pip install ./python`. No Node build step is required. To verify local distributions without publishing them, run `python scripts/check_packages.py dist/*.whl dist/*.tar.gz dist/*.tgz` after building both packages.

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

## Agent tools

Install only the integration that your application uses. Both tools take a single `code` argument and operate on the same session. The Node package exports native ESM `.mjs` modules with `.d.mts` declarations.

| Framework | Python extra and entry | Node peers and entry |
|---|---|---|
| LangChain | `best-sandbox[langchain]` · `best_sandbox.langchain` | `langchain@^1.6.11`, `@langchain/core` and `zod` · `best-sandbox/langchain` |
| DeepSeek Harness | `best-sandbox[dsh]` · `python -m best_sandbox.dsh` over MCP stdio | `@deepseek-ai/dsh-tools@0.2.2-rc.5` · `best-sandbox/dsh` |
| Pi Agent | `best-sandbox[piagent]` · `best_sandbox.piagent` | `@earendil-works/pi-agent-core` and `@earendil-works/pi-schema` · `best-sandbox/piagent` |

### LangChain middleware

Pass a caller-owned session to the middleware. It contributes the tools and workspace instructions. Use one session per authorization scope and close the session after the agent finishes.

```python
from langchain.agents import create_agent
from best_sandbox.langchain import SandboxMiddleware

agent = create_agent(model, middleware=[SandboxMiddleware(session)])
```

```ts
import { createAgent } from "langchain"
import { sandboxMiddleware } from "best-sandbox/langchain"

const agent = createAgent({ model, middleware: [sandboxMiddleware(session)] })
```

### DeepSeek Harness plugin

```ts
import { sandboxPlugin } from "best-sandbox/dsh"

const plugin = ctx.plugin(sandboxPlugin(session))
await plugin
// Run the scoped agent, then release its tools before closing the session.
await plugin.dispose()
```

In Python, run `python -m best_sandbox.dsh --plugin-config` to generate the official DSH MCP client entry. The server uses one private session per stdio process.

### Pi Agent

Use `with attach_sandbox_tools(agent, session):` in Python. In Node call `const detach = attachSandboxTools(agent, session)` and invoke `detach()` in a finally block. Both preserve unrelated agent tools. The adapters also provide direct tool factories for custom registries.

## Extensions

Select a backend for local execution, Docker, E2B, Cube, an existing Linux VM over SSH, or AgentENV. Implement a custom execution handle to integrate another platform. Services stay on the host. Commands expose explicit callbacks to scripts. Volumes accept individual capabilities, and observers receive lifecycle events without script bodies. See [extension examples](https://bestlyg.github.io/best-sandbox/extensions).

## Development

```sh
npm ci
npm run build
python3 -m venv .venv
. .venv/bin/activate
pip install -e './python[langchain,dsh,piagent,cloud]' pytest pytest-asyncio
python -m pytest python/tests
python -m pytest -q -c python/pyproject.toml integration
npm test
npm run examples
npm run docs:dev
```

Python builds include the worker directly from `python/src/best_sandbox/_runtime/runner.py`. The TypeScript build copies the same file into the Node package. Running `npm pack -w best-sandbox` after `npm ci` compiles the package automatically. Run `npm run docs:build` to generate the static site and a self-contained documentation ZIP. Open the ZIP with `python3 dist/best-sandbox-docs-0.2.1.zip` to use the guide and Playground offline. The integration suite uses the official E2B clients against a local test service. On Linux it also runs guest workers with Bubblewrap through simulated SSH and AgentENV transports. Integration switches and the shared test fixtures are documented in [the guide](https://bestlyg.github.io/best-sandbox/testing).

This is an early release. Local implementations constrain filesystem and network access. They do not provide VM-level protection, hard quotas across every backend, or transactional multi-file updates. Review [SECURITY.md](https://github.com/bestlyg/best-sandbox/blob/main/SECURITY.md).
