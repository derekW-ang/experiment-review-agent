import pandas as pd
from src.decision_engine import make_decision
from src.metrics import calculate_metrics


def test_decision_is_one_of_three(exp_request):
    rows = [
        {"uid":"t1","group_name":"treatment","order_id":"1","order_amount":110,"pay_tool":"xjk","pay_status":"SUCCESS"},
        {"uid":"c1","group_name":"control","order_id":"2","order_amount":100,"pay_tool":"xjk","pay_status":"SUCCESS"},
    ]
    raw = pd.DataFrame(rows)
    rules = {"launch_minimum_lift":.02,"stop_threshold":-.02,"mall_guardrail_minimum_lift":-.01,"allocation_warning_tolerance":.10}
    assert make_decision(raw, calculate_metrics(raw), exp_request, rules)["decision"] in {"建议放量","建议继续观察","建议停止实验"}
