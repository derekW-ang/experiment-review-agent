import pandas as pd
from openpyxl import load_workbook
from datetime import datetime
from src.excel_exporter import build_excel_path, export_excel


def test_excel_has_four_sheets(tmp_path, exp_request):
    raw = pd.DataFrame([{c: None for c in ["uid","group_name","exposure_time","order_id","order_amount","pay_tool","pay_status","pay_succ_time","create_time"]}])
    metrics = pd.DataFrame([{"scope":"商城整体","metric_name":"人均GMV","treatment_value":1,"control_value":1,"absolute_difference":0,"relative_lift":0,"treatment_formula":"a","control_formula":"b","difference_formula":"a-b","lift_formula":"a/b-1","remark":""}])
    path = export_excel(tmp_path/"x.xlsx", raw, metrics, {"remaining_users":1,"预测限制":"限制"}, exp_request, "SELECT 1", {}, {"decision":"建议继续观察"}, "报告", "原始描述", {"request":{}}, "openai")
    workbook = load_workbook(path)
    assert workbook.sheetnames == ["原始明细", "指标计算", "收益预测", "实验报告"]
    labels = [cell.value for cell in workbook["实验报告"]["A"]]
    assert "原始自然语言输入" in labels
    assert "AI初始解析结果" in labels
    assert "用户最终确认结果" in labels
    assert "运行模式" in labels
    assert "完整SQL预览" in labels
    assert "SQL参数" not in labels
    assert "实验ID" not in labels


def test_excel_filename_uses_safe_strategy_summary_and_timestamp(tmp_path, exp_request):
    exp_request.treatment_description = '策略/A:*?"测试'
    path = build_excel_path(tmp_path, exp_request, datetime(2026, 7, 17, 15, 30, 12))
    assert path.name == "策略_A_测试_20260717_153012_000000.xlsx"
    assert not any(char in path.name for char in '/:*?"<>|')
