"""Travel 开发消融使用的末步收尾契约，保持两臂的模型和总步数一致。"""

from official_memoryarena_math import GatewayChatClient
from product_baseline import fingerprint


FINAL_REQUEST = (
    "The tool budget is exhausted. Give the final answer now in the requested format using the information already "
    "available. Leave unsupported details unspecified."
)


def final_step_contract(max_steps):
    """冻结末步行为，评分器和原生工具交互不变。"""
    return {"step": max_steps, "tools": False, "instruction_sha256": fingerprint(FINAL_REQUEST)}


def final_response_request(request):
    """保留可见工具历史，在预算最后一步交付明确的作答请求。"""
    return {**request, "tools": None, "tool_choice": None,
            "messages": [*request["messages"], {"role": "user", "content": FINAL_REQUEST}]}


class FinalStepTravelGateway(GatewayChatClient):
    """从当前原生循环计算剩余步数，新一位旅客自动从第一步开始。"""

    def __init__(self, *args, final_step, **kwargs):
        super().__init__(*args, **kwargs)
        self.final_step = final_step

    def create(self, **kwargs):
        # 上游每完成一个工具步骤追加一条 assistant 消息，旅行组的记忆由 user 消息注入。
        used = sum(message["role"] == "assistant" for message in kwargs["messages"])
        if used + 1 < self.final_step:
            return super().create(**kwargs)
        if used + 1 != self.final_step or kwargs["tool_choice"] != "auto":
            raise ValueError("Travel final step differs from the recorded agent loop")
        response = super().create(final_response=True, **final_response_request(kwargs))
        if response.choices[0].message.tool_calls:
            raise ValueError("Tool call returned in Travel's final-response-only step")
        return response
