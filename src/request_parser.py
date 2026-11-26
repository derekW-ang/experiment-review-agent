"""自然语言实验需求解析编排。"""
import logging
import re
from typing import Any
from pydantic import ValidationError

from .llm_client import StructuredParserClient, create_parser_client
from .models import ExperimentParseResult, PartialExperimentRequest, PopulationFilter
from .population_catalog import validate_condition

logger = logging.getLogger(__name__)

SAME_ORDER_UNSUPPORTED = "当前版本暂不支持多个条件作用于同一笔历史订单，请改为独立条件或扩展组合订单条件。"
PAY_TOOL_PATTERNS = {
    "xjk": ("小金库",),
    "bt": ("白条",),
    "kj": ("银行卡快捷支付", "快捷支付", "快捷"),
    "xxhf": ("先享后付",),
    "wx": ("微信支付", "微信"),
}

REQUIRED_FIELDS = ["experiment_start", "experiment_end", "pre_period_days",
                   "population_filters", "treatment_allocation", "control_allocation",
                   "treatment_description", "control_description", "current_rollout_rate",
                   "total_eligible_users"]
FIELD_NAMES = {
    "experiment_start": "实验开始日期", "experiment_end": "实验结束日期",
    "pre_period_days": "历史回溯天数", "population_filters": "人群筛选条件",
    "treatment_allocation": "实验组比例", "control_allocation": "对照组比例",
    "treatment_description": "实验组策略", "control_description": "对照组策略",
    "current_rollout_rate": "当前放量比例", "total_eligible_users": "全量目标用户数",
}


def _missing_errors(request: PartialExperimentRequest) -> list[str]:
    """以确定性代码补充缺失字段提示，不补业务值。"""
    data = request.model_dump()
    return [f"请确认{FIELD_NAMES[name]}。" for name in REQUIRED_FIELDS if data.get(name) in (None, "", [])]


def _extract_history_windows(text: str) -> list[int]:
    """提取明确的统一历史回溯窗口表达。"""
    patterns = [r"实验(?:开始)?前\s*(\d+)\s*天", r"回溯(?:期)?\s*(\d+)\s*天",
                r"过去\s*(\d+)\s*天", r"(?:^|[，。；,;\s])\s*(\d+)\s*天内"]
    return sorted({int(value) for pattern in patterns for value in re.findall(pattern, text)})


def _amount_filter_from_text(text: str) -> dict[str, Any] | None:
    """确定性识别语义明确的累计GMV或单笔成功订单金额条件。"""
    operator_pattern = r"(大于等于|不少于|至少为|大于|超过|高于|>=|>)\s*(\d+(?:\.\d+)?)\s*元?"
    single_markers = ("至少有一笔", "单笔成功订单金额", "单笔订单金额", "存在成交订单金额", "存在成功订单金额")
    cumulative_markers = ("历史累计成功订单金额", "历史成功GMV", "回溯期成交金额合计", "成交金额合计")
    field = None
    if any(marker in text for marker in single_markers):
        field = "historical_single_success_order_amount"
    elif any(marker in text for marker in cumulative_markers):
        field = "historical_success_gmv"
    if field is None:
        return None
    match = re.search(operator_pattern, text)
    if not match:
        return None
    operator = ">=" if match.group(1) in {"大于等于", "不少于", "至少为", ">="} else ">"
    return {"field": field, "operator": operator, "value": float(match.group(2))}


def _pay_tool_filter_from_text(text: str) -> dict[str, Any] | None:
    """识别明确的历史支付工具使用表达，不把策略描述误判成人群条件。"""
    population_markers = ("使用过", "用", "交易过", "支付过", "用户", "人群")
    for code, aliases in PAY_TOOL_PATTERNS.items():
        for alias in aliases:
            pattern = rf"(?:使用过|使用|用)?\s*{re.escape(alias)}(?:支付)?(?:交易过|支付过|过)?"
            match = re.search(pattern, text)
            if match and any(marker in text[max(0, match.start() - 12):match.end() + 12]
                             for marker in population_markers):
                return {"field": "historical_pay_tool", "operator": "=", "value": code}
    return None


def _requires_same_order_semantics(text: str) -> bool:
    """识别支付工具与金额被明确限定在同一笔历史订单上的表达。"""
    tool = r"(?:小金库|白条|快捷(?:支付)?|银行卡快捷支付|先享后付|微信(?:支付)?)"
    amount = r"(?:订单)?金额\s*(?:大于等于|不少于|大于|超过|高于|>=|>)\s*\d+"
    return bool(re.search(rf"(?:同一笔|至少(?:有)?一笔)\s*{tool}[^，。；]{{0,16}}{amount}", text))


def _append_condition(filters: list[PopulationFilter], payload: dict[str, Any],
                      warnings: list[str], warning: str) -> None:
    """添加不重复条件；模型与明确文本冲突时保留模型值并提示人工确认。"""
    candidate = PopulationFilter.model_validate(payload)
    exact = any(item.model_dump() == candidate.model_dump() for item in filters)
    if exact:
        return
    same_field = next((item for item in filters if item.field == candidate.field), None)
    if same_field:
        warnings.append(
            f"模型解析的{candidate.field}与原文明确表达不一致，请确认最终条件；未自动覆盖模型结果。"
        )
        return
    if len(filters) >= 3:
        warnings.append("模型结果与原文明确信息合并后超过3条人群条件，请人工确认保留哪些条件。")
        return
    filters.append(candidate)
    warnings.append(warning)


def _condition_is_amount_related(text: str) -> bool:
    return any(word in text for word in ("订单金额", "成功GMV", "成交金额", "至少有一笔", "单笔"))


def normalize_parse_result(raw_text: str, result: ExperimentParseResult) -> ExperimentParseResult:
    """结合原文规范化明确窗口与金额口径，并完成目录和安全校验。"""
    payload = result.model_dump(mode="json")
    serialized = str(payload).upper()
    if any(keyword in serialized for keyword in ("DELETE FROM", "DROP TABLE", "INSERT INTO", "UPDATE TRADE_ORDER", "API KEY:")):
        # 丢弃潜在指令回显，仍保留安全的结构化字段。
        result.unsupported_conditions = [item for item in result.unsupported_conditions
                                         if not any(k in item.upper() for k in ("DELETE", "DROP", "API KEY"))]
        result.parser_warnings.append("已忽略与实验字段提取无关的指令。")
    errors = [error for error in result.validation_errors
              if not ("缺少" in error and any(name in error for name in REQUIRED_FIELDS))]
    warnings = list(result.parser_warnings)
    windows = _extract_history_windows(raw_text)
    if len(windows) == 1:
        if result.request.pre_period_days is None:
            result.request.pre_period_days = windows[0]
            warnings.append("已根据明确文本补全历史回溯天数。")
        elif result.request.pre_period_days != windows[0]:
            errors.append(f"模型解析的历史回溯天数与原文明确的{windows[0]}天不一致，请确认最终使用哪一个。")
    elif len(windows) > 1:
        result.request.pre_period_days = None
        errors.append(f"检测到{'天和'.join(str(value) for value in windows)}天两个历史窗口，当前版本只支持统一历史回溯窗口，请确认最终使用哪一个。")

    same_order = _requires_same_order_semantics(raw_text)
    if same_order:
        result.request.population_filters = [
            item for item in result.request.population_filters
            if item.field not in {"historical_pay_tool", "historical_single_success_order_amount"}
        ]
        result.unsupported_conditions = [
            item for item in result.unsupported_conditions
            if not (_condition_is_amount_related(item)
                    or any(alias in item for aliases in PAY_TOOL_PATTERNS.values() for alias in aliases))
        ]
        result.unsupported_conditions.append(SAME_ORDER_UNSUPPORTED)
    else:
        normalized_pay_tool = _pay_tool_filter_from_text(raw_text)
        normalized_amount = _amount_filter_from_text(raw_text)
        if normalized_pay_tool:
            _append_condition(result.request.population_filters, normalized_pay_tool, warnings,
                              "已根据明确文本补全历史支付工具条件。")
        if normalized_amount:
            _append_condition(result.request.population_filters, normalized_amount, warnings,
                              "已根据明确文本补全历史单笔订单金额条件。")
        if normalized_pay_tool or normalized_amount:
            result.unsupported_conditions = [
                item for item in result.unsupported_conditions
                if not (_condition_is_amount_related(item)
                        or any(alias in item for aliases in PAY_TOOL_PATTERNS.values() for alias in aliases))
            ]

    errors.extend(_missing_errors(result.request))
    for condition in result.request.population_filters:
        try:
            condition.value = validate_condition(condition.field, condition.operator, condition.value)
        except ValueError as exc:
            errors.append(str(exc))
    errors.extend(item if item == SAME_ORDER_UNSUPPORTED
                  else "该人群条件暂时无法映射到现有筛选规则，请确认订单金额是累计金额还是单笔金额。"
                  if _condition_is_amount_related(item)
                  else f"该人群条件“{item}”暂时无法映射到现有筛选规则，请确认实验条件。"
                  for item in result.unsupported_conditions)
    errors.extend(warning for warning in warnings if "不一致" in warning or "超过3条" in warning)
    result.validation_errors = list(dict.fromkeys(errors))
    result.parser_warnings = list(dict.fromkeys(warnings))
    normalized = ExperimentParseResult.model_validate(result.model_dump(mode="json"))
    logger.info("规范化后结果=%s", normalized.model_dump_json())
    logger.info("最终validation_errors=%s", json_safe(normalized.validation_errors))
    logger.info("最终unsupported_conditions=%s", json_safe(normalized.unsupported_conditions))
    return normalized


def json_safe(value: Any) -> str:
    """生成不含密钥或请求头的结构化开发日志文本。"""
    import json
    return json.dumps(value, ensure_ascii=False, default=str)


def parse_experiment_description(text: str,
                                 client: StructuredParserClient | None = None) -> ExperimentParseResult:
    """使用OpenAI结构化输出解析；测试可注入客户端，但生产不提供回退。"""
    if not text or not text.strip():
        raise ValueError("请输入实验描述。")
    parser_client: StructuredParserClient = client or create_parser_client()
    try:
        raw_result = parser_client.parse(text)
        logger.info("解析客户端返回结果=%s", json_safe(
            raw_result.model_dump(mode="json") if hasattr(raw_result, "model_dump") else raw_result))
        result = ExperimentParseResult.model_validate(raw_result)
        logger.info("编排层Pydantic校验结果=%s", result.model_dump_json())
    except ValidationError as exc:
        raise ValueError("模型解析结果格式异常") from exc
    except (ValueError, RuntimeError):
        raise
    except Exception as exc:
        raise RuntimeError("模型解析失败，请检查网络后重试，也可以手动填写结构化实验条件。") from exc
    return normalize_parse_result(text, result)


def merge_user_edits(model_result: ExperimentParseResult, edits: dict[str, Any]) -> dict[str, Any]:
    """合并时页面人工编辑值始终覆盖模型初始解析结果。"""
    base = model_result.request.model_dump(mode="json")
    base.update(edits)
    return base
