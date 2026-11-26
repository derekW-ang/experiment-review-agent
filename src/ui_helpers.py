"""页面步骤条、格式化和结果卡片辅助函数。"""
from html import escape
import math
from typing import Any

import pandas as pd

from .metrics import metric_value

STEP_NAMES = ["输入需求", "确认解析", "确认SQL", "执行分析", "数据结果", "决策报告"]


def render_stepper(current_step: int, completed_steps: set[int] | None = None) -> str:
    """生成不可点击的六步顶部进度条。"""
    completed = completed_steps if completed_steps is not None else set(range(1, current_step))
    parts = ['<div class="stepper-shell"><div class="stepper">']
    for step, name in enumerate(STEP_NAMES, 1):
        state = "done" if step in completed else "current" if step == current_step else "pending"
        content = "✓" if state == "done" else str(step)
        parts.append(f'<div class="step-item {state}"><div class="step-node">{content}</div><div class="step-label">{step} {name}</div></div>')
        if step < len(STEP_NAMES):
            parts.append(f'<div class="step-line {"done" if step in completed else ""}"></div>')
    parts.append("</div></div>")
    return "".join(parts)


def status_html(message: str, kind: str = "warning") -> str:
    """生成网页内成功、警告或错误提示。"""
    return f'<div class="status-box status-{kind}">{escape(message)}</div>'


def format_percent(value: Any, negative_label: bool = False) -> str:
    """比例统一显示两位百分数，负向可添加文本标识。"""
    if value is None or pd.isna(value):
        return "-"
    number = float(value)
    text = f"{number * 100:.2f}%"
    return f"【负向】 {text}" if negative_label and number < 0 else text


def format_number(value: Any) -> str:
    """普通数值四舍五入并增加千分位。"""
    if value is None or pd.isna(value):
        return "-"
    return f"{round(float(value)):,}"


def format_metrics_for_display(metrics: pd.DataFrame) -> pd.DataFrame:
    """从数值型指标生成只读展示表，不修改计算结果。"""
    result = metrics[["scope", "metric_name", "treatment_value", "control_value",
                      "absolute_difference", "relative_lift"]].copy()
    for column in ["treatment_value", "control_value", "absolute_difference", "relative_lift"]:
        result[column] = result[column].astype(object)
    result["scope"] = result["scope"].replace({"京东支付汇总": "京东支付"})
    percent_metrics = {"用户支付转化率"}
    for index, row in result.iterrows():
        formatter = format_percent if row["metric_name"] in percent_metrics else format_number
        result.at[index, "treatment_value"] = formatter(row["treatment_value"])
        result.at[index, "control_value"] = formatter(row["control_value"])
        result.at[index, "absolute_difference"] = formatter(row["absolute_difference"])
        result.at[index, "relative_lift"] = format_percent(row["relative_lift"], negative_label=True)
    result.columns = ["指标范围", "指标名称", "实验组", "对照组", "绝对差值", "相对提升"]
    return result


def format_forecast_for_display(forecast: dict[str, Any]) -> pd.DataFrame:
    """把推全预测转换为紧凑表格。"""
    rows = [
        ("全量目标用户数", format_number(forecast.get("total_eligible_users")), "-", "用户确认的目标规模"),
        ("当前放量比例", format_percent(forecast.get("current_rollout_rate")), "-", "当前实验覆盖比例"),
        ("剩余待放量用户数", "-", format_number(forecast.get("remaining_users")), "目标用户 × (1-当前放量比例)"),
        ("人均增量GMV", "-", format_number(forecast.get("incremental_gmv_per_user")), "实验组与对照组商城人均GMV差"),
        ("预计新增GMV", "-", format_number(forecast.get("estimated_incremental_gmv")), "人均增量GMV × 剩余用户"),
        ("人均增量成交单量", "-", f"{float(forecast.get('incremental_orders_per_user', 0)):.4f}", "实验组与对照组人均订单差"),
        ("预计新增成交订单量", "-", format_number(forecast.get("estimated_incremental_orders")), "人均增量订单 × 剩余用户"),
    ]
    return pd.DataFrame(rows, columns=["预测指标", "当前值", "计算结果", "说明"])


def render_analysis_progress(active_index: int, failed: bool = False, message: str = "") -> str:
    """展示四项分析任务与整体进度。"""
    tasks = ["加载实验数据", "计算实验指标", "计算全量收益", "生成实验报告"]
    rows = []
    for index, task in enumerate(tasks):
        if failed and index == active_index:
            state, icon, label = "failed", "!", "执行失败"
        elif index < active_index or (active_index >= 4):
            state, icon, label = "done", "✓", "已完成"
        elif index == active_index:
            state, icon, label = "processing", "•", "处理中"
        else:
            state, icon, label = "waiting", str(index + 1), "等待中"
        rows.append(f'<div class="task-row {state}"><span class="task-dot">{icon}</span><span class="task-name">{task}</span><span class="task-status">{label}</span></div>')
    percent = min(max(active_index, 0), 4) * 25
    detail = escape(message or "准备开始分析……")
    return (f'<div class="progress-track"><div class="progress-fill" style="width:{percent}%"></div></div>'
            f'<div class="task-list">{"".join(rows)}</div><p style="color:#646A73;margin-top:18px">{detail}</p>')


def render_decision_card(decision: dict[str, Any]) -> str:
    """生成结论先行的状态卡片。"""
    title = str(decision.get("decision", "建议继续观察"))
    css = "launch" if title == "建议放量" else "stop" if title == "建议停止实验" else "error" if title.startswith("数据异常") else "observe"
    reasons = decision.get("reasons", [])[:4]
    reason_html = "".join(f"<li>{escape(str(item))}</li>" for item in reasons)
    if title == "建议放量":
        sentence, action = "核心指标达到放量门槛，商城整体护栏未触发。", "建议逐步扩大实验流量，并持续关注商城整体GMV表现。"
    elif title == "建议停止实验":
        sentence, action = "核心指标或商城整体护栏已触发停止条件。", "建议暂停扩大流量，检查策略影响与数据口径。"
    elif title.startswith("数据异常"):
        sentence, action = "当前数据不满足正式决策条件。", "请先检查实验分流或数据源，再重新执行分析。"
    else:
        sentence, action = "当前结果尚未同时满足放量或停止条件。", "建议维持当前流量继续观察，并关注核心指标变化。"
    return (f'<div class="decision-card {css}"><div class="decision-kicker">最终建议</div><h2>{escape(title)}</h2>'
            f'<p><strong>{sentence}</strong></p><p>主要依据：</p><ol>{reason_html}</ol><p><strong>下一步建议：</strong>{action}</p></div>')


def render_metric_summary(metrics: pd.DataFrame, forecast: dict[str, Any]) -> str:
    """生成最终报告页四项核心结果摘要。"""
    values = [
        ("京东支付人均GMV提升", format_percent(metric_value(metrics, "京东支付汇总", "人均GMV", "relative_lift"), True), "核心决策指标"),
        ("小金库支付转化率变化", format_percent(metric_value(metrics, "小金库支付", "用户支付转化率", "relative_lift"), True), "支付用户转化相对变化"),
        ("商城整体人均GMV变化", format_percent(metric_value(metrics, "商城整体", "人均GMV", "relative_lift"), True), "商城整体护栏指标"),
        ("预计新增GMV", format_number(forecast.get("estimated_incremental_gmv")), "剩余用户简单线性外推"),
    ]
    tiles = "".join(f'<div class="metric-tile"><div class="name">{name}</div><div class="value">{value}</div><div class="note">{note}</div></div>' for name, value, note in values)
    return f'<div class="metric-summary">{tiles}</div>'


def format_report_markdown(report: str) -> str:
    """把确定性纯文本报告转换为易读Markdown，不改变报告内容。"""
    lines = []
    for raw in report.splitlines():
        line = raw.strip()
        if not line:
            lines.append("")
        elif len(line) > 2 and line[0] in "一二三四五六七八九十" and "、" in line[:3]:
            # SQL说明仍保留简述，完整SQL只在Excel中保存。
            lines.append(f"## **{line}**")
        else:
            segments = [segment.strip() for segment in line.split("；") if segment.strip()]
            if len(segments) > 1:
                lines.extend(f"- {segment}" for segment in segments)
            else:
                lines.append(line)
    return "\n".join(lines)
