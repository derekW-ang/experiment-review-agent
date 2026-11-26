import pytest
from src.database import execute_query
from src.sql_builder import build_sql
from src.sql_validator import validate_sql


def test_sql_has_required_conditions(exp_request):
    sql, params = build_sql(exp_request)
    assert ":experiment_id" not in sql and ":experiment_start" in sql and ":experiment_end_exclusive" in sql
    assert params["experiment_end_exclusive"] == "2026-07-08 00:00:00"
    assert params["treatment_threshold"] == 5000
    assert "experiment_population" in sql
    validate_sql(sql, params)


def test_non_select_rejected():
    with pytest.raises(ValueError, match="只允许"):
        validate_sql("DELETE FROM trade_order WHERE create_time BETWEEN :experiment_start AND :experiment_end_exclusive", {"experiment_start":"x", "experiment_end_exclusive":"x", "pre_start":"x", "treatment_threshold":5000})


def test_zero_order_users_preserved(db_path, exp_request):
    sql, params = build_sql(exp_request)
    frame = execute_query(db_path, sql, params)
    assert frame["order_id"].isna().any()


def test_missing_database_reports_clear_error(tmp_path, exp_request):
    sql, params = build_sql(exp_request)
    with pytest.raises(RuntimeError, match="数据库文件不存在"):
        execute_query(tmp_path / "missing.db", sql, params)
