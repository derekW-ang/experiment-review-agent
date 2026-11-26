import pytest

from src.llm_client import DeepSeekRequestClient, OpenAIRequestClient, create_parser_client
from src.request_parser import parse_experiment_description
from tests.fakes import FakeDeepSeekClient
from tests.test_request_parser import complete_payload


def test_deepseek_valid_json_uses_chat_completions_json_output():
    fake = FakeDeepSeekClient(complete_payload(), "valid")
    result = parse_experiment_description("实验描述", client=fake)
    assert result.request.current_rollout_rate == .2
    assert fake.request_kwargs["response_format"] == {"type": "json_object"}
    assert fake.request_kwargs["temperature"] == 0
    assert "JSON Schema" in fake.request_kwargs["messages"][0]["content"]


def test_deepseek_empty_response_is_rejected():
    with pytest.raises(ValueError, match="DeepSeek返回了空内容"):
        parse_experiment_description("实验描述", client=FakeDeepSeekClient(response_kind="empty"))


def test_deepseek_invalid_json_is_rejected():
    with pytest.raises(ValueError, match="DeepSeek模型解析结果格式异常"):
        parse_experiment_description("实验描述", client=FakeDeepSeekClient(response_kind="invalid_json"))


def test_deepseek_api_exception_is_wrapped():
    with pytest.raises(RuntimeError, match="DeepSeek解析失败"):
        parse_experiment_description("实验描述", client=FakeDeepSeekClient(response_kind="api_error"))


def test_factory_selects_real_provider_clients_for_production(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    assert isinstance(create_parser_client(), DeepSeekRequestClient)
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    assert isinstance(create_parser_client(), OpenAIRequestClient)


def test_factory_rejects_unknown_provider():
    with pytest.raises(ValueError, match="只支持openai或deepseek"):
        create_parser_client("unknown")
