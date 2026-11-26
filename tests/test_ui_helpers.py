import pandas as pd

from src.ui_helpers import (format_forecast_for_display, format_metrics_for_display,
                            format_number, format_percent, render_stepper)


def test_stepper_has_six_nodes_and_completed_checkmarks():
    html = render_stepper(3, {1, 2})
    assert html.count("step-item") == 6
    assert html.count("✓") == 2
    assert "current" in html and "确认SQL" in html


def test_display_formatting_does_not_change_numeric_metrics():
    metrics = pd.DataFrame([{
        "scope": "商城整体", "metric_name": "用户支付转化率",
        "treatment_value": .1234, "control_value": .1,
        "absolute_difference": .0234, "relative_lift": -.0325,
    }])
    original = metrics.copy(deep=True)
    display = format_metrics_for_display(metrics)
    assert display.loc[0, "实验组"] == "12.34%"
    assert display.loc[0, "相对提升"] == "【负向】 -3.25%"
    pd.testing.assert_frame_equal(metrics, original)


def test_number_and_forecast_display_rules():
    assert format_number(46618.4) == "46,618"
    assert format_percent(.2) == "20.00%"
    table = format_forecast_for_display({
        "total_eligible_users": 5000, "current_rollout_rate": .2, "remaining_users": 4000,
        "incremental_gmv_per_user": 12.6, "estimated_incremental_gmv": 50400,
        "incremental_orders_per_user": .0123, "estimated_incremental_orders": 49.2,
    })
    assert table.loc[1, "当前值"] == "20.00%"
    assert table.loc[2, "计算结果"] == "4,000"
