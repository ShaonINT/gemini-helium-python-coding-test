from datetime import date

from loader import parse_week, parse_units, series_for


def test_parse_week_day_first():
    assert parse_week("13/01/2025") == date(2025, 1, 13)
    assert parse_week("03/02/2025") == date(2025, 2, 3)


def test_parse_units_blank():
    assert parse_units("") == 0
    assert parse_units("12") == 12


def test_series_for_sorts_by_week():
    rows = [
        {"store": "A", "sku": "X", "week_start": date(2025, 1, 13), "units": 2},
        {"store": "A", "sku": "X", "week_start": date(2025, 1, 6), "units": 1},
        {"store": "B", "sku": "X", "week_start": date(2025, 1, 6), "units": 9},
    ]
    assert series_for(rows, "A", "X") == [1, 2]
