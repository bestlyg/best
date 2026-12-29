"""Opt-in interoperability test with a private PostgreSQL schema and local Moto S3."""

import asyncio
import os
import subprocess
import uuid
from pathlib import Path

import boto3
import psycopg
from best_store import BestStore, S3Blobs
from moto.server import ThreadedMotoServer

ROOT = Path(__file__).resolve().parents[3]


async def check(endpoint):
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name="us-east-1",
        aws_access_key_id="mock",
        aws_secret_access_key="mock",
    )
    client.create_bucket(Bucket="store-test")
    schema = "store_" + uuid.uuid4().hex
    async with await psycopg.AsyncConnection.connect(autocommit=True) as db:
        await db.execute(f"CREATE SCHEMA {schema}")
        try:
            await db.execute(f"SET search_path TO {schema}")
            s = await BestStore.open(postgres=db, blobs=S3Blobs(client, "store-test"))
            dest = await BestStore.open()
            try:
                root = await s.head()
                base = await s.commit("main", root, {"a": "from python"})
                await asyncio.to_thread(
                    subprocess.run,
                    [
                        "node",
                        "packages/store/integration/remote.mjs",
                        endpoint,
                        schema,
                        base,
                    ],
                    check=True,
                    timeout=45,
                    cwd=ROOT,
                )
                changed = await s.head()
                assert await s.read(changed, "b") == b"from node"
                assert await s.sync_to(dest, changed, "main", root) > 0
                assert await dest.read(changed, "a") == b"from python"
                assert await s.gc() == 0
                assert client.list_objects_v2(Bucket="store-test")["KeyCount"] == 2
            finally:
                await s.close()
                await dest.close()
        finally:
            await db.execute(f"DROP SCHEMA {schema} CASCADE")
            client.close()


if __name__ == "__main__":
    if not os.environ.get("PGDATABASE") or not os.environ.get("PGHOST"):
        raise SystemExit(
            "Select an isolated PostgreSQL test database using PGDATABASE and PGHOST"
        )
    server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
    server.start()
    try:
        host, port = server.get_host_and_port()
        asyncio.run(check(f"http://{host}:{port}"))
        print("PostgreSQL + Moto S3 round trip passed")
    finally:
        server.stop()
