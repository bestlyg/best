from .config import ResourceLimits


def _wire(limits: ResourceLimits) -> dict[str, int]:
    if not isinstance(limits, ResourceLimits):
        raise TypeError("Expected ResourceLimits")
    return {k: v for k, v in vars(limits).items() if v is not None}


class SandboxManager:
    """Own one session's adjustable limits. The host binds identity and approvals."""

    def __init__(
        self,
        ceilings: ResourceLimits,
        defaults: ResourceLimits = ResourceLimits(),
        minimums: ResourceLimits = ResourceLimits(),
    ):
        self._high = _wire(ceilings)
        self._low = {**dict.fromkeys(self._high, 1), **_wire(minimums)}
        self._initial = {**self._high, **_wire(defaults)}
        self._validate(self._low)
        self._validate(self._initial)
        self._current = self._initial

    def _validate(self, patch):
        if not patch:
            raise ValueError("Expected non-empty limits")
        for key, n in patch.items():
            if key not in self._high:
                raise ValueError("Limit is not delegated")
            low, high = self._low[key], self._high[key]
            if type(n) is not int or not low <= n <= high:
                raise ValueError(f"Expected integer {key} in [{low}, {high}]")

    @property
    def limits(self) -> ResourceLimits:
        """Only delegated values. Keep non-delegated host constraints intact."""
        return ResourceLimits(**self._current)

    def parameters(self) -> dict:
        """JSON Schema for registering a tool on the host."""
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["action"],
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["inspect", "preview", "update", "reset"],
                },
                "limits": {
                    "type": "object",
                    "minProperties": 1,
                    "additionalProperties": False,
                    "properties": {
                        key: {
                            "type": "integer",
                            "minimum": self._low[key],
                            "maximum": maximum,
                        }
                        for key, maximum in self._high.items()
                    },
                },
            },
            "oneOf": [
                {
                    "properties": {"action": {"enum": ["preview", "update"]}},
                    "required": ["limits"],
                },
                {
                    "properties": {"action": {"enum": ["inspect", "reset"]}},
                    "not": {"required": ["limits"]},
                },
            ],
        }

    def handle(self, request: dict) -> dict:
        """Validate atomically. Preview reports the candidate without changing state."""
        if not isinstance(request, dict) or request.keys() - {"action", "limits"}:
            raise ValueError("Invalid sandbox_manager request")
        action = request.get("action")
        candidate = self._current
        if action in ("preview", "update"):
            limits = request.get("limits")
            if not isinstance(limits, dict):
                raise ValueError("Expected limits")
            self._validate(limits)
            candidate = {**self._current, **limits}
        elif action in ("inspect", "reset") and "limits" not in request:
            if action == "reset":
                candidate = self._initial
        else:
            raise ValueError("Invalid sandbox_manager action or fields")
        changed = candidate != self._current
        if action in ("update", "reset"):
            self._current = candidate
        return {
            "action": action,
            "changed": changed,
            "limits": candidate.copy(),
            "defaults": self._initial.copy(),
            "minimums": self._low.copy(),
            "ceilings": self._high.copy(),
        }
