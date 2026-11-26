from pathlib import Path

import pytest

from src.models import ExperimentRequest
from src.population_catalog import load_population_catalog, validate_condition
from src.request_parser import normalize_parse_result
from src.models import ExperimentParseResult
from src.web_app import add_condition_action, delete_condition_action
from tests.sample_data import SAMPLE_REQUEST


def test_catalog_supports_number_date_and_enum_types():
    assert validate_condition("historical_success_gmv", ">", "500") == 500.0
    assert validate_condition("register_days", ">=", "30") == 30
    assert validate_condition("register_date", ">=", "2026-01-01") == "2026-01-01"
    assert validate_condition("historical_pay_tool", "=", "xjk") == "xjk"


def test_unknown_field_has_clear_error():
    with pytest.raises(ValueError, match="当前数据表中不包含“city”字段"):
        validate_condition("city", "=", "北京")


def test_catalog_rejects_raw_sql(tmp_path: Path):
    path = tmp_path / "fields.yaml"
    path.write_text("""fields:\n  unsafe:\n    label: 不安全\n    value_type: string\n    operators: ['=']\n    sql_handler: register_date\n    sql: DROP TABLE trade_order\n""", encoding="utf-8")
    with pytest.raises(RuntimeError, match="不得配置原始SQL"):
        load_population_catalog(path)


def test_unsupported_model_condition_blocks_confirmation():
    result = ExperimentParseResult.model_validate({
        "request": {**SAMPLE_REQUEST, "population_filters": []},
        "unsupported_conditions": ["城市"],
    })
    normalized = normalize_parse_result("仅限城市用户", result)
    assert any("该人群条件“城市”暂时无法映射" in error for error in normalized.validation_errors)


def test_condition_editor_adds_and_deletes_typed_condition():
    added_result = add_condition_action([], "historical_pay_tool", "=", None, "", "xjk", "")
    added = added_result[0]
    assert added == [{"field": "historical_pay_tool", "operator": "=", "value": "xjk"}]
    assert "历史使用支付工具" in added_result[4]
    deleted_result = delete_condition_action(added, True, False, False)
    assert deleted_result[0] == []


def test_experiment_request_has_no_experiment_id():
    assert "experiment_id" not in ExperimentRequest.model_fields
    with pytest.raises(Exception):
        ExperimentRequest.model_validate({**SAMPLE_REQUEST, "experiment_id": "legacy-id"})
