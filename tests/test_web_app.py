from src import web_app
from src.ui_styles import APP_CSS
from src.web_app import (DESCRIPTION_PLACEHOLDER, EMPTY_DESCRIPTION_MESSAGE,
                         EXAMPLE_DESCRIPTION, add_condition_action, analyze_action,
                         delete_condition_action, delete_selection_action, fill_example_action,
                         condition_field_action, confirm_request_action, filters_dataframe,
                         invalidate_action, parse_action,
                         parse_ui_action, parse_ui_adapter_action, restart_action)
from tests.sample_data import SAMPLE_REQUEST


def test_cannot_analyze_without_sql():
    result = analyze_action({}, "", {}, False)
    assert "不能开始分析" in result[0]


def test_editing_form_invalidates_old_sql():
    data = SAMPLE_REQUEST.copy()
    values = [data["experiment_start"], data["experiment_end"], data["pre_period_days"], data["population_filters"],
              data["treatment_allocation"], data["control_allocation"], data["treatment_description"],
              data["control_description"], data["current_rollout_rate"], 9000]
    result = invalidate_action(*values)
    assert result[1] == "" and result[2] == {} and "旧SQL已失效" in result[4]


def test_empty_description_does_not_call_llm(monkeypatch):
    calls = []
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: calls.append(text))
    result = parse_action("   ")
    assert calls == []
    assert result[0] == {} and result[1] == ""
    assert result[2] == EMPTY_DESCRIPTION_MESSAGE


def test_fill_example_only_returns_text(monkeypatch):
    calls = []
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: calls.append(text))
    assert fill_example_action() == EXAMPLE_DESCRIPTION
    assert calls == []


def test_current_user_text_is_sent_to_parser(monkeypatch):
    class Result:
        validation_errors = []
        unsupported_conditions = []
        parser_warnings = []
        request = web_app.ExperimentParseResult(request={}).request

        def model_dump(self, **kwargs):
            return {"request": {}}

    seen = []
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: seen.append(text) or Result())
    parse_action("这是用户当前输入")
    assert seen == ["这是用户当前输入"]


def test_restart_restores_empty_description_and_results():
    result = restart_action()
    assert result[0] == {}
    assert result[1] == "" and result[2] == {} and result[3] is False
    assert result[4] == {} and result[5] == "" and result[6] == {}
    assert result[7] == ""


def test_home_textbox_has_empty_value_and_placeholder():
    config = web_app.build_app().get_config_file()
    textbox = next(component for component in config["components"]
                   if component.get("props", {}).get("label") == "请输入实验描述")
    assert textbox["props"].get("value", "") == ""
    assert textbox["props"]["placeholder"] == DESCRIPTION_PLACEHOLDER
    assert EXAMPLE_DESCRIPTION not in textbox["props"]["placeholder"]


def _layout_node(node, component_id):
    if node.get("id") == component_id:
        return node
    for child in node.get("children", []):
        found = _layout_node(child, component_id)
        if found:
            return found
    return None


def test_step1_and_step2_are_full_width_vertical_cards_in_order():
    config = web_app.build_app().get_config_file()
    components = config["components"]
    by_elem_id = {item.get("props", {}).get("elem_id"): item for item in components
                  if item.get("props", {}).get("elem_id")}
    stack = by_elem_id["input-parse-stack"]
    stack_node = _layout_node(config["layout"], stack["id"])
    child_ids = [child["id"] for child in stack_node["children"]]
    assert child_ids.index(by_elem_id["step1-card"]["id"]) < child_ids.index(by_elem_id["step2-card"]["id"])
    assert stack["type"] == "column"
    assert by_elem_id["step1-card"]["type"] == by_elem_id["step2-card"]["type"] == "column"


def test_structured_form_sections_and_white_visual_hierarchy_exist():
    config = web_app.build_app().get_config_file()
    html = " ".join(str(item.get("props", {}).get("value", "")) for item in config["components"])
    for title in ("实验基本信息", "实验人群", "实验分流与策略", "放量信息"):
        assert f"<h3>{title}</h3>" in html
    assert ".subsection h3" in APP_CSS and "font-weight:650" in APP_CSS
    assert "#confirmed-filters { background:#FFFFFF" in APP_CSS


def test_add_filter_controls_share_one_row_and_button_is_last():
    config = web_app.build_app().get_config_file()
    components = config["components"]
    row = next(item for item in components if item.get("props", {}).get("elem_id") == "add-filter-row")
    node = _layout_node(config["layout"], row["id"])
    def descendant_ids(layout_node):
        return [layout_node["id"], *(item for child in layout_node.get("children", [])
                                     for item in descendant_ids(child))]

    ids = set(descendant_ids(node))
    field = next(item for item in components if item.get("props", {}).get("label") == "筛选字段")
    operator = next(item for item in components if item.get("props", {}).get("label") == "运算符")
    button = next(item for item in components if item.get("props", {}).get("value") == "＋ 添加")
    assert row["type"] == "row"
    assert {field["id"], operator["id"], button["id"]}.issubset(ids)
    assert len(node["children"]) == 4
    assert all(next(item for item in components if item["id"] == child["id"])["type"] == "column"
               for child in node["children"])
    assert button["id"] in set(descendant_ids(node["children"][-1]))


def test_step2_sections_have_exact_ids_and_no_gray_container_classes():
    config = web_app.build_app().get_config_file()
    components = config["components"]
    by_id = {item.get("props", {}).get("elem_id"): item for item in components
             if item.get("props", {}).get("elem_id")}
    assert by_id["step2-card"]["type"] == "column"
    assert by_id["step2-form-content"]["type"] == "column"
    for section_id in ("basic-info-section", "population-section", "allocation-section", "rollout-section"):
        section = by_id[section_id]
        assert section["type"] == "column"
        assert section["props"].get("elem_classes") == ["step2-section"]
    assert ".step-form-card .gr-group" not in APP_CSS
    assert "#step2-card div" not in APP_CSS


def test_dynamic_filter_values_share_the_third_column_and_no_empty_spacer_column():
    config = web_app.build_app().get_config_file()
    components = config["components"]
    row = next(item for item in components if item.get("props", {}).get("elem_id") == "add-filter-row")
    row_node = _layout_node(config["layout"], row["id"])

    def descendant_ids(node):
        return {node["id"], *(item for child in node.get("children", []) for item in descendant_ids(child))}

    value_ids = {next(item for item in components if item.get("props", {}).get("label") == label)["id"]
                 for label in ("数值", "日期（YYYY-MM-DD）", "选项", "文本值")}
    assert value_ids.issubset(descendant_ids(row_node["children"][2]))
    assert len(row_node["children"]) == 4


def test_field_help_is_transparent_lightweight_text():
    config = web_app.build_app().get_config_file()
    helpers = [item for item in config["components"]
               if "field-help-block" in (item.get("props", {}).get("elem_classes") or [])]
    assert len(helpers) == 4
    assert ".field-help-block { background:transparent" in APP_CSS


def test_sql_screen_only_exposes_full_preview():
    config = web_app.build_app().get_config_file()
    components = config["components"]
    preview = next(component for component in components
                   if component.get("props", {}).get("label") == "完整SQL预览（用于核查和复制）")
    params = next(component for component in components
                  if component.get("props", {}).get("label") == "参数化查询值")
    html_text = " ".join(str(component.get("props", {}).get("value", "")) for component in components)
    assert preview["props"].get("visible", True) is True
    assert params["props"].get("visible") is False
    assert "后台执行说明" not in html_text


def test_parsed_filter_backfills_complete_chinese_table():
    frame = filters_dataframe([{"field": "historical_single_success_order_amount", "operator": ">", "value": 500}])
    assert frame.to_dict("records") == [{"筛选字段": "历史单笔成功订单金额", "运算符": "大于", "值": 500}]


def test_parse_status_success_warning_and_error(monkeypatch):
    complete = web_app.ExperimentParseResult.model_validate({"request": SAMPLE_REQUEST})
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: complete)
    assert "status-success" in parse_ui_action("完整描述")[-1]

    needs = web_app.ExperimentParseResult.model_validate({"request": {}, "validation_errors": ["请确认历史回溯天数。"]})
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: needs)
    warning = parse_ui_action("不完整描述")[-1]
    assert "status-warning" in warning and "NEEDS_CONFIRMATION" in warning

    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: (_ for _ in ()).throw(RuntimeError("API异常")))
    assert "status-error" in parse_ui_action("触发异常")[-1]


def test_gradio_parse_adapter_backfill_order(monkeypatch):
    parsed = web_app.ExperimentParseResult.model_validate({
        "request": {**SAMPLE_REQUEST, "pre_period_days": 30, "population_filters": [{
            "field": "historical_single_success_order_amount", "operator": ">", "value": 500,
        }]},
    })
    monkeypatch.setattr(web_app, "parse_experiment_description", lambda text: parsed)
    output = parse_ui_adapter_action(EXAMPLE_DESCRIPTION)
    assert output[2:5] == ("2026-07-01", "2026-07-07", 30)
    assert output[5][0]["field"] == "historical_single_success_order_amount"
    assert "已添加 1 条" in output[6]
    assert "历史单笔成功订单金额" in output[9]
    assert "大于" in output[9] and "500元" in output[9]


def test_operator_uses_chinese_label_and_internal_symbol():
    operator_update, number_update, date_update, enum_update, text_update = condition_field_action(
        "historical_single_success_order_amount")
    assert ("大于", ">") in operator_update["choices"]
    assert operator_update["value"] == ">"
    assert number_update["visible"] is True


def test_pay_tool_operator_is_fixed_to_equals_and_disabled():
    operator_update, _, _, enum_update, _ = condition_field_action("historical_pay_tool")
    assert operator_update["value"] == "="
    assert operator_update["interactive"] is False
    assert enum_update["visible"] is True


def test_empty_condition_list_disables_delete_button():
    config = web_app.build_app().get_config_file()
    button = next(component for component in config["components"]
                  if component.get("props", {}).get("value") == "删除所选")
    assert button["props"].get("interactive") is False and button["props"].get("visible") is False


def test_condition_ui_has_checkboxes_and_no_delete_dropdown_or_filter_table():
    config = web_app.build_app().get_config_file()
    props = [component.get("props", {}) for component in config["components"]]
    assert sum(item.get("label") == "删除选择" for item in props) == 3
    assert not any(item.get("label") == "选择需要删除的条件" for item in props)
    assert not any(item.get("label") == "已添加条件" for item in props)


def test_duplicate_and_fourth_condition_are_rejected():
    condition = {"field": "register_days", "operator": ">=", "value": 30}
    duplicate = add_condition_action([condition], "register_days", ">=", 30, "", None, "")
    assert duplicate[0] == [condition] and "已经存在" in duplicate[-1]
    three = [condition, {"field": "historical_success_order_count", "operator": ">", "value": 1},
             {"field": "historical_pay_tool", "operator": "=", "value": "xjk"}]
    fourth = add_condition_action(three, "historical_success_gmv", ">", 500, "", None, "")
    assert fourth[0] == three and "最多支持3条" in fourth[-1]


def test_checkbox_selection_and_batch_delete_sync_filters():
    filters = [{"field": "register_days", "operator": ">=", "value": 30},
               {"field": "historical_pay_tool", "operator": "=", "value": "xjk"}]
    action = delete_selection_action(True, True, False)
    assert action["visible"] is True and "（2）" in action["value"]
    deleted = delete_condition_action(filters, True, False, False)
    assert deleted[0] == [filters[1]]
    assert deleted[5]["value"] is False


def test_empty_confirmed_conditions_show_light_empty_state():
    output = web_app.render_confirmed_conditions([])
    assert "已添加 0 条" in output[0]
    assert output[1]["visible"] is True


def test_compound_parsed_conditions_render_as_two_confirmed_rows():
    filters = [{"field": "historical_pay_tool", "operator": "=", "value": "xjk"},
               {"field": "historical_single_success_order_amount", "operator": ">", "value": 500}]
    output = web_app.render_confirmed_conditions(filters)
    assert "已添加 2 条" in output[0]
    assert "历史使用支付工具" in output[3] and "小金库" in output[3]
    assert "历史单笔成功订单金额" in output[6] and "500" in output[6]


def test_manual_completed_fields_can_generate_sql_without_reparse():
    values = [SAMPLE_REQUEST["experiment_start"], SAMPLE_REQUEST["experiment_end"],
              30, [{"field": "historical_single_success_order_amount", "operator": ">", "value": 500}],
              SAMPLE_REQUEST["treatment_allocation"], SAMPLE_REQUEST["control_allocation"],
              SAMPLE_REQUEST["treatment_description"], SAMPLE_REQUEST["control_description"],
              SAMPLE_REQUEST["current_rollout_rate"], SAMPLE_REQUEST["total_eligible_users"]]
    result = confirm_request_action(*values)
    assert result[1] and "EXISTS (SELECT 1 FROM trade_order h_order" in result[1]
