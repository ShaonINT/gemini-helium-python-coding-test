# retail_forecast

Small weekly sales forecasting project for five stores. Synthetic data.

- `generate_data.py` writes `data/weekly_sales.csv` (fixed seed)
- `loader.py` reads the export, `promo.py` flags promotions
- `features.py` lags and rolling means, `baseline.py` seasonal-naive forecast
- `metrics.py` WAPE / MAPE / bias, `report.py` weekly summary table

Run the tests with `python3 -m pytest`.
