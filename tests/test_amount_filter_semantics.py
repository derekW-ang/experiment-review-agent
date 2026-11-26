import sqlite3

from src.database import execute_query
from src.request_validator import validate_request
from src.sql_builder import build_sql
from tests.sample_data import SAMPLE_REQUEST


def _semantic_db(path):
    with sqlite3.connect(path) as conn:
        conn.executescript("""
        CREATE TABLE user_info(uid TEXT PRIMARY KEY, device_id TEXT, ip TEXT, register_time DATETIME);
        CREATE TABLE experiment_population(uid TEXT PRIMARY KEY, random_bucket INTEGER);
        CREATE TABLE trade_order(order_id TEXT PRIMARY KEY, uid TEXT, order_amount REAL, pay_tool TEXT,
          pay_status TEXT, pay_succ_time DATETIME, create_time DATETIME);
        INSERT INTO user_info VALUES ('two_300','','','2025-01-01'), ('one_600','','','2025-01-01');
        INSERT INTO experiment_population VALUES ('two_300',100), ('one_600',6000);
        INSERT INTO trade_order VALUES
          ('o1','two_300',300,'xjk','SUCCESS','2026-06-10 00:01:00','2026-06-10 00:00:00'),
          ('o2','two_300',300,'xjk','SUCCESS','2026-06-11 00:01:00','2026-06-11 00:00:00'),
          ('o3','one_600',600,'xjk','SUCCESS','2026-06-12 00:01:00','2026-06-12 00:00:00');
        """)


def _uids(path, field):
    data = {**SAMPLE_REQUEST, "population_filters": [{"field": field, "operator": ">", "value": 500}]}
    sql, params = build_sql(validate_request(data))
    return set(execute_query(path, sql, params)["uid"]), sql


def test_cumulative_and_single_order_amount_have_distinct_sql_semantics(tmp_path):
    path = tmp_path / "semantic.db"
    _semantic_db(path)
    cumulative, cumulative_sql = _uids(path, "historical_success_gmv")
    single, single_sql = _uids(path, "historical_single_success_order_amount")
    assert cumulative == {"two_300", "one_600"}
    assert single == {"one_600"}
    assert "SUM(CASE WHEN pay_status = 'SUCCESS'" in cumulative_sql
    assert "EXISTS (SELECT 1 FROM trade_order h_order" in single_sql
