# Demand forecasting

Monthly demand per product, forecast only from months that came before.

## How accurate it is

Measured on the last 12 months of data (2024), each forecast 1 to 3 months ahead:

| Method | Accuracy (100% − WAPE) |
|--------|------------------------|
| Method in use (`product_average`) | **82.7%** |
| Repeating last month's sales | 76.6% |

The numbers come from `model_metrics.json`, which every training run rewrites.

Earlier versions reported R² = 0.9984 and WAPE = 1.51%. Those figures were wrong: the features
included sales, revenue and stock of the very month being predicted, which are not known when a
forecast is made.

## How it works

1. `monthly_histories` turns daily sales into full months, with zeros for months without sales.
   An unfinished last month is dropped.
2. `make_features` builds the features of one month from earlier months of the same product.
   Training and prediction share this function.
3. `evaluate` backtests four methods: the product's average, a seasonal average, XGBoost and a
   blend. It picks the best one on the older months and reports its score on the last 12.
4. The chosen method is fitted on all months and saved.

On the current data a plain average per product scores best on the older months, so forecasts are
the same for every month ahead. The data has no usable trend or seasonality. When new sales give
XGBoost an edge, the next training run selects it.

## Usage

```bash
python -m ml_platform.models.demand_forecasting_pipeline
```

```python
from ml_platform.models.demand_forecasting_pipeline import ForecastModel

model = ForecastModel.load()
model.predict("BL_KIT", n_months=3)   # first month after the data ends
model.predict_all(n_months=6)
model.metrics["accuracy_pct"]
```

`predict` never writes files. `save_forecast` writes `future_forecast.csv`.

## Forecast columns

`product_id`, `period`, `predicted_demand`, `confidence_level`, `demand_trend`, `current_stock`,
`stock_risk_level`, `recommended_order_qty`, `supplier_score`, `best_supplier`, `lead_time_days`,
`delay_risk`, `avg_delay`, `profit_margin`, `revenue_forecast`, `demand_low`, `demand_high`.

- `confidence_level` is the product's accuracy in the backtest. It is empty for months further
  ahead than the backtest covers (36).
- `demand_low` to `demand_high` held 8 out of 10 backtested months.

## Files

| File | In git |
|------|--------|
| `demand_model_pipeline.pkl` | No. The backend trains it on first start if it is missing |
| `model_metrics.json`, `future_forecast.csv`, `shap_summary.csv` | Yes, rewritten by training |
