"""Run after src/analysis.py: python -m unittest discover -s tests -v."""
from pathlib import Path
import sqlite3, json, unittest
import pandas as pd
import numpy as np
R=Path(__file__).resolve().parents[1]/"reports"
class VerifiedOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con=sqlite3.connect(R/"zippto.sqlite")
        cls.audit=json.loads((R/"audit.json").read_text())
        cls.answer=json.loads((R/"answers.json").read_text())
    @classmethod
    def tearDownClass(cls):cls.con.close()
    def fetch(self,query): return self.con.execute(query).fetchone()[0]
    def test_clean_count(self):
        a=self.audit
        self.assertEqual(a["raw_rows"]-a["duplicate_rows_removed"]-a["test_rows_removed"]-a["cancelled_rows_removed"]-a["refund_rows_linked"],self.fetch("SELECT COUNT(*) FROM orders"))
        self.assertEqual(self.fetch("SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM orders"),0)
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders WHERE delivery_fee<0 OR refund>gmv OR gmv<=0"),0)
    def test_cost_ledger(self):
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM store_nights"),16*56)
        self.assertEqual(self.fetch("SELECT SUM(cost) FROM store_nights"),16*56*2300)
        self.assertAlmostEqual(self.fetch("SELECT SUM(store_cost_total) FROM orders"),self.fetch("SELECT SUM(cost) FROM store_nights"),places=5)
        self.assertAlmostEqual(self.fetch("SELECT MAX(ABS(margin-(.22*(gmv-discount)+delivery_fee-rider_cost-packaging-store_cost_total))) FROM orders"),0,places=9)
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders WHERE band='Day' AND store_cost_total!=0"),0)
    def test_night_window(self):
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders WHERE (band='Night') != (hour<4)"),0)
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders WHERE since_launch=1 AND (date < '2026-09-28' OR date >= '2026-11-23')"),0)
    def test_answers_pandas(self):
        d=pd.read_sql_query("SELECT * FROM orders",self.con)
        post=d[d.since_launch.eq(1)]
        night=post[post.band.eq("Night")]
        self.assertEqual(len(d),self.answer[0]["answer"][0]["delivered_orders"])
        self.assertAlmostEqual(100*len(night)/len(post),self.answer[2]["answer"][0]["night_share_pct"],places=4)
        self.assertAlmostEqual(night.margin.mean(),self.answer[5]["answer"][1]["margin_per_order"],places=2)
        self.assertAlmostEqual(100*night.groupby("customer_id").size().ge(2).mean(),self.answer[7]["answer"][0]["repeat_pct"],places=4)
        self.assertAlmostEqual(100*night.refund.sum()/night.gmv.sum(),self.answer[8]["answer"][1]["refund_pct"],places=4)
    def test_itt_denominator(self):
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM assignment"),42000)
        r=self.answer[11]["answer"]
        self.assertEqual(sum(x["assigned_users"] for x in r),42000)
        self.assertEqual(sum(x["night_orders"] for x in r),self.fetch("SELECT COUNT(*) FROM orders WHERE since_launch=1 AND band='Night'"))
        e=pd.read_csv(R/"experiment_results.csv")
        n=e[(e.scope=="night")&(e.metric=="orders per assigned user")].iloc[0]
        self.assertAlmostEqual(n.free,r[1]["orders_per_user"],places=6)
        self.assertAlmostEqual(n.control,r[0]["orders_per_user"],places=6)
if __name__=="__main__":unittest.main()
