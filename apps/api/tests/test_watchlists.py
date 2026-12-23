import unittest

from tests.accounts_helper import ANA, SHARED, sign_in, start


class WatchlistTests(unittest.TestCase):
    def setUp(self):
        self.client, _main, self.db, self.tables = start(self)
        self.ana, self.ben = sign_in(self.client), sign_in(self.client, "ben@example.com", "ben-password")

    def create(self, headers, name="Tech"):
        response = self.client.post("/account/watchlists", headers=headers, json={"name": name})
        self.assertEqual(response.status_code, 201, response.text)
        return "/account/watchlists/" + response.json()["id"]

    def lists(self, headers):
        return [(row["name"], row["tickers"]) for row in self.client.get("/account/watchlists", headers=headers).json()]

    def test_symbols_are_normalized_and_kept_once(self):
        path = self.create(self.ana, "  Tech ")
        for ticker in ("brk.b", "BRK.B", "%20brk.b%20", "aapl"):
            self.assertEqual(self.client.put(f"{path}/tickers/{ticker}", headers=self.ana).status_code, 204, ticker)
        self.assertEqual(self.lists(self.ana), [("Tech", ["AAPL", "BRK.B"])])
        self.client.delete(f"{path}/tickers/aapl", headers=self.ana)
        self.assertEqual(self.lists(self.ana), [("Tech", ["BRK.B"])])

    def test_accounts_cannot_see_or_change_each_other(self):
        path = self.create(self.ana)
        self.client.put(path + "/tickers/AAA", headers=self.ana)
        before = str(self.tables["watchlists"]) + str(self.tables["watchlist_tickers"])
        self.assertEqual(self.lists(self.ben), [])
        for method, url, body in (("PUT", path, {"name": "Mine"}), ("DELETE", path, None), ("PUT", path + "/tickers/BBB", None)):
            self.assertEqual(self.client.request(method, url, headers=self.ben, json=body).status_code, 404, (method, url))
        self.client.delete(path + "/tickers/AAA", headers=self.ben)
        # An owner in the request is ignored.
        self.client.post("/account/watchlists", headers=self.ben, json={"name": "Ben", "owner_id": ANA})
        self.assertEqual(self.lists(self.ana), [("Tech", ["AAA"])])
        self.assertTrue((str(self.tables["watchlists"][:1]) + str(self.tables["watchlist_tickers"])) == before)

    def test_signals_of_a_watchlist_are_for_its_owner(self):
        path = self.create(self.ana)
        query = "/signals?watchlist=" + path.rsplit("/", 1)[1]
        self.db.rpc.reset_mock()
        self.db.rpc.return_value.execute.return_value.data = []
        self.assertEqual(self.client.get(query, headers=self.ana).json(), [])
        self.db.rpc.assert_not_called()  # an empty list never means every symbol
        self.client.put(path + "/tickers/bbb", headers=self.ana)
        self.client.put(path + "/tickers/aaa", headers=self.ana)
        self.assertEqual(self.client.get(query, headers=self.ana).status_code, 200)
        self.assertEqual(self.db.rpc.call_args.args[1]["ticker_list"], ["AAA", "BBB"])
        self.assertEqual(self.client.get(query, headers=self.ben).status_code, 404)
        self.assertEqual(self.client.get(query, headers=sign_in(self.client, *SHARED)).status_code, 403)
        self.assertEqual(self.client.get("/signals?watchlist=x", headers=self.ana).status_code, 422)

    def test_shared_login_has_no_watchlists(self):
        headers = sign_in(self.client, *SHARED)
        self.assertEqual(self.client.get("/account/watchlists", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/account/watchlists", headers=headers, json={"name": "X"}).status_code, 403)

    def test_invalid_names_and_symbols(self):
        path = self.create(self.ana)
        for name in ("", "   ", "x" * 61, "a\nb"):
            self.assertEqual(self.client.put(path, headers=self.ana, json={"name": name}).status_code, 422, repr(name))
        for ticker in ("1A", "A%20B", "A" * 16, "A;B"):
            self.assertEqual(self.client.put(f"{path}/tickers/{ticker}", headers=self.ana).status_code, 422, ticker)
        self.assertEqual(self.client.put(path, headers=self.ana, json={"name": "New"}).status_code, 204)
        self.assertEqual(self.lists(self.ana), [("New", [])])


if __name__ == "__main__":
    unittest.main()
