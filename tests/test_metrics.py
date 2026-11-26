import pandas as pd
import pytest
from src.metrics import calculate_metrics, metric_value


def test_conversion_rate_correct():
    frame = pd.DataFrame([
        {"uid":"t1","group_name":"treatment","order_id":"1","order_amount":100,"pay_tool":"xjk","pay_status":"SUCCESS"},
        {"uid":"t2","group_name":"treatment","order_id":None,"order_amount":None,"pay_tool":None,"pay_status":None},
        {"uid":"c1","group_name":"control","order_id":"2","order_amount":80,"pay_tool":"xjk","pay_status":"FAILED"},
    ])
    metrics = calculate_metrics(frame)
    assert metric_value(metrics, "商城整体", "用户支付转化率", "treatment_value") == pytest.approx(0.5)

