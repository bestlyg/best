from dataclasses import dataclass

from .volumes import validate_volume_path


@dataclass(frozen=True)
class VfsPermissions:
    """Deny an absolute path and its descendants. Hidden paths cannot be written."""

    deny_read: tuple[str, ...] = ()
    deny_write: tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("deny_read", "deny_write"):
            paths = getattr(self, name)
            if not isinstance(paths, (list, tuple)):
                raise TypeError("Expected a sequence of absolute paths")
            for path in paths:
                if not isinstance(path, str) or not path.startswith("/"):
                    raise ValueError("Expected an absolute path")
                validate_volume_path(path[1:])
            object.__setattr__(self, name, tuple(paths))

    def denies(self, path: str, write: bool = False) -> bool:
        paths = self.deny_read + (self.deny_write if write else ())
        return any(path == p or path.startswith(p + "/") for p in paths)
