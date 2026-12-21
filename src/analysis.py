"""Reproducible Zippto Night Owl data preparation and analysis."""
from pathlib import Path
import argparse, json, sqlite3, urllib.request, zipfile
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
LAUNCH = pd.Timestamp("2026-09-28")
END = pd.Timestamp("2026-11-23")
URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
CITY = {"bangalore":"Bengaluru","bengaluru":"Bengaluru","blr":"Bengaluru","mumbai":"Mumbai","bombay":"Mumbai","gurgaon":"Gurugram","gurugram":"Gurugram","hyderabad":"Hyderabad","hyd":"Hyderabad"}

def find_data(data_dir=None):
    if data_dir:
        return Path(data_dir)
    folder = ROOT/"data"/"raw"
    for p in [folder, *[x for x in folder.rglob("*") if x.is_dir()]]:
        if (p/"orders.csv").exists(): return p
    folder.mkdir(parents=True, exist_ok=True)
    z=folder/"dataset.zip"
    urllib.request.urlretrieve(URL,z)
    with zipfile.ZipFile(z) as file:
        for member in file.infolist():
            candidate=(folder/member.filename).resolve()
            assert candidate.is_relative_to(folder.resolve()),"Unsafe archive path"
        file.extractall(folder)
    for p in [folder,*[x for x in folder.rglob("*") if x.is_dir()]]:
        if (p/"orders.csv").exists(): return p
    raise FileNotFoundError("Place the nine source files under data/raw/.")

def prepare(data_dir, output):
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    raw=pd.read_csv(data_dir/"orders.csv")
    customers=pd.read_csv(data_dir/"customers.csv")
    stores=pd.read_csv(data_dir/"stores.csv")
    riders=pd.read_csv(data_dir/"riders.csv")
    assignment=pd.read_csv(data_dir/"experiment_assignment.csv")
    rider_cost=pd.read_csv(data_dir/"cost_rider_by_hour.csv")
    costs=json.loads((data_dir/"cost_sheet.json").read_text())
    assert all(x[k].is_unique for x,k in [(customers,"customer_id"),(stores,"store_id"),(riders,"rider_id"),(assignment,"customer_id"),(rider_cost,"hour")])
    assert set(assignment.customer_id)==set(customers.customer_id)
    x=raw.copy()
    utc=x.created_at.str.endswith("Z")
    assert utc.eq(x.source_system.eq("legacy_pos")).all()
    x["created_ist"]=pd.to_datetime(x.created_at.str.replace("T"," ").str.rstrip("Z"),format="%Y-%m-%d %H:%M:%S")+pd.to_timedelta(utc.astype(int)*330,unit="min")
    canon=x.city.str.strip().str.lower().map(CITY)
    assert canon.notna().all()
    audit={"raw_rows":len(raw),"raw_exact_duplicate_rows":int(raw.duplicated().sum()),"raw_utc_rows":int(utc.sum()),"raw_city_rows_changed":int(canon.ne(x.city).sum()),"raw_test_rows":int(x.is_test.sum()),"raw_refund_rows":int(x.status.eq("REFUNDED").sum()),"raw_cancelled_rows":int(x.status.eq("CANCELLED").sum()),"raw_status_counts":raw.status.value_counts().to_dict(),"raw_city_counts":raw.city.value_counts().to_dict(),"raw_utc_night_flag_changed":int((utc & (pd.to_datetime(x.created_at.str.replace("T"," ").str.rstrip("Z"),format="%Y-%m-%d %H:%M:%S").dt.hour.lt(4)!=x.created_ist.dt.hour.lt(4))).sum())}
    x["city"]=canon
    # A duplicate may arrive from both integrations; compare normalized business fields.
    canonical=x.drop(columns=["created_at","source_system"])
    conflicts=canonical.groupby("order_id").nunique(dropna=False).gt(1).any(axis=1)
    assert not conflicts.any(), f"{conflicts.sum()} conflicting ids"
    audit["conflicting_duplicate_ids_after_normalization"]=int(conflicts.sum())
    audit["duplicate_rows_removed"]=int(x.duplicated("order_id").sum())
    x=x.drop_duplicates("order_id").copy()
    audit["after_dedup"]=len(x)
    audit["dedup_status_counts"]=x.status.value_counts().to_dict()
    audit["test_rows_removed"]=int(x.is_test.sum())
    x=x[~x.is_test].copy()
    audit["after_test_filter"]=len(x)
    audit["cancelled_rows_removed"]=int(x.status.eq("CANCELLED").sum())
    refund=x[x.status.eq("REFUNDED")].copy()
    d=x[x.status.eq("DELIVERED")].copy()
    assert refund.order_id.str.endswith("-R").all() and refund.gmv.lt(0).all()
    refund["parent_id"]=refund.order_id.str.removesuffix("-R")
    assert refund.parent_id.isin(d.order_id).all()
    parent=d.set_index("order_id")
    assert refund.customer_id.eq(refund.parent_id.map(parent.customer_id)).all()
    assert refund.store_id.eq(refund.parent_id.map(parent.store_id)).all()
    assert refund.created_ist.ge(refund.parent_id.map(parent.created_ist)).all()
    assert d.gmv.gt(0).all() and d.delivered_minutes.notna().all()
    assert d.city.eq(d.store_id.map(stores.set_index("store_id").city)).all()
    assert d.store_id.isin(stores.store_id).all() and d.rider_id.isin(riders.rider_id).all()
    assert d.customer_id.isin(customers.customer_id).all()
    audit["refund_rows_linked"]=len(refund)
    audit["refund_unmatched"]=0
    r=-refund.groupby("parent_id").gmv.sum()
    d["refund"]=d.order_id.map(r).fillna(0)
    assert d.refund.le(d.gmv+1e-8).all()
    d["net_gmv"]=d.gmv-d.refund
    d["hour"]=d.created_ist.dt.hour
    d["band"]=np.where(d.hour.lt(4),"Night","Day")
    d["date"]=d.created_ist.dt.normalize()
    d["week"]=(d.date-LAUNCH).dt.days//7+1
    d["since_launch"]=d.created_ist.ge(LAUNCH)&d.created_ist.lt(END)
    d["on_time"]=d.delivered_minutes.le(d.promised_minutes).astype(int)
    d["experiment_group"]=d.customer_id.map(assignment.set_index("customer_id").experiment_group)
    d["rider_cost"]=d.hour.map(rider_cost.set_index("hour").rider_cost_per_order)
    d["packaging"]=costs["packaging_cost_per_order"]
    # Source definition specifies 22% of (GMV-discount) + delivery fee.
    # Track refund-adjusted sensitivity separately; do not silently override sheet.
    d["net_revenue"]=costs["gross_margin_on_goods"]*(d.gmv-d.discount)+d.delivery_fee
    d["refund_adjusted_revenue"]=costs["gross_margin_on_goods"]*(d.net_gmv-d.discount)+d.delivery_fee
    d["variable_margin"]=d.net_revenue-d.rider_cost-d.packaging
    d["store_cost"]=0.0
    d["empty_store_cost"]=0.0
    n=d[d.since_launch & d.band.eq("Night")].copy()
    enabled=stores[stores.night_enabled]
    assert n.store_id.isin(enabled.store_id).all()
    dates=pd.date_range(LAUNCH,END-pd.Timedelta(days=1))
    ledger=enabled[["store_id","city"]].merge(pd.DataFrame({"date":dates}),how="cross")
    counts=n.groupby(["store_id","date"]).size().rename("orders").reset_index()
    ledger=ledger.merge(counts,on=["store_id","date"],how="left")
    ledger["orders"]=ledger.orders.fillna(0).astype(int)
    ledger["cost"]=float(costs["night_store_cost_per_store_per_night_inr"])
    ledger["week"]=(ledger.date-LAUNCH).dt.days//7+1
    # Allocate actual store-night cost to its orders; empty nights pooled by city-week.
    nonempty=ledger[ledger.orders.gt(0)].set_index(["store_id","date"])
    key=pd.MultiIndex.from_frame(n[["store_id","date"]])
    d.loc[n.index,"store_cost"]=(nonempty.cost/nonempty.orders).reindex(key).to_numpy()
    empty=ledger[ledger.orders.eq(0)].groupby(["city","week"]).cost.sum()
    vol=n.groupby(["city","week"]).size()
    assert empty.index.isin(vol.index).all(),"City-week without night orders; retain unallocated cost ledger"
    empty_per_order=empty.div(vol).fillna(0)
    cityweek=pd.MultiIndex.from_frame(n[["city","week"]])
    d.loc[n.index,"empty_store_cost"]=empty_per_order.reindex(cityweek,fill_value=0).to_numpy()
    d["store_cost_total"]=d.store_cost+d.empty_store_cost
    d["margin"]=d.variable_margin-d.store_cost_total
    d["refund_adjusted_margin"]=d.margin-(d.refund*costs["gross_margin_on_goods"])
    assert np.isclose(d.store_cost_total.sum(),ledger.cost.sum())
    audit.update({"clean_delivered_orders":len(d),"net_gmv_reconciled":float(d.net_gmv.sum()),"clean_city_count":int(d.city.nunique()),"clean_duplicate_ids":int(d.order_id.duplicated().sum()),"clean_test_rows":int(d.is_test.sum()),"clean_missing_delivery_minutes":int(d.delivered_minutes.isna().sum()),"clean_unmatched_assignments":int(d.experiment_group.isna().sum()),"night_enabled_stores":len(enabled),"launch_nights":len(dates),"store_nights":len(ledger),"empty_store_nights":int(ledger.orders.eq(0).sum()),"total_store_cost":float(ledger.cost.sum()),"empty_night_cost":float(ledger.loc[ledger.orders.eq(0),"cost"].sum()),"raw_noncanonical_city_spellings":int(raw.city.nunique()-d.city.nunique()),"refund_parent_count":int(d.refund.gt(0).sum()),"refund_total":float(d.refund.sum())})
    assert len(raw)==audit["duplicate_rows_removed"]+audit["test_rows_removed"]+audit["cancelled_rows_removed"]+audit["refund_rows_linked"]+len(d)
    db=output/"zippto.sqlite"
    with sqlite3.connect(db) as con:
        cols=["order_id","customer_id","store_id","rider_id","city","created_ist","date","hour","week","band","since_launch","gmv","refund","net_gmv","discount","delivery_fee","promo_code","promised_minutes","delivered_minutes","on_time","experiment_group","rider_cost","packaging","net_revenue","variable_margin","store_cost","empty_store_cost","store_cost_total","margin","refund_adjusted_margin"]
        d[cols].to_sql("orders",con,index=False,if_exists="replace")
        assignment.to_sql("assignment",con,index=False,if_exists="replace")
        customers.to_sql("customers",con,index=False,if_exists="replace")
        ledger.to_sql("store_nights",con,index=False,if_exists="replace")
        pd.DataFrame([{"metric":k,"value":v} for k,v in audit.items() if not isinstance(v,dict)]).to_sql("audit",con,index=False,if_exists="replace")
        con.execute("CREATE INDEX IF NOT EXISTS ix_orders_group ON orders(since_launch,band,city,week)")
    (output/"audit.json").write_text(json.dumps(audit,indent=2))
    return d, assignment, customers, ledger, audit

def experiment(d, assignment, customers, output):
    # Unit of randomization and analysis: assigned customer, including zero orders.
    post=d[d.since_launch].copy()
    pre=d[~d.since_launch].copy()
    night=post[post.band.eq("Night")]
    base=assignment.merge(customers,on="customer_id",validate="one_to_one").set_index("customer_id")
    base["pre_orders"]=pre.groupby("customer_id").size()
    base["pre_gmv"]=pre.groupby("customer_id").gmv.sum()
    base["pre_active"]=base.pre_orders.notna().astype(int)
    def attach(prefix, df):
        base[prefix+"_orders"]=df.groupby("customer_id").size()
        base[prefix+"_gmv"]=df.groupby("customer_id").gmv.sum()
        base[prefix+"_variable_margin"]=df.groupby("customer_id").variable_margin.sum()
        base[prefix+"_allocated_margin"]=df.groupby("customer_id").margin.sum()
    attach("night",night); attach("all",post)
    base=base.fillna(0)
    for k in ["night","all"]: base[k+"_conversion"]=base[k+"_orders"].gt(0).astype(int)
    base["signup_age_days"]=(LAUNCH-pd.to_datetime(base.signup_date)).dt.days
    f=base[base.experiment_group.eq("free_delivery")]; c=base[base.experiment_group.eq("control")]
    def mean_diff(name,a,b,scope):
        a=np.asarray(a,dtype=float); b=np.asarray(b,dtype=float)
        diff=a.mean()-b.mean(); va=a.var(ddof=1)/len(a); vb=b.var(ddof=1)/len(b)
        se=np.sqrt(va+vb); df=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1)) if se else np.inf
        crit=stats.t.ppf(.975,df)
        pv=2*stats.t.sf(abs(diff/se),df) if se else (1.0 if diff==0 else 0.0)
        return dict(scope=scope,metric=name,free=float(a.mean()),control=float(b.mean()),difference=float(diff),ci_low=float(diff-crit*se),ci_high=float(diff+crit*se),p_value=float(pv),lift_pct=float(100*diff/b.mean()) if b.mean()!=0 else None)
    def ratio(name, numerator, denominator, scope):
        # Delta-method user-clustered ratio of totals; retain zero-order users.
        estimates=[]; variances=[]
        for g in [f,c]:
            y=g[numerator].to_numpy(); x=g[denominator].to_numpy()
            theta=y.sum()/x.sum(); inf=(y-theta*x)/x.mean()
            estimates.append(theta); variances.append(inf.var(ddof=1)/len(g))
        a,b=estimates; diff=a-b; se=np.sqrt(sum(variances))
        return dict(scope=scope,metric=name,free=a,control=b,difference=diff,ci_low=diff-1.96*se,ci_high=diff+1.96*se,p_value=2*stats.norm.sf(abs(diff/se)),lift_pct=100*diff/b if b else None)
    results=[]
    for scope in ["night","all"]:
        for field in ["conversion","orders","gmv","variable_margin","allocated_margin"]:
            key=scope+"_"+field
            results.append(mean_diff(field+" per assigned user",f[key],c[key],scope))
        results.append(ratio("AOV",scope+"_gmv",scope+"_orders",scope))
        results.append(ratio("variable margin per order",scope+"_variable_margin",scope+"_orders",scope))
        results.append(ratio("allocated margin per order",scope+"_allocated_margin",scope+"_orders",scope))
    balance=[mean_diff(k,f[k],c[k],"pre-launch balance") for k in ["pre_orders","pre_gmv","pre_active","signup_age_days"]]
    city=pd.crosstab(base.city,base.experiment_group)
    chi=stats.chi2_contingency(city)
    srm=stats.chisquare([len(f),len(c)])
    checks={"assigned_free":len(f),"assigned_control":len(c),"sample_ratio_mismatch_p":float(srm.pvalue),"city_balance_chi2_p":float(chi.pvalue),"city_counts":city.to_dict(),"balance":balance,"night_fee_free":float(night[night.experiment_group.eq("free_delivery")].delivery_fee.mean()),"night_fee_control":float(night[night.experiment_group.eq("control")].delivery_fee.mean())}
    weekly=[]
    for w in range(1,9):
        count=night[night.week.eq(w)].groupby("customer_id").size().reindex(base.index,fill_value=0)
        weekly.append(dict(week=w,**mean_diff("orders per assigned user",count.loc[f.index],count.loc[c.index],"weekly night")))
    # Compare per-user average weekly effects weeks 1-2 vs 7-8 (same users, correlated).
    early=night[night.week.isin([1,2])].groupby("customer_id").size().reindex(base.index,fill_value=0)/2
    late=night[night.week.isin([7,8])].groupby("customer_id").size().reindex(base.index,fill_value=0)/2
    novelty=mean_diff("late minus early weekly orders", (late-early).loc[f.index],(late-early).loc[c.index],"novelty difference-in-differences")
    checks["novelty"]=novelty
    try:
        from src.adjustment import adjusted_itt
    except ModuleNotFoundError:
        from adjustment import adjusted_itt
    adjusted_itt(base).to_csv(output/"experiment_adjusted.csv",index=False)
    results=pd.DataFrame(results); weekly=pd.DataFrame(weekly)
    results.to_csv(output/"experiment_results.csv",index=False)
    weekly.to_csv(output/"experiment_weekly.csv",index=False)
    (output/"experiment_checks.json").write_text(json.dumps(checks,indent=2))
    # Descriptive habit comparison; not causal.
    base["night_user"]=base.night_orders.gt(0)
    day=post[post.band.eq("Day")].groupby("customer_id").size().reindex(base.index,fill_value=0)
    preday=pre[pre.band.eq("Day")].groupby("customer_id").size().reindex(base.index,fill_value=0)
    base["day_post"]=day; base["day_pre"]=preday
    habit=base.groupby("night_user").agg(users=("day_post","size"),pre_day_orders_per_user=("day_pre","mean"),post_day_orders_per_user=("day_post","mean")).reset_index()
    habit["change"]=habit.post_day_orders_per_user-habit.pre_day_orders_per_user
    habit.to_csv(output/"daytime_habit.csv",index=False)
    # Four-week simple weekly OLS trend; backtest final 2 weeks versus naive and select using MAE.
    y=night.groupby("week").size().reindex(range(1,9),fill_value=0).to_numpy(dtype=float)
    train=y[:6]; test=y[6:]; x=np.arange(1,7); lr=stats.linregress(x,train)
    pred=np.maximum(0,lr.intercept+lr.slope*np.arange(7,9)); naive=np.repeat(train[-1],2)
    scores={"trend_mae":float(np.abs(pred-test).mean()),"naive_mae":float(np.abs(naive-test).mean())}
    model="trend" if scores["trend_mae"]<scores["naive_mae"] else "naive"
    if model=="trend":
        fit=stats.linregress(np.arange(1,9),y); future=fit.intercept+fit.slope*np.arange(9,13)
        residual=y-(fit.intercept+fit.slope*np.arange(1,9))
        s=np.sqrt((residual**2).sum()/6); h=stats.t.ppf(.975,6)*s*np.sqrt(1+1/8+(np.arange(9,13)-4.5)**2/42)
    else:
        future=np.repeat(y[-1],4); sigma=np.std(np.diff(y),ddof=1); h=stats.t.ppf(.975,6)*sigma*np.sqrt(np.arange(1,5))
    forecast=pd.DataFrame({"week":np.arange(9,13),"forecast":np.maximum(0,future),"low_approx":np.maximum(0,future-h),"high_approx":np.maximum(0,future+h),"week_start":pd.date_range(END,periods=4,freq="7D").date})
    forecast.to_csv(output/"forecast.csv",index=False)
    (output/"forecast_model.json").write_text(json.dumps({"selected":model,**scores,"historical_weeks":y.tolist(),"interval":"Approximate model-based 95% prediction intervals; only eight history points."},indent=2))
    return results, checks, weekly

def main():
    p=argparse.ArgumentParser(); p.add_argument("--data-dir"); p.add_argument("--output",default=str(ROOT/"reports")); args=p.parse_args()
    output=Path(args.output)
    d,a,c,l,audit=prepare(find_data(args.data_dir),output)
    experiment(d,a,c,output)
    with sqlite3.connect(output/"zippto.sqlite") as con:
        queries=(ROOT/"sql"/"business_questions.sql").read_text().split("-- Q")[1:]
        answers=[]
        for query in queries:
            heading, sql=query.split("\n",1)
            result=pd.read_sql_query(sql,con)
            answers.append({"question":int(heading.split()[0]),"title":heading.split(" ",1)[1].strip(),"query":sql.strip(),"answer":json.loads(result.to_json(orient="records"))})
        (output/"answers.json").write_text(json.dumps(answers,indent=2))
        unit=pd.read_sql_query("""
        SELECT city, band, COUNT(*) AS orders, SUM(gmv) AS gmv, SUM(refund) AS refunds,
          AVG(gmv) AS aov, AVG(discount) AS discount_per_order, AVG(delivery_fee) AS fee_per_order,
          AVG(net_revenue) AS revenue_per_order, AVG(rider_cost) AS rider_per_order,
          AVG(packaging) AS packaging_per_order, AVG(store_cost_total) AS store_per_order,
          SUM(margin) AS total_margin, AVG(margin) AS margin_per_order,
          AVG(refund_adjusted_margin) AS refund_adjusted_margin_per_order
        FROM orders WHERE since_launch=1 GROUP BY city, band ORDER BY band, city
        """,con)
        unit.to_csv(output/"unit_economics.csv",index=False)
        pd.read_sql_query("SELECT city, hour, COUNT(*) AS orders, AVG(net_revenue) AS revenue, AVG(rider_cost) AS rider, AVG(packaging) AS packaging, AVG(store_cost_total) AS store_cost, AVG(margin) AS margin FROM orders WHERE since_launch=1 GROUP BY city,hour ORDER BY city,hour",con).to_csv(output/"hourly_economics.csv",index=False)
    print(json.dumps(audit,indent=2))
    print("Analysis complete:", output)
if __name__=="__main__": main()
