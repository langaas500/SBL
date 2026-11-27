"""Abstract exchange interface STUB. No credentials handling, no network code, no live trading.

Exists only so that future execution adapters have a typed contract; the research engine never imports an implementation.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class OrderRequest:
    symbol: str
    side: str            # 'buy' | 'sell'
    quantity: float
    order_type: str      # 'market' | 'limit'
    limit_price: Optional[float] = None


@dataclass(frozen=True)
class OrderAck:
    order_id: str
    status: str


class Exchange(ABC):
    @abstractmethod
    def get_ticker(self, symbol: str) -> Dict[str, float]: ...
    @abstractmethod
    def get_orderbook(self, symbol: str, depth: int = 10) -> Dict[str, List[List[float]]]: ...
    @abstractmethod
    def place_order(self, req: OrderRequest) -> OrderAck: ...
    @abstractmethod
    def cancel_order(self, order_id: str) -> bool: ...
    @abstractmethod
    def get_balances(self) -> Dict[str, float]: ...
