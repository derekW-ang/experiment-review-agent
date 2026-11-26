"""实验结果 Excel 导出。"""
from datetime import datetime
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .models import ExperimentRequest

RAW_COLUMNS = ["uid", "group_name", "exposure_time", "order_id", "order_amount",
               "pay_tool", "pay_status", "pay_succ_time", "create_time"]


def export_excel(path: Path, raw: pd.DataFrame, metrics: pd.DataFrame, forecast: dict[str, Any],
                 request: ExperimentRequest, preview_sql: str, params: dict[str, Any],
                 decision: dict[str, Any], report: str, natural_language_input: str = "",
                 model_parsed_request: dict[str, Any] | None = None,
                 run_mode: str = "openai") -> Path:
    """生成包含四个指定工作表的完整工作簿。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    forecast_rows = []
    formulas = {
        "remaining_users": "total_eligible_users × (1-current_rollout_rate)",
        "incremental_gmv_per_user": "treatment_gmv_per_user - control_gmv_per_user",
        "estimated_incremental_gmv": "incremental_gmv_per_user × remaining_users",
        "incremental_orders_per_user": "treatment_orders_per_user - control_orders_per_user",
        "estimated_incremental_orders": "incremental_orders_per_user × remaining_users",
    }
    for key, value in forecast.items():
        forecast_rows.append({"参数名称": key, "参数值": value, "数据来源": "ExperimentRequest" if key in {"total_eligible_users", "current_rollout_rate"} else "实验指标计算",
                              "公式": formulas.get(key, "直接读取/计算"), "结果": value, "备注": forecast.get("预测限制", "") if key.startswith("estimated_") else ""})
    report_rows = [
        ("报告标题", f"实验组：{request.treatment_description}｜对照组：{request.control_description}｜{request.experiment_start}至{request.experiment_end}"),
        ("报告生成时间", datetime.now()),
        ("原始自然语言输入", natural_language_input),
        ("AI初始解析结果", json.dumps(model_parsed_request or {}, ensure_ascii=False, indent=2)),
        ("用户最终确认结果", json.dumps(request.model_dump(mode="json"), ensure_ascii=False, indent=2)),
        ("实验组策略", request.treatment_description), ("对照组策略", request.control_description),
        ("实验组分流比例", request.treatment_allocation), ("对照组分流比例", request.control_allocation),
        ("treatment_threshold", round(request.treatment_allocation * 10000)),
        ("运行模式", run_mode),
        ("完整SQL预览", preview_sql),
        ("固定模拟数据库说明", "固定数据库覆盖2026年4月至6月历史数据及2026年7月交易数据；策略描述为本次分析元数据，不用于筛选或修改固定模拟交易数据。"),
        ("核心指标", metrics.to_json(force_ascii=False, orient="records")),
        ("推全预测", json.dumps(forecast, ensure_ascii=False, indent=2)),
        ("最终建议", decision["decision"]), ("完整报告正文", report),
    ]
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        raw[RAW_COLUMNS].to_excel(writer, sheet_name="原始明细", index=False)
        metrics.to_excel(writer, sheet_name="指标计算", index=False)
        pd.DataFrame(forecast_rows).to_excel(writer, sheet_name="收益预测", index=False)
        pd.DataFrame(report_rows, columns=["项目", "内容"]).to_excel(writer, sheet_name="实验报告", index=False)
        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            sheet["A1"].font = Font(bold=True)
            for row in sheet.iter_rows():
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
            for col in range(1, sheet.max_column + 1):
                max_len = max(len(str(sheet.cell(row, col).value or "")) for row in range(1, min(sheet.max_row, 100) + 1))
                sheet.column_dimensions[get_column_letter(col)].width = min(max(max_len + 2, 12), 55)
        for cell in writer.book["原始明细"]["D"][1:] + writer.book["原始明细"]["I"][1:] + writer.book["原始明细"]["J"][1:]:
            cell.number_format = "yyyy-mm-dd hh:mm:ss"
    return path


def build_excel_path(output_dir: Path, request: ExperimentRequest,
                     generated_at: datetime | None = None) -> Path:
    """使用安全的实验组策略摘要和时间戳生成不易冲突的文件名。"""
    summary = re.sub(r'[\\/:*?"<>|\r\n]+', "_", request.treatment_description).strip(" ._")
    summary = summary[:24] or "实验分析结果"
    timestamp = (generated_at or datetime.now()).strftime("%Y%m%d_%H%M%S_%f")
    return output_dir / f"{summary}_{timestamp}.xlsx"
