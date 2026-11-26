"""测试专用实验请求，不参与产品运行。"""

SAMPLE_REQUEST = {
    "experiment_start": "2026-07-01",
    "experiment_end": "2026-07-07",
    "pre_period_days": 30,
    "population_filters": [
        {"field": "historical_success_gmv", "operator": ">", "value": 500}
    ],
    "treatment_allocation": 0.5,
    "control_allocation": 0.5,
    "treatment_description": "小金库支付楼层排序置顶",
    "control_description": "保持原状",
    "current_rollout_rate": 0.2,
    "total_eligible_users": 5000,
}
