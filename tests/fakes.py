"""LLM测试替身：通过依赖注入模拟DeepSeek，不发起网络请求。"""
import json
from types import SimpleNamespace
from typing import Any, Literal

from src.llm_client import DeepSeekRequestClient


class _FakeCompletions:
    def __init__(self, owner: "FakeDeepSeekClient") -> None:
        self.owner = owner

    def create(self, **kwargs: Any) -> Any:
        self.owner.request_kwargs = kwargs
        self.owner.sdk_calls += 1
        if self.owner.response_kind == "api_error":
            raise ConnectionError("simulated DeepSeek API failure")
        content = {
            "valid": json.dumps(self.owner.payload, ensure_ascii=False),
            "empty": "",
            "invalid_json": "{invalid-json",
        }[self.owner.response_kind]
        choice = SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=content))
        return SimpleNamespace(choices=[choice])


class FakeDeepSeekClient:
    """同时充当解析协议客户端和DeepSeek兼容SDK，完整隔离真实网络。"""

    def __init__(self, payload: dict[str, Any] | None = None,
                 response_kind: Literal["valid", "empty", "invalid_json", "api_error"] = "valid") -> None:
        self.payload = payload or {}
        self.response_kind = response_kind
        self.calls = 0
        self.sdk_calls = 0
        self.request_kwargs: dict[str, Any] | None = None
        self.chat = SimpleNamespace(completions=_FakeCompletions(self))

    def parse(self, text: str):
        """通过正式DeepSeek适配器解析伪响应，测试真实JSON/Pydantic处理路径。"""
        self.calls += 1
        adapter = DeepSeekRequestClient(model="deepseek-test", sdk_client=self)
        return adapter.parse(text)
