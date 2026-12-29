import { BestStore, StoreConflict } from "best-store";
const store = await BestStore.open();
try {
  const base = await store.commit("main", await store.head(), {
    "report.md": "v1",
  });
  await store.fork("draft", base);
  const draft = await store.commit("draft", base, { "report.md": "v2" });
  const current = await store.commit("main", base, { "report.md": "review" });
  try {
    await store.merge("main", current, draft);
  } catch (error) {
    if (!(error instanceof StoreConflict)) throw error;
    console.log(error.paths);
  }
  const merged = await store.merge("main", current, draft, {
    "report.md": "theirs",
  });
  console.log((await store.read(merged, "report.md")).toString());
} finally {
  await store.close();
}
