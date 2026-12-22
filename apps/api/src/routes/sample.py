"""Public read-only sample. Serves a bundled file and never uses the database."""
import json
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException

from ..domain import news_with_latency, signal_timing
from ..exposure import PUBLIC, expose
from ..metrics import trade_totals
from ..performance import report

router = APIRouter(prefix="/sample", tags=["sample"])
# The same records as supabase/fixtures/sample.sql (checked by tests/test_sample.py).
SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "sample.json").read_text(encoding="utf-8"))


# An invented account that holds the sample trade.
PERFORMANCE = json.loads((Path(__file__).resolve().parents[1] / "sample_performance.json").read_text(encoding="utf-8"))


def sample_signals() -> list[dict]:
    traded = {order["signal_id"] for order in SAMPLE["orders"]}
    return [{**signal, "news_event": news_with_latency(signal["news_event"]), "direction": signal["analysis"]["direction"],
             "trade_state": "traded" if signal["id"] in traded else "skipped",
             "outcome": {**outcome, "horizon_sessions": 5, "return_fraction": outcome["outcome_price"] / outcome["reference_price"] - 1}}
            for signal, outcome in zip(SAMPLE["signals"], PERFORMANCE["outcomes"], strict=True)]


def sample_trade() -> dict:
    entry, exit_order = SAMPLE["orders"]
    return {**SAMPLE["trade"], "signal_id": entry["signal_id"], "quantity": entry["filled_quantity"],
            "avg_exit_price": exit_order["filled_avg_price"]}


@router.get("")
def get_sample():
    # The list omits analysis, like the /signals feed.
    summaries = [{key: value for key, value in signal.items() if key != "analysis"} for signal in sample_signals()]
    article = {**news_with_latency(SAMPLE["article"]), "id": "sample-article-1",
               "tickers": [{"ticker": signal["ticker"], "signal_id": signal["id"]} for signal in SAMPLE["signals"]]}
    return {"article": expose("article", article, PUBLIC), "signals": expose("signal", summaries, PUBLIC),
            "orders": expose("order", SAMPLE["orders"], PUBLIC),
            "trades": expose("trade", [sample_trade()], PUBLIC)}


@router.get("/performance")
def get_sample_performance():
    """The performance page's calculations applied to invented records."""
    trades = [{**sample_trade(), "strategy_version": None}]
    signals = [{**signal["outcome"], "signal_id": signal["id"], "ticker": signal["ticker"], "strategy_version": None,
                "direction": signal["direction"], "available_at": signal["created_at"]} for signal in sample_signals()]
    groups = [{**row, "signals": 1, "gains": int(row["return_fraction"] > 0), "return_sum": row["return_fraction"]} for row in signals]
    fees = [{"trading_day": order["broker_updated_at"][:10], "amount": order["fee"]} for order in SAMPLE["orders"]]
    data = {"days": PERFORMANCE["days"], "flows": PERFORMANCE["flows"], "fees": fees, "versions": [],
            "trades": trade_totals(trades), "signals": groups}
    summary = report(data, PERFORMANCE["benchmark"], PERFORMANCE["benchmark_symbol"], PERFORMANCE["period"], PERFORMANCE["as_of"])
    return {"report": expose("performance", summary, PUBLIC), "trades": expose("performance_trade", trades, PUBLIC),
            "signals": expose("performance_signal", signals, PUBLIC)}


@router.get("/signals/{signal_id}")
def get_sample_signal(signal_id: UUID):
    signal = next((row for row in sample_signals() if row["id"] == str(signal_id)), None)
    if signal is None:
        raise HTTPException(status_code=404, detail="Signal not found")
    trades = [row for row in (sample_trade(),) if row["signal_id"] == signal["id"]]
    return {"signal": expose("signal", {**signal, "timing": signal_timing(signal)}, PUBLIC), "trades": expose("trade", trades, PUBLIC)}
