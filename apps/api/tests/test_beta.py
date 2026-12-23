import unittest

from postgrest.exceptions import APIError

from tests.accounts_helper import start

VALID = {"email": " Ana@Example.com ", "contact_preference": "invite_only", "workflow": "I read news before the open."}


class BetaRequestTests(unittest.TestCase):
    def open(self, **overrides):
        client, _main, db, _tables = start(self, support_email="help@horizon.example", **overrides)
        return client, db

    def test_closed_without_a_support_address(self):
        client, _main, db, _tables = start(self, support_email="")
        self.assertEqual(client.get("/beta").json(), {"open": False, "contact": None})
        self.assertEqual(client.post("/beta", json=VALID).status_code, 404)
        db.rpc.assert_not_called()

    def test_request_is_normalized_and_the_answer_says_nothing_about_the_address(self):
        client, db = self.open()
        answers = [client.post("/beta", json=VALID) for _ in range(2)]
        self.assertEqual([(answer.status_code, answer.json()) for answer in answers], [(202, {"status": "received"})] * 2)
        db.rpc.assert_called_with("request_beta", {"email": "ana@example.com", "contact_preference": "invite_only", "workflow": VALID["workflow"]})
        self.assertEqual(client.get("/beta").json(), {"open": True, "contact": "help@horizon.example"})

    def test_invalid_requests(self):
        client, db = self.open()
        for wrong in ({"email": "x"}, {"email": "a b@example.com"}, {"email": "a@" + "b" * 260 + ".com"}, {"contact_preference": "all"}, {"workflow": "x" * 501}):
            self.assertEqual(client.post("/beta", json={**VALID, **wrong}).status_code, 422, wrong)
        self.assertEqual(client.post("/beta", json={"email": "a@example.com"}).status_code, 422, "the contact choice has no default")
        db.rpc.assert_not_called()

    def test_abuse_controls(self):
        client, db = self.open()
        self.assertEqual(client.post("/beta", json={**VALID, "website": "https://spam.example"}).json(), {"status": "received"})
        db.rpc.assert_not_called()
        codes = [client.post("/beta", json=VALID, headers={"x-horizon-client": "203.0.113.9"}).status_code for _ in range(6)]
        self.assertEqual(codes, [202] * 5 + [429])
        self.assertEqual(client.post("/beta", json=VALID, headers={"x-horizon-client": "203.0.113.10"}).status_code, 202)
        db.rpc.return_value.execute.side_effect = APIError({"code": "P0001", "message": "Too many requests", "details": None, "hint": None})
        self.assertEqual(client.post("/beta", json=VALID).status_code, 429)


if __name__ == "__main__":
    unittest.main()
