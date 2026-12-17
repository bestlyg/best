from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from ._environment import guest_env
from ._limit_values import _MAX_LIMITS
from .runtimes import _runtime_names
from .volumes import DirectoryVolume, VolumeCapabilities, validate_volume_path

_DEFAULT_WORKSPACE_PATH = "/workspace"
_DEFAULT_TEMP_PATH = "/tmp"
_RESERVED_ROOTS = frozenset(
    [
        "etc",
        "bin",
        "sbin",
        "usr",
        "lib",
        "lib64",
        "var",
        "dev",
        "tmp",
        "proc",
        "home",
        "root",
        "opt",
        "sys",
        "run",
    ]
)


def _validate_root(path: str, *, temp: bool = False) -> None:
    if (
        not isinstance(path, str)
        or not re.fullmatch(r"/[a-z][a-z0-9_-]{0,254}", path)
        or (path[1:] in _RESERVED_ROOTS and not (temp and path == _DEFAULT_TEMP_PATH))
        or re.fullmatch(r"/(?:con|prn|aux|nul|com[0-9]|lpt[0-9])", path)
    ):
        raise ValueError("Invalid mount or sandbox path")


def _validate_paths(workspace_path: str, temp_path: str) -> None:
    _validate_root(workspace_path)
    _validate_root(temp_path, temp=True)
    if workspace_path == temp_path:
        raise ValueError("Workspace and temporary paths must differ")


def _environment(*layers: Mapping[str, str] | None) -> Mapping[str, str]:
    return MappingProxyType(
        guest_env(*(layer for layer in layers if layer is not None))
    )


def _keys(config, allowed):
    if not isinstance(config, dict) or set(config) - set(allowed):
        raise ValueError("Invalid configuration keys")


def _merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = (
            _merge(out[k], v)
            if k in out and isinstance(out[k], dict) and isinstance(v, dict)
            else v
        )
    return out


@dataclass(frozen=True)
class SandboxPermissions:
    """Deny paths by path segment. A denied read also prevents changes at that path."""

    deny_read: tuple[str, ...] = ()
    deny_write: tuple[str, ...] = ()
    network: str = "deny"
    allowed_domains: tuple[str, ...] = ()

    def __post_init__(self):
        for x in ("deny_read", "deny_write", "allowed_domains"):
            v = getattr(self, x)
            if not isinstance(v, (tuple, list)) or not all(
                isinstance(s, str) for s in v
            ):
                raise TypeError("Invalid permission list")
            object.__setattr__(self, x, tuple(v))
        for p in self.deny_read + self.deny_write:
            if not p.startswith("/"):
                raise ValueError("Expected absolute path")
            validate_volume_path(p[1:])
        if self.network not in ("deny", "allow", "allowlist") or (
            self.network == "allowlist"
        ) != bool(self.allowed_domains):
            raise ValueError("Invalid network policy")

    def intersect(self, other):
        if other is None:
            return self
        modes = {self.network, other.network}
        domains = ()
        if "deny" in modes:
            mode = "deny"
        elif "allowlist" in modes:
            domains = (
                tuple(sorted(set(self.allowed_domains) & set(other.allowed_domains)))
                if len(modes) == 1
                else self.allowed_domains or other.allowed_domains
            )
            mode = "allowlist" if domains else "deny"
        else:
            mode = "allow"
        return SandboxPermissions(
            tuple(dict.fromkeys(self.deny_read + other.deny_read)),
            tuple(dict.fromkeys(self.deny_write + other.deny_write)),
            mode,
            domains,
        )

    def denies(self, path, write=False):
        return any(
            path == p or path.startswith(p + "/")
            for p in self.deny_read + (self.deny_write if write else ())
        )

    @classmethod
    def parse(cls, data):
        _keys(data, ["network", "filesystem"])
        fs = data.get("filesystem", {})
        net = data.get("network", {})
        _keys(fs, ["deny_read", "deny_write"])
        _keys(net, ["mode", "allowed_domains"])
        return cls(
            **fs,
            network=net.get("mode", "deny"),
            allowed_domains=net.get("allowed_domains", ()),
        )


@dataclass(frozen=True)
class SandboxLifecycle:
    """Monotonic session deadlines in seconds. Zero disables the corresponding deadline."""

    session_idle_seconds: int = 900
    session_max_seconds: int = 3600
    cleanup_interval_seconds: int = 60

    def __post_init__(self):
        for name, value in vars(self).items():
            low, high = (1, 3600) if name == "cleanup_interval_seconds" else (0, 86400)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Invalid lifecycle option: {name}")


@dataclass(frozen=True)
class ResourceLimits:
    """Host-enforced ceilings. Unsupported operating system limits fail closed."""

    # Generated from sandbox.schema.json by pnpm run docs:toml.
    cpu_seconds: int | None = None
    memory_bytes: int | None = None
    processes: int | None = None
    file_bytes: int | None = None
    scratch_bytes: int | None = None
    workspace_bytes: int | None = None
    files: int | None = None
    timeout: int | None = None
    output_bytes: int | None = None
    stderr_bytes: int | None = None
    transfer_seconds: int | None = None
    process_cache_bytes: int | None = None
    execution_cache_bytes: int | None = None
    runner_cache_bytes: int | None = None
    cache_ttl_ms: int | None = None
    io_concurrency: int | None = None
    io_inflight_bytes: int | None = None
    io_chunk_bytes: int | None = None
    volume_fallback_bytes: int | None = None
    directory_page_entries: int | None = None
    volume_operations: int | None = None
    volume_entries: int | None = None

    def __post_init__(self):
        for key, value in vars(self).items():
            if value is not None and (
                type(value) is not int or not 1 <= value <= _MAX_LIMITS[key]
            ):
                raise ValueError(f"Invalid resource limit: {key}")

    def _frame(self):
        return {
            k.split("_")[0] + "".join(s.title() for s in k.split("_")[1:]): v
            for k, v in vars(self).items()
            if v is not None
        }


def _directories(items):
    if not isinstance(items, dict):
        raise TypeError("Expected a mounts table")
    for name, options in items.items():
        _keys(options, ["type", "path", "mode", "writable"])
        path = options.get("path")
        writable = options.get("writable", False)
        if (
            options.get("type") != "directory"
            or not isinstance(path, str)
            or not Path(path).is_absolute()
            or type(writable) is not bool
        ):
            raise ValueError(
                "Expected directory mount with absolute path and boolean writable"
            )
        yield (
            "/" + name,
            DirectoryVolume(
                path,
                mode=options.get("mode", "sync"),
                capabilities=VolumeCapabilities.read_write()
                if writable
                else VolumeCapabilities.read_only(),
            ),
        )


class SandboxConfig:
    """Load trusted TOML layers and intersect the selected permission profile with administrator limits."""

    def __init__(self, data, requirements=None):
        _keys(
            data,
            [
                "default_permissions",
                "permissions",
                "backend",
                "mounts",
                "env",
                "runtimes",
                "limits",
                "lifecycle",
                "workspace_path",
                "temp_path",
                "workspace_mode",
                "workspace_commit",
            ],
        )
        self._runtimes = _runtime_names(data.get("runtimes", ("bash", "python")))
        self._env = _environment(data.get("env"))
        _keys(data.get("limits", {}), _MAX_LIMITS)
        self._limits = ResourceLimits(**data["limits"]) if "limits" in data else None
        self._lifecycle = None
        if "lifecycle" in data:
            _keys(data["lifecycle"], SandboxLifecycle.__dataclass_fields__)
            self._lifecycle = SandboxLifecycle(**data["lifecycle"])
        _validate_paths(
            data.get("workspace_path", _DEFAULT_WORKSPACE_PATH),
            data.get("temp_path", _DEFAULT_TEMP_PATH),
        )
        self._workspace = {
            k: data[k]
            for k in (
                "workspace_path",
                "temp_path",
                "workspace_mode",
                "workspace_commit",
            )
            if k in data
        }
        self._mounts = dict(_directories(data.get("mounts", {})))
        self.backend = data.get("backend", {})
        self._default = data.get("default_permissions")
        self._profiles = {}
        profiles = data.get("permissions", {})

        def build(k, seen):
            if k not in profiles or k in seen:
                raise ValueError("Cyclic or missing permission profile")
            v = dict(profiles[k])
            parent = v.pop("extends", None)
            return _merge(build(parent, seen | {k}), v) if parent is not None else v

        limits = (
            SandboxPermissions.parse(requirements) if requirements is not None else None
        )
        for k in profiles:
            self._profiles[k] = SandboxPermissions.parse(build(k, set())).intersect(
                limits
            )
        self._profiles[None] = SandboxPermissions().intersect(limits)
        self.permissions()

    @classmethod
    def from_files(cls, paths, *, requirements=None):
        paths = list(paths)
        if not paths:
            raise ValueError("Expected configuration files")
        merged = {}
        for i, path in enumerate(paths):
            with Path(path).open("rb") as stream:
                layer = tomllib.load(stream)
            if "env" in layer:
                guest_env(layer["env"])
            if i and layer.keys() & {
                "limits",
                "lifecycle",
                "workspace_path",
                "temp_path",
                "workspace_mode",
                "workspace_commit",
            }:
                raise PermissionError(
                    "Only the first layer sets workspace options, lifecycle and limits"
                )
            if i and "runtimes" in layer:
                raise PermissionError("Only the first file selects runtimes")
            if i and "mounts" in layer:
                raise PermissionError("Only the first file selects mounts")
            if i and "backend" in layer:
                raise PermissionError("Only the first file selects a backend")
            merged = _merge(merged, layer)
        return cls(
            merged,
            tomllib.loads(Path(requirements).read_text()) if requirements else None,
        )

    @classmethod
    def from_file(cls, path, *, requirements=None):
        return cls.from_files([path], requirements=requirements)

    def permissions(self, profile=None):
        key = self._default if profile is None else profile
        if key not in self._profiles:
            raise ValueError("Unknown permission profile")
        return self._profiles[key]

    def create(self, *, profile=None, env: Mapping[str, str] | None = None, **kwargs):
        from .backends import backend_from_config
        from .core import Sandbox
        from .vfs import _merge_mounts

        kwargs["mounts"] = _merge_mounts(self._mounts, kwargs.get("mounts"))

        if self._lifecycle is not None:
            if "lifecycle" in kwargs:
                raise ValueError("Lifecycle already configured")
            kwargs["lifecycle"] = self._lifecycle
        if self._limits is not None:
            if "limits" in kwargs:
                raise ValueError("Limits already configured")
            kwargs["limits"] = self._limits
        for name, value in self._workspace.items():
            kwargs.setdefault(name, value)
        kwargs.setdefault("runtimes", self._runtimes)
        return Sandbox.create(
            env=_environment(self._env, env),
            backend=backend_from_config(self.backend),
            permissions=self.permissions(profile),
            **kwargs,
        )
