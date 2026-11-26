"""可配置的多供应商结构化实验请求解析客户端。"""
import json
import logging
import os
from typing import Any, Protocol

from pydantic import ValidationError

from .models import ExperimentParseResult
from .prompts import get_system_prompt

logger = logging.getLogger(__name__)


class StructuredParserClient(Protocol):
    """自然语言结构化解析客户端统一协议。"""

    def parse(self, text: str) -> ExperimentParseResult:
        """解析自然语言并返回严格结构化结果。"""


class OpenAIRequestClient:
    """使用OpenAI Responses API和Pydantic结构化输出。"""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 timeout: float = 30.0, sdk_client: Any | None = None) -> None:
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("OPENAI_MODEL")
        self.timeout = timeout
        self.sdk_client = sdk_client

    def parse(self, text: str) -> ExperimentParseResult:
        """单次调用OpenAI；不重试、不记录密钥和完整system Prompt。"""
        if not self.api_key and self.sdk_client is None:
            raise ValueError("未检测到OPENAI_API_KEY，请配置环境变量后重新解析。")
        if not self.model:
            raise ValueError("未检测到OPENAI_MODEL，请配置环境变量后重新解析。")
        try:
            logger.info("LLM结构化解析开始 provider=openai model=%s", self.model)
            client = self.sdk_client or _create_openai_sdk_client(
                api_key=self.api_key, timeout=self.timeout
            )
            response = client.responses.parse(
                model=self.model,
                input=[{"role": "system", "content": get_system_prompt()},
                       {"role": "user", "content": text}],
                text_format=ExperimentParseResult,
            )
            parsed = response.output_parsed
            if parsed is None:
                raise ValueError("OpenAI模型解析结果格式异常。")
            logger.info("OpenAI原始结构化结果=%s", json.dumps(
                parsed.model_dump(mode="json") if hasattr(parsed, "model_dump") else parsed,
                ensure_ascii=False, default=str))
            validated = ExperimentParseResult.model_validate(parsed)
            logger.info("OpenAI Pydantic校验结果=%s", validated.model_dump_json())
            return validated
        except ValidationError as exc:
            raise ValueError("OpenAI模型解析结果格式异常。") from exc
        except ValueError:
            raise
        except Exception as exc:
            raise RuntimeError("OpenAI解析失败，请检查网络、模型和API配置后重试。") from exc


class DeepSeekRequestClient:
    """使用DeepSeek OpenAI兼容Chat Completions JSON Output。"""

    def __init__(self, api_key: str | None = None, model: str | None = None,
                 base_url: str | None = None, timeout: float = 30.0,
                 max_tokens: int = 4096, sdk_client: Any | None = None) -> None:
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        self.model = model or os.getenv("DEEPSEEK_MODEL")
        self.base_url = base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.sdk_client = sdk_client

    def parse(self, text: str) -> ExperimentParseResult:
        """调用DeepSeek JSON Output，并在本地执行严格Pydantic校验。"""
        if not self.api_key and self.sdk_client is None:
            raise ValueError("未检测到DEEPSEEK_API_KEY，请配置环境变量后重新解析。")
        if not self.model:
            raise ValueError("未检测到DEEPSEEK_MODEL，请配置环境变量后重新解析。")
        schema = json.dumps(ExperimentParseResult.model_json_schema(), ensure_ascii=False)
        deepseek_prompt = (
            f"{get_system_prompt()}\n"
            "必须只输出一个合法JSON对象，并严格满足下面的JSON Schema；不得使用Markdown代码块：\n"
            f"{schema}"
        )
        try:
            logger.info("LLM结构化解析开始 provider=deepseek model=%s", self.model)
            client = self.sdk_client or _create_openai_sdk_client(
                api_key=self.api_key, timeout=self.timeout, base_url=self.base_url
            )
            response = client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": deepseek_prompt},
                          {"role": "user", "content": text}],
                response_format={"type": "json_object"},
                temperature=0,
                max_tokens=self.max_tokens,
            )
            choice = response.choices[0]
            if getattr(choice, "finish_reason", None) == "length":
                raise ValueError("DeepSeek返回内容被截断，请调整模型输出长度后重试。")
            content = choice.message.content
            if not content:
                raise ValueError("DeepSeek返回了空内容，请重试。")
            raw_payload = json.loads(content)
            logger.info("DeepSeek原始结构化JSON=%s", json.dumps(raw_payload, ensure_ascii=False))
            validated = ExperimentParseResult.model_validate(raw_payload)
            logger.info("DeepSeek Pydantic校验结果=%s", validated.model_dump_json())
            return validated
        except (json.JSONDecodeError, ValidationError) as exc:
            raise ValueError("DeepSeek模型解析结果格式异常。") from exc
        except ValueError:
            raise
        except Exception as exc:
            raise RuntimeError("DeepSeek解析失败，请检查网络、模型和API配置后重试。") from exc


def create_parser_client(provider: str | None = None) -> StructuredParserClient:
    """根据LLM_PROVIDER创建解析客户端，默认保持OpenAI兼容。"""
    selected = get_llm_provider(provider)
    if selected == "openai":
        return OpenAIRequestClient()
    if selected == "deepseek":
        return DeepSeekRequestClient()
    raise ValueError("LLM_PROVIDER只支持openai或deepseek。")


def get_llm_provider(provider: str | None = None) -> str:
    """读取并标准化供应商名称，供工厂和运行元数据复用。"""
    return (provider or os.getenv("LLM_PROVIDER", "openai")).strip().lower()


def get_llm_configuration_error(provider: str | None = None) -> str | None:
    """检查当前供应商必要配置，仅返回变量名，绝不返回密钥内容。"""
    selected = get_llm_provider(provider)
    if selected == "openai":
        missing = [name for name in ("OPENAI_API_KEY", "OPENAI_MODEL") if not os.getenv(name)]
    elif selected == "deepseek":
        missing = [name for name in ("DEEPSEEK_API_KEY", "DEEPSEEK_MODEL") if not os.getenv(name)]
    else:
        return "LLM_PROVIDER只支持openai或deepseek，请检查.env配置。"
    if missing:
        return f"缺少必要配置：{', '.join(missing)}。请在项目根目录.env中配置后重新启动。"
    return None


def _create_openai_sdk_client(api_key: str | None, timeout: float,
                              base_url: str | None = None) -> Any:
    """延迟创建OpenAI SDK客户端，供两种兼容接口复用。"""
    from openai import OpenAI

    kwargs: dict[str, Any] = {"api_key": api_key, "timeout": timeout, "max_retries": 0}
    if base_url:
        kwargs["base_url"] = base_url
    return OpenAI(**kwargs)
