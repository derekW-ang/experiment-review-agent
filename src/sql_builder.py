"""基于固定模拟数据库的确定性、参数化 SQL 生成器。"""
from datetime import datetime, time, timedelta
from typing import Any

from .models import ExperimentRequest
from .population_catalog import load_population_catalog

FIELD_EXPRESSIONS = {
    "historical_success_gmv": "COALESCE(h.hist_amount, 0)",
    "historical_success_order_count": "COALESCE(h.hist_count, 0)",
    "register_days": "CAST(julianday(:experiment_start) - julianday(u.register_time) AS INTEGER)",
    "register_date": "date(u.register_time)",
}


def build_sql(request: ExperimentRequest) -> tuple[str, dict[str, Any]]:
    """动态筛选固定用户池、按稳定随机桶划组，并保留实验期零订单用户。"""
    start = datetime.combine(request.experiment_start, time.min)
    end_exclusive = datetime.combine(request.experiment_end + timedelta(days=1), time.min)
    params: dict[str, Any] = {
        "experiment_start": start.isoformat(sep=" "),
        "experiment_end_exclusive": end_exclusive.isoformat(sep=" "),
        "pre_start": (start - timedelta(days=request.pre_period_days)).isoformat(sep=" "),
        "treatment_threshold": round(request.treatment_allocation * 10000),
    }
    clauses: list[str] = []
    for index, condition in enumerate(request.population_filters):
        key = f"filter_{index}"
        params[key] = condition.value
        handler = load_population_catalog()[condition.field]["sql_handler"]
        if handler == "historical_pay_tool":
            clauses.append(
                "EXISTS (SELECT 1 FROM trade_order hp WHERE hp.uid = p.uid "
                "AND hp.create_time >= :pre_start AND hp.create_time < :experiment_start "
                f"AND hp.pay_status = 'SUCCESS' AND hp.pay_tool = :{key})"
            )
        elif handler == "historical_single_success_order_amount":
            clauses.append(
                "EXISTS (SELECT 1 FROM trade_order h_order WHERE h_order.uid = p.uid "
                "AND h_order.pay_status = 'SUCCESS' "
                "AND h_order.create_time >= :pre_start AND h_order.create_time < :experiment_start "
                f"AND h_order.order_amount {condition.operator} :{key})"
            )
        else:
            clauses.append(f"{FIELD_EXPRESSIONS[handler]} {condition.operator} :{key}")
    filter_sql = " AND ".join(clauses)
    sql = f"""WITH historical AS (
    SELECT uid,
           SUM(CASE WHEN pay_status = 'SUCCESS' THEN order_amount ELSE 0 END) AS hist_amount,
           SUM(CASE WHEN pay_status = 'SUCCESS' THEN 1 ELSE 0 END) AS hist_count
    FROM trade_order
    WHERE create_time >= :pre_start AND create_time < :experiment_start
    GROUP BY uid
), eligible AS (
    SELECT p.uid,
           CASE WHEN p.random_bucket < :treatment_threshold THEN 'treatment' ELSE 'control' END AS group_name,
           :experiment_start AS exposure_time
    FROM experiment_population p
    JOIN user_info u ON u.uid = p.uid
    LEFT JOIN historical h ON h.uid = p.uid
    WHERE ({filter_sql})
)
SELECT e.uid, e.group_name, e.exposure_time,
       o.order_id, o.order_amount, o.pay_tool, o.pay_status,
       o.pay_succ_time, o.create_time
FROM eligible e
LEFT JOIN trade_order o ON o.uid = e.uid
 AND o.create_time >= :experiment_start
 AND o.create_time < :experiment_end_exclusive
ORDER BY e.group_name, e.uid, o.create_time"""
    return sql, params
