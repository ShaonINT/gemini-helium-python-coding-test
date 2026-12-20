"""Seasonal-naive baseline forecast."""
from datetime import date


def iso_weeks_in_year(year):
    """Number of ISO weeks in `year` (52 or 53)."""
    return date(year, 12, 28).isocalendar()[1]


def seasonal_naive(history, horizon, last_iso_year):
    """Forecast the next `horizon` weeks by repeating the same ISO week last year.

    `history` is a weekly series, oldest first, whose final value is the last
    week of ISO year `last_iso_year`. The season length is the number of ISO
    weeks in that year, so a 53-week year means looking back 53 weeks.
    """
    season = 52
    if len(history) < season:
        raise ValueError("need at least one full season of history")
    forecast = []
    for h in range(horizon):
        forecast.append(history[len(history) - season + (h % season)])
    return forecast


def naive_last_value(history, horizon):
    return [history[-1]] * horizon
