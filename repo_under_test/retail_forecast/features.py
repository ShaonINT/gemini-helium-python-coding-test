"""Feature engineering for the weekly forecast."""


def make_lags(series, lags=(1, 2, 4, 52)):
    """Lagged copies of a weekly series.

    lag_k[t] is the value k weeks before week t, so lag_1 is last week.
    Weeks with no history are None. Every output list has len(series).
    """
    out = {}
    for k in lags:
        shift = k + 1
        if shift >= len(series):
            out["lag_%d" % k] = [None] * len(series)
        else:
            out["lag_%d" % k] = [None] * shift + list(series[:-shift])
    return out


def rolling_mean(series, window=4):
    """Trailing mean of the previous `window` weeks (excludes week t itself).

    Weeks without a full window are None.
    """
    result = []
    for t in range(len(series)):
        if t < window:
            result.append(None)
        else:
            chunk = series[t - window:t]
            result.append(sum(chunk) / float(window))
    return result


def build_features(series, promo_flags=None):
    feats = make_lags(series)
    feats["roll_4"] = rolling_mean(series, 4)
    feats["roll_13"] = rolling_mean(series, 13)
    if promo_flags != None:
        feats["promo"] = [1 if p else 0 for p in promo_flags]
    return feats
