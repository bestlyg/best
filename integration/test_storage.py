"""Check all storage prefixes against the installed Node workspace package."""

import json
import subprocess
from pathlib import Path

from best_sandbox import SandboxIdentity, SandboxStorage

ROOT = Path(__file__).resolve().parents[1]


def test_portable_storage_paths():
    cases = json.loads((ROOT / "contracts/identity.json").read_text())
    session, execution = "构建/😀", "run-1"
    expected = []
    for case in cases:
        storage = SandboxStorage(
            SandboxIdentity(**case["identity"]), session, execution
        )
        expected.append(
            {
                "root": storage.root,
                "shared": storage.shared,
                "session": storage.session,
                "workspace": storage.workspace,
                "snapshots": storage.snapshots,
            }
        )
    script = """
        import { readFileSync } from "node:fs";
        import { SandboxStorage } from "best-sandbox";
        const { cases, session, execution } = JSON.parse(readFileSync(0, "utf8"));
        console.log(JSON.stringify(cases.map(({ identity }) =>
          new SandboxStorage(identity, session, execution)
        )));
    """
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=ROOT,
        input=json.dumps({"cases": cases, "session": session, "execution": execution}),
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert json.loads(result.stdout) == expected
