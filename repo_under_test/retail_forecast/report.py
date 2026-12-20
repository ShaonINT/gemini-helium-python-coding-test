"""Weekly summary table."""
from promo import is_promo


def store_rows(rows):
    """One summary row per store: total units, promo units and promo share %."""
    by_store = {}
    for r in rows:
        s = by_store.setdefault(r["store"], {"store": r["store"], "units": 0, "promo_units": 0})
        s["units"] += r["units"]
        if is_promo(r):
            s["promo_units"] += r["units"]
    out = []
    for name in sorted(by_store):
        s = by_store[name]
        s["promo_share_pct"] = 100.0 * s["promo_units"] / s["units"] if s["units"] else 0.0
        out.append(s)
    return out


def add_total_row(summary):
    """Append an "ALL STORES" row to a list of store rows.

    units and promo_units are summed. promo_share_pct is the share for all
    stores combined (total promo units / total units * 100).
    """
    total = {"store": "ALL STORES", "units": 0, "promo_units": 0, "promo_share_pct": 0.0}
    for s in summary:
        total["units"] += s["units"]
        total["promo_units"] += s["promo_units"]
        total["promo_share_pct"] += s["promo_share_pct"]
    return summary + [total]


def format_table(summary):
    lines = []
    lines.append("%-15s %10s %12s %8s" % ("store", "units", "promo_units", "promo%"))
    for s in summary:
        lines.append("%-15s %10d %12d %7.1f%%" % (s["store"], s["units"], s["promo_units"], s["promo_share_pct"]))
    return "\n".join(lines)


if __name__ == "__main__":
    from loader import load_sales
    rows = load_sales()
    print(format_table(add_total_row(store_rows(rows))))
