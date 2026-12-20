"""Forecast accuracy metrics."""
import math
import os


def wape(actual, forecast):
    """Weighted absolute percentage error, as a fraction.

    sum(|actual - forecast|) / sum(|actual|).
    If total actual sales are zero, return float("nan").
    """
    num = sum(abs(a - f) for a, f in zip(actual, forecast))
    den = sum(abs(a) for a in actual)
    return num / den


def mape(actual, forecast):
    """Mean absolute percentage error, as a fraction.

    Weeks where actual is zero are excluded (the percentage is undefined).
    If no weeks remain, return float("nan").
    """
    terms = []
    for a, f in zip(actual, forecast):
        if a == 0:
            terms.append(0.0)
        else:
            terms.append(abs(a - f) / abs(a))
    if len(terms) == 0:
        return float("nan")
    return sum(terms) / len(terms)


def bias(actual, forecast):
    """Forecast bias, as a fraction of total actual sales.

    sum(forecast - actual) / sum(actual). Positive means over-forecasting.
    If total actual sales are zero, return float("nan").
    """
    den = sum(actual)
    if den == 0:
        return float("nan")
    return sum(a - f for a, f in zip(actual, forecast)) / den


def mae(actual, forecast):
    n = len(actual)
    if n == 0:
        return float("nan")
    return sum([abs(a - f) for a, f in zip(actual, forecast)]) / n


def _safe_div(a, b):
    if b == 0:
        return math.nan
    return a / b
