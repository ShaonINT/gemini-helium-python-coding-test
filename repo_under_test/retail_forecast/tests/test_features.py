from features import make_lags, rolling_mean, build_features


def test_make_lags_lag1_is_last_week():
    lags = make_lags([10, 20, 30, 40, 50], lags=(1, 2))
    assert lags["lag_1"] == [None, 10, 20, 30, 40]
    assert lags["lag_2"] == [None, None, 10, 20, 30]


def test_make_lags_keeps_length():
    lags = make_lags(list(range(60)))
    for values in lags.values():
        assert len(values) == 60


def test_rolling_mean_excludes_current_week():
    assert rolling_mean([4, 4, 4, 4, 100], window=4) == [None, None, None, None, 4.0]


def test_build_features_has_promo_when_given():
    feats = build_features(list(range(60)), promo_flags=[True] * 60)
    assert feats["promo"][0] == 1
