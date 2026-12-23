import asyncio

from best_memory import AccessContext, BestMemory, Source, SourceRef, SpaceRef


async def main():
    space = SpaceRef("demo", "notes")
    access = AccessContext("demo", "alice", {space}, {space})
    source = Source(SourceRef(space, "inline", "message", "1"), {}, "alice", None, "Project aurora")
    async with BestMemory(environ={}) as app:
        await app.engine.observe(access, space, [source])
        for evidence in await app.engine.recall(access, "aurora", 256):
            print(evidence.text)


if __name__ == "__main__":
    asyncio.run(main())
