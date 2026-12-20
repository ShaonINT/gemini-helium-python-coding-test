"""Generate the synthetic weekly sales CSV used by this project.

5 invented stores x 20 invented products x 104 weeks, fixed seed.
Dates are written day-first (DD/MM/YYYY), as the upstream export does.
"""
import csv
import math
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 20261218

STORES = ["Harbourside", "Millbrook", "Kestrel Park", "Oakhaven", "Fenwick Cross"]

PRODUCTS = [
    "Oat Granola 500g", "Sparkling Water 1L", "Wholemeal Loaf 800g", "Cheddar Block 400g",
    "Free Range Eggs 6pk", "Orange Juice 1L", "Basmati Rice 1kg", "Penne Pasta 500g",
    "Tomato Passata 500g", "Greek Yoghurt 500g", "Ground Coffee 227g", "Earl Grey Tea 80pk",
    "Dark Chocolate 100g", "Salted Crisps 150g", "Peanut Butter 340g", "Strawberry Jam 340g",
    "Dish Soap 500ml", "Kitchen Roll 4pk", "Laundry Liquid 1.5L", "Bin Bags 20pk",
]

PROMO_TYPES = ["", "PRICE_CUT", "MULTI_BUY_3FOR2", "MULTI_BUY_2FOR1"]

START = date(2024, 12, 30)  # Monday of ISO week 2025-W01
N_WEEKS = 104


def main(out_path="data/weekly_sales.csv"):
    rng = random.Random(SEED)
    rows = []
    for s_i, store in enumerate(STORES):
        store_scale = 0.8 + 0.1 * s_i
        for p_i, product in enumerate(PRODUCTS):
            sku = "SKU%03d" % (p_i + 1)
            base = rng.uniform(20, 120) * store_scale
            for w in range(N_WEEKS):
                week = START + timedelta(weeks=w)
                season = 1 + 0.25 * math.sin(2 * math.pi * w / 52.0)
                r = rng.random()
                promo = PROMO_TYPES[0] if r < 0.8 else PROMO_TYPES[1 + int((r - 0.8) / 0.2 * 3) % 3]
                uplift = 1.0 if promo == "" else rng.uniform(1.3, 1.9)
                units = max(0, int(round(base * season * uplift + rng.gauss(0, base * 0.12))))
                # a few discontinued weeks with zero sales
                if p_i == 19 and s_i == 4 and w >= 96:
                    units = 0
                rows.append({
                    "week_start": week.strftime("%d/%m/%Y"),
                    "store": store,
                    "sku": sku,
                    "product": product,
                    "units": units,
                    "promo_type": promo,
                })
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print("wrote %d rows to %s" % (len(rows), out_path))


if __name__ == "__main__":
    main()
