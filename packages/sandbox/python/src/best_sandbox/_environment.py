import re
from collections.abc import Mapping

_RESERVED = {
    "PATH",
    "HOME",
    "TMPDIR",
    "TMP",
    "TEMP",
    "LANG",
    "ENV",
    "BASH_ENV",
    "NODE_OPTIONS",
    "NODE_PATH",
    "NODE_EXTRA_CA_CERTS",
    "NODE_V8_COVERAGE",
    "NODE_COMPILE_CACHE",
    "NODE_REDIRECT_WARNINGS",
    "BASHOPTS",
    "SHELLOPTS",
    "IFS",
    "CDPATH",
    "GLOBIGNORE",
    "PWD",
    "OLDPWD",
    "SHLVL",
    "_",
}
_PREFIXES = ("BEST_SANDBOX_", "LD_", "DYLD_", "PYTHON")


def guest_env(*layers):
    """Validate every layer and copy the effective guest variables, never the host environment."""
    merged = {}
    for layer in layers:
        if not isinstance(layer, Mapping):
            raise TypeError("Expected an environment mapping")
        for key, value in layer.items():
            if (
                not isinstance(key, str)
                or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key)
                or key in _RESERVED
                or key.startswith(_PREFIXES)
            ):
                raise ValueError("Invalid or reserved environment variable name")
            if not isinstance(value, str) or "\0" in value:
                raise ValueError("Expected an environment string without NUL")
            if re.search(r"[\ud800-\udfff]", value):
                raise ValueError("Invalid Unicode in environment variable")
            merged[key] = value
    if sum(len(k) + len(v.encode("utf-8")) + 2 for k, v in merged.items()) > 65536:
        raise ValueError("Guest environment exceeds 64 KiB")
    return merged
