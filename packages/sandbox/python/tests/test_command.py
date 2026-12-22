import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from best_sandbox import Command, Sandbox
from pydantic import BaseModel, Field, RootModel

CASES = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/command.json").read_text()
)


class Meta(BaseModel, strict=True):
    rate: int = 1


class Order(BaseModel, strict=True, extra="forbid"):
    quantity: int = Field(ge=1)
    offset: int = 0
    sku: str = "NA"
    tags: list[str] = Field(default_factory=list)
    gift: bool = True
    meta: Meta = Field(default_factory=Meta)


class Quote(BaseModel, strict=True):
    sku: str
    total: int = Field(ge=1)
    tags: list[str]
    gift: bool


class Empty(BaseModel):
    pass


@pytest.mark.asyncio
async def test_command_line_contract():
    calls = []

    async def quote(scope, order: Order) -> Quote:
        calls.append((scope.env["LABEL"], order))
        return Quote(
            sku=order.sku,
            total=order.quantity * order.meta.rate + order.offset,
            tags=order.tags,
            gift=order.gift,
        )

    def broken(scope, request):
        result = Quote(sku="private", total=1, tags=[], gift=True)
        result.total = 0
        return result

    def crash(scope, request):
        raise RuntimeError("private")

    box = Sandbox.create(
        commands=[
            Command("quote", input=Order, output=Quote, handler=quote),
            Command("broken", input=Empty, output=Quote, handler=broken),
            Command("crash", input=Empty, output=Quote, handler=crash),
        ]
    )
    try:
        async with box.spawn() as session:
            for line, status, stdout, stderr in CASES:
                result = await session.bash(line, env={"LABEL": "local"})
                assert (result.exit_code, result.stdout, result.stderr) == (
                    status,
                    stdout,
                    stderr,
                ), line
        assert len(calls) == 4
        assert all(
            label == "local" and isinstance(order, Order) for label, order in calls
        )
    finally:
        await box.close()


@pytest.mark.asyncio
async def test_structured_invocation_and_text():
    text = RootModel[str]
    command = Command(
        "show", input=Order, output=text, handler=lambda _, request: text(request.sku)
    )
    box = Sandbox.create()
    try:
        async with box.spawn() as session:
            assert (
                await command.invoke(session.scope, {"quantity": 1, "sku": "001"})
            ).stdout == "001"
            request = Order(quantity=2, sku="001")
            assert (await command.invoke(session.scope, request)).stdout == "001"
            request.quantity = 0
            for invalid in [request, {"quantity": "1"}, ["--quantity", "1"], {}]:
                assert (await command.invoke(session.scope, invalid)).exit_code == 2
    finally:
        await box.close()


@pytest.mark.asyncio
async def test_untyped_commands_are_rejected_before_opening_a_session():
    commands = [SimpleNamespace(name="show", handler=print)]
    with pytest.raises(TypeError, match="Command instance"):
        Sandbox.create(commands=commands)
    box = Sandbox.create()
    try:
        with pytest.raises(TypeError, match="Command instance"):
            async with box.spawn(commands=commands):
                pytest.fail("unexpected session")
        assert not box.list()
    finally:
        await box.close()


def test_registration_requires_object_input_and_model_output():
    with pytest.raises(TypeError):
        Command("show", input=RootModel[str], output=Quote, handler=print)
    with pytest.raises(TypeError):
        Command("show", input=Empty, output=str, handler=print)
