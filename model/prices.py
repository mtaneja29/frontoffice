"""Hypothetical player prices. There is no licensed salary source, so none are real."""

import pandas as pd

# (players in the tier, price each). Everyone after the last tier costs LOWEST_PRICE.
PRICE_TIERS = [(30, 40), (30, 30), (60, 20), (90, 10), (120, 4)]
LOWEST_PRICE = 1


def tier_prices(ranked_by: pd.Series) -> pd.Series:
    """Price players by rank: the 30 highest cost 40, the next 30 cost 30, and so on."""
    order = ranked_by.sort_values(ascending=False, kind="stable").index
    prices = pd.Series(LOWEST_PRICE, index=order, name="price")
    start = 0
    for size, price in PRICE_TIERS:
        prices.iloc[start : start + size] = price
        start += size
    return prices.reindex(ranked_by.index)
