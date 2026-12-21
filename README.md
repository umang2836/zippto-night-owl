# Zippto Night Owl | Data Analyst (Gen AI)
**Author:** Umang Kumar Sharma

An analysis of 16 weeks of grocery deliveries, including a randomized midnight delivery-fee experiment. Source: Zippto Night Owl v1.1 challenge dataset.

## Reproduce
Python 3.10+ recommended. Download and extract the original source files to `data/raw/` or let the script download the challenge ZIP automatically.

```bash
pip install -r requirements.txt
python src/analysis.py
streamlit run app.py
```

For a local extracted folder use `python src/analysis.py --data-dir /path/to/extracted`. The dashboard reads the resulting SQLite database and will bootstrap it if it is absent (source download must be reachable). Set the environment variable `ZIPPTO_DATA_DIR` to use an alternative directory. Raw data and generated database are intentionally gitignored.

## Submission deliverables
- `reports/final_report.pdf` — analysis, interpretation, evidence, 12 questions with SQL and audit.
- `reports/cfo_memo.pdf` — one-page decision memo.
- `sql/business_questions.sql` — executable SQLite queries after running the preparation script.
- `src/analysis.py` — validation, cost ledger, ITT, forecasts.
- `app.py` — interactive dashboard; filters city, band, launch week, experiment, hour; store-level drill-down, Gemini-powered analytical chat (optional API key), and labeled rule-based fallback.
- `reports/*.csv`, `reports/*.json` — machine-readable results, audit and sensitivity.
- `tests/test_outputs.py` — reconciliation and independent output tests.

## Accounting definitions
00:00 to before 04:00 IST. Launch window: 28 September through 22 November 2026, inclusive.
Refunds link via the parent order ID (suffix -R removed). Gross AOV uses original positive GMV; net GMV subtracts refunds. Primary net revenue follows the provided cost sheet: 22% × (gross GMV - discount) + delivery fee. A separate refund-adjusted sensitivity applies 22% to net GMV instead. Rider costs follow IST hour; packaging INR 7; all 16 enabled stores × 56 nights × INR 2,300 are charged. A cost ledger captures empty store-nights even if none occur. For a nonempty night, allocate each store's cost across its own orders; if an empty store-night occurs, pool its cost by city-week across night orders. This is accounting attribution, not treatment incremental cost.

## Gemini-powered Ask the Data

The assistant uses Google Gemini to convert natural-language questions and follow-ups into one to three restricted JSON query plans, including general project overviews and multi-part questions. The application validates the plan, performs approved aggregate calculations in Python, and displays the result with the evidence source and validated plan. Gemini never receives raw order records, customer IDs, or the API key as prompt content. No generated SQL or Python is executed. Without a configured key, or if the API is unavailable or returns an invalid plan, the dashboard continues with an explicitly labeled, limited rule-based fallback. The fallback is not Gemini and may ask you to rephrase. One transient 5xx retry is permitted and counts against the request cap.

1. Obtain a Gemini API key from https://aistudio.google.com/apikey. Review model access, pricing, and quotas for your project.
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` locally and replace the placeholder with your key. Do not upload this file or paste the actual key into chat.
3. Run `python -m streamlit run app.py` and open the **Ask the data** tab. Check that **Use Google Gemini** is enabled.
4. Ask "Which city is losing the most per night order?" (expected Hyderabad, INR -52.14 per order with all filters); ask "Compare day and night average order value and margin." Try "Tell me about Zippto" and "Compare night and day AOV; did the offer wear off?" A follow-up such as "What about Bengaluru?" works after a single supported Gemini plan; multi-plan follow-ups should specify the metric again.
5. The model is configurable using `GEMINI_MODEL` (default `gemini-helium`, per Gemini's official documentation). Choose an available model from AI Studio if model access changes.
6. A session cap (10 Gemini API attempts (including retry)) and process-wide configurable daily cap (default 100, reset on process restart) limit demo usage. Set provider quotas/limits separately because these in-memory caps are not billing guarantees.

Tests: `python -m unittest discover -s tests -v` after database preparation. The Gemini transport and failure cases are exercised against mocked provider responses, not a live credential. The user demonstrated a successful live query on the earlier version (Hyderabad, INR -52.14). The revised multi-plan integration still needs a live retest using the existing key before claiming it works live.

## Publish on GitHub and Streamlit Cloud

- Create a new public repository at https://github.com/new after brief unlock. Do not initialize it with a README.
- In an extracted project directory, use the VS Code terminal:
  ```bash
  git init
  git add .
  git status
  git commit -m "Zippto Night Owl analytics and Gemini chatbot"
  git branch -M main
  git remote add origin https://github.com/YOUR_USERNAME/zippto-night-owl.git
  git push -u origin main
  ```
- Before committing, verify that `.streamlit/secrets.toml`, raw data and SQLite databases are not staged. Git authentication happens in your own browser or credential manager.
- At https://share.streamlit.io/ sign in with GitHub, select **Create app**, choose the public repository, the `main` branch and `app.py`. Choose Python 3.12 in Advanced settings.
- Paste the secret settings there (not on GitHub): `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_DAILY_LIMIT`.
- Deploy. The first run downloads the official challenge ZIP and rebuilds the database; wait for KPIs. Verify the dashboard and Gemini question with all filters selected, then open the public app in an incognito window.
- The report is `reports/final_report.pdf` in the public repo. Open its GitHub URL while signed out to verify access.
- Submit the GitHub repository URL, public Streamlit app URL, and public GitHub report PDF URL. Do not claim publication until checked.

References: [Gemini API structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Gemini API generateContent](https://ai.google.dev/api/generate-content), [Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).
