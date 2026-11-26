"""固定通用模拟数据库和动态分组SQL的验收测试。"""
from pathlib import Path
import sqlite3

import pandas as pd

from src.database import execute_query
from src.request_validator import validate_request
from src.simulated_data_generator import generate_demo_database
from src.sql_builder import build_sql
from tests.sample_data import SAMPLE_REQUEST


def _snapshot(path: Path) -> tuple[list[tuple], list[tuple], list[tuple]]:
    with sqlite3.connect(path) as conn:
        buckets = conn.execute("SELECT uid, random_bucket FROM experiment_population ORDER BY uid").fetchall()
        users = conn.execute("SELECT * FROM user_info ORDER BY uid").fetchall()
        orders = conn.execute("SELECT * FROM trade_order ORDER BY order_id").fetchall()
    return buckets, users, orders


def _request(**updates):
    data = SAMPLE_REQUEST.copy()
    data.update(updates)
    return validate_request(data)


def test_fixed_seed_is_fully_reproducible(tmp_path):
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    generate_demo_database(first, user_count=300)
    generate_demo_database(second, user_count=300)
    assert _snapshot(first) == _snapshot(second)


def test_data_ranges_tools_statuses_amounts_and_zero_users(tmp_path):
    path = tmp_path / "coverage.db"
    generate_demo_database(path, user_count=1200)
    with sqlite3.connect(path) as conn:
        frame = pd.read_sql_query("SELECT * FROM trade_order", conn)
        buckets = pd.read_sql_query("SELECT * FROM experiment_population", conn)
        zero_july = conn.execute("""SELECT COUNT(*) FROM experiment_population p WHERE NOT EXISTS (
            SELECT 1 FROM trade_order o WHERE o.uid=p.uid AND o.create_time >= '2026-07-01' AND o.create_time < '2026-08-01')""").fetchone()[0]
    dates = pd.to_datetime(frame["create_time"])
    history = frame[dates < "2026-07-01"]
    july = frame[dates >= "2026-07-01"]
    assert dates.min() < pd.Timestamp("2026-04-03") and dates.max() >= pd.Timestamp("2026-07-31")
    assert set(pd.to_datetime(july["create_time"]).dt.day) == set(range(1, 32))
    assert (pd.to_datetime(history["create_time"]).max() - pd.to_datetime(history["create_time"]).min()).days >= 88
    assert set(history["pay_tool"]) == set(july["pay_tool"]) == {"bt", "kj", "xjk", "xxhf", "wx"}
    assert set(history["pay_status"]) == set(july["pay_status"]) == {"SUCCESS", "FAILED"}
    assert zero_july > 0
    assert (history["order_amount"] > 500).sum() > 0
    assert (history["order_amount"] > 1000).sum() > 0
    assert (history["order_amount"] > 2000).sum() > 0
    assert buckets["random_bucket"].between(0, 9999).all()


def test_dynamic_allocation_and_strategy_metadata(db_path):
    common_filter = [{"field": "historical_success_gmv", "operator": ">=", "value": 0}]
    half = _request(population_filters=common_filter)
    sql, params = build_sql(half)
    frame = execute_query(db_path, sql, params)
    users = frame[["uid", "group_name"]].drop_duplicates()
    assert 0.40 < (users["group_name"] == "treatment").mean() < 0.60
    assert "experiment_id" not in sql and "experiment_id" not in frame.columns

    thirty = _request(population_filters=common_filter, treatment_allocation=.3, control_allocation=.7)
    sql_30, params_30 = build_sql(thirty)
    frame_30 = execute_query(db_path, sql_30, params_30)
    users_30 = frame_30[["uid", "group_name"]].drop_duplicates()
    assert 0.20 < (users_30["group_name"] == "treatment").mean() < 0.40
    repeated = execute_query(db_path, sql_30, params_30)[["uid", "group_name"]].drop_duplicates()
    pd.testing.assert_frame_equal(users_30.reset_index(drop=True), repeated.reset_index(drop=True))

    other_strategy = _request(population_filters=common_filter, treatment_description="另一段策略说明")
    strategy_sql, strategy_params = build_sql(other_strategy)
    assert sql == strategy_sql
    comparable = execute_query(db_path, strategy_sql, strategy_params)
    pd.testing.assert_frame_equal(frame, comparable)


def test_historical_pay_tool_filter(db_path):
    request = _request(population_filters=[{"field": "historical_pay_tool", "operator": "=", "value": "xjk"}])
    sql, params = build_sql(request)
    assert "hp.pay_tool = :filter_0" in sql
    assert not execute_query(db_path, sql, params).empty
