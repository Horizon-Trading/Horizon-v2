#!/usr/bin/env python3
"""Walk through the beta on a local or staging system: sample, sign-in, watchlist,
signal, performance, sandbox alert, then a news feed outage and recovery.

Needs only Python and psql. See docs/beta-support.md. It refuses to run on a system
that is not local or named as a test system, and removes what it created.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
LOCAL = {"localhost", "127.0.0.1", "::1"}
TEST_LABEL = re.compile(r"(^|[.-])(staging|test|dev|preview)[.-]")  # not an ending such as horizon.dev
TICKER = "ZZRHRSL"  # no such listing, so nothing can be traded
SAMPLE_SIGNAL = "5a3b1e00-0004-4000-8000-000000000011"
DELIVER = "uv run python -c 'from alerts.delivery import deliver_due; deliver_due()'"
run = uuid.uuid4().hex[:8]


def is_test_host(host: str | None) -> bool:
    return bool(host) and (host in LOCAL or bool(TEST_LABEL.search(host)))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args):
        return None


class Web:
    def __init__(self, base: str):
        self.base, self.cookie, self.opener = base.rstrip("/"), "", build_opener(NoRedirect)

    def call(self, method: str, path: str, body=None):
        headers = {"Origin": self.base, "Cookie": self.cookie, "Content-Type": "application/json"}
        request = Request(self.base + path, method=method, headers=headers, data=None if body is None else json.dumps(body).encode())
        try:
            response = self.opener.open(request, timeout=20)
        except HTTPError as error:
            response = error
        with response:
            text = response.read().decode()
            if response.headers.get("Set-Cookie"):
                self.cookie = response.headers["Set-Cookie"].split(";")[0]
        return response.status, json.loads(text) if text[:1] in "[{" and text else text

    def get(self, path: str):
        status, body = self.call("GET", path)
        assert status == 200, f"GET {path} gave {status}"
        return body


class Database:
    def __init__(self, url: str):
        self.url = url

    def run(self, sql: str, **values: str) -> str:
        """Values are passed as psql variables and quoted by psql."""
        options = [part for name, value in values.items() for part in ("-v", f"{name}={value}")]
        done = subprocess.run(["psql", self.url, "-X", "-qAt", "-v", "ON_ERROR_STOP=1", *options], input=sql, capture_output=True, text=True, timeout=30)
        if done.returncode:
            raise RuntimeError("psql: " + done.stderr.strip()[-300:])
        return done.stdout.strip()

    def signal(self, name: str, recovered=False, age="10 seconds", deliveries=2) -> str:
        """Save an article and its signal as the worker does, more than once."""
        for _ in range(deliveries):
            signal = self.run("""
                insert into public.news_events(provider, provider_event_id, ticker, title, url, published_at, recovered, awaiting_snapshot, awaiting_signal)
                values ('alpaca', :'event', :'ticker', 'Beta rehearsal: not a real story', 'https://example.com', now() - :'age'::interval, :'recovered', false, false)
                on conflict (provider, provider_event_id, ticker) do nothing;
                insert into public.signals(news_event_id, ticker, score, strategy_version, analysis)
                select id, ticker, 80, 'rehearsal', '{"direction": "long"}' from public.news_events where provider_event_id = :'event'
                on conflict (news_event_id) do update set score = excluded.score;
                select s.id from public.signals s join public.news_events e on e.id = s.news_event_id where e.provider_event_id = :'event';""",
                event=f"rehearsal-{run}-{name}", ticker=TICKER, age=age, recovered=str(recovered).lower())
        return signal

    def alert(self, signal: str) -> str:
        return self.run("select coalesce(string_agg(status || coalesce(':' || reason, ''), ','), 'none') from public.alerts where signal_id = :'signal'", signal=signal)


def step(text: str) -> None:
    print("ok  " + text, flush=True)


def wait_for_feed(web: Web, expected: set[str]) -> str:
    """The API keeps the feed state for up to 15 seconds."""
    for _ in range(25):
        state = web.get("/api/feed-status")["state"]
        if state in expected:
            return state
        time.sleep(1)
    raise AssertionError(f"feed state is {state}, expected {' or '.join(sorted(expected))}")


def set_feed(database: Database, status: str) -> None:
    database.run("""insert into public.worker_status(component, status, updated_at) values ('news_stream', :'status', now())
                    on conflict (component) do update set status = excluded.status, updated_at = now(), error = null;""", status=status)


def rehearse(web: Web, database: Database, outbox: Path, deliver, email: str, password: str) -> None:
    def messages() -> set[Path]:
        return set(outbox.glob("*.eml"))

    status, page = web.call("GET", "/")
    assert status == 200 and SAMPLE_SIGNAL in page, "the landing page does not lead to a sample signal"
    assert web.get("/api/sample/signals/" + SAMPLE_SIGNAL)["signal"] and web.get("/api/sample/performance")
    assert web.call("GET", "/api/signals")[0] == 401 and web.call("GET", "/signals")[0] in (307, 308)
    step("a visitor sees the sample and nothing private")

    status, session = web.call("POST", "/api/session", {"name": email, "password": password})
    assert status == 200 and session["has_account"], "sign-in failed"
    step("the tester signs in")

    before = web.get("/api/account/alerts")
    feed = database.run("select status from public.worker_status where component = 'news_stream'")
    status, watchlist = web.call("POST", "/api/account/watchlists", {"name": "Rehearsal " + run})
    assert status == 201, "no watchlist"
    try:
        assert web.call("PUT", f"/api/account/watchlists/{watchlist['id']}/tickers/{TICKER.lower()}")[0] == 204
        preferences = {**before, "enabled": True, "paused": False, "watchlist_id": watchlist["id"], "min_score": 60, "direction": None,
                       "quiet_start": None, "quiet_end": None, "time_zone": before["time_zone"] or "UTC"}
        assert web.call("PUT", "/api/account/alerts", preferences)[0] == 200
        step("the tester follows a symbol and turns alerts on")

        set_feed(database, "connected")
        wait_for_feed(web, {"live", "quiet"})
        live = database.signal("live")
        shown = [row["id"] for row in web.get("/api/signals?watchlist=" + watchlist["id"])]
        assert shown == [live], f"the watchlist shows {shown}, expected {live}"
        for part in ("", "/history", "/trade"):
            web.get(f"/api/signals/{live}{part}")
        web.get("/api/performance")
        step("the new signal, its details and the performance page open")

        assert database.alert(live) == "queued", database.alert(live)
        known = messages()
        deliver()
        deliver()
        new = messages() - known
        assert len(new) == 1 and database.alert(live) == "sent", f"{len(new)} messages, alert {database.alert(live)}"
        assert live in new.pop().read_text().replace("=\n", ""), "the message does not link to the signal"
        step("one sandbox message arrives although the signal was saved twice")

        set_feed(database, "reconnecting")
        step(f"during an outage the site shows the feed as {wait_for_feed(web, {'reconnecting'})}")

        known = messages()
        missed, old = database.signal("missed", recovered=True, age="5 minutes"), database.signal("old", age="20 minutes")
        assert (database.alert(missed), database.alert(old)) == ("suppressed:recovered", "suppressed:stale")
        deliver()
        assert messages() == known, "an alert went out for old news"
        step("news found after the outage does not alert")

        set_feed(database, "connected")
        wait_for_feed(web, {"live", "quiet"})
        for name, recovered in (("live", False), ("missed", True)):
            database.signal(name, recovered=recovered)
        after = database.signal("after")
        deliver()
        assert len(messages() - known) == 1 and database.alert(after) == "sent"
        assert database.run("select count(*) from public.signals where ticker = :'ticker'", ticker=TICKER) == "4"
        step("after recovery only the new signal alerts; nothing is duplicated")
    finally:
        web.call("PUT", "/api/account/alerts", {**before, "enabled": before["enabled"] and bool(before["watchlist_id"]), "time_zone": before["time_zone"] or "UTC"})
        web.call("DELETE", "/api/account/watchlists/" + watchlist["id"])
        if feed:
            set_feed(database, feed)
        else:
            database.run("delete from public.worker_status where component = 'news_stream'")
        database.run("delete from public.news_events where provider_event_id like :'events'", events=f"rehearsal-{run}-%")
    assert web.call("DELETE", "/api/session")[0] == 200
    web.cookie = ""
    assert web.call("GET", "/api/account/watchlists")[0] == 401
    step("signed out; everything the rehearsal created was removed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--web", default="http://localhost:3000")
    parser.add_argument("--confirm-database", default="", metavar="HOST", help="repeat the database host when it is not local, to confirm that it is a test database")
    parser.add_argument("--deliver", default=DELIVER, help="command that delivers due alerts, run in workers/")
    options = parser.parse_args()
    try:
        database_url, email, password = (os.environ[name] for name in ("REHEARSAL_DATABASE_URL", "REHEARSAL_EMAIL", "REHEARSAL_PASSWORD"))
    except KeyError as missing:
        parser.error(f"set {missing.args[0]} in the environment")
    if not is_test_host(urlsplit(options.web).hostname):
        parser.error("the website must be local, or have staging, test, dev or preview in its name")
    host = urlsplit(database_url).hostname
    if host and host not in LOCAL and options.confirm_database != host:
        parser.error("this database is not local; repeat its host with --confirm-database if it is a test database")
    outbox = Path(os.environ.get("ALERT_OUTBOX_PATH") or ROOT / ".alert-outbox")

    def deliver() -> None:
        subprocess.run(options.deliver, shell=True, check=True, cwd=ROOT / "workers", timeout=60,
                       env={**os.environ, "ALERT_OUTBOX_PATH": str(outbox), "PUBLIC_BASE_URL": options.web}, stdout=subprocess.DEVNULL)

    try:
        rehearse(Web(options.web), Database(database_url), outbox, deliver, email, password)
    except (AssertionError, RuntimeError, subprocess.SubprocessError, OSError) as problem:
        print(f"FAILED  {problem or type(problem).__name__}", file=sys.stderr)
        return 1
    print("The rehearsal passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
