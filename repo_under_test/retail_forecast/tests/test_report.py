from report import store_rows, add_total_row, format_table


ROWS = [
    {"store": "Harbourside", "units": 100, "promo_type": "PRICE_CUT"},
    {"store": "Harbourside", "units": 100, "promo_type": ""},
    {"store": "Millbrook", "units": 300, "promo_type": ""},
    {"store": "Millbrook", "units": 100, "promo_type": "PRICE_CUT"},
]


def test_store_rows():
    rows = store_rows(ROWS)
    assert [r["store"] for r in rows] == ["Harbourside", "Millbrook"]
    assert rows[0]["promo_share_pct"] == 50.0
    assert rows[1]["promo_share_pct"] == 25.0


def test_total_row_recomputes_share():
    table = add_total_row(store_rows(ROWS))
    total = table[-1]
    assert total["store"] == "ALL STORES"
    assert total["units"] == 600
    assert total["promo_units"] == 200
    assert abs(total["promo_share_pct"] - 100.0 * 200 / 600) < 1e-9


def test_format_table_has_header():
    assert format_table(store_rows(ROWS)).splitlines()[0].startswith("store")
