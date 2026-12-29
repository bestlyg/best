import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { BestStore, S3Blobs } from "best-store";
const require = createRequire(import.meta.url);
const { Client } = require("pg");
const { S3 } = require("@aws-sdk/client-s3");
const [endpoint, schema, base] = process.argv.slice(2);
assert.match(schema, /^store_[0-9a-f]{32}$/);
assert.match(endpoint, /^http:\/\/127\.0\.0\.1:\d+$/);
const client = new S3({
  region: "us-east-1",
  endpoint,
  forcePathStyle: true,
  credentials: { accessKeyId: "mock", secretAccessKey: "mock" },
});
const postgres = new Client();
await postgres.connect();
try {
  await postgres.query("SET search_path TO " + schema);
  const s = await BestStore.open({
    postgres,
    blobs: new S3Blobs(client, "store-test"),
  });
  try {
    assert.equal(await s.head(), base);
    assert.equal((await s.read(base, "a")).toString(), "from python");
    await s.fork("tmp", base);
    const junk = await s.commit("tmp", base, { junk: "remove me" });
    await s.deleteBranch("tmp", junk);
    assert.equal(await s.gc(), 4);
    await s.commit("main", base, { b: "from node" });
  } finally {
    await s.close();
  }
} finally {
  client.destroy();
  await postgres.end();
}
