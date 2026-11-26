import os

from src.llm_client import get_llm_configuration_error
from src.main import load_environment


def test_dotenv_loads_deepseek_configuration(tmp_path, monkeypatch):
    for name in ("LLM_PROVIDER", "DEEPSEEK_API_KEY", "DEEPSEEK_MODEL", "DEEPSEEK_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_PROVIDER=deepseek\n"
        "DEEPSEEK_API_KEY=secret-from-dotenv\n"
        "DEEPSEEK_MODEL=deepseek-test\n"
        "DEEPSEEK_BASE_URL=https://api.deepseek.com\n",
        encoding="utf-8",
    )
    assert load_environment(env_file) is True
    assert os.getenv("LLM_PROVIDER") == "deepseek"
    assert os.getenv("DEEPSEEK_MODEL") == "deepseek-test"
    assert os.getenv("DEEPSEEK_BASE_URL") == "https://api.deepseek.com"
    assert get_llm_configuration_error() is None


def test_dotenv_does_not_override_injected_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "injected-secret")
    monkeypatch.setenv("DEEPSEEK_MODEL", "injected-model")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://injected.example.com")
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_PROVIDER=openai\n"
        "DEEPSEEK_API_KEY=dotenv-secret\n"
        "DEEPSEEK_MODEL=dotenv-model\n",
        encoding="utf-8",
    )
    load_environment(env_file)
    assert os.getenv("LLM_PROVIDER") == "deepseek"
    assert os.getenv("DEEPSEEK_API_KEY") == "injected-secret"
    assert os.getenv("DEEPSEEK_MODEL") == "injected-model"
    assert os.getenv("DEEPSEEK_BASE_URL") == "https://injected.example.com"


def test_configuration_error_never_contains_key_value(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "must-not-be-displayed")
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    error = get_llm_configuration_error()
    assert error is not None and "DEEPSEEK_MODEL" in error
    assert "must-not-be-displayed" not in error
