import math

from metrics import wape, mape, bias, mae


def test_wape_basic():
    assert wape([100, 100], [90, 120]) == 30 / 200


def test_wape_all_zero_actuals():
    assert math.isnan(wape([0, 0, 0], [5, 0, 2]))


def test_mape_basic():
    assert abs(mape([100, 200], [110, 180]) - 0.10) < 1e-9


def test_mape_skips_zero_actual_weeks():
    # the zero week is excluded, so only |100-110|/100 counts
    assert abs(mape([0, 100], [5, 110]) - 0.10) < 1e-9


def test_bias_zero_when_perfect():
    assert bias([10, 20], [10, 20]) == 0


def test_bias_positive_when_over_forecasting():
    assert bias([100, 100], [110, 120]) > 0
    assert abs(bias([100, 100], [110, 120]) - 0.15) < 1e-9


def test_mae():
    assert mae([1, 2, 3], [2, 2, 2]) == 2 / 3
