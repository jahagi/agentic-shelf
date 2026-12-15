# The Agentic Shelf

**How visible are beauty brands and retailers when shoppers ask AI assistants what to buy?**

> 🚧 In progress. Findings will be added once the first weeks of real data are collected.

<!-- hero GIF of the animated brand race goes here -->

## Why it matters
Shoppers increasingly ask AI assistants for recommendations before they ever open a
retailer's site. If an assistant names a brand, or tells a shopper to buy at Sephora vs. Ulta vs.
Amazon, that shapes demand. This project measures that new shelf every week.

## What it does
1. **120 shopper prompts** across skincare, makeup, hair and fragrance, by intent
   (best, budget, concern, dupe, luxury gift, where to buy, Sephora vs. Ulta, TikTok-trending).
2. **Asks several AI assistants**, each prompt repeated 3 times (answers vary run to run).
3. **Extracts** every brand (66, tagged by tier and parent company) and retailer mentioned, and the order they appear in.
4. **Measures** share of voice, mention rate, top-3 rate and average rank, weekly.
5. **Visualises** it in an interactive Streamlit dashboard with an animated brand race.

## Run it
```bash
pip install -r requirements.txt
cd src
python build_prompts.py                 # regenerate data/prompts.csv
python collect.py --limit 5 --runs 1    # smoke test (needs API keys)
python collect.py && python extract.py  # full weekly run
cd .. && streamlit run app/streamlit_app.py
```
Demo without keys (synthetic data, kept in `data/demo/`, never used for findings):
```bash
cd src && SHELF_DEMO=1 python collect.py --mock && SHELF_DEMO=1 python extract.py
cd .. && SHELF_DEMO=1 streamlit run app/streamlit_app.py
```

## Method notes and limitations
- API answers can differ from the consumer apps (which add memory, location and live shopping features).
- Brands the shopper named in the question (e.g. the product in a dupe question) are excluded from the metrics.
- Brand matching uses names and aliases in `data/brands.yaml`; parent-company data should be re-checked.

## Product work
See [`pm/`](pm/) for the PRD, metrics and roadmap.
