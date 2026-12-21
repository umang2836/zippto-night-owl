"""Streamlit dashboard for the Zippto analyst challenge. Run streamlit run app.py."""
import json, sqlite3, os
from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from src.analysis import ROOT, find_data, prepare, experiment
from src.chatbot import DEFAULT_MODEL, DailyBudget, PlanError, ProviderError, gemini_plans, demo_plans, execute_plan

st.set_page_config(page_title="Zippto Night Owl | Analytics",layout="wide",page_icon="🦉")
REPORTS=ROOT/"reports"
@st.cache_resource(show_spinner="Preparing verified order-level data…")
def get_db():
    db=REPORTS/"zippto.sqlite"
    if not db.exists():
        d,a,c,l,_=prepare(find_data(os.getenv("ZIPPTO_DATA_DIR")),REPORTS)
        experiment(d,a,c,REPORTS)
    return db

@st.cache_data
def get_orders(db):
    with sqlite3.connect(db) as con:
        return pd.read_sql_query("""SELECT order_id, customer_id, city, store_id, date,
          hour, week, band, experiment_group, gmv, net_gmv, refund, discount, delivery_fee,
          rider_cost, packaging, store_cost_total, net_revenue, margin, refund_adjusted_margin,
          on_time FROM orders WHERE since_launch=1""",con)
orders=get_orders(get_db())
st.title("Zippto · Night Owl")
st.caption("28 Sep – 22 Nov 2026 · IST · Delivered orders · Contribution margin uses the supplied cost-sheet formula")
st.sidebar.header("Explore results")
def options(name, values):
    selection=st.sidebar.multiselect(name, values, default=values)
    return selection
cities=options("City",sorted(orders.city.unique().tolist()))
bands=options("Hour band",["Night","Day"])
weeks=options("Launch week",list(range(1,9)))
groups=options("Experiment group",sorted(orders.experiment_group.unique().tolist()))
hours=st.sidebar.slider("Hour of day (IST)",0,23,(0,23))
d=orders[orders.city.isin(cities)&orders.band.isin(bands)&orders.week.isin(weeks)&orders.experiment_group.isin(groups)&orders.hour.between(*hours)]
def summary(x):
    repeat=x.groupby("customer_id").size()
    return {"Orders":len(x),"Gross GMV":x.gmv.sum(),"Net GMV":x.net_gmv.sum(),"AOV":x.gmv.mean(),"Margin / order":x.margin.mean(),"Repeat rate":100*repeat.ge(2).mean(),"On-time":100*x.on_time.mean()}
s=summary(d)
if d.empty:
    st.warning("No completed orders match these filters. Change the sidebar selections.")
    st.stop()
def money(v):return f"INR {v:,.2f}"
# Three wide cards for high-value totals, four for compact operating KPIs.
# Keeping full amounts visible makes this usable at ordinary browser zoom.
for names in [("Orders","Gross GMV","Net GMV"),("AOV","Margin / order","Repeat rate","On-time")]:
    for cell,name in zip(st.columns(len(names)),names):
        value=s[name]
        if name=="Orders": fmt=f"{value:,}"
        elif name in ["Repeat rate","On-time"]: fmt=f"{value:.1f}%"
        else: fmt=money(value)
        cell.metric(name,fmt)
night_slice=d[d.band.eq("Night")]
day_slice=d[d.band.eq("Day")]
if not night_slice.empty and not day_slice.empty:
    nmargin=night_slice.margin.mean()
    dmargin=day_slice.margin.mean()
    verdict="Night delivery is loss-making" if nmargin < 0 else "Night delivery has positive contribution"
    st.info(f"**{verdict} in this selection.** Night: {money(nmargin)} per order; day: {money(dmargin)} per order.")
elif not night_slice.empty:
    st.info(f"**Selected night contribution:** {money(night_slice.margin.sum())} total, {money(night_slice.margin.mean())} per order.")
st.caption("Repeat rate = customers with 2+ orders / customers with at least one order within the selected slice. Fixed night costs are allocated once, before filtering; group attribution is accounting, not incremental cost.")
tab1,tab2,tab3,tab4=st.tabs(["Performance","Experiment","Forecast & habit","Ask the data"])
with tab1:
    lhs,rhs=st.columns(2)
    hourly=d.groupby(["hour","band"],as_index=False).agg(orders=("order_id","size"),margin_per_order=("margin","mean"))
    fig=px.bar(hourly,x="hour",y="margin_per_order",color="band",color_discrete_map={"Night":"#e76f51","Day":"#2a9d8f"},title="Contribution margin by order hour",labels={"hour":"Hour (IST)","margin_per_order":"INR / order","band":"Hour band"})
    fig.add_hline(y=0,line_dash="dot");lhs.plotly_chart(fig,use_container_width=True)
    city=d.groupby(["city","band"],as_index=False).agg(margin_per_order=("margin","mean"))
    rhs.plotly_chart(px.bar(city,x="city",y="margin_per_order",color="band",barmode="group",title="City economics",labels={"city":"City","margin_per_order":"INR / order","band":"Hour band"},color_discrete_map={"Night":"#e76f51","Day":"#2a9d8f"}),use_container_width=True)
    lhs,rhs=st.columns(2)
    weekly=d.groupby(["week","band"],as_index=False).agg(orders=("order_id","size"),net_gmv=("net_gmv","sum"))
    lhs.plotly_chart(px.line(weekly,x="week",y="orders",color="band",markers=True,title="Weekly completed orders",labels={"week":"Launch week","orders":"Delivered orders","band":"Hour band"},color_discrete_map={"Night":"#e76f51","Day":"#2a9d8f"}),use_container_width=True)
    waterfall=go.Figure(go.Waterfall(
        x=["Revenue","Rider","Packaging","Night store","Contribution"],
        y=[d.net_revenue.mean(),-d.rider_cost.mean(),-d.packaging.mean(),-d.store_cost_total.mean(),0],
        measure=["absolute","relative","relative","relative","total"],
        connector={"line":{"color":"#64748b"}},
        increasing={"marker":{"color":"#2a9d8f"}},decreasing={"marker":{"color":"#e76f51"}},
        totals={"marker":{"color":"#2a9d8f" if d.margin.mean()>=0 else "#e76f51"}},
        hovertemplate="%{x}: INR %{y:,.2f}<extra></extra>"
    ))
    waterfall.update_layout(title="Per-order contribution bridge",yaxis_title="INR / order",showlegend=False)
    rhs.plotly_chart(waterfall,use_container_width=True)
    st.subheader("Drill down")
    level=st.selectbox("Group results by",["city","store_id","hour","week","experiment_group","date"])
    table=d.groupby(level,as_index=False).agg(orders=("order_id","size"),net_gmv=("net_gmv","sum"),aov=("gmv","mean"),margin_per_order=("margin","mean"),on_time_pct=("on_time",lambda x:100*x.mean()))
    repeat_by_level=d.groupby([level,"customer_id"]).size().groupby(level).agg(lambda x:100*x.ge(2).mean()).rename("repeat_pct").reset_index()
    table=table.merge(repeat_by_level,on=level,how="left")
    st.dataframe(table.round(2),use_container_width=True,hide_index=True,column_config={
      "net_gmv":st.column_config.NumberColumn("Net GMV (INR)",format="%.2f"),
      "aov":st.column_config.NumberColumn("AOV (INR)",format="%.2f"),
      "margin_per_order":st.column_config.NumberColumn("Margin / order (INR)",format="%.2f"),
      "on_time_pct":st.column_config.NumberColumn("On-time (%)",format="%.1f"),
      "repeat_pct":st.column_config.NumberColumn("Repeat (%)",format="%.1f")})
    st.download_button("Download selected summary CSV",table.to_csv(index=False),file_name="zippto_summary.csv")
with tab2:
    st.subheader("Randomized experiment · all assigned users")
    st.info("This tab intentionally uses the full assigned population and full 8-week post-launch window, regardless of sidebar filters. Conditioning on night buyers or a post-treatment subset would bias the intention-to-treat result.")
    r=pd.read_csv(REPORTS/"experiment_results.csv")
    st.dataframe(r[r.scope.eq("night")].round(5),hide_index=True,use_container_width=True)
    w=pd.read_csv(REPORTS/"experiment_weekly.csv")
    st.plotly_chart(px.line(w,x="week",y=["free","control"],markers=True,title="Night orders per assigned user by week"),use_container_width=True)
    fig=px.scatter(w,x="week",y="difference",error_y=w.ci_high-w.difference,error_y_minus=w.difference-w.ci_low,title="Treatment effect (95% CI)")
    fig.add_hline(y=0,line_dash="dot");st.plotly_chart(fig,use_container_width=True)
    checks=json.loads((REPORTS/"experiment_checks.json").read_text())
    st.write(f"Sample ratio check p={checks['sample_ratio_mismatch_p']:.3f}; city balance p={checks['city_balance_chi2_p']:.3f}. Small pre-active and signup-age imbalances are flagged in the report.")
with tab3:
    st.caption("Portfolio-wide model; eight post-launch weekly observations. Forecast intervals are approximate.")
    fm=json.loads((REPORTS/"forecast_model.json").read_text()); f=pd.read_csv(REPORTS/"forecast.csv")
    hist=pd.DataFrame({"week":range(1,9),"orders":fm["historical_weeks"],"series":"Actual"})
    fut=f[["week","forecast"]].rename(columns={"forecast":"orders"});fut["series"]="Forecast"
    st.plotly_chart(px.line(pd.concat([hist,fut]),x="week",y="orders",color="series",markers=True,title="Four-week demand outlook"),use_container_width=True)
    st.dataframe(f.round(1),hide_index=True)
    st.subheader("Do night users order more in the day?")
    st.dataframe(pd.read_csv(REPORTS/"daytime_habit.csv").round(3),hide_index=True)
    st.caption("Descriptive grouping based on post-launch behavior; not a causal habit effect.")
@st.cache_resource
def llm_budget(maximum):
    return DailyBudget(maximum)

def setting(name, default=""):
    env=os.getenv(name)
    if env is not None:
        return env
    try:
        return st.secrets.get(name,default)
    except Exception:
        return default

with tab4:
    st.subheader("Ask the data")
    st.caption("Natural-language questions → Gemini-generated query plan → validated calculations. Raw order rows, customer IDs and the API key are never sent to the model.")
    api_key=str(setting("GEMINI_API_KEY","")).strip()
    model=str(setting("GEMINI_MODEL",DEFAULT_MODEL)).strip()
    try: daily_limit=int(setting("GEMINI_DAILY_LIMIT","100"))
    except (TypeError,ValueError):daily_limit=100
    if api_key:
        use_ai=st.toggle("Use Google Gemini",value=True,key="use_gemini")
        st.caption(f"Gemini model: {model}" if use_ai else "Rule-based demo selected — not an LLM response.")
    else:
        use_ai=False
        st.info("Gemini is not configured. Rule-based demo mode is available now. Add GEMINI_API_KEY to Streamlit Secrets to enable real AI.")
    if "chat_history" not in st.session_state:st.session_state.chat_history=[]
    if "gemini_session_calls" not in st.session_state:st.session_state.gemini_session_calls=0
    if st.button("Clear conversation",key="clear_chat"):
        st.session_state.chat_history=[]
        st.session_state.pop("last_plan",None)
    st.markdown("""**Example questions**
- Tell me about Zippto.
- Which city is losing the most per night order?
- Compare night and day AOV; did the offer wear off?
- Forecast night orders for the next four weeks.

Ask up to three questions in one message. Separate distinct questions with a semicolon.""")
    def show_result(result):
        st.write(result["message"])
        if result.get("table") is not None and not result["table"].empty:
            st.dataframe(result["table"],hide_index=True,use_container_width=True)
        if result.get("source"):
            st.caption("Evidence: "+result["source"])
        if result.get("plan"):
            with st.expander("Validated query plan"):
                st.json(result["plan"])
    def show_entry(entry):
        with st.chat_message(entry["role"]):
            if entry.get("warning"):
                st.warning(entry["warning"])
            if entry.get("mode"):
                st.caption(entry["mode"])
            if "results" in entry:
                for i,result in enumerate(entry["results"],1):
                    if len(entry["results"])>1:
                        st.markdown(f"**Answer {i}**")
                    show_result(result)
            else:
                show_result(entry)

    def reserve_attempt():
        if st.session_state.gemini_session_calls>=10:
            raise ProviderError("Session limit reached (10 Gemini API attempts).")
        llm_budget(daily_limit).reserve()
        st.session_state.gemini_session_calls+=1

    for entry in st.session_state.chat_history:show_entry(entry)
    question=st.chat_input("Ask about Zippto Night Owl",max_chars=600,key="zippto_chat")
    if question:
        st.session_state.chat_history.append({"role":"user","message":question})
        warning=None
        try:
            if use_ai:
                try:
                    with st.spinner("Gemini is interpreting your question…"):
                        plans=gemini_plans(question,api_key,model,st.session_state.get("last_plan"),
                                           reserve_attempt=reserve_attempt)
                    label=f"Gemini · {model} · validated analytical plan"
                except ProviderError as exc:
                    warning=str(exc)+" The response below uses the limited rule-based fallback, not Gemini."
                    plans=demo_plans(question)
                    label="Rule-based fallback · not Gemini"
            else:
                plans=demo_plans(question)
                label="Rule-based demo · validated analytical plan"
            evidence=[execute_plan(plan,d,REPORTS) for plan in plans]
            # Only use successful model-backed plans as conversational context.
            supported=[plan for plan in plans if plan["mode"]!="unsupported"]
            if use_ai and warning is None and len(supported)==1 and len(plans)==1:
                st.session_state.last_plan=supported[0]
            else:
                st.session_state.pop("last_plan",None)
            answer={"role":"assistant","mode":label,"warning":warning,"results":[
                {"message":e.message,"table":e.table,"source":e.source,"plan":e.plan}
                for e in evidence]}
        except (ProviderError,PlanError) as exc:
            answer={"role":"assistant","warning":warning,"message":str(exc),"mode":"Request not completed. No result was fabricated."}
        except (OSError,ValueError,KeyError):
            answer={"role":"assistant","message":"The calculation could not be completed. Check the data files or try another question.",
                    "mode":"Request not completed. No result was fabricated."}
        st.session_state.chat_history.append(answer)
        # Keep the last 10 conversational turns in this browser session.
        st.session_state.chat_history=st.session_state.chat_history[-20:]
        st.rerun()
