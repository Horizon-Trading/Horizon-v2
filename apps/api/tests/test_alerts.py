import unittest

from tests.accounts_helper import SHARED, sign_in, start

URL = "/account/alerts"


class AlertPreferenceTests(unittest.TestCase):
    def setUp(self):
        self.client, _main, _db, self.tables = start(self)
        self.ana, self.ben = sign_in(self.client), sign_in(self.client, "ben@example.com", "ben-password")
        self.watchlist = self.client.post("/account/watchlists", headers=self.ana, json={"name": "Tech"}).json()["id"]

    def test_alerts_start_disabled(self):
        saved = self.client.get(URL, headers=self.ana).json()
        self.assertEqual((saved["enabled"], saved["paused"], saved["watchlist_id"], saved["time_zone"]), (False, False, None, None))
        self.assertEqual(self.client.get(URL, headers=sign_in(self.client, *SHARED)).status_code, 403)

    def test_a_saved_preference_is_returned_to_its_owner_only(self):
        body = {"enabled": True, "paused": True, "watchlist_id": self.watchlist, "min_score": 72.5, "direction": "long",
                "quiet_start": "22:00:00", "quiet_end": "07:00:00", "time_zone": "Europe/Berlin"}
        self.assertEqual(self.client.put(URL, headers=self.ana, json=body).status_code, 200)
        self.assertEqual(self.client.get(URL, headers=self.ana).json(), body)
        self.assertFalse(self.client.get(URL, headers=self.ben).json()["enabled"])
        self.assertEqual(len(self.tables["alert_preferences"]), 1)

    def test_unsubscribe_needs_only_the_token(self):
        self.client.put(URL, headers=self.ana, json={"enabled": True, "watchlist_id": self.watchlist})
        token = "5a3b1e00-0004-4000-8000-000000000011"
        self.tables["alert_preferences"][0]["unsubscribe_token"] = token
        for sent, status, enabled in (("x", 422, True), (token[:-1] + "2", 204, True), (token, 204, False), (token, 204, False)):
            self.assertEqual(self.client.post("/unsubscribe", json={"token": sent}).status_code, status)
            self.assertEqual(self.client.get(URL, headers=self.ana).json()["enabled"], enabled)
        self.assertNotIn(token, self.client.get(URL, headers=self.ana).text)

    def test_invalid_ranges_fail(self):
        for wrong in ({"min_score": -1}, {"min_score": 101}, {"min_score": "NaN"}, {"direction": "short"}, {"quiet_start": "22:00"},
                      {"quiet_start": "22:00", "quiet_end": "22:00"}, {"quiet_start": "25:00", "quiet_end": "07:00"},
                      {"quiet_start": "22:00Z", "quiet_end": "07:00"}, {"time_zone": "a b"}, {"enabled": True}, {"watchlist_id": "x"}):
            self.assertEqual(self.client.put(URL, headers=self.ana, json=wrong).status_code, 422, wrong)
        self.assertEqual(self.tables.get("alert_preferences", []), [])


if __name__ == "__main__":
    unittest.main()
