import pytest

from baseline import iso_weeks_in_year, seasonal_naive, naive_last_value


def test_iso_weeks_in_year():
    assert iso_weeks_in_year(2025) == 52
    assert iso_weeks_in_year(2026) == 53


def test_seasonal_naive_52_week_year():
    history = list(range(104))  # last value is final week of 2025 (52 weeks)
    assert seasonal_naive(history, 2, 2025) == [52, 53]


def test_seasonal_naive_53_week_year():
    history = list(range(106))  # last value is final week of 2026 (53 weeks)
    # the same ISO week last year is 53 weeks back
    assert seasonal_naive(history, 2, 2026) == [53, 54]


def test_seasonal_naive_needs_history():
    with pytest.raises(ValueError):
        seasonal_naive([1, 2, 3], 1, 2025)


def test_naive_last_value():
    assert naive_last_value([1, 2, 3], 2) == [3, 3]
