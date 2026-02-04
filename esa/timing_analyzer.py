"""Entry timing analysis for strangle positions."""

from models import TimingSignals


class TimingAnalyzer:
    """Analyzes entry timing for strangles."""

    def analyze_timing(
        self,
        days_to_earnings: int,
        implied_move: float,
        hist_move: float,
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
