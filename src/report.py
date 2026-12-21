from pathlib import Path
import json, math
import pandas as pd
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted, KeepTogether
from reportlab.lib.pagesizes import A4
ROOT=Path(__file__).resolve().parents[1]; R=ROOT/"reports"
navy=colors.HexColor("#132B3A"); teal=colors.HexColor("#007D78"); pale=colors.HexColor("#EAF4F2"); gray=colors.HexColor("#50616D"); red=colors.HexColor("#B54235")
s=getSampleStyleSheet()
s.add(ParagraphStyle(name="Kicker",fontName="Helvetica-Bold",fontSize=9,leading=12,textColor=teal,spaceAfter=7))
s.add(ParagraphStyle(name="Big",fontName="Helvetica-Bold",fontSize=29,leading=33,textColor=navy,spaceAfter=15))
s.add(ParagraphStyle(name="H",fontName="Helvetica-Bold",fontSize=17,leading=21,textColor=navy,spaceAfter=9,spaceBefore=6))
s.add(ParagraphStyle(name="Sub",fontName="Helvetica-Bold",fontSize=12,leading=15,textColor=navy,spaceBefore=8,spaceAfter=5))
s.add(ParagraphStyle(name="B",fontName="Helvetica",fontSize=10,leading=14,textColor=navy,spaceAfter=7))
s.add(ParagraphStyle(name="Small",fontName="Helvetica",fontSize=8.3,leading=11,textColor=gray,spaceAfter=5))
s.add(ParagraphStyle(name="TH",fontName="Helvetica-Bold",fontSize=8.5,leading=10,textColor=colors.white))
s.add(ParagraphStyle(name="TD",fontName="Helvetica",fontSize=8.5,leading=11,textColor=navy))
s.add(ParagraphStyle(name="SQL",fontName="Courier",fontSize=7.25,leading=9,textColor=navy,leftIndent=0,spaceAfter=3))
def p(t,sty="B"):return Paragraph(t,s[sty])
def h(t):return p(t,"H")
def sub(t):return p(t,"Sub")
def tbl(rows,widths=None):
    cells=[[p(escape(str(v)),"TH" if i==0 else "TD") for v in r] for i,r in enumerate(rows)]
    t=Table(cells,colWidths=widths,repeatRows=1,hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),navy),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,pale]),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),("LINEBELOW",(0,-1),(-1,-1),.5,colors.HexColor("#C9D9D8"))]))
    return t
def footer(c,doc):
    w,h=A4;c.setStrokeColor(teal);c.setLineWidth(2);c.line(18*mm,h-14*mm,w-18*mm,h-14*mm)
    c.setFont("Helvetica",8);c.setFillColor(gray);c.drawString(18*mm,12*mm,"ZIP P TO  /  NIGHT OWL  /  UMANG KUMAR SHARMA".replace("ZIP P TO","ZIPPTO"));c.drawRightString(w-18*mm,12*mm,f"{doc.page}")
def save(name,flow):
    doc=SimpleDocTemplate(str(R/name),pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=21*mm,bottomMargin=19*mm)
    doc.build(flow,onFirstPage=footer,onLaterPages=footer)
W=174*mm
a=json.loads((R/"audit.json").read_text()); q=json.loads((R/"answers.json").read_text())
u=pd.read_csv(R/"unit_economics.csv"); e=pd.read_csv(R/"experiment_results.csv"); w=pd.read_csv(R/"experiment_weekly.csv")
n=u[u.band=="Night"]; day=u[u.band=="Day"]; checks=json.loads((R/"experiment_checks.json").read_text()); adj=pd.read_csv(R/"experiment_adjusted.csv")
f=[]
f += [p("DECISION BRIEF  /  21 DECEMBER 2026","Kicker"),p("Night Owl: demand is real, profitability is not.","Big"),p("Zippto grocery delivery | 16-week analysis | Umang Kumar Sharma","Sub"),
p("Recommendation: stop the blanket free-delivery waiver. Retain a paid, capacity-optimized night pilot in stronger cities; redesign or reduce unprofitable store-night coverage in Gurugram and Hyderabad before scaling."),
tbl([["Night delivered orders","Night margin/order","Night total contribution","Repeat rate"],["29,343","INR -21.52","INR -631,513","85.72%"]],[W/4]*4),Spacer(1,10),h("Three decisions from the evidence"),
sub("1. Night service is not yet self-funding"),p("Night contribution is -INR 21.52 per order versus +INR 97.17 by day. All four cities are negative, with Bengaluru the closest to break-even (-INR 1.77) and Hyderabad the weakest (-INR 52.14). Full night store cost is INR 2,060,800."),
sub("2. The waiver buys frequency, not conversion"),p("Free delivery raises night orders per assigned user by 14.85% (0.747 vs 0.650), but reduces variable margin per assigned user by INR 12.48 (95% CI -14.16 to -10.80). The conversion difference is not statistically clear."),
sub("3. Habit signals are not enough to justify subsidy"),p("85.72% of night customers repeat, but the weekly treatment effect erodes to approximately zero by week 8. Night buyers do not show higher post-launch daytime frequency than non-night buyers in a descriptive comparison."),
p("<b>Scope:</b> Delivered orders only; 3 Aug to 22 Nov 2026 for base orders, launch period 28 Sep to 22 Nov, all local time (IST). Refunds attributed to original order. Revenue follows the supplied cost sheet; refund-adjusted sensitivity also shown.","Small"),PageBreak()]
f += [p("M1  /  DATA QUALITY","Kicker"),h("From 340,249 raw rows to 316,981 delivered orders"),
tbl([["Step / issue","Rows affected","Before > after / fix"],
["Raw ingestion","340,249","321,328 delivered; 10,128 refunds; 8,793 cancelled"],
["City spelling / whitespace","102,359 raw rows","13 spellings > 4 canonical cities; store dimension cross-check"],
["Mixed timestamps","102,224 UTC rows","UTC + 05:30; app times already IST. 17,710 raw UTC rows change night flag"],
["Duplicate order IDs","3,702 removed","340,249 > 336,547; only 1,133 exact copies; 0 unresolved canonical conflicts"],
["Test orders","900 removed after dedup","917 raw test rows; 336,547 > 335,647"],
["Cancelled order rows","8,661 removed","335,647 > 326,986; no delivery costs/KPIs"],
["Refund transactions","10,005 linked","326,986 > 316,981 delivered base records; -R suffix linked to original IDs; 0 unmatched"],
["Missing values","18,921 raw missing delivery times","All non-delivered statuses; 0 delivered missing. 280,899 blank promo codes are no code, not dropped"]],[W*.28,W*.19,W*.53]),Spacer(1,8),
sub("Reconciliation and validation"),p("340,249 - 3,702 - 900 - 8,661 - 10,005 = 316,981. After normalization, duplicate groups agree on all business fields. All retained IDs are unique, all four cities validate against stores, all customer and rider IDs match dimensions, and 42,000 assigned customers are unique. Refund amounts do not exceed original GMV; INR 3,374,553.45 of refunds are retained as an order-level measure."),
p("Refund timestamps can cross the observation boundary. Attribute refunds to original delivery date to answer cohort net GMV; latest refund timestamp is 23 Nov. No delivered orders fall outside 3 Aug to 22 Nov. No assignment or delivery-time gaps remain.","Small"),PageBreak()]
f += [p("M2  /  UNIT ECONOMICS","Kicker"),h("Night operating costs overwhelm lower baskets"),
p("Primary cost-sheet formula: 22% x (gross GMV - discount) + delivery fee - rider cost - packaging - night store cost. Refund rate and net GMV are reported separately; alternative revenue using net GMV tests the risk of refund exposure."),
tbl([["Bridge (INR/order)","Day","Night"],["Average gross GMV","575.30","475.08"],["Net revenue after discounts + fee","138.99","113.71"],["Rider cost","34.81","58.00"],["Packaging","7.00","7.00"],["Night store cost","0.00","70.23"],["Contribution margin","97.17","-21.52"],["Refund-adjusted sensitivity","94.88","-24.36"]],[W*.5,W*.25,W*.25]),Spacer(1,7),
sub("Night city contribution"),
tbl([["City","Orders","Revenue/order","Store/order","CM/order","Total CM"]]+[[z.city,f"{z.orders:,}",f"{z.revenue_per_order:.2f}",f"{z.store_per_order:.2f}",f"{z.margin_per_order:.2f}",f"{z.total_margin:,.0f}"] for z in n.itertuples()],[W*.2,W*.15,W*.17,W*.16,W*.16,W*.16]),Spacer(1,7),
p("Cost ledger: 16 night-enabled stores x 56 operating nights x INR 2,300 = INR 2,060,800. The full 896 store-nights are enumerated, including zero-order nights (none in this dataset). Nonempty costs are spread over each store-night's orders; empty costs would be pooled over the city-week. Ledger allocations reconcile exactly."),
p("Night variable margin before store costs: INR 48.71/order. At unchanged mix, roughly 42,306 orders across eight weeks would cover fixed store costs (44% above current demand). This is a scenario, not a demand prediction. Full city/hour and city/band tables are provided in hourly_economics.csv and unit_economics.csv.","Small"),PageBreak()]
f += [p("M4  /  RANDOMIZED EXPERIMENT","Kicker"),h("The fee waiver increases orders, destroys margin"),
p("Intention-to-treat: 21,098 free and 20,902 control assigned users, including non-buyers. Sample ratio mismatch p=0.339; city balance chi-square p=0.492. Pre-period orders and GMV balance (p=0.826, 0.534), while pre-active share differs by 1.05 pp (p=0.0017) and signup age by -2.95 days (p=0.0088). Waiver compliance: night mean fee INR 0 vs INR 25."),
tbl([["Night metric","Free","Control","Difference (95% CI)","p-value"]]+[
["Conversion","21.53%","21.18%","+0.35 pp [-0.43, 1.14]","0.377"],
["Orders / assigned","0.7467","0.6501","+0.0966 [0.0670, 0.1262]","<0.001"],
["Gross AOV (INR)","475.54","474.54","+0.99 [-4.21, 6.19]","0.708"],
["Variable CM / assigned","27.82","40.30","-12.48 [-14.16, -10.80]","<0.001"],
["Full CM / assigned","-24.58","-5.41","-19.17 [-20.50, -17.84]","<0.001"],
["Full CM / order","-32.91","-8.31","-24.60 [-26.17, -23.03]","<0.001"]],[W*.26,W*.15,W*.15,W*.33,W*.11]),Spacer(1,7),
p("Welch tests and 95% CIs use customer-level outcomes; AOV and per-order margin use ratio-of-totals with user-clustered delta-method uncertainty. Variable margin excludes fixed store allocation; full margin is accounting attribution, not incremental fixed costs. Multiple secondary outcomes and weekly comparisons are exploratory; significance is not proof of all causal assumptions."),
sub("Robustness and novelty"),
p("HC1 covariate adjustment uses city, signup age, pre-orders, pre-GMV and pre-active status. Adjusted night frequency difference +0.0969 (95% CI 0.0672 to 0.1265), variable margin -INR 12.49/user (CI -14.17 to -10.81), conversion +0.35 pp (CI -0.43 to +1.14). Main conclusions survive the observable imbalances."),
tbl([["Week","Free orders/user","Control orders/user","Relative lift"]]+[[int(z.week),f"{z.free:.4f}",f"{z.control:.4f}",f"{z.lift_pct:+.1f}%"] for z in w.itertuples()],[W*.15,W*.3,W*.3,W*.25]),Spacer(1,5),
p("Late (weeks 7-8) minus early (weeks 1-2) difference-in-differences: -0.0222 orders/user/week [95% CI -0.0279, -0.0165]; p&lt;0.001. Total post-launch variable CM is also lower by INR 7.47/user (CI -13.77, -1.16). Caveats: shared capacity spillovers, segment imbalance, no independent repeat experiment, eight-week horizon.","Small"),PageBreak()]
f += [p("BONUS  /  AI JUDGMENT","Kicker"),h("Habit and forecast: useful signals, not promises"),
sub("Do night customers buy more during the day?"),
tbl([["Post-launch segment","Customers","Pre daytime/user","Post daytime/user","Change"],["Night buyers","8,968","3.454","3.439","-0.015"],["No night order","33,032","3.399","3.437","+0.038"]],[W*.31,W*.16,W*.19,W*.19,W*.15]),
p("Night customers have similar daytime frequency after launch. They started slightly higher and their daytime orders declined descriptively. Segment definition is post-treatment, so this comparison does not identify a causal effect."),
sub("Four-week demand forecast"),
p("A two-model comparison used weeks 1-6 for training and weeks 7-8 for a holdout. Last-week naive forecast achieved MAE 84.5 vs trend MAE 127.3, then refit on all eight weeks. Forecast assumes no fee or coverage policy change; intervals are approximate, and only eight data points exist."),
tbl([["Week starting","Expected orders","Approx. 95% prediction interval"]]+[[str(z.week_start),f"{z.forecast:,.0f}",f"{z.low_approx:,.0f} - {z.high_approx:,.0f}"] for z in pd.read_csv(R/"forecast.csv").itertuples()],[W*.33,W*.3,W*.37]),Spacer(1,7),
sub("M7: AI judgment"),
p("<b>Where AI helped:</b> proposed the cleaning sequence, SQL, user-level experiment tests, margin ledger, dashboard and report structure. <b>How it was checked:</b> ran raw ID and exact-row duplicate counts, normalized and checked each duplicate group's business fields, verified keys/refunds and reconciled 896 store-nights. Executed every SQL query and cross-checked key numbers with independent Pandas calculations and tests."),
p("<b>Where AI was wrong:</b> an initial exact-row duplicate check yielded 1,133; using it alone would miss another 2,569 copies because copies came from different time systems or city aliases. The key-based dedup after normalization removed 3,702 verified duplicate rows. This is a concrete correction, not a hypothetical claim."),
p("The dashboard includes optional Gemini-assisted natural-language query planning. A validated allowlist controls calculations; no model-generated code is executed. Without a key it runs in labeled rule-based demo mode. The integration is tested with a mocked API response; live authentication and public deployment require verification.","Small"),PageBreak()]
for batch in [q[:4],q[4:8],q[8:]]:
    f += [p("M3  /  VERIFIED ANSWER TABLE","Kicker"),h(f"Business questions {batch[0]['question']} - {batch[-1]['question']}")]
    for item in batch:
        records=item["answer"]
        keys=list(records[0])
        def val(v):
            if v is None or isinstance(v,float) and math.isnan(v): return "-"
            if isinstance(v,float):return f"{v:,.6f}".rstrip("0").rstrip(".")
            if isinstance(v,int):return f"{v:,}"
            return str(v)
        answer="; ".join(", ".join(f"{k.replace('_',' ')}: {val(v)}" for k,v in r.items()) for r in records)
        f += [sub(f"Q{item['question']}. {escape(item['title'])}"),p("<b>Answer:</b> "+escape(answer)),Preformatted(item["query"],s["SQL"],maxLineLength=105),Spacer(1,6)]
    if batch[-1]["question"]!=12:f +=[PageBreak()]
save("final_report.pdf",f)
memo=[p("CFO MEMO  /  21 DECEMBER 2026","Kicker"),p("Stop blanket waivers. Optimize the night network.","Big"),
p("<b>To:</b> Chief Financial Officer, Zippto<br/><b>From:</b> Umang Kumar Sharma, Data Analyst<br/><b>Subject:</b> Decision on post-launch midnight delivery"),
h("Decision"),p("Do not expand blanket free night delivery. Preserve paid night service as a targeted pilot; prioritize Bengaluru and Mumbai. Reduce or consolidate poor-performing operating capacity in Hyderabad and Gurugram after validating store-level demand and SLA impacts. Set weekly contribution break-even gates."),
h("Evidence"),p("<b>1 | Unit economics:</b> 29,343 night orders (16.89% of post-launch orders) lost INR 631,513, or INR 21.52 per order, versus INR 97.17 positive day margin. Bengaluru -INR 1.77; Mumbai -INR 9.41; Gurugram -INR 50.65; Hyderabad -INR 52.14. Refund-adjusted night margin is -INR 24.36."),
p("<b>2 | Experiment:</b> free delivery generates +14.85% night orders per assigned user, but variable contribution is INR 12.48 lower per assigned user (95% CI -14.16 to -10.80). Conversion difference is not statistically clear. At week 8, the frequency effect is effectively zero."),
p("<b>3 | Habit:</b> 85.72% of night customers repeat, but night users' daytime order frequency is 3.439 versus 3.437 for other users, and their daytime frequency did not increase from the pre-period. Repeat activity does not establish causal retention value."),
h("Risks and next steps"),p("Before changing coverage, model each store's avoidable costs and demand substitution. Run a new randomized targeted offer or minimum-basket fee pilot, with variable margin/user as primary outcome and SLA, refunds, retention and order frequency as guardrails. Randomization balance checks flag small baseline differences; adjusted estimates preserve the primary conclusion. The eight-week window cannot establish lifetime value. Shared rider capacity may cause spillovers."),
p("<b>Decision gate:</b> require positive incremental margin, an operational path to covering fixed night costs, and stable customer response over multiple weeks. Monitor night CM/store-night, refund %, on-time %, and cohort repeat.","Small")]
save("cfo_memo.pdf",memo)
