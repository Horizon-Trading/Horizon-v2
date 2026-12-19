"""Public read-only sample. Serves a bundled file and never uses the database."""
import json
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException

from ..domain import news_with_latency, signal_timing
from ..exposure import PUBLIC, expose

router = APIRouter(prefix="/sample", tags=["sample"])
# The same records as supabase/fixtures/sample.sql (checked by tests/test_sample.py).
SAMPLE = json.loads((Path(__file__).resolve().parents[1] / "sample.json").read_text(encoding="utf-8"))


def sample_signals() -> list[dict]:
    return [{**signal, "news_event": news_with_latency(signal["news_event"])} for signal in SAMPLE["signals"]]


def sample_trade() -> dict:
    entry, exit_order = SAMPLE["orders"]
    return {**SAMPLE["trade"], "signal_id": entry["signal_id"], "quantity": entry["filled_quantity"],
            "avg_exit_price": exit_order["filled_avg_price"]}


@router.get("")
def get_sample():
    # The list omits analysis, like the /signals feed.
    summaries = [{key: value for key, value in signal.items() if key != "analysis"} for signal in sample_signals()]
    return {"signals": expose("signal", summaries, PUBLIC),
            "orders": expose("order", SAMPLE["orders"], PUBLIC),
            "trades": expose("trade", [sample_trade()], PUBLIC)}


@router.get("/signals/{signal_id}")
def get_sample_signal(signal_id: UUID):
    signal = next((row for row in sample_signals() if row["id"] == str(signal_id)), None)
    if signal is None:
        raise HTTPException(status_code=404, detail="Signal not found")
    trades = [row for row in (sample_trade(),) if row["signal_id"] == signal["id"]]
    return {"signal": expose("signal", {**signal, "timing": signal_timing(signal)}, PUBLIC), "trades": expose("trade", trades, PUBLIC)}
