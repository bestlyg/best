"""使用冻结商品库，在独立 Python 环境运行 MAGE 原生商店。"""

import importlib
import json
from pathlib import Path
import sys


def serve(mage, assets, human_attributes, dataset, address_file):
    """仅监听回环地址，由上层评估进程管理生命周期。"""
    sys.path.insert(0, str(mage / "benchmark/webshop/WebShopEnv"))
    from flask import request
    from pyserini.search.lucene import LuceneSearcher
    from werkzeug.serving import make_server

    store = importlib.import_module("web_agent_site.app")
    engine = importlib.import_module("web_agent_site.engine.engine")
    store.DEFAULT_FILE_PATH = str(assets / "items_shuffle.json")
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
    serve(*(Path(value) for value in sys.argv[1:]))
