# Pre-registration: h03_intraday_momrev (hourly intraday momentum vs reversal)
Companion of `h03_mean_reversion.md`; that file's hypothesis, rationale, signal definitions, selection rule, validation criteria,
TEST conditions, sensitivity section, falsification and caveats apply IN FULL. Only the interval/grid/MIN_RT differ:
Interval 1h; model in {mom,rev}, n in {4,24} h, k in {1,2}, hold in {4,24} h (16 configs) with trigger definition in the parent file; MIN_RT = 30. Expected sign: two-sided prior (published evidence mixed); the pre-declared selection simply picks the best TRAIN Sharpe config of either sign.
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
