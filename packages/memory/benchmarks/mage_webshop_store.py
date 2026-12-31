"""使用冻结商品库，在独立 Python 环境运行 MAGE 原生商店。"""

import importlib
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace


_JSON_SPACE = re.compile(r"[ \t\r\n]*")
_CATALOG_BATCH_PRODUCTS = 4096


def load_product_catalog(stream, *, chunk_size=1024 * 1024, clean_products=None):
    """Decode the ordered catalog using the stdlib without retaining its full JSON text."""
    buffer = ""
    cursor = 0
    keys = {}

    def share_keys(pairs):
        # json.load shares keys within a document. Keep sharing them across decoded rows.
        return {keys.setdefault(key, key): value for key, value in pairs}

    decoder = json.JSONDecoder(object_pairs_hook=share_keys)

    def next_token():
        nonlocal buffer, cursor
        while True:
            cursor = _JSON_SPACE.match(buffer, cursor).end()
            if cursor < len(buffer):
                return buffer[cursor]
            buffer = stream.read(chunk_size)
            cursor = 0
            if not buffer:
                return ""

    if next_token() != "[":
        raise ValueError("Expected an array of Shopping products")
    cursor += 1
    products = []
    batch_start = 0
    token = next_token()
    if token != "]":
        while True:
            if token != "{":
                raise ValueError("Expected a Shopping product object")
            while True:
                try:
                    product, cursor = decoder.raw_decode(buffer, cursor)
                    break
                except json.JSONDecodeError:
                    unread = buffer[cursor:]
                    more = stream.read(max(chunk_size, len(unread)))
                    if not more:
                        raise
                    buffer = unread + more
                    cursor = 0
            products.append(product)
            if clean_products is not None and len(products) - batch_start == _CATALOG_BATCH_PRODUCTS:
                products[batch_start:] = clean_products(products[batch_start:])
                batch_start = len(products)
            token = next_token()
            if token != ",":
                break
            cursor += 1
            token = next_token()
    if token != "]":
        raise ValueError("Expected the end of the Shopping catalog")
    cursor += 1
    if next_token():
        raise ValueError("Unexpected data after the Shopping catalog")
    if clean_products is not None and batch_start < len(products):
        products[batch_start:] = clean_products(products[batch_start:])
    return products


def configure_catalog(engine, path, stream_catalog, *, preclean_catalog=False):
    if stream_catalog or preclean_catalog:
        clean_products = engine.clean_product_keys if preclean_catalog else None
        # Only switch the product file. Attribute files and Lucene documents use native JSON.
        def load(stream):
            if stream.name == str(path):
                return load_product_catalog(stream, clean_products=clean_products)
            return json.load(stream)

        engine.json = SimpleNamespace(load=load, loads=json.loads)


def serve(mage, assets, human_attributes, dataset, address_file, *, stream_catalog=False, preclean_catalog=False):
    """仅监听回环地址，由上层评估进程管理生命周期。"""
    sys.path.insert(0, str(mage / "benchmark/webshop/WebShopEnv"))
    from flask import request
    from pyserini.search.lucene import LuceneSearcher
    from werkzeug.serving import make_server

    store = importlib.import_module("web_agent_site.app")
    engine = importlib.import_module("web_agent_site.engine.engine")
    catalog = assets / "items_shuffle.json"
    store.DEFAULT_FILE_PATH = str(catalog)
    configure_catalog(engine, catalog, stream_catalog, preclean_catalog=preclean_catalog)
    store.BUNDLE_GOAL_PATH = str(dataset)
    engine.DEFAULT_ATTR_PATH = str(assets / "items_ins_v2.json")
    engine.HUMAN_ATTR_PATH = str(human_attributes)
    receipts = address_file.with_name("checkout-prices.jsonl")
    receipts.touch(mode=0o600, exist_ok=False)

    @store.app.after_request
    def record_checkout(response):
        if request.endpoint == "done" and response.status_code == 200:
            fields = request.view_args
            asin = fields["asin"]
            row = {"session": fields["session_id"], "asin": asin, "price": store.product_prices[asin]}
            with receipts.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(row) + "\n")
        return response

    def open_index(num_products=None):
        if num_products is not None:
            raise ValueError("Expected the complete Shopping index")
        return LuceneSearcher(str(assets / "search_engine/indexes-full"))

    store.init_search_engine = open_index
    with make_server("127.0.0.1", 0, store.app) as server:
        temporary = address_file.with_suffix(".tmp")
        temporary.write_text(json.dumps({"port": server.server_port}) + "\n")
        temporary.replace(address_file)
        server.serve_forever()


if __name__ == "__main__":
    arguments = sys.argv[1:]
    stream_catalog = arguments[-1:] == ["--stream-product-catalog"]
    preclean_catalog = arguments[-1:] == ["--preclean-product-catalog"]
    if stream_catalog or preclean_catalog:
        arguments = arguments[:-1]
    serve(*(Path(value) for value in arguments), stream_catalog=stream_catalog, preclean_catalog=preclean_catalog)
