"""实验请求数据模型。"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class PopulationFilter(BaseModel):
    """历史人群筛选条件。"""

    field: str
    operator: Literal[">", ">=", "<", "<=", "="]
    value: float | str


class ExperimentRequest(BaseModel):
    """结构化实验需求；实验周期由日期自动推导。"""

    model_config = ConfigDict(extra="forbid")
    experiment_start: date
    experiment_end: date
    pre_period_days: int = Field(gt=0)
    population_filters: list[PopulationFilter] = Field(min_length=1, max_length=3)
    treatment_allocation: float = Field(gt=0)
    control_allocation: float = Field(gt=0)
    treatment_description: str
    control_description: str
    current_rollout_rate: float = Field(gt=0, lt=1)
    total_eligible_users: int = Field(gt=0)

    @model_validator(mode="before")
    @classmethod
    def discard_readonly_days(cls, data: object) -> object:
        """接受页面回传但忽略只读实验周期，始终根据日期重算。"""
        if isinstance(data, dict) and "experiment_days" in data:
            data = dict(data)
            data.pop("experiment_days", None)
        return data

    @computed_field
    @property
    def experiment_days(self) -> int:
        """按首尾日期均包含计算实验天数。"""
        return (self.experiment_end - self.experiment_start).days + 1


class PartialExperimentRequest(BaseModel):
    """模型解析阶段允许关键字段为空的实验请求。"""

    model_config = ConfigDict(extra="forbid")
    experiment_start: date | None = None
    experiment_end: date | None = None
    pre_period_days: int | None = None
    population_filters: list[PopulationFilter] = Field(default_factory=list, max_length=3)
    treatment_allocation: float | None = None
    control_allocation: float | None = None
    treatment_description: str | None = None
    control_description: str | None = None
    current_rollout_rate: float | None = None
    total_eligible_users: int | None = None


class ExperimentParseResult(BaseModel):
    """自然语言解析的严格结构化结果。"""

    model_config = ConfigDict(extra="forbid")
    request: PartialExperimentRequest
    validation_errors: list[str] = Field(default_factory=list)
    unsupported_conditions: list[str] = Field(default_factory=list)
    parser_warnings: list[str] = Field(default_factory=list)
