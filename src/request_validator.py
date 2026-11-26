"""实验请求校验。"""
from typing import Any

from pydantic import ValidationError

from .models import ExperimentRequest
from .population_catalog import validate_condition

DEMO_START = "2026-07-01"
DEMO_END = "2026-07-31"


def validate_request(data: dict[str, Any]) -> ExperimentRequest:
    """校验请求并返回模型，错误转换为可读中文。"""
    try:
        request = ExperimentRequest.model_validate(data)
    except ValidationError as exc:
        errors = []
        names = {"experiment_start": "开始日期", "experiment_end": "结束日期",
                 "pre_period_days": "历史回溯天数", "population_filters": "人群筛选条件",
                 "treatment_allocation": "实验组比例", "control_allocation": "对照组比例",
                 "current_rollout_rate": "当前放量比例", "total_eligible_users": "全量目标用户数"}
        for item in exc.errors():
            field = names.get(str(item["loc"][0]), str(item["loc"][0]))
            errors.append(f"{field}不合法：{item['msg']}")
        raise ValueError("；".join(errors)) from exc
    if request.experiment_start > request.experiment_end:
        raise ValueError("开始日期不能晚于结束日期")
    if request.experiment_start.isoformat() < DEMO_START or request.experiment_end.isoformat() > DEMO_END:
        raise ValueError("当前演示数据库仅覆盖2026年7月1日至7月31日，请调整实验时间。")
    if request.pre_period_days > 90:
        raise ValueError("当前演示数据库仅提供实验开始前90天的历史数据。")
    if abs(request.treatment_allocation + request.control_allocation - 1.0) > 1e-9:
        raise ValueError("实验组比例与对照组比例之和必须等于1")
    if not request.treatment_description.strip():
        raise ValueError("实验组策略不能为空")
    if not request.control_description.strip():
        raise ValueError("对照组策略不能为空")
    for condition in request.population_filters:
        condition.value = validate_condition(condition.field, condition.operator, condition.value)
    return request
