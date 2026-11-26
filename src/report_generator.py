"""确定性中文实验报告。"""
from datetime import datetime
from typing import Any
import math
import pandas as pd

from .metrics import metric_value
from .models import ExperimentRequest


def _performance(metrics: pd.DataFrame, scope: str) -> str:
    lift = metric_value(metrics, scope, "人均GMV", "relative_lift")
    mark = "【负向】" if not math.isnan(lift) and lift < 0 else ""
    return f"{scope}人均GMV相对变化为 {lift:.2%}。{mark}"


def generate_report(request: ExperimentRequest, sql: str, metrics: pd.DataFrame,
                    forecast: dict[str, Any], decision: dict[str, Any]) -> str:
    """生成不声称统计显著的十段结构化报告。"""
    return f"""一、实验概况
实验组策略：{request.treatment_description}；对照组策略：{request.control_description}；分析时间范围：{request.experiment_start} 至 {request.experiment_end}（{request.experiment_days}天）。

二、实验人群与分流
实验组 {decision['treatment_users']} 人，对照组 {decision['control_users']} 人；实际实验组比例 {decision['actual_treatment_allocation']:.2%}。

三、SQL查询说明
查询从固定 experiment_population 用户池出发，根据稳定随机桶动态分组；历史期筛选与实验期订单严格分离，并以 LEFT JOIN 保留零订单用户。SQL长度 {len(sql)} 字符。

四、核心指标对比
指标覆盖曝光用户数、成交订单数、成交GMV、用户支付转化率、客单价和人均GMV。

五、小金库支付表现
{_performance(metrics, '小金库支付')}

六、京东支付表现
{_performance(metrics, '京东支付汇总')}

七、商城整体表现
{_performance(metrics, '商城整体')}

八、全量收益预测
剩余待放量用户 {forecast['remaining_users']:.0f} 人；预计新增GMV {forecast['estimated_incremental_gmv']:.2f}；预计新增成交订单量 {forecast['estimated_incremental_orders']:.2f}。

九、最终建议
{decision['decision']}。依据：{'；'.join(decision['reasons'])}。

十、风险与限制
本报告为规则化口径计算，不代表统计显著或真实因果效果；推全为线性外推，未考虑季节性、用户结构变化、策略衰减及外部环境变化。当前演示数据库用于验证通用实验分析流程。策略描述仅用于报告展示，不直接改变模拟用户交易行为；分析结果由时间、人群筛选和分流条件决定。报告生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}。
"""
