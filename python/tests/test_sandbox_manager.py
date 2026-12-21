import json
from pathlib import Path

import pytest
from best_sandbox import ResourceLimits, SandboxManager

CASES = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/sandbox-manager.json").read_text()
)


def test_agent_tuning():
    manager = SandboxManager(
        ResourceLimits(timeout=30, io_concurrency=4),
        ResourceLimits(timeout=10),
        ResourceLimits(timeout=2),
    )
    for request, changed, timeout, concurrency in CASES["steps"]:
        result = manager.handle(request)
        assert result["limits"] == {"timeout": timeout, "io_concurrency": concurrency}
        assert result["changed"] is changed
        result["ceilings"]["timeout"] = 999
        result["limits"]["timeout"] = 999
    schema = manager.parameters()
    fields = schema["properties"]["limits"]["properties"]
    assert fields == {
        "timeout": {"type": "integer", "minimum": 2, "maximum": 30},
        "io_concurrency": {"type": "integer", "minimum": 1, "maximum": 4},
    }
    for request in CASES["invalid"]:
        with pytest.raises(ValueError):
            manager.handle(request)
    assert manager.limits == ResourceLimits(timeout=10, io_concurrency=4)
    with pytest.raises(ValueError):
        SandboxManager(ResourceLimits())
    with pytest.raises(ValueError):
        SandboxManager(ResourceLimits(timeout=10), ResourceLimits(timeout=11))
    with pytest.raises(ValueError):
        SandboxManager(ResourceLimits(timeout=10), minimums=ResourceLimits(files=1))
