"""可配置人群条件目录及确定性类型校验。"""
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "config" / "population_fields.yaml"
SUPPORTED_TYPES = {"number", "integer", "enum", "date", "string"}
SUPPORTED_HANDLERS = {
    "historical_success_gmv", "historical_single_success_order_amount",
    "historical_success_order_count", "register_days", "register_date", "historical_pay_tool",
}


@lru_cache(maxsize=1)
def load_population_catalog(path: Path = CATALOG_PATH) -> dict[str, dict[str, Any]]:
    """加载并校验条件目录，配置不得包含可直接执行的SQL。"""
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError("人群条件目录加载失败，请检查config/population_fields.yaml。") from exc
    fields = payload.get("fields")
    if not isinstance(fields, dict) or not fields:
        raise RuntimeError("人群条件目录不能为空。")
    for name, spec in fields.items():
        if not isinstance(spec, dict) or spec.get("value_type") not in SUPPORTED_TYPES:
            raise RuntimeError(f"人群条件字段{name}的类型配置不合法。")
        if spec.get("sql_handler") not in SUPPORTED_HANDLERS:
            raise RuntimeError(f"人群条件字段{name}缺少安全SQL Handler。")
        if not spec.get("operators") or any(op not in {">", ">=", "<", "<=", "="} for op in spec["operators"]):
            raise RuntimeError(f"人群条件字段{name}的运算符配置不合法。")
        if "sql" in spec or "expression" in spec:
            raise RuntimeError("人群条件目录不得配置原始SQL文本。")
    return fields


def validate_condition(field: str, operator: str, value: Any) -> float | int | str:
    """按目录校验并规范化单条条件值。"""
    catalog = load_population_catalog()
    if field not in catalog:
        raise ValueError(f"当前数据表中不包含“{field}”字段，请确认实验条件。")
    spec = catalog[field]
    if operator not in spec["operators"]:
        raise ValueError(f"{spec['label']}不支持运算符{operator}")
    value_type = spec["value_type"]
    if value_type == "number":
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{spec['label']}必须填写数字") from exc
    if value_type == "integer":
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{spec['label']}必须填写整数") from exc
        if not number.is_integer():
            raise ValueError(f"{spec['label']}必须填写整数")
        return int(number)
    if value_type == "enum":
        normalized = str(value).strip()
        if normalized not in spec.get("options", []):
            raise ValueError(f"{spec['label']}仅支持：{'、'.join(spec.get('options', []))}")
        return normalized
    if value_type == "date":
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except ValueError as exc:
            raise ValueError(f"{spec['label']}必须使用YYYY-MM-DD格式") from exc
    normalized = str(value).strip()
    if not normalized:
        raise ValueError(f"{spec['label']}不能为空")
    return normalized


def catalog_prompt_text() -> str:
    """生成供LLM理解的字段目录，不包含SQL实现。"""
    items = []
    for name, spec in load_population_catalog().items():
        options = f"，可选值：{','.join(spec.get('options', []))}" if spec.get("options") else ""
        items.append(f"{name}（{spec['label']}，类型{spec['value_type']}，运算符{','.join(spec['operators'])}{options}）")
    return "；".join(items)
