"""Replay Hypothesis and fast-check operations in both SDKs and a dictionary model."""

import json
import subprocess
from pathlib import Path

import best_sandbox as b
import best_vfs as vfs
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["a", "b", "文件", "report.csv", "one two", "🌐"]


def node(data):
    return subprocess.run(
        ["node", "integration/volume_properties.mjs"],
        input=json.dumps(data),
        text=True,
        cwd=ROOT,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout


@pytest.mark.asyncio
@settings(max_examples=10, deadline=None, derandomize=True)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(["put", "get", "remove"]),
            st.sampled_from(NAMES),
            st.text(max_size=30),
        ),
        min_size=1,
        max_size=40,
    ),
    st.integers(0, 2**31 - 1),
)
async def test_generated_operations(ops, seed):
    observed = json.loads(node({"ops": ops, "seed": seed, "names": NAMES}))
    for sequence, result in zip(
        [ops, *observed["cases"]], observed["results"], strict=True
    ):
        fs = b.VirtualFileSystem(
            {
                "/data": vfs.MemoryVolume(capabilities=vfs.VolumeCapabilities.read_write()),
                "/locked": vfs.MemoryVolume({"file": "safe"}),
            }
        )
        files, log = {}, []
        for op, name, value in sequence:
            path = "/data/" + name
            if op == "put":
                await fs.write_file(path, value)
                files[name] = value
            elif op == "get":
                if name in files:
                    assert await fs.read_file(path) == files[name]
                else:
                    with pytest.raises(FileNotFoundError):
                        await fs.read_file(path)
                log.append(files.get(name))
            elif name in files:
                await fs.remove(path)
                del files[name]
        with pytest.raises(PermissionError):
            await fs.write_file("/locked/file", "bad")
        with pytest.raises((ValueError, PermissionError)):
            await fs.write_file("/data/../locked/file", "bad")
        assert await fs.read_file("/locked/file") == "safe"
        assert {
            e.name: await fs.read_file("/data/" + e.name)
            for e in await fs.listdir("/data")
        } == files
        assert result == {"log": log, "files": files}


def test_schema_draft_2020_12():
    schemas = {
        "sandbox": [
            ({"limits": {"io_concurrency": n}}, ok)
            for n, ok in [
                (0, False),
                (1, True),
                (128, True),
                (129, False),
                (True, False),
                ("8", False),
            ]
        ]
        + [
            ({"mounts": {"assets": {"type": "directory", "path": "/files"}}}, True),
            ({"mounts": {"workspace": {"type": "directory", "path": "/files"}}}, True),
            ({"limits": {"unknown": 1}}, False),
        ],
        "requirements": [
            ({"network": {"mode": "deny"}}, True),
            ({"filesystem": {"deny_write": ["/data/secret"]}}, True),
            ({"network": {"mode": "other"}}, False),
            ({"filesystem": {"deny_read": ["../file"]}}, False),
        ],
    }
    schemas["sandbox"] = [
        ({"sandbox": value}, expected) for value, expected in schemas["sandbox"]
    ] + [
        ({"limits": {"timeout": 10}}, False),
        ({"sandbox": {}, "host": {"routing": {}}}, False),
        ({"sandbox": {}}, True),
    ]
    for name, cases in schemas.items():
        schema = json.loads((ROOT / f"../../docs/public/{name}.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for value, expected in cases:
            assert validator.is_valid(value) == expected, value
    node({"schemas": schemas})
