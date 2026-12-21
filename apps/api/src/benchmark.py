"""Compare the account with a benchmark on the dates both have a value."""
from datetime import date

from .metrics import number


def align(points: list[dict], prices: list[dict]) -> dict:
    """Both series start at 100 on the first matched date.

    `points` come from equity.daily_equity(); `prices` hold session_date and
    close. Nothing is carried forward: a weekend or a missing observation on
    either side is left out. Coverage counts weekdays with an account value.
    """
    closes = {row["session_date"]: number(row["close"]) for row in prices}
    account = {point["date"]: point["index"] for point in points if point["index"] is not None}
    matched = [day for day in sorted(account) if closes.get(day)]
    # A weekday without a price is either a market holiday or a gap.
    unmatched = [day for day in sorted(account) if not closes.get(day) and date.fromisoformat(day).weekday() < 5]
    first = matched[0] if matched else None
    series = [{"date": day, "account": round(account[day] / account[first] * 100, 4),
               "benchmark": round(closes[day] / closes[first] * 100, 4)} for day in matched]
    enough = len(series) > 1
    return {"status": "unavailable" if not enough else "partial" if unmatched else "complete",
            "series": series if enough else [], "matched_days": len(matched),
            "expected_days": len(matched) + len(unmatched), "missing_dates": unmatched,
            "account_return": round(series[-1]["account"] / 100 - 1, 6) if enough else None,
            "benchmark_return": round(series[-1]["benchmark"] / 100 - 1, 6) if enough else None}
