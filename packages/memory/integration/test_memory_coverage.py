"""Keep the staged migration inventory complete as the Python plugin set evolves."""

import tomllib
from pathlib import Path

from best_memory import builtin_registry


def test_registered_plugin_inventory():
    root = Path(__file__).parents[1]
    inventory = tomllib.loads((root / "contracts/coverage.toml").read_text())
    plugins = builtin_registry().plugins
    assert set(inventory) == {"compared", "partial", "pending"}
    labels = [key for group in inventory.values() for ids in group.values() for key in ids]
    assert len(labels) == len(set(labels)), "Duplicate plugin status"
    assert set(labels) == set(plugins), "Record new implementations and retired plugins"
    for test in inventory["compared"]:
        assert (root / "integration" / test).is_file()
    for module in inventory["partial"]:
        assert (root / "typescript/src" / module).is_file()
    for port, keys in inventory["pending"].items():
        assert all(plugins[key][0].port == port for key in keys)
