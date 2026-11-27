# Pre-registration: h03_mean_reversion_1h (hourly)
Companion of `h03_mean_reversion.md`; that file's hypothesis, rationale, signal definitions, selection rule, validation criteria,
TEST conditions, sensitivity section, falsification and caveats apply IN FULL. Only the interval/grid/MIN_RT differ:
Interval 1h; model in {rsi,zscore,bollinger,ou}, k in {1,2}, n in {24,72,168} hours (24 configs); MIN_RT = 30.
Written before any h03 run. Family `mean_reversion` (shared trial count).

```json
{
  "selection_metric": "sharpe",
  "criteria_cost_preset": "firi",
  "validation_criteria": {"min_sharpe": 0.5, "min_net_cagr": 0.04, "min_excess_cagr_vs_bh": 0.0, "max_drawdown": 0.40, "min_round_trips": 30},
  "test_criteria": {"min_net_cagr": 0.04, "min_dsr": 0.95},
  "capital_nok": 100000,
  "tax": {"method": "FIFO", "loss_mode": "carry_forward", "rate": 0.22}
}
```
