# Walkthrough preparation (Umang)

**How did you identify duplicate orders?**
Exact-row dedup identified 1,133 only. I compared records with the same order ID after normalizing aliases and converting UTC to IST. All 3,702 copies agreed on canonical business fields. One record per order ID remains. Refund transaction IDs end in -R and are linked to, not mistaken for, duplicated base orders.

**Why is timestamp conversion important?**
The raw legacy POS timestamps are UTC and app timestamps are already IST. Adding 5:30 only to the UTC rows changed the night classification for 17,710 raw UTC rows. The launch cutoff is local midnight, and rider cost uses local hour. I validated the source system and format agree.

**How did you compute margin?**
22% × (gross GMV minus discount) plus delivery fee, minus hour-specific rider cost, INR 7 packaging and allocated fixed night store cost. I built all 896 store-nights from 16 enabled stores and 56 days, costing INR 2,060,800 in full. No store-night was empty in this dataset, but the ledger includes them; an empty cost would pool into the city-week. Net GMV subtracts refunds; revenue sensitivity also subtracts refund GMV before applying the 22% rate. Primary margin follows the literal supplied cost sheet.

**Why not compare only the night buyers in treatment and control?**
Selection depends on treatment. ITT includes every randomized user, even if they never order. Welch inference uses each assigned customer as one observation. Ratio-of-totals AOV uses user-clustered delta-method uncertainty.

**Could your experiment conclusion be wrong?**
Assignment ratio and city checks look balanced, but pre-active share and signup age have small differences. I adjusted for pre-orders, pre-GMV, pre-activity, signup age and city, and conclusions persisted. Shared store/rider capacity may violate no-interference; repeated weekly tests are exploratory, and eight weeks cannot identify lifetime value. Frequency lift is significant but conversion isn't; the uplift fades and variable contribution falls.

**What should the CFO do?**
Stop blanket waivers, retain paid targeted pilots, and assess avoidable operating capacity in high-loss cities. Measure incremental contribution/user and monitor retention, order quality, and SLA. The forecast assumes no policy change and is uncertain.

**Where did AI help and where was it wrong?**
AI drafted the workflow and queries. The initial exact-row duplicate approach missed 2,569 cross-source/city-alias copies, which the canonical-key check corrected. I ran independently reproducible reconciliations, SQL, and pandas checks. Explain this as an analysis done with AI assistance, not an invented personal mistake.
