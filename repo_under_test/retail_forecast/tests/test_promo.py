from promo import is_promo, promo_share


def test_price_cut_is_promo():
    assert is_promo({"promo_type": "PRICE_CUT"})


def test_blank_is_not_promo():
    assert not is_promo({"promo_type": ""})
    assert not is_promo({})


def test_multi_buy_is_promo():
    assert is_promo({"promo_type": "MULTI_BUY_3FOR2"})
    assert is_promo({"promo_type": "multi_buy_2for1"})


def test_promo_share_price_cut_only():
    rows = [{"units": 30, "promo_type": "PRICE_CUT"}, {"units": 70, "promo_type": ""}]
    assert promo_share(rows) == 30.0
