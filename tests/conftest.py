from pathlib import Path
import socket
import pytest

from src.simulated_data_generator import generate_demo_database
from src import llm_client
from src.request_validator import validate_request
from tests.sample_data import SAMPLE_REQUEST


@pytest.fixture(autouse=True)
def block_real_deepseek_network(monkeypatch):
    """全测试套件禁止解析DeepSeek公网域名，并清除可能存在的真实密钥。"""
    original_getaddrinfo = socket.getaddrinfo
    original_sdk_factory = llm_client._create_openai_sdk_client

    def guarded_getaddrinfo(host, *args, **kwargs):
        if str(host).lower() == "api.deepseek.com":
            raise AssertionError("pytest禁止访问api.deepseek.com，请注入FakeDeepSeekClient")
        return original_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)

    def guarded_sdk_factory(api_key, timeout, base_url=None):
        if base_url and "deepseek.com" in base_url.lower():
            raise AssertionError("pytest禁止创建真实DeepSeek SDK客户端，请注入FakeDeepSeekClient")
        return original_sdk_factory(api_key=api_key, timeout=timeout, base_url=base_url)

    monkeypatch.setattr(llm_client, "_create_openai_sdk_client", guarded_sdk_factory)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)


@pytest.fixture
def exp_request():
    return validate_request(SAMPLE_REQUEST.copy())


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "demo.db"
    generate_demo_database(path, user_count=200)
    return path
