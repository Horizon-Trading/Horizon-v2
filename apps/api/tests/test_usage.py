import unittest

from postgrest.exceptions import APIError

from tests.accounts_helper import ANA, SHARED, sign_in, start

EVENT = "5a3b1e00-0004-4000-8000-0000000000e1"


class UsageTests(unittest.TestCase):
    def setUp(self):
        self.client, _main, self.db, self.tables = start(self)
        self.ana = sign_in(self.client)

    def sent(self):
        return [call.args for call in self.db.rpc.call_args_list]

    def test_consent_starts_unanswered(self):
        self.assertEqual(self.client.get("/account/usage", headers=self.ana).json(), {"allowed": None})
        self.client.put("/account/usage", headers=self.ana, json={"allowed": False})
        self.assertEqual(self.sent(), [("set_usage_consent", {"owner": ANA, "allowed": False})])

    def test_events_hold_only_a_kind_an_account_and_a_random_id(self):
        body = {"event_id": EVENT, "kind": "signal_inspected", "ticker": "AAA", "email": "x@example.com", "owner": "someone"}
        self.assertEqual(self.client.post("/account/usage/events", headers=self.ana, json=body).status_code, 204)
        self.assertEqual(self.client.post("/usage/sample", json={"event_id": EVENT, "signal": "s"}).status_code, 204)
        self.assertEqual(self.sent(), [("record_usage", {"event_id": EVENT, "kind": "signal_inspected", "owner": ANA}),
                                       ("record_usage", {"event_id": EVENT, "kind": "sample_opened", "owner": None})])

    def test_shared_login_and_invented_kinds_are_refused(self):
        event = {"event_id": EVENT, "kind": "visit"}
        self.assertEqual(self.client.post("/account/usage/events", headers=sign_in(self.client, *SHARED), json=event).status_code, 403)
        for kind in ("returned", "sample_opened", "watchlist_created", "x"):
            self.assertEqual(self.client.post("/account/usage/events", headers=self.ana, json={**event, "kind": kind}).status_code, 422)
        self.assertEqual(self.sent(), [])

    def test_creating_a_watchlist_is_counted_and_survives_a_failing_counter(self):
        self.db.rpc.return_value.execute.side_effect = APIError({"code": "XX000", "message": "down", "details": None, "hint": None})
        for name, status in (("Tech", 201), ("", 422)):
            self.assertEqual(self.client.post("/account/watchlists", headers=self.ana, json={"name": name}).status_code, status)
        (name, arguments), = self.sent()
        self.assertEqual((name, arguments["kind"], arguments["owner"]), ("record_usage", "watchlist_created", ANA))
        self.assertNotEqual(arguments["event_id"], self.tables["watchlists"][0]["id"], "an event must not point at the list")


if __name__ == "__main__":
    unittest.main()
