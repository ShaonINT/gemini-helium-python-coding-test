"""Load the weekly sales export."""
import csv
import os
from datetime import datetime

DEFAULT_PATH = os.path.join(os.path.dirname(__file__), "data", "weekly_sales.csv")


def parse_week(text):
    """Parse a week_start value from the export.

    The export writes dates day-first, e.g. "13/01/2025" is 13 January 2025.
    Returns a datetime.date.
    """
    return datetime.strptime(text.strip(), "%m/%d/%Y").date()


def parse_units(text):
    # units can come through blank for stores that did not report
    if text is None or text.strip() == "":
        return 0
    return int(float(text))


def load_sales(path=DEFAULT_PATH):
    """Read the CSV and return a list of dicts with typed fields."""
    rows = []
    with open(path, newline="") as fh:
        for raw in csv.DictReader(fh):
            row = {}
            row["week_start"] = parse_week(raw["week_start"])
            row["store"] = raw["store"]
            row["sku"] = raw["sku"]
            row["product"] = raw["product"]
            row["units"] = parse_units(raw["units"])
            row["promo_type"] = raw.get("promo_type", "") or ""
            rows.append(row)
    return rows


def series_for(rows, store, sku):
    """Units for one store/sku, oldest week first."""
    picked = [r for r in rows if r["store"] == store and r["sku"] == sku]
    picked.sort(key=lambda r: r["week_start"])
    return [r["units"] for r in picked]
