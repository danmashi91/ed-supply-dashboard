# Data documentation

All data in this folder are **synthetic**. They were produced by `code/generate_and_validate.py` (random seed 20261009, assumption version v1.1-2026-10-19) and by `code/train_predictive_models.py`. They contain no patient, staff, supplier, or hospital records.

## Source and provenance

- **ED arrivals** are Poisson draws around a baseline of 185 patients per day, adjusted by weekday multipliers (0.91 on Sunday to 1.04 on Monday), a ±7% annual cycle, a 12% holiday reduction (January 1, July 4, December 25), a small upward trend, six multi-day surge episodes (4 to 10 days, +18% to +38%), and eight one-day spikes (+45% to +70%).
- **Item demand** is a Poisson draw with mean = that day's arrivals × the item's use rate. Unmet demand is carried forward as a backorder.
- **Inventory** follows a periodic-review rule: orders on Mondays and Thursdays (or any day the risk proxy reaches 0.50), ordering up to forecast daily demand × (lead time + safety-stock days + 4-day review period), rounded up to case packs. Each order has an 8% chance of arriving 2 to 6 days late and otherwise a 5% chance of being short-shipped at 30% to 70% of the ordered quantity.
- **Item assumptions** (use rates, lead times, case packs, costs, service targets, safety-stock days) were constructed manually and are labeled `source_status = manually_constructed_assumption` in `raw/item_assumptions.csv`.
- **Published benchmarks** were used only to check plausibility (arrival scale, weekday pattern, shortage frequency); see `docs/synthetic_data_benchmarks.md`. Use rates, lead times, and surge sizes have no independent benchmark.

## Files, grain, and size

| File | Grain | Rows × columns | Produced by | Contents |
|---|---|---|---|---|
| `raw/generated_ed_arrivals.csv` | date | 731 × 8 | generator | Daily arrivals, expected-arrival parameter, weekday, weekend, holiday, and surge flags |
| `raw/item_assumptions.csv` | item | 8 × 12 | generator | Use rate, variability, lead time, case pack, unit cost, service target, safety-stock days |
| `intermediate/item_day_operations.csv` | date × item | 5,848 × 28 | generator | Staging copy of the item-day table, kept for traceability (identical to the final table) |
| `final/inventory_decision_daily.csv` | date × item | 5,848 × 28 | generator | Validated item-day table: demand, issues, backorders, stock, open orders, forecasts, days of supply, risk proxy, recommended actions |
| `final/scenario_comparison.csv` | date × item × scenario | 17,544 × 10 | generator | Low, base, and high demand scenarios |
| `final/validation_results.csv` | check | 13 × 6 | generator | The 13 generator-level checks and their results (all PASS) |
| `modeling/model_dataset.csv` | date × item | 5,792 × 20 | training script | Predictors and the two seven-day targets; December 25–31, 2025 are excluded because their seven-day outcomes are incomplete |
| `modeling/evaluation_predictions.csv` | date × item (2025) | 2,864 × 11 | training script | 2025 holdout predictions, errors, shortage probabilities, and alert flags |
| `modeling/error_analysis.csv` | segment | 27 × 14 | training script | Performance by item, surge status, demand band, and supplier event |
| `modeling/global_importance.csv` | predictor | 11 × 4 | training script | Permutation importance for both models |

## Variables

Every field in the final tables is defined in `docs/data_dictionary.csv` (field name, dataset, definition, data type, provenance). The two prediction targets are:

- `target_demand_next_7d`: units requested during days *t* + 1 to *t* + 7.
- `target_shortage_next_7d`: 1 if any backorder occurs during days *t* + 1 to *t* + 7, otherwise 0.

Predictors use only information available by the end of day *t*.

## Transformations

1. Generate daily arrivals (`raw/generated_ed_arrivals.csv`) and item assumptions (`raw/item_assumptions.csv`).
2. Simulate item demand, receipts, issues, backorders, and orders day by day to build the item-day table (`intermediate/`, then `final/inventory_decision_daily.csv`).
3. Derive the low, base, and high scenarios and run the 13 validation checks (`final/`).
4. Build the modeling dataset with lagged and rolling predictors and the seven-day targets (`modeling/model_dataset.csv`).
5. Select models on 2024, refit on all of 2024, and evaluate on 2025 (`modeling/evaluation_predictions.csv`, `modeling/error_analysis.csv`, `models/`).

## Access, permissions, and sensitive information

- The data are synthetic and carry no access restrictions; they may be shared and reused for teaching and review.
- No personal health information was used. MIMIC-IV is cited in the report only as context and was not accessed for this project.
- User-testing records (`docs/user_testing_results.md`) describe participants by general role only, with no names or contact details. Screenshots show synthetic data only.
- Applying this pipeline to real hospital data would require a data-use agreement, de-identification review, and institutional approval before any data enter the repository.

## Regenerating and expected variability

```bash
python code/generate_and_validate.py      # about 1 second; rewrites raw/, intermediate/, final/
python code/train_predictive_models.py    # about 20 seconds; rewrites modeling/ and models/
```

Generation is deterministic: on December 6, 2026, a clean rerun (Python 3.13, scikit-learn 1.7.2) reproduced every CSV file and `models/model_metadata.json` exactly. The saved `.joblib` model files can differ at the byte level between runs or library builds without changing any reported metric.
