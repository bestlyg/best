"""将 HTTP Bearer 凭据交给宿主访问策略。"""

from dataclasses import dataclass, field
from hashlib import sha256
from hmac import compare_digest
import os

from pydantic import BaseModel, ConfigDict, Field

from best_memory import AccessContext, SpaceRef, builtin_registry
from best_memory.ports import AccessResolver


@dataclass(frozen=True, slots=True)
class BearerRequest:
    """认证插件只接收凭据。空间选择由 HTTP 入口在鉴权后处理。"""

    token: str = field(repr=False)


class Grant(BaseModel):
    """由部署方声明一个凭据对应的主体及其空间授权。"""

    model_config = ConfigDict(extra="forbid", strict=True)
    token_env: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    principal_id: str = Field(min_length=1)
    read_spaces: list[str] = Field(default_factory=list)
    write_spaces: list[str] = Field(default_factory=list)


class BearerConfig(BaseModel):
    """静态 Bearer 插件从环境变量取凭据，配置文件只保存变量名。"""

    model_config = ConfigDict(extra="forbid", strict=True)
    grants: list[Grant] = Field(min_length=1)


class StaticBearerAccess(AccessResolver):
    """适用于由部署方管理的服务账号。企业身份可替换同一个访问端口。"""

    def __init__(self, config: BearerConfig) -> None:
        self.grants: dict[bytes, AccessContext] = {}
        for grant in config.grants:
            token = os.environ.get(grant.token_env, "")
            if len(token) < 32 or any(not 33 <= ord(char) <= 126 for char in token):
                raise ValueError(f"Expected a printable bearer secret of at least 32 characters in {grant.token_env}")
            digest = sha256(token.encode()).digest()
            if digest in self.grants:
                raise ValueError("Duplicate bearer grant")
            read = frozenset(SpaceRef(grant.tenant_id, key) for key in grant.read_spaces)
            write = frozenset(SpaceRef(grant.tenant_id, key) for key in grant.write_spaces)
            self.grants[digest] = AccessContext(grant.tenant_id, grant.principal_id, read, write)

    async def resolve(self, request: object) -> AccessContext:
        if not isinstance(request, BearerRequest):
            raise TypeError("Expected a bearer request")
        presented = sha256(request.token.encode()).digest()
        for digest, access in self.grants.items():
            if compare_digest(presented, digest):
                return access
        raise PermissionError("Invalid bearer credentials")


def server_registry():
    """返回带官方 HTTP 鉴权插件的 SDK 注册表，宿主可继续登记其他插件。"""
    registry = builtin_registry()
    registry.add("http.bearer", "access", BearerConfig, StaticBearerAccess)
    return registry


def local_access() -> StaticBearerAccess:
    """供未配置认证插件的单进程实例使用的固定服务账号。"""
    return StaticBearerAccess(BearerConfig(grants=[Grant(
        token_env="BEST_MEMORY_SERVER_TOKEN", tenant_id="local", principal_id="service",
        read_spaces=["default"], write_spaces=["default"],
    )]))
