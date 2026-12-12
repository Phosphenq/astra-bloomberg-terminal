"""Zero-key public financial data connectors with deterministic offline snapshot fallback."""

from astraterm.data.crypto import get_crypto_candles, get_crypto_orderbook_analytics
from astraterm.data.equities import (
    get_equity_candles,
    get_equity_quote,
    get_multi_asset_screener,
)
from astraterm.data.polymarket import (
    get_macro_prediction_markets,
    scan_outcome_arbitrage,
)
from astraterm.data.sec_edgar import (
    compute_forensic_quality_flags,
    get_company_financials,
    get_recent_filings,
)
from astraterm.data.sentiment_and_news import (
    get_fear_and_greed_index,
    get_market_news_wire,
)
from astraterm.data.treasury import get_yield_curve
from astraterm.data.wallstreet_2027 import (
    compute_2027_consensus_matrix,
    list_bank_outlooks,
)

__all__ = [
    "get_equity_candles",
    "get_equity_quote",
    "get_multi_asset_screener",
    "get_crypto_candles",
    "get_crypto_orderbook_analytics",
    "get_company_financials",
    "get_recent_filings",
    "compute_forensic_quality_flags",
    "get_fear_and_greed_index",
    "get_market_news_wire",
    "get_yield_curve",
    "get_macro_prediction_markets",
    "scan_outcome_arbitrage",
    "list_bank_outlooks",
    "compute_2027_consensus_matrix",
]
