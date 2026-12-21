"""Test secure intent planning and calculations without spending API quota."""
import json
from pathlib import Path
import sqlite3
import unittest
import urllib.error
from unittest.mock import patch, MagicMock
import pandas as pd
from src.chatbot import _base,validate_plan,gemini_plan,gemini_plans,demo_plan,demo_plans,execute_plan,DailyBudget,PlanError,ProviderError

ROOT=Path(__file__).resolve().parents[1]
class ChatbotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with sqlite3.connect(ROOT/"reports/zippto.sqlite") as con:
            cls.orders=pd.read_sql_query("SELECT * FROM orders WHERE since_launch=1",con)
        cls.reports=ROOT/"reports"
    def run_plan(self,plan,selected=None):
        return execute_plan(plan,self.orders if selected is None else selected,self.reports)
    def test_city_night_margin(self):
        p=_base(metrics=["margin_per_order"],group_by="city",bands=["Night"],sort_metric="margin_per_order",sort_direction="asc",limit=1)
        e=self.run_plan(p)
        self.assertEqual(e.table.iloc[0]["city"],"Hyderabad")
        self.assertAlmostEqual(e.table.iloc[0]["Contribution margin / order (INR)"],-52.14,2)
    def test_night_share_denominator(self):
        e=self.run_plan(_base(metrics=["night_share_pct"]))
        self.assertAlmostEqual(e.table.iloc[0]["Night order share (%)"],16.8904,4)
    def test_grouped_day_night(self):
        e=self.run_plan(_base(metrics=["aov","margin_per_order","orders"],group_by="band"))
        night=e.table[e.table.band=="Night"].iloc[0]
        self.assertEqual(night["Delivered orders"],29343)
        self.assertAlmostEqual(night["Contribution margin / order (INR)"],-21.52,2)
    def test_intersect_filters(self):
        e=self.run_plan(_base(metrics=["orders"],cities=["Mumbai"]),self.orders[self.orders.city=="Bengaluru"])
        self.assertTrue(e.table.empty)
    def test_official_answers_and_forecast(self):
        e=self.run_plan(_base("official_answer",question_number=10))
        self.assertEqual(e.table.iloc[0]["duplicates_removed"],3702)
        self.assertEqual(len(self.run_plan(_base("forecast")).table),4)
        self.assertEqual(len(self.run_plan(_base("experiment",experiment_scope="both")).table),16)
    def test_invalid_model_outputs(self):
        defaults=_base(metrics=["orders"])
        for bad in [defaults|{"sql":"DROP TABLE orders"},defaults|{"group_by":"customer_id"},defaults|{"cities":["Delhi"]},defaults|{"limit":500},defaults|{"metrics":["secret"]}]:
            with self.subTest(bad=bad),self.assertRaises(PlanError):validate_plan(bad)
    def test_demo_label_and_fallback(self):
        p=demo_plan("Which city has the lowest night margin?")
        self.assertEqual(p["group_by"],"city")
        self.assertEqual(p["bands"],["Night"])
        self.assertEqual(demo_plan("Write me a poem")["mode"],"unsupported")
    @patch("src.chatbot.urllib.request.urlopen")
    def test_mock_provider_real_request_contract(self,mock_url):
        plan=_base(metrics=["orders"],cities=["Mumbai"])
        response=MagicMock()
        response.read.return_value=json.dumps({"candidates":[{"content":{"parts":[{"text":json.dumps(plan)}]}}]}).encode()
        mock_url.return_value.__enter__.return_value=response
        self.assertEqual(gemini_plan("How many orders in Mumbai?","test-key","gemini-helium"),plan)
        request=mock_url.call_args.args[0]
        self.assertEqual(request.full_url,"https://generativelanguage.googleapis.com/v1beta/models/gemini-helium:generateContent")
        self.assertEqual(request.get_header("X-goog-api-key"),"test-key")
        body=json.loads(request.data)
        self.assertEqual(body["generationConfig"]["responseMimeType"],"application/json")
        self.assertNotIn("test-key",request.data.decode())
    def mock_response(self,mock_url,plans,finish="STOP"):
        response=MagicMock()
        response.read.return_value=json.dumps({"candidates":[{"finishReason":finish,"content":{"parts":[
            {"text":"not the answer","thought":True},{"text":json.dumps(plans)}]}}]}).encode()
        mock_url.return_value.__enter__.return_value=response
        return response

    def test_project_overview(self):
        plan=demo_plan("Tell me about Zippto.")
        self.assertEqual(plan["mode"],"overview")
        e=self.run_plan(plan)
        results=dict(zip(e.table.Metric,e.table.Result))
        self.assertEqual(results["Clean delivered orders (16 weeks)"],"316,981")
        self.assertEqual(results["Post-launch orders"],"173,726")
        self.assertEqual(results["Night contribution per order"],"INR -21.52")
        self.assertIn("Hyderabad",results["Lowest night margin city"])
        self.assertIn("Full portfolio",e.message)

    def test_multi_question_fallback_and_novelty(self):
        plans=demo_plans("· Compare night and day AOV · Did the offer wear off?")
        self.assertEqual([p["mode"] for p in plans],["orders","novelty"])
        self.assertEqual(plans[0]["group_by"],"band")
        self.assertEqual(plans[0]["metrics"],["aov"])
        result=self.run_plan(plans[0])
        self.assertIn("475.08",result.message)
        self.assertIn("575.30",result.message)
        self.assertIn("36.57%",self.run_plan(plans[1]).message)
        self.assertEqual(len(demo_plans("Compare night and day AOV and did the offer wear off?")),2)
        with self.assertRaises(PlanError):
            demo_plans("orders; forecast; repeat; margin")

    @patch("src.chatbot.urllib.request.urlopen")
    def test_multi_model_response(self,mock_url):
        plans=[_base(metrics=["aov"],group_by="band"),_base("novelty")]
        self.mock_response(mock_url,{"plans":plans})
        self.assertEqual(gemini_plans("Compare night and day AOV; did the offer wear off?","test-key"),plans)
        body=json.loads(mock_url.call_args.args[0].data)
        self.assertIn("plans",body["generationConfig"]["responseJsonSchema"]["properties"])
        self.assertEqual(body["generationConfig"]["thinkingConfig"]["thinkingLevel"],"LOW")
        self.assertEqual(mock_url.call_count,1)

    @patch("src.chatbot.urllib.request.urlopen")
    def test_bad_multi_response_rejects_every_plan(self,mock_url):
        plans=[_base(metrics=["orders"]),_base(metrics=["orders"],group_by="customer_id")]
        self.mock_response(mock_url,{"plans":plans})
        with self.assertRaisesRegex(ProviderError,"invalid analytical plan"):
            gemini_plans("Show orders and individual customers","test-key")

    @patch("src.chatbot.urllib.request.urlopen")
    def test_truncated_model_response(self,mock_url):
        self.mock_response(mock_url,{"plans":[_base(metrics=["orders"])]},"MAX_TOKENS")
        with self.assertRaisesRegex(ProviderError,"MAX_TOKENS"):
            gemini_plans("How many orders?","test-key")

    @patch("src.chatbot.time.sleep")
    @patch("src.chatbot.urllib.request.urlopen")
    def test_transient_http_retry_counts_each_attempt(self,mock_url,mock_sleep):
        self.mock_response(mock_url,{"plans":[_base("overview")]})
        context=mock_url.return_value
        mock_url.side_effect=[urllib.error.HTTPError("https://example.invalid",503,"unavailable",{},None),context]
        reserve=MagicMock()
        self.assertEqual(gemini_plans("Tell me about Zippto","key",reserve_attempt=reserve)[0]["mode"],"overview")
        self.assertEqual(reserve.call_count,2)
        self.assertEqual(mock_url.call_count,2)
        mock_sleep.assert_called_once()

    @patch("src.chatbot.urllib.request.urlopen")
    def test_quota_failure_does_not_retry_or_leak_key(self,mock_url):
        mock_url.side_effect=urllib.error.HTTPError("https://example.invalid",429,"secret-key",{},None)
        reserve=MagicMock()
        with self.assertRaises(ProviderError) as ctx:
            gemini_plans("How many orders?","secret-key",reserve_attempt=reserve)
        self.assertIn("HTTP 429",str(ctx.exception))
        self.assertNotIn("secret-key",str(ctx.exception))
        self.assertEqual(reserve.call_count,1)

    def test_budget(self):
        budget=DailyBudget(1);budget.reserve()
        with self.assertRaises(ProviderError):budget.reserve()

if __name__=="__main__":unittest.main()
