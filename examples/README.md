# Runnable examples

From a source checkout, use a supported macOS or Linux host with Python 3.11+, Node 22.19+ and the prerequisites in [the backend guide](../docs/backends.md).

```sh
npm ci --ignore-scripts
npm run build
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e './python[langchain,dsh,piagent]'
npm run examples
```

All commands below run from the repository root. Python and Node use the same workspace semantics. These checks call the real tool APIs directly and require no model credentials.

| Example | Python | Node ESM | Expect |
|---|---|---|---|
| Quickstart | `python examples/quickstart.py` | `node examples/quickstart.mjs` | report-1, 10 |
| Backend probe | `python examples/probe.py contracts/base.toml` | `node examples/probe.mjs contracts/base.toml` | local backend and ok |
| LangChain middleware | `python examples/langchain/middleware.py` | `node examples/langchain/middleware.mjs` | 42 |
| LangChain tools | `python examples/langchain/main.py` | `node examples/langchain/main.mjs` | 42 |
| DeepSeek Harness | `python examples/dsh/main.py` | `node examples/dsh/main.mjs` | 42 |
| DSH client to Python server | Requires the Python dsh extra | `node examples/dsh/mcp.mjs` | 42 |
| Pi Agent | `python examples/piagent/main.py` | `node examples/piagent/main.mjs` | 42 |

For a Cube or E2B template, install the Python `cloud` extra. Set `idle_seconds = 30` in a private configuration file and pass `--reuse` after its path to either probe. This checks that two sessions reuse one VM, the second guest cannot read the first workspace, and each command sees the correct execution ID. Verify that closing the sandbox releases the VM in the control plane.

The probe takes a trusted TOML file. A remote template may incur charges. The default check uses local sync mode. To select a different interpreter for the DSH bridge, export `PYTHON` as an absolute executable path. See [framework integration](../docs/harness.md) for dependency versions and plugin configuration.
