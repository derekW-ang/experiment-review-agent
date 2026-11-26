"""企业级分步骤 Gradio 页面，仅编排既有业务函数。"""
import json
from html import escape
from pathlib import Path
from typing import Any, Generator

import gradio as gr
import pandas as pd

from .database import execute_query
from .decision_engine import load_rules, make_decision
from .excel_exporter import build_excel_path, export_excel
from .forecast import forecast_rollout
from .metrics import calculate_metrics
from .llm_client import get_llm_configuration_error, get_llm_provider
from .models import ExperimentParseResult
from .population_catalog import load_population_catalog, validate_condition
from .report_generator import generate_report
from .request_parser import parse_experiment_description
from .request_validator import validate_request
from .sql_builder import build_sql
from .sql_preview import render_sql_preview, sql_confirmation_token
from .ui_helpers import (format_forecast_for_display, format_metrics_for_display,
                         format_report_markdown, render_analysis_progress,
                         render_decision_card, render_metric_summary,
                         render_stepper, status_html)
from .ui_styles import APP_CSS

ROOT = Path(__file__).resolve().parents[1]
POPULATION_CATALOG = load_population_catalog()
FILTER_CHOICES = [(spec["label"], name) for name, spec in POPULATION_CATALOG.items()]
EXAMPLE_DESCRIPTION = ("实验ID为exp_xjk_top_0701。筛选实验开始前30天内至少有一笔成功订单金额大于500元的用户。"
                       "实验周期为2026-07-01至2026-07-07，计划1:1分流。实验组将小金库支付楼层排序置顶，"
                       "对照组保持原状。当前实验覆盖目标人群的20%，预计全量目标用户为5000人。")
DESCRIPTION_PLACEHOLDER = "请描述实验人群、实验周期、分流比例、实验组策略、当前放量比例和全量目标用户数。"
EMPTY_DESCRIPTION_MESSAGE = "请先输入实验需求，也可以点击‘填入示例’查看完整流程。"
OPERATOR_LABELS = {">": "大于", ">=": "大于等于", "<": "小于", "<=": "小于等于", "=": "等于"}
PAY_TOOL_LABELS = {"bt": "白条", "kj": "快捷银行卡", "xjk": "小金库", "xxhf": "先享后付", "wx": "微信"}


def request_from_inputs(*values: Any) -> dict[str, Any]:
    """将页面字段和条件状态转换为最终请求字典。"""
    (start, end, pre_days, filters, ta, ca, td, cd, rollout, users) = values
    return {"experiment_start": start or None, "experiment_end": end or None,
            "pre_period_days": pre_days, "population_filters": filters or [],
            "treatment_allocation": ta, "control_allocation": ca,
            "treatment_description": td, "control_description": cd,
            "current_rollout_rate": rollout, "total_eligible_users": users}


def _parse_form_values(result: ExperimentParseResult) -> list[Any]:
    """把部分解析结果转换为固定页面表单值。"""
    request = result.request
    filters = [item.model_dump() for item in request.population_filters]
    days = ((request.experiment_end - request.experiment_start).days + 1
            if request.experiment_start and request.experiment_end else None)
    return [request.experiment_start.isoformat() if request.experiment_start else "",
            request.experiment_end.isoformat() if request.experiment_end else "", request.pre_period_days, filters,
            request.treatment_allocation, request.control_allocation, request.treatment_description or "",
            request.control_description or "", request.current_rollout_rate, request.total_eligible_users, days]


def filters_dataframe(filters: list[dict[str, Any]] | None) -> pd.DataFrame:
    """将内部条件列表转换为只读中文展示表。"""
    rows = []
    for item in filters or []:
        label = POPULATION_CATALOG.get(item["field"], {}).get("label", item["field"])
        rows.append({"筛选字段": label, "运算符": OPERATOR_LABELS.get(item["operator"], item["operator"]), "值": item["value"]})
    return pd.DataFrame(rows, columns=["筛选字段", "运算符", "值"])


def _format_condition_value(item: dict[str, Any]) -> str:
    """按业务字段格式化条件值。"""
    value = item["value"]
    if item["field"] == "historical_pay_tool":
        return PAY_TOOL_LABELS.get(str(value), str(value))
    number = f"{float(value):g}" if isinstance(value, (int, float)) else str(value)
    if item["field"] in {"historical_success_gmv", "historical_single_success_order_amount"}:
        return f"{number}元"
    if item["field"] == "historical_success_order_count":
        return f"{number}笔"
    if item["field"] == "register_days":
        return f"{number}天"
    return number


def condition_row_html(item: dict[str, Any]) -> str:
    """生成不暴露内部字段名的单行条件文案。"""
    label = POPULATION_CATALOG.get(item["field"], {}).get("label", item["field"])
    operator = OPERATOR_LABELS.get(item["operator"], item["operator"])
    return (f'<div class="condition-copy"><span class="condition-field-name">{escape(label)}</span>'
            f'<span class="condition-operator">{escape(operator)}</span>'
            f'<span class="condition-value">{escape(_format_condition_value(item))}</span></div>')


def render_confirmed_conditions(filters: list[dict[str, Any]] | None) -> tuple[Any, ...]:
    """基于唯一filters状态渲染计数、空状态、三条条件行和删除操作。"""
    current = list(filters or [])[:3]
    outputs: list[Any] = [f'<span class="condition-count">已添加 {len(current)} 条</span>',
                          gr.update(visible=not current)]
    for index in range(3):
        visible = index < len(current)
        outputs.extend([gr.update(visible=visible), condition_row_html(current[index]) if visible else "",
                        gr.update(value=False)])
    outputs.append(gr.update(value="删除所选", visible=False, interactive=False))
    return tuple(outputs)


def delete_selection_action(*selected: bool) -> Any:
    """勾选条件时显示轻量批量删除操作。"""
    count = sum(bool(value) for value in selected)
    return gr.update(value=f"删除所选（{count}）", visible=count > 0, interactive=count > 0)


def condition_field_action(field: str | None) -> tuple[Any, ...]:
    """根据目录类型切换运算符及数字、日期、枚举或文本输入组件。"""
    if not field or field not in POPULATION_CATALOG:
        return (gr.update(choices=[], value=None), *[gr.update(visible=False, value=None)] * 4)
    spec = POPULATION_CATALOG[field]
    kind = spec["value_type"]
    operator_choices = [(OPERATOR_LABELS.get(operator, operator), operator) for operator in spec["operators"]]
    return (gr.update(choices=operator_choices, value=spec["operators"][0], interactive=kind != "enum"),
            gr.update(visible=kind in {"number", "integer"}, value=None),
            gr.update(visible=kind == "date", value=""),
            gr.update(visible=kind == "enum", choices=[(PAY_TOOL_LABELS.get(option, option), option)
                                                        for option in spec.get("options", [])], value=None),
            gr.update(visible=kind == "string", value=""))


def add_condition_action(filters: list[dict[str, Any]] | None, field: str | None, operator: str | None,
                         number_value: Any, date_value: str, enum_value: str | None,
                         text_value: str) -> tuple[Any, ...]:
    """点击添加时校验条件并同步唯一filters状态，最多三条。"""
    current = list(filters or [])
    unchanged_inputs = (gr.update(), gr.update(), gr.update(), gr.update(), gr.update(), gr.update())
    if len(current) >= 3:
        return (current, *render_confirmed_conditions(current), *unchanged_inputs,
                status_html("当前最多支持3条人群筛选条件。", "error"))
    if not field or not operator:
        message = "请选择筛选字段。" if not field else "请选择运算符。"
        return (current, *render_confirmed_conditions(current), *unchanged_inputs, status_html(message, "error"))
    kind = POPULATION_CATALOG[field]["value_type"]
    value = {"number": number_value, "integer": number_value, "date": date_value,
             "enum": enum_value, "string": text_value}[kind]
    try:
        normalized = validate_condition(field, operator, value)
    except ValueError as exc:
        message = "请输入筛选值。" if value in (None, "") else str(exc)
        return (current, *render_confirmed_conditions(current), *unchanged_inputs, status_html(message, "error"))
    new_condition = {"field": field, "operator": operator, "value": normalized}
    if new_condition in current:
        return (current, *render_confirmed_conditions(current), *unchanged_inputs,
                status_html("该筛选条件已经存在。", "error"))
    current.append(new_condition)
    cleared_inputs = (gr.update(value=None), gr.update(choices=[], value=None), gr.update(value=None, visible=False),
                      gr.update(value="", visible=False), gr.update(value=None, visible=False),
                      gr.update(value="", visible=False))
    return (current, *render_confirmed_conditions(current), *cleared_inputs,
            status_html("筛选条件已添加。", "success"))


def delete_condition_action(filters: list[dict[str, Any]] | None, *selected: bool) -> tuple[Any, ...]:
    """删除所有勾选条件并清空选择状态。"""
    current = list(filters or [])
    indexes = {index for index, checked in enumerate(selected) if checked and index < len(current)}
    if not indexes:
        return (current, *render_confirmed_conditions(current), "")
    updated = [item for index, item in enumerate(current) if index not in indexes]
    return (updated, *render_confirmed_conditions(updated), status_html("所选筛选条件已删除。", "success"))


def _parse_feedback_html(payload: dict[str, Any], message: str, kind: str) -> str:
    """展示业务友好状态，并将内部字段放入可折叠技术详情。"""
    details = {
        "request": payload.get("request", {}),
        "validation_errors": payload.get("validation_errors", []),
        "unsupported_conditions": payload.get("unsupported_conditions", []),
        "parser_warnings": payload.get("parser_warnings", []),
    }
    summary = status_html(message, kind)
    if not any(details.values()):
        return summary
    technical = escape(json.dumps(details, ensure_ascii=False, indent=2))
    return f'{summary}<details class="parse-details"><summary>查看技术详情</summary><pre>{technical}</pre></details>'


def parse_action(text: str) -> tuple[Any, ...]:
    """兼容测试的解析回调：只解析和回填，不生成SQL。"""
    if text is None or not text.strip():
        empty = ExperimentParseResult(request={})
        return ({}, "", EMPTY_DESCRIPTION_MESSAGE, *_parse_form_values(empty),
                gr.update(interactive=False))
    try:
        result = parse_experiment_description(text)
        issues = [*result.validation_errors, *result.parser_warnings]
        message = ("SUCCESS：实验需求解析成功，所有必填信息和人群筛选条件均已识别。"
                   if not result.validation_errors and not result.unsupported_conditions
                   else "NEEDS_CONFIRMATION：已识别实验基本信息，但部分内容需要确认。 " + "；".join(issues))
        return (result.model_dump(mode="json"), text, message, *_parse_form_values(result),
                gr.update(interactive=not result.validation_errors))
    except Exception as exc:
        empty = ExperimentParseResult(request={})
        return ({}, text, f"解析失败：{exc}", *_parse_form_values(empty), gr.update(interactive=False))


def parse_ui_action(text: str) -> tuple[Any, ...]:
    """解析后切换步骤1/2状态，并显示右侧表单。"""
    result = parse_action(text)
    ok = bool(result[0])
    needs_confirmation = bool(result[0].get("validation_errors") or result[0].get("unsupported_conditions")) if ok else False
    kind = "warning" if needs_confirmation else "success" if ok else "error"
    return (*result[:-1], gr.update(visible=not ok), gr.update(visible=ok), result[-1],
            render_stepper(2, {1}) if ok else render_stepper(1, set()),
            _parse_feedback_html(result[0], result[2], kind))


def parse_ui_adapter_action(text: str) -> tuple[Any, ...]:
    """按Gradio组件绑定顺序回填解析结果、条件表格和删除区状态。"""
    result = parse_ui_action(text)
    filters = result[6]
    return (result[0], result[1], result[3], result[4], result[5], filters,
            *render_confirmed_conditions(filters), *result[7:])


def generate_sql_action(*values: Any) -> tuple[Any, ...]:
    """兼容测试的SQL生成回调；不执行查询。"""
    try:
        request = validate_request(request_from_inputs(*values))
        sql, params = build_sql(request)
        preview_sql = render_sql_preview(sql, params)
        final_request = request.model_dump(mode="json")
        return (final_request, sql, params, False, "SQL已生成，请人工核查后确认。", preview_sql,
                json.dumps(params, ensure_ascii=False, indent=2), gr.update(interactive=True),
                pd.DataFrame(), pd.DataFrame(), {}, "", None)
    except Exception as exc:
        return ({}, "", {}, False, f"请求校验失败：{exc}", "", "", gr.update(interactive=False),
                pd.DataFrame(), pd.DataFrame(), {}, "", None)


def invalidate_action(*values: Any) -> tuple[Any, ...]:
    """兼容测试：用户编辑后使旧SQL失效。"""
    try:
        validate_request(request_from_inputs(*values))
        button = gr.update(interactive=True)
        message = "实验条件已修改，旧SQL已失效，请重新确认实验条件。"
    except Exception as exc:
        button = gr.update(interactive=False)
        message = f"实验条件尚未完整：{exc}"
    return ({}, "", {}, False, message, "", "", gr.update(interactive=False),
            pd.DataFrame(), pd.DataFrame(), {}, "", None, button)


def invalidate_ui_action(*values: Any) -> tuple[Any, ...]:
    """表单编辑时清除SQL状态并就地反馈校验情况。"""
    try:
        validate_request(request_from_inputs(*values))
        return {}, "", {}, False, status_html("字段已更新，请确认实验条件后生成新SQL。", "warning"), gr.update(interactive=True)
    except Exception as exc:
        return {}, "", {}, False, status_html(str(exc), "error"), gr.update(interactive=False)


def confirm_request_action(*values: Any) -> tuple[Any, ...]:
    """校验最终请求、生成确定性SQL，并进入独立SQL画面。"""
    try:
        request = validate_request(request_from_inputs(*values))
        sql, params = build_sql(request)
        preview_sql = render_sql_preview(sql, params)
        return (request.model_dump(mode="json"), sql, params, False,
                status_html("实验条件校验通过，SQL已生成。请核查后再执行分析。", "success"),
                preview_sql, json.dumps(params, ensure_ascii=False, indent=2), render_stepper(3, {1, 2}),
                gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
                gr.update(visible=False), gr.update(visible=False))
    except Exception as exc:
        return ({}, "", {}, False, status_html(str(exc), "error"), "", "", render_stepper(2, {1}),
                gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
                gr.update(visible=False), gr.update(visible=False))


def analyze_action(final_request: dict[str, Any], sql: str, params: dict[str, Any], confirmed: bool,
                   natural_text: str = "", model_result: dict[str, Any] | None = None,
                   provider: str | None = None) -> tuple[Any, ...]:
    """兼容测试的同步完整分析回调。"""
    if not sql or not params:
        return ("SQL未生成，不能开始分析。", pd.DataFrame(), pd.DataFrame(), {}, "", None, False)
    try:
        request = validate_request(final_request)
        preview_sql = render_sql_preview(sql, params)
        raw = execute_query(ROOT / "data" / "experiment_demo.db", sql, params)
        metrics = calculate_metrics(raw)
        forecast = forecast_rollout(metrics, request)
        decision = make_decision(raw, metrics, request, load_rules(ROOT / "config" / "decision_rules.yaml"))
        report = generate_report(request, sql, metrics, forecast, decision)
        output = export_excel(build_excel_path(ROOT / "outputs", request), raw, metrics, forecast,
                              request, preview_sql, params, decision, report, natural_text, model_result or {},
                              get_llm_provider(provider))
        return ("报告已完成", pd.DataFrame(), metrics, forecast, report, str(output), True)
    except Exception as exc:
        return f"分析失败：{exc}", pd.DataFrame(), pd.DataFrame(), {}, "", None, False


def analysis_stream_action(final_request: dict[str, Any], sql: str, params: dict[str, Any],
                           natural_text: str, model_result: dict[str, Any], provider: str,
                           confirmation_token: str
                           ) -> Generator[tuple[Any, ...], None, None]:
    """逐步执行既有分析函数，并通过yield更新四项任务状态。"""
    base_screens = (gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
                    gr.update(visible=False), gr.update(visible=False))
    yield (render_stepper(4, {1, 2, 3}), *base_screens,
           render_analysis_progress(0, message="正在加载实验组和对照组订单数据……"), "", gr.update(visible=False),
           pd.DataFrame(), pd.DataFrame(), {}, None, True)
    active = 0
    try:
        if not sql or not params:
            raise ValueError("SQL未生成或已失效，请返回检查SQL。")
        if confirmation_token != sql_confirmation_token(sql, params):
            raise ValueError("SQL模板或查询参数已变化，请返回重新确认SQL。")
        request = validate_request(final_request)
        preview_sql = render_sql_preview(sql, params)
        raw = execute_query(ROOT / "data" / "experiment_demo.db", sql, params)
        active = 1
        yield (render_stepper(4, {1, 2, 3}), *base_screens,
               render_analysis_progress(1, message="正在计算小金库、京东支付和商城整体指标……"), "", gr.update(visible=False),
               pd.DataFrame(), pd.DataFrame(), {}, None, True)
        metrics = calculate_metrics(raw)
        active = 2
        yield (render_stepper(4, {1, 2, 3}), *base_screens,
               render_analysis_progress(2, message="正在计算剩余用户的全量收益预估……"), "", gr.update(visible=False),
               pd.DataFrame(), pd.DataFrame(), {}, None, True)
        forecast = forecast_rollout(metrics, request)
        active = 3
        yield (render_stepper(4, {1, 2, 3}), *base_screens,
               render_analysis_progress(3, message="正在生成规则化实验结论和复盘报告……"), "", gr.update(visible=False),
               pd.DataFrame(), pd.DataFrame(), {}, None, True)
        decision = make_decision(raw, metrics, request, load_rules(ROOT / "config" / "decision_rules.yaml"))
        report = generate_report(request, sql, metrics, forecast, decision)
        output = export_excel(build_excel_path(ROOT / "outputs", request), raw, metrics, forecast,
                              request, preview_sql, params, decision, report, natural_text, model_result or {}, provider)
        analysis_result = {"metrics": metrics, "forecast": forecast, "decision": decision,
                           "report": report, "excel_path": str(output)}
        yield (render_stepper(5, {1, 2, 3, 4}), gr.update(visible=False), gr.update(visible=False),
               gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
               render_analysis_progress(4, message="分析已完成。"), "", gr.update(visible=False),
               format_metrics_for_display(metrics), format_forecast_for_display(forecast),
               analysis_result, str(output), True)
    except Exception as exc:
        message = f"分析执行失败：{exc}"
        yield (render_stepper(4, {1, 2, 3}), *base_screens,
               render_analysis_progress(active, failed=True, message=message), status_html(message, "error"),
               gr.update(visible=True), pd.DataFrame(), pd.DataFrame(), {}, None, False)


def show_report_action(result: dict[str, Any]) -> tuple[Any, ...]:
    """将分析结果排版为结论先行的独立报告画面。"""
    metrics = result["metrics"]
    forecast = result["forecast"]
    return (render_stepper(6, {1, 2, 3, 4, 5}), gr.update(visible=False), gr.update(visible=False),
            gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
            render_decision_card(result["decision"]), render_metric_summary(metrics, forecast),
            format_report_markdown(result["report"]), result["excel_path"])


def confirm_sql_action(sql: str, params: dict[str, Any]) -> str:
    """人工点击确认时绑定当前 SQL 模板与参数。"""
    if not sql or not params:
        raise gr.Error("SQL未生成或已失效，请重新生成SQL。")
    return sql_confirmation_token(sql, params)


def fill_example_action() -> str:
    """仅在用户主动点击时填入示例，不触发解析或更新业务状态。"""
    return EXAMPLE_DESCRIPTION


def clear_downstream_action() -> tuple[Any, ...]:
    """再次解析前统一清空旧模型结果及所有下游分析产物。"""
    return ({}, {}, "", {}, False, {}, None, "", "", pd.DataFrame(), pd.DataFrame(), "", "", None)


def screen_switch(target: str) -> tuple[Any, ...]:
    """在允许的历史画面间切换，不提供未来步骤跳转。"""
    if target == "input":
        return (render_stepper(2, {1}), gr.update(visible=True), gr.update(visible=False),
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=False))
    if target == "sql":
        return (render_stepper(3, {1, 2}), gr.update(visible=False), gr.update(visible=True),
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=False))
    return (render_stepper(5, {1, 2, 3, 4}), gr.update(visible=False), gr.update(visible=False),
            gr.update(visible=False), gr.update(visible=True), gr.update(visible=False))


def restart_action() -> tuple[Any, ...]:
    """清空本轮全部状态并回到空白的步骤1。"""
    empty_form = ["", "", None, [], *render_confirmed_conditions([]),
                  None, None, "", "", None, None, None]
    return ({}, "", {}, False, {}, "", {}, "", render_stepper(1, set()),
            gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
            gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
            gr.update(visible=False), "",
            *empty_form, gr.update(interactive=False), "", "", pd.DataFrame(), pd.DataFrame(),
            "", "", None)


def build_app() -> gr.Blocks:
    """构建五画面、六业务步骤的向导式页面。"""
    with gr.Blocks(title="电商支付工具A/B实验分析与开量决策助手", css=APP_CSS) as app:
        model_state, natural_state = gr.State({}), gr.State("")
        filters_state = gr.State([])
        final_state, sql_state, params_state = gr.State({}), gr.State(""), gr.State({})
        confirmed_state, analysis_state = gr.State(False), gr.State({})
        provider_state = gr.State(get_llm_provider())
        configuration_error = get_llm_configuration_error()

        gr.HTML('<div class="app-shell"><div class="app-header"><h1>电商支付工具A/B实验分析与开量决策助手</h1><p>自然语言定义实验条件 · 自动生成SQL · 完成指标分析与收益预估</p></div></div>')
        stepper = gr.HTML(render_stepper(1, set()))

        with gr.Group(visible=True, elem_classes="screen-wrap") as screen_input:
            with gr.Column(elem_id="input-parse-stack"):
                with gr.Column(elem_id="step1-card", elem_classes=["app-card", "step-input-card"]):
                    gr.HTML('<div class="card-heading"><h2>步骤1：输入实验需求</h2><p>请用自然语言描述实验人群、实验周期、分流比例和实验策略。</p></div>')
                    natural = gr.Textbox(label="请输入实验描述", value="", placeholder=DESCRIPTION_PLACEHOLDER,
                                         lines=8, max_lines=10)
                    with gr.Row(elem_classes="step1-actions"):
                        fill_example = gr.Button("填入示例", variant="secondary",
                                                 elem_classes=["secondary-btn", "example-btn"])
                        parse_button = gr.Button("AI解析实验需求", variant="primary",
                                                 elem_classes=["primary-btn", "parse-btn"])
                with gr.Column(elem_id="step2-card", elem_classes=["app-card", "step-form-card"]):
                    gr.HTML('<div class="card-heading"><h2>步骤2：确认结构化实验条件</h2><p>解析后请核对并修改，人工确认值将优先用于SQL生成。</p></div>')
                    parse_status = gr.HTML(status_html(configuration_error, "error") if configuration_error else "")
                    with gr.Column(visible=True, elem_id="step2-empty-state") as parse_empty:
                        gr.HTML('<div class="empty-state"><div class="empty-icon">▦</div><strong>等待解析</strong><p>请先在上方输入实验描述并点击“AI解析实验需求”。</p></div>')
                    with gr.Column(visible=False, elem_id="step2-form-content") as parse_form:
                        with gr.Column(elem_id="basic-info-section", elem_classes="step2-section"):
                            gr.HTML('<div class="subsection"><h3>实验基本信息</h3></div>')
                            with gr.Row(elem_classes="form-two-columns"):
                                pre_days = gr.Number(label="历史回溯天数", precision=0)
                                days = gr.Number(label="实验周期天数", interactive=False)
                            with gr.Row(elem_classes="form-two-columns"):
                                start = gr.Textbox(label="实验开始日期")
                                end = gr.Textbox(label="实验结束日期")
                        with gr.Column(elem_id="population-section", elem_classes="step2-section"):
                            gr.HTML('<div class="subsection"><h3>实验人群</h3></div>')
                            with gr.Group(elem_id="confirmed-filters", elem_classes="confirmed-conditions-card"):
                                with gr.Row(elem_classes="conditions-header"):
                                    gr.HTML('<strong>已确认筛选条件</strong>')
                                    condition_count = gr.HTML('<span class="condition-count">已添加 0 条</span>')
                                    delete_condition = gr.Button("删除所选", visible=False, interactive=False,
                                                                 elem_classes="delete-selected-btn")
                                with gr.Column(visible=True) as conditions_empty:
                                    gr.HTML('<div class="conditions-empty">暂无已确认筛选条件，请通过AI解析或在下方手动添加。</div>')
                                condition_rows, condition_texts, condition_checks = [], [], []
                                for index in range(3):
                                    with gr.Row(visible=False, elem_classes="confirmed-condition-row") as condition_row:
                                        condition_text = gr.HTML()
                                        condition_check = gr.Checkbox(label="删除选择", value=False,
                                                                      elem_classes="condition-delete-check")
                                    condition_rows.append(condition_row)
                                    condition_texts.append(condition_text)
                                    condition_checks.append(condition_check)
                            gr.HTML('<div class="condition-subtitle">新增条件</div>')
                            with gr.Row(elem_id="add-filter-row", elem_classes="new-condition-grid", equal_height=True):
                                with gr.Column(scale=4, min_width=220, elem_classes="filter-field-column"):
                                    condition_field = gr.Dropdown(FILTER_CHOICES, label="筛选字段")
                                with gr.Column(scale=2, min_width=150, elem_classes="filter-operator-column"):
                                    condition_operator = gr.Dropdown([], label="运算符")
                                with gr.Column(scale=3, min_width=200, elem_classes="condition-value-slot"):
                                    condition_number = gr.Number(label="数值", visible=False)
                                    condition_date = gr.Textbox(label="日期（YYYY-MM-DD）", visible=False)
                                    condition_enum = gr.Dropdown([], label="选项", visible=False)
                                    condition_text = gr.Textbox(label="文本值", visible=False)
                                with gr.Column(scale=1, min_width=120, elem_classes="add-filter-action-column"):
                                    add_condition = gr.Button("＋ 添加", variant="primary",
                                                              elem_classes="add-condition-btn")
                            condition_status = gr.HTML()
                        with gr.Column(elem_id="allocation-section", elem_classes="step2-section"):
                            gr.HTML('<div class="subsection"><h3>实验分流与策略</h3></div>')
                            with gr.Row(elem_classes="form-two-columns"):
                                with gr.Column():
                                    ta = gr.Number(label="实验组比例")
                                    gr.HTML('<div class="field-help">实验组和对照组比例之和必须为1。</div>',
                                            elem_classes="field-help-block")
                                with gr.Column():
                                    ca = gr.Number(label="对照组比例")
                                    gr.HTML('<div class="field-help">实验组和对照组比例之和必须为1。</div>',
                                            elem_classes="field-help-block")
                            with gr.Row(elem_classes="form-two-columns"):
                                td = gr.Textbox(label="实验组策略", lines=2)
                                cd = gr.Textbox(label="对照组策略", lines=2)
                        with gr.Column(elem_id="rollout-section", elem_classes="step2-section"):
                            gr.HTML('<div class="subsection"><h3>放量信息</h3></div>')
                            with gr.Row(elem_classes="form-two-columns"):
                                with gr.Column():
                                    rollout = gr.Number(label="当前放量比例")
                                    gr.HTML('<div class="field-help">例如20%填写0.2。</div>',
                                            elem_classes="field-help-block")
                                with gr.Column():
                                    users = gr.Number(label="全量目标用户数", precision=0)
                                    gr.HTML('<div class="field-help">用于估算剩余人群的推全收益。</div>',
                                            elem_classes="field-help-block")
                        with gr.Row(elem_id="step2-actions", elem_classes="step2-actions"):
                            reparse = gr.Button("重新解析", variant="secondary",
                                                elem_classes=["secondary-btn", "reparse-btn"])
                            confirm_request = gr.Button("确认实验条件，进入下一步", variant="primary",
                                                        elem_classes=["primary-btn", "confirm-request-btn"],
                                                        interactive=False)

        with gr.Group(visible=False, elem_classes="screen-wrap") as screen_sql:
            with gr.Column(elem_classes="app-card"):
                gr.HTML('<div class="card-heading"><h2>步骤3：确认查询SQL</h2><p>系统已根据您确认的实验条件生成查询SQL。请核对时间范围、人群条件及实验分组。</p></div>')
                sql_status = gr.HTML()
                sql_code = gr.Code(label="完整SQL预览（用于核查和复制）", language="sql", interactive=False, elem_classes="sql-code")
                # 参数组件仅承接回调输出，不在业务确认页面展示；实际执行仍使用params_state。
                sql_params = gr.Code(label="参数化查询值", language="json", interactive=False, visible=False)
                with gr.Row():
                    back_input = gr.Button("返回修改实验条件", variant="secondary", elem_classes="secondary-btn")
                    start_analysis = gr.Button("确认SQL无误，开始分析", variant="primary", elem_classes="primary-btn")

        with gr.Group(visible=False, elem_classes="screen-wrap") as screen_analysis:
            with gr.Column(elem_classes=["app-card", "analysis-card"]):
                gr.HTML('<div class="card-heading"><h2>步骤4：正在执行实验分析</h2><p>系统将按顺序完成数据加载、指标计算、收益预测和报告生成。</p></div>')
                analysis_progress = gr.HTML(render_analysis_progress(0))
                analysis_error = gr.HTML()
                analysis_back = gr.Button("返回检查SQL", variant="secondary", visible=False, elem_classes="secondary-btn")

        with gr.Group(visible=False, elem_classes="screen-wrap") as screen_results:
            with gr.Column(elem_classes="app-card"):
                gr.HTML('<div class="card-heading"><h2>实验组与对照组指标对比</h2><p>重点比较小金库支付、京东支付汇总和商城整体表现。</p></div>')
                metrics_view = gr.Dataframe(interactive=False, show_search="filter", show_row_numbers=False)
            with gr.Column(elem_classes="app-card"):
                gr.HTML('<div class="card-heading"><h2>全量放量收益预估</h2><p>基于实验组与对照组人均差异进行简单线性外推。</p></div>')
                forecast_view = gr.Dataframe(interactive=False, show_search="filter", show_row_numbers=False)
                gr.HTML('<div class="forecast-note">预测说明：该结果采用简单线性外推，未考虑流量结构变化、边际收益递减和长期效果变化。</div>')
                result_excel = gr.File(visible=False)
            with gr.Row():
                back_sql = gr.Button("返回查看SQL", variant="secondary", elem_classes="secondary-btn")
                next_report = gr.Button("下一步：查看决策报告", variant="primary", elem_classes="primary-btn")

        with gr.Group(visible=False, elem_classes="screen-wrap") as screen_report:
            decision_view = gr.HTML()
            gr.HTML('<div style="height:20px"></div>')
            summary_view = gr.HTML()
            with gr.Column(elem_classes="app-card"):
                gr.HTML('<div class="card-heading"><h2>完整实验复盘报告</h2><p>以下内容由确定性模板生成，不包含统计显著性判断或AI润色。</p></div>')
                report_view = gr.Markdown(elem_classes="report-markdown")
            with gr.Column(elem_classes="app-card"):
                gr.HTML('<div class="card-heading"><h2>下载完整分析结果</h2><p>Excel文件包含原始明细、指标计算过程、收益预测过程和完整实验报告。</p></div>')
                download_file = gr.File(label="下载完整Excel", interactive=False)
                restart = gr.Button("重新开始一次分析", variant="secondary", elem_classes="secondary-btn")

        gr.HTML('<div class="footer-note">固定Demo数据库仅用于功能演示，覆盖2026年4月至7月。策略描述仅用于报告展示，不改变模拟交易行为；预测结果为简单线性外推。</div>')

        inputs = [start, end, pre_days, filters_state, ta, ca, td, cd, rollout, users]
        condition_render_outputs = [condition_count, conditions_empty]
        for row, text, checkbox in zip(condition_rows, condition_texts, condition_checks):
            condition_render_outputs.extend([row, text, checkbox])
        condition_render_outputs.append(delete_condition)
        parse_outputs = [model_state, natural_state, start, end, pre_days, filters_state,
                         *condition_render_outputs, ta, ca, td, cd, rollout, users, days,
                         parse_empty, parse_form, confirm_request, stepper, parse_status]
        fill_example.click(fill_example_action, outputs=natural)
        clear_outputs = [model_state, final_state, sql_state, params_state, confirmed_state, analysis_state,
                         result_excel, sql_code, sql_params, metrics_view, forecast_view,
                         report_view, decision_view, download_file]
        parse_event = parse_button.click(clear_downstream_action, outputs=clear_outputs)
        parse_event.then(parse_ui_adapter_action, inputs=natural, outputs=parse_outputs)
        reparse_event = reparse.click(clear_downstream_action, outputs=clear_outputs)
        reparse_event.then(parse_ui_adapter_action, inputs=natural, outputs=parse_outputs)

        condition_field.change(condition_field_action, inputs=condition_field,
                               outputs=[condition_operator, condition_number, condition_date,
                                        condition_enum, condition_text])
        condition_outputs = [filters_state, *condition_render_outputs, condition_field, condition_operator,
                             condition_number, condition_date, condition_enum, condition_text, condition_status]
        add_event = add_condition.click(add_condition_action,
                                        inputs=[filters_state, condition_field, condition_operator,
                                                condition_number, condition_date, condition_enum, condition_text],
                                        outputs=condition_outputs)
        for checkbox in condition_checks:
            checkbox.change(delete_selection_action, inputs=condition_checks, outputs=delete_condition)
        delete_outputs = [filters_state, *condition_render_outputs, condition_status]
        delete_event = delete_condition.click(delete_condition_action,
                                              inputs=[filters_state, *condition_checks], outputs=delete_outputs)

        edit_outputs = [final_state, sql_state, params_state, confirmed_state, parse_status, confirm_request]
        for component in [start, end, pre_days, ta, ca, td, cd, rollout, users]:
            component.input(invalidate_ui_action, inputs=inputs, outputs=edit_outputs)
        add_event.then(invalidate_ui_action, inputs=inputs, outputs=edit_outputs)
        delete_event.then(invalidate_ui_action, inputs=inputs, outputs=edit_outputs)

        confirm_outputs = [final_state, sql_state, params_state, confirmed_state, sql_status, sql_code, sql_params,
                           stepper, screen_input, screen_sql, screen_analysis, screen_results, screen_report]
        confirm_request.click(confirm_request_action, inputs=inputs, outputs=confirm_outputs)

        screens = [stepper, screen_input, screen_sql, screen_analysis, screen_results, screen_report]
        back_input.click(lambda: screen_switch("input"), outputs=screens)
        back_sql.click(lambda: screen_switch("sql"), outputs=screens)
        analysis_back.click(lambda: screen_switch("sql"), outputs=screens)

        analysis_outputs = [stepper, screen_input, screen_sql, screen_analysis, screen_results, screen_report,
                            analysis_progress, analysis_error, analysis_back, metrics_view, forecast_view,
                            analysis_state, result_excel, confirmed_state]
        confirm_event = start_analysis.click(confirm_sql_action, inputs=[sql_state, params_state], outputs=confirmed_state)
        confirm_event.then(analysis_stream_action,
                           inputs=[final_state, sql_state, params_state, natural_state, model_state,
                                   provider_state, confirmed_state], outputs=analysis_outputs)

        report_outputs = [stepper, screen_input, screen_sql, screen_analysis, screen_results, screen_report,
                          decision_view, summary_view, report_view, download_file]
        next_report.click(show_report_action, inputs=analysis_state, outputs=report_outputs)

        restart_outputs = [model_state, sql_state, params_state, confirmed_state, analysis_state, natural_state,
                           final_state, natural, stepper, screen_input, screen_sql, screen_analysis, screen_results,
                           screen_report, parse_empty, parse_form, parse_status, start, end, pre_days, filters_state,
                           *condition_render_outputs, ta, ca, td, cd, rollout, users, days, confirm_request,
                           sql_code, sql_params, metrics_view, forecast_view, report_view, decision_view, download_file]
        restart.click(restart_action, outputs=restart_outputs)

    return app.queue()
