"""Main orchestrator for earnings strangle analysis."""

from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
import pandas as pd

from models import (
    OptionData,
    StranglePosition,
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

from esa.volatility_analyzer import VolatilityAnalyzer
from esa.timing_analyzer import TimingAnalyzer
from esa.monte_carlo import MonteCarloSimulator
from esa.strike_selector import ImpliedMoveStrikeSelector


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
        self.timing_analyzer = TimingAnalyzer()
        self.simulator = MonteCarloSimulator(n_sims)

        # Enhanced features from options_core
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

            # IV crush analysis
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

        # Create OptionData objects
        put_option = self._create_option_data(put_row, OptionType.PUT)
        call_option = self._create_option_data(call_row, OptionType.CALL)

        # Create strangle
        strangle = StranglePosition(
            put_strike=put_strike,
            call_strike=call_strike,
            put_option=put_option,
            call_option=call_option,
            position_type=PositionType.LONG
        )

        # Spread evaluation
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
            days_to_earnings, implied_move, hist_move,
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

        # Enhanced analysis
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

        # Create AnalysisResult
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
