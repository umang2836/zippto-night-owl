# Gemini chatbot: AI judgment and verification addendum

The optional Gemini integration interprets natural-language questions (including a previous validated plan for follow-ups) into a restricted analytical JSON plan. The model does not calculate business metrics; the application validates allowed dimensions, filter values, aggregations and result limits and executes only prewritten Python calculations or loads the verified reports. Raw customer/order rows and individual IDs are not sent to the model. UI identifies which mode produced each result and shows its evidence source and plan. Provider failures are explicit; no numbers are fabricated. The revised planner accepts up to three requests per message, including project overviews. One retry is permitted for temporary server errors; if it fails, usable results from a limited deterministic fallback are labeled as rule-based, never Gemini.

## Verifications
- Lowest night margin for full portfolio is Hyderabad, INR -52.14 per order.
- Night share denominator includes all selected delivered orders, unless dashboard filters restrict the denominator.
- Grouped day/night metrics reconcile to known results; explicit query filters intersect with the sidebar.
- Invalid dimensions (including customer_id), unauthorized SQL fields, unsupported metrics and overlarge result limits are rejected.
- Gemini HTTP request format, multi-plan JSON parsing, truncated output, retry accounting and quota error handling are tested with mocked API responses. The user demonstrated one live successful call in the prior version: Hyderabad, INR -52.14 per night order. Their screenshot also showed a failed general question and a rejected compound question. These motivated the revised overview mode and multi-plan schema, with dataset-grounded verification. The exact cause of the earlier failures was not established. The revised code requires a live retest using the existing user-owned Gemini key.
- Session and process-level limits reduce demo abuse, but are not durable billing limits. Manage API quotas and billing at the provider.

## Known limitation / honest disclosure
The rule-based fallback is not a large language model. In Gemini mode, the model may still misunderstand intent, so users can inspect its validated plan and rephrase. The original project initially used a rule-based assistant only; true model-backed planning was subsequently added. The prior live success does not establish that every new prompt or the revised API configuration works. No claim of public deployment is made until the account holder completes and verifies publication.

The revised backend suite passed 21 tests. Streamlit AppTest passed the overview, compound query, and quota-error fallback scenarios using a mocked provider. This is not a live Gemini retest.
