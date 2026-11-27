"""h00: the benchmark itself (always fully invested). PLUMBING TEST ONLY - not a hypothesis about an edge."""
import pandas as pd
from . import Hypothesis

HYPOTHESIS = Hypothesis(
    id="h00_buy_and_hold_sanity", family="sanity",
    description="Fully invested long position; used to test the pipeline (engine, costs, tax, splits, runner).",
    expected_sign=+1, param_grid={"w": [1.0]}, assets=["BTC"], interval="1d")


def signal(df: pd.DataFrame, params: dict) -> pd.Series:
    return pd.Series(float(params["w"]), index=df.index)
