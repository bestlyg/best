import asyncio

from best_store import BestStore, StoreConflict


async def main():
    store = await BestStore.open()
    try:
        base = await store.commit("main", await store.head(), {"report.md": "v1"})
        await store.fork("draft", base)
        draft = await store.commit("draft", base, {"report.md": "v2"})
        current = await store.commit("main", base, {"report.md": "review"})
        try:
            await store.merge("main", current, draft)
        except StoreConflict as error:
            print(error.paths)
        merged = await store.merge("main", current, draft, {"report.md": "theirs"})
        print((await store.read(merged, "report.md")).decode())
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
