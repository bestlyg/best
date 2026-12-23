"""覆盖纯文本与结构化生成遇到输出长度上限时的调用契约。"""

import json
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from best_memory.openai_model import OpenAIModel, TruncatedJSONError, TruncatedTextError


def response(text, reason):
    """构造适配器依赖的最小服务响应。"""
    choice = SimpleNamespace(message=SimpleNamespace(content=text), finish_reason=reason)
    return SimpleNamespace(model="configured", choices=[choice])


class OpenAIModelTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(find_spec("openai"), "Requires the evaluation extra")
    async def test_temporary_sdk_failure_keeps_the_original_exception_at_the_model_port(self):
        from httpx import Request, Response
        from openai import APIStatusError, APITimeoutError

        request = Request("POST", "https://gateway.example.test/v1/chat/completions")
        timeout = APITimeoutError(request=request)
        unavailable = APIStatusError("Busy", response=Response(503, request=request), body=None)
        auth = APIStatusError("Invalid account", response=Response(401, request=request), body=None)
        create = AsyncMock(side_effect=timeout)
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        model = OpenAIModel(client, "configured")

        self.assertTrue(model.is_temporarily_unavailable(timeout))
        self.assertTrue(model.is_temporarily_unavailable(unavailable))
        self.assertFalse(model.is_temporarily_unavailable(auth))
        with self.assertRaises(APITimeoutError) as failure:
            await model.complete_json("system", "data", schema={"type": "object"})
        self.assertIs(failure.exception, timeout)

    async def test_structured_timeout_does_not_cap_long_text(self):
        create = AsyncMock(return_value=response("{}", "stop"))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        model = OpenAIModel(client, "configured", structured_timeout=90)
        await model.complete_json("system", "data", schema={"type": "object"})
        await model.complete("system", "data")
        structured, text = create.await_args_list
        self.assertEqual(structured.kwargs["timeout"], 90)
        self.assertNotIn("timeout", text.kwargs)

    async def test_text_reissues_the_same_request_and_uses_the_complete_response(self):
        for clipped in ("Incomplete text", ""):
            with self.subTest(clipped=clipped):
                create = AsyncMock(side_effect=[response(clipped, "length"), response("Full text.", "stop")])
                client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
                model = OpenAIModel(client, "configured", max_tokens=32, text_retry_max_tokens=128)

                self.assertEqual(await model.complete("system", "data"), "Full text.")
                first, second = (dict(invocation.kwargs) for invocation in create.await_args_list)
                self.assertEqual((first.pop("max_tokens"), second.pop("max_tokens")), (32, 128))
                self.assertEqual(first, second)

    async def test_text_reports_truncation_at_the_last_allowed_attempt(self):
        for retry in (None, 128):
            with self.subTest(retry=retry):
                create = AsyncMock(return_value=response("Incomplete text", "length"))
                client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
                model = OpenAIModel(client, "configured", max_tokens=32, text_retry_max_tokens=retry)

                with self.assertRaises(TruncatedTextError):
                    await model.complete("system", "data")
                self.assertEqual(create.await_count, 1 if retry is None else 2)

    async def test_json_reissues_the_same_request_at_the_configured_retry_limit(self):
        for clipped in ('{"items":', ""):
            with self.subTest(clipped=clipped):
                create = AsyncMock(side_effect=[response(clipped, "length"), response('{"items":[]}', "stop")])
                client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
                model = OpenAIModel(client, "configured", max_tokens=32, json_retry_max_tokens=128)

                self.assertEqual(await model.complete_json("system", "data", schema={"type": "object"}),
                                 {"items": []})

                first, second = (dict(invocation.kwargs) for invocation in create.await_args_list)
                self.assertEqual((first.pop("max_tokens"), second.pop("max_tokens")), (32, 128))
                self.assertEqual(first, second)

    async def test_json_parse_error_after_normal_stop_is_not_retried(self):
        create = AsyncMock(return_value=response("{", "stop"))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        model = OpenAIModel(client, "configured", json_retry_max_tokens=1024)

        with self.assertRaises(json.JSONDecodeError):
            await model.complete_json("system", "data", schema={"type": "object"})

        create.assert_awaited_once()

    async def test_json_keeps_the_default_single_attempt(self):
        create = AsyncMock(return_value=response("{", "length"))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        model = OpenAIModel(client, "configured")

        with self.assertRaises(TruncatedJSONError):
            await model.complete_json("system", "data", schema={"type": "object"})

        create.assert_awaited_once()
