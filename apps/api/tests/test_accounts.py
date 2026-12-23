import unittest

from tests.accounts_helper import ANA, SHARED, sign_in, start

# Everything else must refuse a signed-out visitor.
OPEN = {"/health", "/ready", "/feed-status", "/session", "/unsubscribe", "/beta", "/usage/sample", "/sample", "/sample/performance", "/sample/signals/{signal_id}"}
ID = "5a3b1e00-0004-4000-8000-000000000011"


class AccountTests(unittest.TestCase):
    def test_every_private_route_refuses_signed_out_requests(self):
        client, main, _db, _tables = start(self)
        checked = 0
        for path, methods in main.app.openapi()["paths"].items():
            if path in OPEN:
                continue
            url = path.replace("{signal_id}", ID).replace("{watchlist_id}", ID).replace("{ticker}", "AAA").replace("{feedback_id}", ID)
            for method in methods:
                for headers in ({}, {"x-horizon-session": "forged"}):
                    self.assertEqual(client.request(method.upper(), url, headers=headers, json={}).status_code, 401, f"{method} {path}")
                checked += 1
        self.assertGreater(checked, 9)

    def test_sample_and_feed_state_work_signed_out(self):
        client, *_ = start(self)
        self.assertEqual(client.get("/sample").status_code, 200)
        self.assertEqual(client.get("/session").json(), {"signed_in": False, "email": None, "has_account": False})

    def test_signing_out_ends_the_session_at_once(self):
        client, _main, db, tables = start(self)
        db.rpc.return_value.execute.return_value.data = []
        headers = sign_in(client)
        self.assertEqual(client.get("/signals", headers=headers).status_code, 200)
        self.assertEqual(client.get("/session", headers=headers).json(), {"signed_in": True, "email": "ana@example.com", "has_account": True})
        self.assertEqual(tables["user_sessions"][0]["user_id"], ANA)
        self.assertNotIn(headers["x-horizon-session"], str(tables), "only a hash is stored")
        self.assertEqual(client.delete("/session", headers=headers).status_code, 204)
        self.assertEqual(client.get("/signals", headers=headers).status_code, 401)
        self.assertEqual(tables["user_sessions"], [])

    def test_wrong_passwords_get_one_answer(self):
        client, _main, _db, tables = start(self)
        answers = {(response.status_code, response.text) for response in (
            client.post("/session", json={"name": name, "password": "wrong"}) for name in ("ana@example.com", "nobody@example.com", SHARED[0]))}
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers.pop()[0], 401)
        self.assertEqual(tables["user_sessions"], [])

    def test_shared_login_sees_the_dashboard_but_is_no_account(self):
        client, _main, db, _tables = start(self)
        db.rpc.return_value.execute.return_value.data = []
        headers = sign_in(client, *SHARED)
        self.assertEqual(client.get("/signals", headers=headers).status_code, 200)
        self.assertEqual(client.get("/session", headers=headers).json(), {"signed_in": True, "email": None, "has_account": False})

    def test_expired_session_is_refused(self):
        client, _main, _db, tables = start(self)
        headers = sign_in(client)
        tables["user_sessions"][0]["expires_at"] = "2020-01-01T00:00:00+00:00"
        self.assertEqual(client.get("/signals", headers=headers).status_code, 401)

    def test_open_access_is_for_unprotected_development_only(self):
        for env, password, status in (("development", "", 200), ("development", "secret", 401), ("production", "", 401)):
            client, _main, db, _tables = start(self, app_env=env, dashboard_password=password)
            db.rpc.return_value.execute.return_value.data = []
            self.assertEqual(client.get("/signals").status_code, status, (env, password))


if __name__ == "__main__":
    unittest.main()
