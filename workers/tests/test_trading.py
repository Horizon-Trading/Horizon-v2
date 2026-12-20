import unittest
import importlib
import sys
from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta, timezone
from types import ModuleType, SimpleNamespace
from trader.decisions import qualifies, skip_reason, order_quantity, exit_reason, age_seconds


class TradingTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,11,4,15,tzinfo=timezone.utc)
        self.settings=SimpleNamespace(max_signal_age_seconds=900,max_quote_age_seconds=120,
            min_signal_score=60,min_profit_probability=.6,min_share_price=5,max_order_notional=100,
            max_equity_fraction=.01,max_holding_days=5,stop_loss_fraction=.05,take_profit_fraction=.1)
        self.signal={"model_version":"normal-log-returns-v1","analysis":{"direction":"long"},
            "score":75,"probability_profit":.7,"expected_return":.01,
            "news_event":{"provider":"alpaca","source":"news","published_at":self.now.isoformat()},
            "market_snapshot":{"price_observed_at":self.now.isoformat()}}

    def test_only_fresh_nonseed_native_signals_qualify(self):
        self.assertTrue(qualifies(self.signal,self.now,self.settings))
        for key,value in (("model_version","baseline-v1"),("score",59),("probability_profit",.59),("expected_return",-.01),("score",float("nan"))):
            with self.subTest(key=key,value=value):
                self.assertFalse(qualifies({**self.signal,key:value},self.now,self.settings))
        for provider in ("seed","test"):
            self.assertFalse(qualifies({**self.signal,"news_event":{**self.signal["news_event"],"provider":provider}},self.now,self.settings))
        # Backfilled news is never traded, however recent it is.
        self.assertFalse(qualifies({**self.signal,"news_event":{**self.signal["news_event"],"recovered":True}},self.now,self.settings))
        self.assertFalse(qualifies(self.signal,self.now+timedelta(minutes=20),self.settings))
        self.assertFalse(qualifies({**self.signal,"market_snapshot":{"price_observed_at":None}},self.now,self.settings))

    def test_skip_reason_names_the_first_lasting_problem(self):
        later=self.now+timedelta(hours=1)
        self.assertEqual(skip_reason(self.signal,later,self.settings),"news_too_old")
        cases={"no_forecast":{"model_version":"baseline-v1"},"direction_not_long":{"analysis":{"direction":"watch"}},
               "invalid_forecast":{"score":None},"score_too_low":{"score":59},"probability_too_low":{"probability_profit":.5},
               "no_expected_gain":{"expected_return":0},"price_too_old":{"market_snapshot":{}}}
        for expected,change in cases.items():
            with self.subTest(expected):
                self.assertEqual(skip_reason({**self.signal,**change},self.now,self.settings),expected)
        # Ageing does not hide why the signal was rejected at the time.
        self.assertEqual(skip_reason({**self.signal,"score":59},later,self.settings),"score_too_low")

    def test_budget_is_cash_capped_integer_sizing(self):
        account={"status":"ACTIVE","equity":"10000","cash":"75","buying_power":"100000"}
        self.assertEqual(order_quantity(account,20,self.settings),3)
        self.assertEqual(order_quantity({**account,"trading_blocked":True},20,self.settings),0)
        self.assertEqual(order_quantity(account,1,self.settings),0)
        self.assertEqual(order_quantity(account,float("nan"),self.settings),0)
        self.assertEqual(order_quantity({**account,"cash":"-1"},20,self.settings),0)

    def test_explicit_exit_rules(self):
        position={"avg_entry_price":100,"opened_at":self.now.isoformat()}
        self.assertEqual(exit_reason(position,94,self.now,self.settings),"stop_loss")
        self.assertEqual(exit_reason(position,111,self.now,self.settings),"take_profit")
        self.assertIsNone(exit_reason(position,102,self.now,self.settings))
        self.assertEqual(exit_reason(position,float("nan"),self.now+timedelta(days=5),self.settings),"max_holding_period")
        self.assertIsNone(age_seconds((self.now+timedelta(seconds=1)).isoformat(),self.now))

    def test_reserved_entry_uses_persisted_limit_and_stops_after_three_attempts(self):
        repository=ModuleType("news.repository")
        repository.supabase=MagicMock()
        with patch.dict(sys.modules,{"news.repository":repository}):
            reconcile=importlib.import_module("trader.reconcile")
        intent={"id":"local","client_order_id":"hzn-entry","ticker":"AAPL","side":"buy",
                "quantity":2,"status":"pending_submit","limit_price":25,"submission_attempts":0}
        with patch.object(reconcile,"supabase"), patch.object(reconcile,"apply_broker_order") as apply, \
             patch.object(reconcile.broker,"submit_order",return_value={"id":"broker"}) as submit:
            reconcile.send_reserved_order(intent)
            self.assertEqual(submit.call_args.args[0]["type"],"limit")
            self.assertEqual(submit.call_args.args[0]["limit_price"],"25")
            apply.assert_called_once()
            reconcile.send_reserved_order({**intent,"submission_attempts":3})
            self.assertEqual(submit.call_count,1)


class OrderErrorBookkeepingTests(unittest.TestCase):
    def test_repeated_error_is_not_rewritten(self):
        repository=ModuleType("news.repository")
        repository.supabase=MagicMock()
        with patch.dict(sys.modules,{"news.repository":repository}):
            sys.modules.pop("trader.repository",None)
            module=importlib.import_module("trader.repository")
            sys.modules.pop("trader.repository",None)
        with patch.object(module,"supabase") as db:
            module.record_error("o","ReadTimeout","ReadTimeout")
            db.table.assert_not_called()
            module.record_error("o","ReadTimeout","ConnectError")
            db.table.return_value.update.assert_called_once_with({"error":"ReadTimeout"})


class OrderCostTests(unittest.TestCase):
    def reserve(self,fee):
        repository=ModuleType("news.repository")
        repository.supabase=MagicMock()
        with patch.dict(sys.modules,{"news.repository":repository}):
            sys.modules.pop("trader.repository",None)
            module=importlib.import_module("trader.repository")
            sys.modules.pop("trader.repository",None)
        with patch.object(module,"settings",SimpleNamespace(modeled_fee_per_order=fee)):
            module.reserve_order("s","AAA",1,"qualifying_signal",strategy_version="v1",reference_price=10.5)
        return repository.supabase.table.return_value.insert.call_args.args[0]

    def test_fee_is_stored_as_an_assumption_or_left_unknown(self):
        row=self.reserve(0)
        self.assertEqual((row["fee"],row["fee_source"]),(0,"modeled"))
        row=self.reserve(None)
        self.assertNotIn("fee",row)
        self.assertEqual((row["reference_price"],row["strategy_version"]),(10.5,"v1"))


class SkipBookkeepingTests(unittest.TestCase):
    def setUp(self):
        repository=ModuleType("news.repository")
        self.db=repository.supabase=MagicMock()
        with patch.dict(sys.modules,{"news.repository":repository}):
            sys.modules.pop("trader.repository",None)
            self.module=importlib.import_module("trader.repository")
            sys.modules.pop("trader.repository",None)
        self.upsert=self.db.table.return_value.upsert

    def written(self):
        return [(row["signal_id"],row["reason"],call.kwargs["ignore_duplicates"])
                for call in self.upsert.call_args_list for row in call.args[0]]

    def test_only_new_or_changed_reasons_are_written(self):
        self.module.record_skips({"a":"score_too_low"})
        self.module.record_skips({"a":"score_too_low","b":"position_limit"})
        self.module.record_skips({"a":"score_too_low","b":"ticker_in_use"})
        self.assertEqual(self.written(),[("a","score_too_low",False),("b","position_limit",False),("b","ticker_in_use",False)])

    def test_ageing_never_replaces_a_known_reason(self):
        self.module.record_skips({"a":"position_limit"})
        self.module.record_skips({"a":"news_too_old","b":"news_too_old"})
        # After a restart the database keeps the earlier reason (insert only).
        self.assertEqual(self.written(),[("a","position_limit",False),("b","news_too_old",True)])

    def test_failed_write_is_logged_and_retried(self):
        self.upsert.return_value.execute.side_effect=[RuntimeError(),None]
        with self.assertLogs("trader.repository","WARNING"):
            self.module.record_skips({"a":"score_too_low"})
        self.module.record_skips({"a":"score_too_low"})
        self.assertEqual(self.upsert.call_count,2)

    def test_bulk_reason_is_written_at_most_every_five_minutes(self):
        now=datetime(2026,12,1,tzinfo=timezone.utc)
        with patch.object(self.module.time,"monotonic",side_effect=[1000,1100,1301]):
            for _ in range(3):
                self.module.record_bulk_skips("market_closed",now)
        self.assertEqual(self.db.rpc.call_count,2)
