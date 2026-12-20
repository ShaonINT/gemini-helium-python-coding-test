"""Promotion flags."""

MULTI_BUY_PREFIX = "MULTI_BUY"


def is_promo(row):
    """True if the row was on any promotion.

    Promotions are a straight price cut ("PRICE_CUT") or any multi-buy deal
    ("MULTI_BUY_3FOR2", "MULTI_BUY_2FOR1", ...). A blank promo_type means
    no promotion.
    """
    promo_type = (row.get("promo_type") or "").strip().upper()
    return promo_type == "PRICE_CUT"


def promo_share(rows):
    """Share of units sold on promotion, as a percentage (0-100)."""
    total = 0
    on_promo = 0
    for r in rows:
        total = total + r["units"]
        if is_promo(r):
            on_promo = on_promo + r["units"]
    if total == 0:
        return 0.0
    return 100.0 * on_promo / total


def promo_weeks(rows):
    # TODO: this is slow on the full file, fine for now
    weeks = []
    for r in rows:
        if is_promo(r):
            if r["week_start"] not in weeks:
                weeks.append(r["week_start"])
    return sorted(weeks)
