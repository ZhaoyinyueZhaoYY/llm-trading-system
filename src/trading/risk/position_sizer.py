from __future__ import annotations

import math


def calculate_position_size(
    total_asset: float,
    current_price: float,
    max_pct: float,
    lot_size: int = 100,
) -> int:
    """Calculate the maximum position size in shares.

    Parameters
    ----------
    total_asset:
        Total portfolio value (cash + market value of holdings).
    current_price:
        Current price per share.
    max_pct:
        Maximum percentage of *total_asset* that may be allocated to
        this position (e.g. 0.3 for 30 %).
    lot_size:
        Minimum tradeable unit.  Defaults to 100 for A-shares.

    Returns
    -------
    int
        Number of shares, rounded down to the nearest *lot_size*.
        Returns 0 if the budget or price is non-positive.
    """
    if total_asset <= 0 or current_price <= 0 or max_pct <= 0:
        return 0

    budget = total_asset * max_pct
    raw_shares = budget / current_price
    lots = math.floor(raw_shares / lot_size)
    return lots * lot_size
