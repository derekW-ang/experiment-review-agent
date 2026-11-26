import pandas as pd
import pytest
from src.forecast import forecast_rollout
from src.metrics import calculate_metrics


def test_rollout_gmv(exp_request):
    frame = pd.DataFrame([
        {"uid":"t1","group_name":"treatment","order_id":"1","order_amount":120,"pay_tool":"xjk","pay_status":"SUCCESS"},
        {"uid":"c1","group_name":"control","order_id":"2","order_amount":100,"pay_tool":"xjk","pay_status":"SUCCESS"},
    ])
    result = forecast_rollout(calculate_metrics(frame), exp_request)
    assert result["estimated_incremental_gmv"] == pytest.approx(20 * 4000)
