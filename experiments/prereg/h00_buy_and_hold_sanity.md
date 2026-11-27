# Pre-registration: h00_buy_and_hold_sanity (PLUMBING ONLY)

Hypothesis: none. This is the buy-and-hold benchmark run through the full pipeline to test the engine. Criteria are
deliberately trivial so that the TEST stage is exercised exactly once.

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "kraken_base",
  "validation_criteria": {"min_sharpe": -10.0},
  "test_criteria": {"min_net_cagr": -1.0, "min_dsr": 0.0},
  "capital_nok": 100000
}
```
