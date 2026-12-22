"""Validate a price lookup on the host and return only the public total."""

import asyncio
import json

from best_sandbox import Command, Sandbox, SessionScope
from pydantic import BaseModel, ConfigDict, Field


class Order(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    quantity: int = Field(ge=1, le=10)


class Quote(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    total: int = Field(ge=0)


async def quote(scope: SessionScope, order: Order) -> Quote:
    return Quote(total=order.quantity * 21)


async def main():
    command = Command("quote", input=Order, output=Quote, handler=quote)
    box = Sandbox.create(commands=[command])
    try:
        async with box.spawn() as session:
            result = await session.bash("quote --quantity 2")
            if result.exit_code:
                raise RuntimeError(result.stderr)
            print(json.loads(result.stdout)["total"])
            invalid = await session.bash("quote --quantity 0")
            print(invalid.exit_code)
    finally:
        await box.close()


asyncio.run(main())
