"""Institutional valuation, risk, fat-tail simulation, indicators, backtester, Excel & Pine Script v6."""

from astraterm.quant.backtest import SUPPORTED_STRATEGIES, run_strategy_backtest
from astraterm.quant.dcf import (
    build_sensitivity_matrix,
    calculate_wacc,
    run_two_stage_dcf,
    solve_reverse_dcf,
)
from astraterm.quant.excel_export import export_dcf_workbook
from astraterm.quant.indicators import (
    atr,
    bollinger_bands,
    build_ai_agent_signal_packet,
    compute_volume_profile,
    detect_chart_structure,
    detect_supply_demand_zones,
    ema,
    macd,
    rolling_vwap,
    rsi,
    sma,
    trend_ribbon,
)
from astraterm.quant.monte_carlo import simulate_price_cone
from astraterm.quant.pinescript import (
    compile_astra_pinescript_v6,
    validate_pinescript_v6_syntax,
)
from astraterm.quant.risk import (
    calmar_ratio,
    compute_full_risk_report,
    compute_return_series,
    cornish_fisher_var,
    deflated_sharpe_ratio,
    fractional_kelly,
    historical_var_cvar,
    hurst_exponent,
    max_drawdown_details,
    probabilistic_sharpe_ratio,
    sharpe_ratio,
    sortino_ratio,
)

__all__ = [
    "SUPPORTED_STRATEGIES",
    "run_strategy_backtest",
    "calculate_wacc",
    "run_two_stage_dcf",
    "build_sensitivity_matrix",
    "solve_reverse_dcf",
    "export_dcf_workbook",
    "simulate_price_cone",
    "compute_return_series",
    "sharpe_ratio",
    "sortino_ratio",
    "calmar_ratio",
    "max_drawdown_details",
    "historical_var_cvar",
    "cornish_fisher_var",
    "probabilistic_sharpe_ratio",
    "deflated_sharpe_ratio",
    "hurst_exponent",
    "fractional_kelly",
    "compute_full_risk_report",
    "sma",
    "ema",
    "trend_ribbon",
    "rsi",
    "macd",
    "bollinger_bands",
    "atr",
    "rolling_vwap",
    "compute_volume_profile",
    "detect_supply_demand_zones",
    "detect_chart_structure",
    "build_ai_agent_signal_packet",
    "compile_astra_pinescript_v6",
    "validate_pinescript_v6_syntax",
]
