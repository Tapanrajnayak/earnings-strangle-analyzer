#!/usr/bin/env python3
"""
Enhanced Earnings Strangle System - Automated strike selection and timing analysis.

REFACTORED to use options_core library for improved modularity and features.

New features added:
- Theta decay analysis
- IV crush prediction
- Percentage-based spread evaluation
- Long vs short recommendations
- Greeks calculation

Usage:
    analyzer = EarningsStrangleAnalyzer(["AAPL", "MSFT", "GOOGL"])
    results = analyzer.analyze_all()
    analyzer.print_summary(results)
"""

from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple
import math
import numpy as np
import pandas as pd

# Use python-options-core library modules
from models import (
    OptionData,
    StranglePosition,
    TimingSignals,
    AnalysisResult,
    OptionType,
    PositionType
)
from data_providers import YFinanceProvider, MarketDataProvider
from greeks import ThetaAnalyzer, calculate_strangle_greeks
from volatility import IVCrushAnalyzer
from spreads import SpreadEvaluator
from strategies import PositionComparator
from strike_selection import StrikeSelector


# ============================================================================
# STRIKE SELECTION STRATEGY (kept for backward compatibility)
# ============================================================================

class ImpliedMoveStrikeSelector(StrikeSelector):
    """Select strikes based on multiples of implied move."""

    def __init__(self, multipliers: Optional[List[float]] = None):
        self.multipliers = multipliers or [1.0, 1.5, 2.0]

    def select_strikes(self, spot: float, calls: pd.DataFrame, puts: pd.DataFrame, **kwargs) -> List[Tuple[float, float]]:
        """
        Select strike pairs based on implied move multiples.

        Args:
            spot: Current spot price
            calls: Call option chain
            puts: Put option chain
            **kwargs: Must include 'implied_move'
        """
        implied_move = kwargs.get('implied_move', 0.05)

        # Filter for liquidity
        liquid_puts = puts[puts["openInterest"] > 10].copy()
        liquid_calls = calls[calls["openInterest"] > 10].copy()

        strike_pairs = []
        for mult in self.multipliers:
            move_dollars = spot * implied_move * mult
            put_target = spot - move_dollars
            call_target = spot + move_dollars

            # Find nearest strikes
            put_strike = self._find_nearest_strike(liquid_puts, put_target, "put")
            call_strike = self._find_nearest_strike(liquid_calls, call_target, "call")

            if put_strike and call_strike and put_strike < call_strike:
                strike_pairs.append((put_strike, call_strike))

        return strike_pairs


# ============================================================================
# VOLATILITY ANALYZER
# ============================================================================

class VolatilityAnalyzer:
    """Analyzes realized and implied volatility."""

    def __init__(self, provider: MarketDataProvider):
        self.provider = provider

    def calculate_realized_vol(self, ticker: str, window: int = 30) -> float:
        """Calculate annualized realized volatility."""
        try:
            hist = self.provider.get_historical_prices(ticker, period="3mo")
            if hist.empty:
                return 0.30

            returns = hist.pct_change().dropna()
            daily_vol = returns.std()
            annual_vol = daily_vol * math.sqrt(252)
            return float(annual_vol)
        except Exception:
            return 0.30  # Default fallback

    def calculate_implied_move(self, calls: pd.DataFrame, puts: pd.DataFrame, spot: float) -> float:
        """Calculate implied move from ATM straddle."""
        # Find ATM strikes
        atm_call = calls.iloc[(calls["strike"] - spot).abs().argsort()[:1]]
        atm_put = puts.iloc[(puts["strike"] - spot).abs().argsort()[:1]]

        if atm_call.empty or atm_put.empty:
            return 0.05

        # Straddle price
        call_mid = (atm_call["bid"].iloc[0] + atm_call["ask"].iloc[0]) / 2
        put_mid = (atm_put["bid"].iloc[0] + atm_put["ask"].iloc[0]) / 2
        straddle = call_mid + put_mid

        return straddle / spot

    def get_historical_earnings_moves(self, ticker: str, quarters: int = 4) -> float:
        """Get average historical earnings move."""
        try:
            earnings_history = self.provider.get_earnings_history(ticker, quarters)
            if earnings_history:
                moves = [abs(move) for _, move in earnings_history]
                return sum(moves) / len(moves) if moves else 0.05
            return 0.05
        except Exception:
            return 0.05


# ============================================================================
# TIMING ANALYZER (Enhanced with new features)
# ============================================================================

class TimingAnalyzer:
    """Analyzes entry timing for strangles."""

    def __init__(self, vol_analyzer: VolatilityAnalyzer):
        self.vol_analyzer = vol_analyzer

    def analyze_timing(
        self,
        ticker: str,
        earnings_date: Optional[datetime],
        days_to_earnings: int,
        implied_move: float,
        hist_move: float,
        realized_vol: float,
        spread_quality_rating: str
    ) -> TimingSignals:
        """Generate timing signals for entry."""
        signals = []

        # IV elevation check
        implied_vs_hist = implied_move / hist_move if hist_move > 0 else 1.0
        iv_doubled = implied_vs_hist > 2.0

        if iv_doubled:
            signals.append(f"⚠️ IV elevated: {implied_vs_hist:.1f}x historical")

        # Days to earnings assessment
        timing_score = 0
        if 2 <= days_to_earnings <= 3:
            signals.append(f"✓ PERFECT timing: {days_to_earnings} days to earnings")
            timing_score = 3
        elif days_to_earnings == 1:
            signals.append(f"⏰ Last minute: {days_to_earnings} day to earnings")
            timing_score = 2
        elif 4 <= days_to_earnings <= 5:
            signals.append(f"✓ Good timing: {days_to_earnings} days to earnings")
            timing_score = 2
        elif days_to_earnings > 5:
            signals.append(f"○ Early entry: {days_to_earnings} days out - more theta decay")
            timing_score = 2
        else:
            signals.append(f"⚠️ Too close: {days_to_earnings} days")
            timing_score = 0

        # Overall timing
        if timing_score == 3 and spread_quality_rating in ["excellent", "good"]:
            overall = "perfect"
        elif timing_score >= 2 and implied_vs_hist <= 1.2 and spread_quality_rating != "poor":
            overall = "good"
        elif timing_score >= 1 and spread_quality_rating != "poor":
            overall = "acceptable"
        elif spread_quality_rating == "poor" or (iv_doubled and implied_vs_hist > 1.3):
            overall = "avoid"
        else:
            overall = "risky"

        return TimingSignals(
            days_to_event=days_to_earnings,
            iv_doubled=iv_doubled,
            implied_vs_historical=implied_vs_hist,
            spread_quality=spread_quality_rating,
            overall_timing=overall,
            signals=signals
        )


# ============================================================================
# MONTE CARLO SIMULATOR
# ============================================================================

class MonteCarloSimulator:
    """Simulates option outcomes using geometric Brownian motion."""

    def __init__(self, n_sims: int = 30000):
        self.n_sims = n_sims

    def simulate_strangle_pnl(
        self,
        spot: float,
        strangle: StranglePosition,
        annual_vol: float,
        days: int,
        position_type: str = "long"
    ) -> Dict:
        """Simulate P&L distribution for strangle."""
        T = max(days / 252.0, 1/252.0)
        sigma_T = annual_vol * math.sqrt(T)
        drift = -0.5 * annual_vol**2 * T

        Z = np.random.normal(size=self.n_sims)
        ST = spot * np.exp(drift + sigma_T * Z)

        # Calculate payoffs
        call_payoff = np.maximum(ST - strangle.call_strike, 0.0)
        put_payoff = np.maximum(strangle.put_strike - ST, 0.0)
        total_payoff = call_payoff + put_payoff

        premium = strangle.total_premium

        if position_type == "long":
            pnl = total_payoff - premium
        else:
            pnl = premium - total_payoff

        return {
            "prob_profit": float((pnl > 0).mean()),
            "mean_pnl": float(pnl.mean()),
            "median_pnl": float(np.median(pnl)),
            "std_pnl": float(pnl.std()),
            "max_gain": float(pnl.max()),
            "max_loss": float(pnl.min()),
            "pct_5": float(np.percentile(pnl, 5)),
            "pct_25": float(np.percentile(pnl, 25)),
            "pct_75": float(np.percentile(pnl, 75)),
            "pct_95": float(np.percentile(pnl, 95)),
            "breakeven_up": strangle.call_strike + premium,
            "breakeven_down": strangle.put_strike - premium
        }


# ============================================================================
# MAIN ANALYZER (Enhanced with new options_core features)
# ============================================================================

class EarningsStrangleAnalyzer:
    """
    Main orchestrator for earnings strangle analysis.

    ENHANCED with options_core library:
    - Theta decay analysis
    - IV crush prediction
    - Percentage-based spread evaluation
    - Long vs short recommendations
    - Greeks calculation
    """

    def __init__(
        self,
        tickers: List[str],
        provider: Optional[MarketDataProvider] = None,
        strike_selector: Optional[StrikeSelector] = None,
        n_sims: int = 30000,
        enable_enhanced_features: bool = True
    ):
        """
        Args:
            tickers: List of ticker symbols to analyze
            provider: Market data provider (default: YFinanceProvider)
            strike_selector: Strike selection strategy
            n_sims: Number of Monte Carlo simulations
            enable_enhanced_features: Enable theta, IV crush, spreads analysis (default: True)
        """
        self.tickers = tickers
        self.provider = provider or YFinanceProvider()
        self.strike_selector = strike_selector or ImpliedMoveStrikeSelector()
        self.vol_analyzer = VolatilityAnalyzer(self.provider)
        self.timing_analyzer = TimingAnalyzer(self.vol_analyzer)
        self.simulator = MonteCarloSimulator(n_sims)

        # NEW: Enhanced features from options_core
        self.enable_enhanced = enable_enhanced_features
        if self.enable_enhanced:
            self.theta_analyzer = ThetaAnalyzer()
            self.iv_analyzer = IVCrushAnalyzer(self.provider)
            self.spread_evaluator = SpreadEvaluator()
            self.position_comparator = PositionComparator()

    def analyze_ticker(self, ticker: str, expiry: Optional[str] = None) -> List[AnalysisResult]:
        """Analyze a single ticker, return results for multiple strike combinations."""

        print(f"\n{'='*60}")
        print(f"Analyzing {ticker}...")
        print(f"{'='*60}")

        try:
            # Get spot price
            spot = self.provider.get_spot_price(ticker)
            print(f"Spot: ${spot:.2f}")

            # Get earnings date
            earnings_date = self.provider.get_earnings_date(ticker)
            if earnings_date:
                print(f"Next Earnings: {earnings_date.strftime('%Y-%m-%d')}")

            # Determine expiry
            if not expiry:
                expiry = self._find_optimal_expiry(ticker, earnings_date)

            exp_date = datetime.strptime(expiry, "%Y-%m-%d")
            days_to_expiry = (exp_date.date() - datetime.now(timezone.utc).date()).days
            print(f"Expiry: {expiry} ({days_to_expiry} days)")

            # Get option chains
            calls, puts = self.provider.get_option_chain(ticker, expiry)

            # Calculate metrics
            implied_move = self.vol_analyzer.calculate_implied_move(calls, puts, spot)
            hist_move = self.vol_analyzer.get_historical_earnings_moves(ticker)
            realized_vol = self.vol_analyzer.calculate_realized_vol(ticker)

            print(f"Implied Move: {implied_move:.2%}")
            print(f"Historical Avg Move: {hist_move:.2%}")
            print(f"Realized Vol: {realized_vol:.2%}")

            # NEW: IV crush analysis
            if self.enable_enhanced:
                avg_iv = (calls['impliedVolatility'].mean() + puts['impliedVolatility'].mean()) / 2
                iv_forecast = self.iv_analyzer.analyze_iv_crush(ticker, avg_iv)
                print(f"IV Elevation: +{iv_forecast.iv_elevation_pct:.0f}%")

            # Select strikes
            strike_pairs = self.strike_selector.select_strikes(
                spot, calls, puts, implied_move=implied_move
            )
            print(f"\nEvaluating {len(strike_pairs)} strike combinations...")

            results = []
            for put_strike, call_strike in strike_pairs:
                try:
                    result = self._analyze_strangle(
                        ticker, spot, earnings_date, expiry, days_to_expiry,
                        implied_move, hist_move, realized_vol,
                        calls, puts, put_strike, call_strike
                    )
                    if result:
                        results.append(result)
                except Exception as e:
                    print(f"  ⚠️ Error analyzing ${put_strike:.0f}/${call_strike:.0f}: {e}")

            return results

        except Exception as e:
            print(f"Error analyzing {ticker}: {e}")
            return []

    def _analyze_strangle(
        self,
        ticker: str,
        spot: float,
        earnings_date: Optional[datetime],
        expiry: str,
        days_to_expiry: int,
        implied_move: float,
        hist_move: float,
        realized_vol: float,
        calls: pd.DataFrame,
        puts: pd.DataFrame,
        put_strike: float,
        call_strike: float
    ) -> Optional[AnalysisResult]:
        """Analyze a specific strike pair."""

        # Get option data
        put_row = puts[puts["strike"] == put_strike]
        call_row = calls[calls["strike"] == call_strike]

        if put_row.empty or call_row.empty:
            return None

        # Create OptionData objects (using new models)
        put_option = self._create_option_data(put_row, OptionType.PUT)
        call_option = self._create_option_data(call_row, OptionType.CALL)

        # Create strangle (using new models)
        strangle = StranglePosition(
            put_strike=put_strike,
            call_strike=call_strike,
            put_option=put_option,
            call_option=call_option,
            position_type=PositionType.LONG
        )

        # NEW: Enhanced spread evaluation
        if self.enable_enhanced:
            spread_quality = self.spread_evaluator.evaluate_strangle(strangle, contracts=1)
            spread_quality_rating = spread_quality.rating
        else:
            # Fallback to old method
            max_spread = strangle.max_spread
            if max_spread <= 0.30:
                spread_quality_rating = "excellent"
            elif max_spread <= 0.50:
                spread_quality_rating = "good"
            elif max_spread <= 0.75:
                spread_quality_rating = "acceptable"
            else:
                spread_quality_rating = "poor"

        # Calculate days to earnings
        if earnings_date:
            days_to_earnings = (earnings_date.date() - datetime.now(timezone.utc).date()).days
        else:
            days_to_earnings = days_to_expiry

        # Timing analysis
        timing = self.timing_analyzer.analyze_timing(
            ticker, earnings_date, days_to_earnings,
            implied_move, hist_move, realized_vol,
            spread_quality_rating
        )

        # Monte Carlo simulation
        monte_carlo = self.simulator.simulate_strangle_pnl(
            spot, strangle, realized_vol, days_to_expiry
        )

        # Recommendation
        if timing.overall_timing == "perfect" and monte_carlo["prob_profit"] > 0.40:
            recommendation = "STRONG BUY"
        elif timing.overall_timing in ["perfect", "good"] and monte_carlo["prob_profit"] > 0.35:
            recommendation = "BUY"
        elif timing.overall_timing == "avoid" or spread_quality_rating == "poor":
            recommendation = "AVOID"
        else:
            recommendation = "WAIT"

        # NEW: Enhanced analysis
        greeks = None
        theta_profile = None
        iv_crush_forecast = None
        strategy_comparison = None

        if self.enable_enhanced:
            # Calculate Greeks
            greeks = calculate_strangle_greeks(
                spot=spot,
                put_strike=put_strike,
                call_strike=call_strike,
                days_to_expiry=days_to_expiry,
                put_mid=put_option.mid,
                call_mid=call_option.mid,
                put_iv=put_option.implied_volatility,
                call_iv=call_option.implied_volatility,
                position_type="long"
            )

            # Theta analysis
            theta_profile = self.theta_analyzer.analyze_theta_profile(
                strangle=strangle,
                spot=spot,
                days_to_expiry=days_to_expiry,
                expected_edge_pct=0.15
            )

            # IV crush forecast
            avg_iv = (put_option.implied_volatility + call_option.implied_volatility) / 2
            iv_crush_forecast = self.iv_analyzer.analyze_iv_crush(ticker, avg_iv)

            # Long vs short comparison
            strategy_comparison = self.position_comparator.compare_strategies(
                strangle=strangle,
                spot=spot,
                iv_crush_forecast=iv_crush_forecast,
                theta_profile=theta_profile,
                spread_quality=spread_quality if self.enable_enhanced else None,
                expected_move_pct=implied_move,
                historical_earnings_vol=hist_move
            )

            # Update recommendation based on enhanced analysis
            if strategy_comparison.recommendation in ["LONG", "SHORT"]:
                recommendation = strategy_comparison.recommendation

        # Create AnalysisResult (using new models)
        return AnalysisResult(
            ticker=ticker,
            spot=spot,
            event_date=earnings_date,
            expiry_date=datetime.strptime(expiry, "%Y-%m-%d"),
            days_to_expiry=days_to_expiry,
            implied_move=implied_move,
            historical_avg_move=hist_move,
            annualized_vol=realized_vol,
            strangle=strangle,
            timing=timing,
            greeks=greeks,
            theta_profile=theta_profile,
            iv_crush_forecast=iv_crush_forecast,
            spread_quality=spread_quality if self.enable_enhanced else None,
            monte_carlo=monte_carlo,
            strategy_comparison=strategy_comparison,
            recommendation=recommendation,
            recommendation_reason=strategy_comparison.reason if strategy_comparison else f"Timing: {timing.overall_timing}, Win prob: {monte_carlo['prob_profit']:.1%}"
        )

    def _create_option_data(self, row_df: pd.DataFrame, option_type: OptionType) -> OptionData:
        """Create OptionData from DataFrame row."""
        row = row_df.iloc[0]
        bid = row["bid"]
        ask = row["ask"]
        mid = (bid + ask) / 2
        last = row.get("last", mid) if "last" in row_df.columns and not pd.isna(row.get("last")) else mid

        return OptionData(
            strike=row["strike"],
            option_type=option_type,
            bid=bid,
            ask=ask,
            mid=mid,
            last=last,
            volume=int(row["volume"]),
            open_interest=int(row["openInterest"]),
            implied_volatility=row["impliedVolatility"]
        )

    def _find_optimal_expiry(self, ticker: str, earnings_date: Optional[datetime]) -> str:
        """Find optimal option expiry."""
        expiries = self.provider.get_available_expiries(ticker)

        if not expiries:
            raise ValueError(f"No option expiries available for {ticker}")

        if earnings_date:
            # Find expiry 1 week after earnings
            target = earnings_date + timedelta(days=7)
            best = None
            min_diff = float('inf')

            for exp in expiries:
                exp_date = datetime.strptime(exp, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                if exp_date > earnings_date:
                    diff = abs((exp_date - target).days)
                    if diff < min_diff:
                        min_diff = diff
                        best = exp

            if best:
                return best

        # Fallback: find expiry ~30 days out
        today = datetime.now(timezone.utc)
        for exp in expiries:
            exp_date = datetime.strptime(exp, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            days = (exp_date - today).days
            if 20 <= days <= 45:
                return exp

        # Last resort: return first available
        return expiries[min(2, len(expiries) - 1)]

    def analyze_all(self) -> Dict[str, List[AnalysisResult]]:
        """Analyze all tickers."""
        results = {}
        for ticker in self.tickers:
            results[ticker] = self.analyze_ticker(ticker, expiry="2025-12-19")
        return results

    def print_summary(self, results: Dict[str, List[AnalysisResult]]):
        """Print analysis summary with enhanced features."""
        print("\n" + "=" * 80)
        print("EARNINGS STRANGLE ANALYSIS SUMMARY")
        print("=" * 80)

        for ticker, ticker_results in results.items():
            if not ticker_results:
                print(f"\n{ticker}: No viable opportunities")
                continue

            print(f"\n{ticker}: {len(ticker_results)} opportunities")
            print("-" * 80)

            # Show top result
            for result in ticker_results:
                print(f"  Spot: ${result.spot:.2f}")
                print(f"  Strangle: ${result.strangle.put_strike:.0f} PUT / ${result.strangle.call_strike:.0f} CALL")
                print(f"  Premium: ${result.strangle.total_premium:.2f}")
                print(f"  Recommendation: {result.recommendation}")
    
                if self.enable_enhanced:
                    # Enhanced output
                    if result.theta_profile:
                        print(f"  Daily Theta: ${result.theta_profile.daily_theta:.2f} ({result.theta_profile.theta_pct:.1f}%)")
    
                    if result.iv_crush_forecast:
                        print(f"  IV Elevation: +{result.iv_crush_forecast.iv_elevation_pct:.0f}%")
    
                    if result.spread_quality:
                        print(f"  Spread Quality: {result.spread_quality.rating.upper()}")
    
                    if result.strategy_comparison:
                        print(f"  Strategy: {result.strategy_comparison.recommendation}")
                        print(f"  Reason: {result.strategy_comparison.reason}")
                else:
                    # Classic output
                    print(f"  Win Probability: {result.monte_carlo['prob_profit']:.1%}")
                    print(f"  Timing: {result.timing.overall_timing}")
                print("-" * 80)

# CLI interface
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Analyze earnings strangle opportunities")
    parser.add_argument("--tickers", nargs="+", required=True, help="Ticker symbols")
    parser.add_argument("--classic", action="store_true", help="Disable enhanced features (theta, IV crush, etc.)")

    args = parser.parse_args()

    # Run analysis
    analyzer = EarningsStrangleAnalyzer(
        args.tickers,
        enable_enhanced_features=not args.classic
    )
    results = analyzer.analyze_all()
    analyzer.print_summary(results)
