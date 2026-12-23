import unittest

from tests.accounts_helper import ANA, SHARED, sign_in, start

URL = "/account/feedback"
ANSWER = {"did_next": "Checked the chart and waited.", "would_miss": "The comparison with earlier signals"}


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.client, _main, self.db, self.tables = start(self)
        self.ana, self.ben = sign_in(self.client), sign_in(self.client, "ben@example.com", "ben-password")

    def test_send_read_and_delete(self):
        sent = self.client.post(URL, headers=self.ana, json=ANSWER)
        self.assertEqual(sent.status_code, 201)
        self.assertFalse(sent.json()["may_contact"], "contact is off unless chosen")
        self.assertEqual([row["did_next"] for row in self.client.get(URL, headers=self.ana).json()], [ANSWER["did_next"]])
        self.assertEqual(self.client.delete(f"{URL}/{sent.json()['id']}", headers=self.ana).status_code, 204)
        self.assertEqual(self.client.get(URL, headers=self.ana).json(), [])

    def test_other_accounts_cannot_reach_it(self):
        path = f"{URL}/{self.client.post(URL, headers=self.ana, json={**ANSWER, 'owner_id': 'someone'}).json()['id']}"
        self.assertEqual(self.client.get(URL, headers=self.ben).json(), [])
        self.assertEqual(self.client.delete(path, headers=self.ben).status_code, 404)
        self.assertEqual(self.client.get(URL, headers=sign_in(self.client, *SHARED)).status_code, 403)
        self.assertEqual([row["owner_id"] for row in self.tables["feedback"]], [ANA])

    def test_validation(self):
        for wrong in ({}, {"did_next": "  "}, {"did_next": "x" * 2001}, {**ANSWER, "would_miss": "x" * 2001}, {**ANSWER, "may_contact": "perhaps"}):
            self.assertEqual(self.client.post(URL, headers=self.ana, json=wrong).status_code, 422, wrong)
        self.assertEqual(self.tables.get("feedback", []), [])

    def test_feedback_does_not_touch_usage_consent(self):
        self.client.post(URL, headers=self.ana, json={**ANSWER, "may_contact": True})
        self.assertEqual(self.client.get("/account/usage", headers=self.ana).json(), {"allowed": None})
        self.db.rpc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
