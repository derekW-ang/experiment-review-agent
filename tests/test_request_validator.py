import pytest
from src.request_validator import validate_request
from tests.sample_data import SAMPLE_REQUEST


def test_normal_request_passes():
    assert validate_request(SAMPLE_REQUEST.copy()).experiment_days == 7


def test_start_after_end_rejected():
    data = SAMPLE_REQUEST.copy(); data.update(experiment_start="2026-07-08", experiment_end="2026-07-07")
    with pytest.raises(ValueError, match="开始日期"):
        validate_request(data)


def test_allocation_sum_rejected():
    data = SAMPLE_REQUEST.copy(); data.update(treatment_allocation=0.6, control_allocation=0.5)
    with pytest.raises(ValueError, match="之和"):
        validate_request(data)


def test_demo_date_range_rejected():
    data = SAMPLE_REQUEST.copy(); data["experiment_start"] = "2026-06-30"
    with pytest.raises(ValueError, match="仅覆盖2026年7月1日至7月31日"):
        validate_request(data)


def test_history_window_over_90_days_rejected():
    data = SAMPLE_REQUEST.copy(); data["pre_period_days"] = 91
    with pytest.raises(ValueError, match="仅提供实验开始前90天"):
        validate_request(data)
