"""Run h05 through the standard Runner with the taker-volume loader (the default loader drops taker_buy_base)."""
from cre.data import load_ohlcv_taker
from cre.runner import Runner

r = Runner(data_loader=lambda a, i: load_ohlcv_taker(a, i)).run("h05_orderbook_imbalance")
print(r["verdict"])
