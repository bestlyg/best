"""将固定 Counterparts 写入桥接的回环请求交给已授权的 Qwen 网关。"""

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

from generation_gate import GenerationGate
from local_evaluation import write_json
from product_baseline import fingerprint


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def serve(args):
    plan = json.loads(args.scoring_plan.read_bytes())
    endpoint = os.environ["MODEL_ENDPOINT"]
    key = os.environ["BEST_MEMORY_API_KEY"]
    token = os.environ["COUNTERPARTS_LOOPBACK_TOKEN"]
    gate = GenerationGate(args.generation_gate)
    if (not token or token == key or fingerprint(endpoint) != plan["expected_endpoint_sha256"]
            or gate.identity != plan["generation_gate_sha256"] or not (gate.directory / "limit").is_file()):
        raise ValueError("Counterparts requires the frozen gateway, initialized gate and a separate loopback token")
    gate.metrics = args.output / "generation.jsonl"
    url = endpoint.rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions"
    audit = args.output / "writer.jsonl"
    opener = build_opener(NoRedirect)
    model = plan["model"]

    class Bridge(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_POST(self):
            if self.path != "/v1/messages" or self.headers.get("Authorization") != f"Bearer {token}":
                self.send_error(403)
                return
            row = {"role": "background_writer"}
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size <= 1_000_000:
                    raise ValueError("Invalid Counterparts writer request size")
                native = json.loads(self.rfile.read(size))
                messages = native["messages"]
                if (native["model"] != model or native["max_tokens"] != 16_000
                        or native["thinking"] != {"type": "disabled"} or not isinstance(native["system"], str)
                        or len(messages) != 1 or messages[0]["role"] != "user"
                        or not isinstance(messages[0]["content"], str)):
                    raise ValueError("Counterparts writer request changed")
                mapped = {"model": model, "messages": [{"role": "system", "content": native["system"]}, *messages],
                          "max_tokens": 16_000, "temperature": 0, "top_p": 1,
                          "chat_template_kwargs": {"enable_thinking": False}}
                row.update(model=model, native_request_sha256=fingerprint(native),
                           gateway_request_sha256=fingerprint(mapped))
                request = Request(url, json.dumps(mapped).encode(),
                                  {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
                with gate.request():
                    with opener.open(request, timeout=120) as stream:
                        result = json.load(stream)
                    choice = result["choices"][0]
                    content = choice["message"]["content"]
                    finish = {"stop": "end_turn", "length": "max_tokens"}[choice["finish_reason"]]
                    if result["model"] != model or not isinstance(content, str) or not content.strip():
                        raise ValueError("Counterparts writer response model or text was not verified")
                    usage = {"input_tokens": result["usage"]["prompt_tokens"],
                             "output_tokens": result["usage"]["completion_tokens"]}
                row.update(returned_model=result["model"], text_sha256=fingerprint(content),
                           usage=usage, finish_reason=choice["finish_reason"])
                body = json.dumps({"id": result["id"], "type": "message", "role": "assistant", "model": model,
                                   "stop_reason": finish, "stop_sequence": None, "usage": usage,
                                   "content": [{"type": "text", "text": content}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (KeyError, TypeError, ValueError, OSError) as error:
                row.update(error=type(error).__name__)
                self.send_error(400, "Counterparts writer exchange was not completed")
            finally:
                with audit.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(row) + "\n")

    args.output.mkdir(mode=0o700)
    with HTTPServer(("127.0.0.1", 0), Bridge) as server:
        write_json(args.output / "route.json", {"base_url": f"http://127.0.0.1:{server.server_port}"})
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("scoring-plan", "generation-gate", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    serve(parser.parse_args())
