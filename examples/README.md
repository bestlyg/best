# Runnable examples

From a source checkout, use a supported macOS or Linux host with Python 3.11+, Node 22.19+ and the prerequisites in [the backend guide](../docs/backends.md).

```sh
uv sync --locked
pnpm install --frozen-lockfile --ignore-scripts
pnpm run examples
```

Use uv and the pnpm version in the root manifest. Run all commands from the repository root. The examples script builds TypeScript first and launches Node inside the uv project environment so the DSH client can locate the Python service. For individual runs, build once with `pnpm run build`. Python and Node use the same workspace semantics. These checks call the real tool APIs directly and require no model credentials.

| Example | Python | Node ESM | Expect |
|---|---|---|---|
| Quickstart | `uv run --locked python examples/quickstart.py` | `pnpm exec node examples/quickstart.mjs` | report-1, 10 |
| Bash → JavaScript → Python | `uv run --locked python examples/javascript.py` | `pnpm exec node examples/javascript.mjs` | 30 |
| Environment and command scope | `uv run --locked python examples/environment.py` | `pnpm exec node examples/environment.mjs` | once, 42, once, session |
| Backend probe | `uv run --locked python examples/probe.py contracts/base.toml` | `pnpm exec node examples/probe.mjs contracts/base.toml` | local backend and ok |
| LangChain middleware | `uv run --locked python examples/langchain/middleware.py` | `pnpm exec node examples/langchain/middleware.mjs` | 42 |
| LangChain tools | `uv run --locked python examples/langchain/main.py` | `pnpm exec node examples/langchain/main.mjs` | 42 |
| DeepSeek Harness | `uv run --locked python examples/dsh/main.py` | `pnpm exec node examples/dsh/main.mjs` | 42 |
| DSH client to Python server | Requires the Python dsh extra | `uv run --locked node examples/dsh/mcp.mjs` | 42 |
| Pi Agent | `uv run --locked python examples/piagent/main.py` | `pnpm exec node examples/piagent/main.mjs` | 42 |

The development group includes the `cloud` extra for Cube and E2B. Set `idle_seconds = 30` in a private configuration file and pass `--reuse` after its path to either probe. This checks that two sessions reuse one VM, the second guest cannot read the first workspace, and each command sees the correct execution ID. Verify that closing the sandbox releases the VM in the control plane.

The probe takes a trusted TOML file. A remote template may incur charges. The default check uses local sync mode. To select a different interpreter for the DSH bridge, export `PYTHON` as an absolute executable path. See [framework integration](../docs/harness.md) for dependency versions and plugin configuration.
