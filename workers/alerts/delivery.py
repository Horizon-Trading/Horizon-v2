"""Send queued alerts. The only adapter is a sandbox that writes each message to a
file, so nothing leaves this machine."""
from email.message import EmailMessage
import logging
import os
from pathlib import Path

from config import settings
from news.repository import supabase

logger = logging.getLogger(__name__)
SENDER = "Horizon alerts <alerts@horizon.invalid>"


def build_message(alert: dict, base_url: str) -> EmailMessage:
    """Only Horizon's own fields. Symbols, headlines, prices and scores stay behind
    sign-in until the provider allows sending them (docs/display-rights.md)."""
    base = base_url.rstrip("/")
    # The part after # is not sent to servers, so the token stays out of their logs.
    unsubscribe = f"{base}/unsubscribe#{alert['unsubscribe_token']}"
    message = EmailMessage()
    message["From"] = SENDER
    message["To"] = alert["recipient"]
    message["Subject"] = "A new signal matches your watchlist"
    message["List-Unsubscribe"] = f"<{unsubscribe}>"
    message.set_content(
        f"A new signal matches your watchlist \"{alert['watchlist']}\".\n\n"
        f"See the signal: {base}/signals/{alert['signal_id']}\n\n"
        "Horizon trades on paper only. This is not investment advice.\n\n"
        f"Stop these messages: {unsubscribe}\n")
    return message


def deliver_to_sandbox(key: str, message: EmailMessage) -> bool:
    """Writes the message once per key; returns False if it was already there."""
    outbox = Path(settings.alert_outbox_path)
    outbox.mkdir(parents=True, exist_ok=True)
    draft = outbox / f".{key}.tmp"
    draft.write_bytes(message.as_bytes())
    try:
        # Appears complete or not at all, and never replaces a delivered message.
        os.link(draft, outbox / f"{key}.eml")
        return True
    except FileExistsError:
        return False
    finally:
        draft.unlink(missing_ok=True)


def deliver_due() -> int:
    """Deliver one batch; returns how many alerts were claimed."""
    alerts = supabase.rpc("claim_alerts", {"batch_size": settings.alert_batch_size}).execute().data
    failed = 0
    for alert in alerts:
        error = None
        try:
            deliver_to_sandbox(alert["alert_id"], build_message(alert, settings.public_base_url))
        except Exception as exc:
            # Only the type: the text could hold the address.
            error, failed = type(exc).__name__, failed + 1
        supabase.rpc("finish_alert", {"alert_id": alert["alert_id"], "attempt": alert["attempt"], "error": error}).execute()
    if alerts:
        logger.info("Alerts delivered to the sandbox claimed=%s failed=%s", len(alerts), failed)
    return len(alerts)
