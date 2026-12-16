# The Agentic Shelf

**Which beauty brands and retailers do AI shopping assistants recommend, and which sources do they trust?**

**🔗 Live report:** https://jahagi.github.io/agentic-shelf/ (updates itself every week)

> 🚧 Data collection starts this week. Findings and the PRD land once a few weeks of real data are in.

## Why it matters
Shoppers increasingly ask ChatGPT, Gemini, Claude or Perplexity what to buy before they ever open a
retailer's site. When an assistant names a brand, or tells a shopper to buy at Sephora vs. Ulta vs. Amazon,
it shapes demand, and nobody can see it in their analytics. This project measures that new
"agentic shelf" every week, the way digital-shelf teams already measure Amazon search rank.

## Questions it answers
| Question | Who cares |
|---|---|
| Which brands win AI recommendations, and is that changing week to week? | Brand e-commerce and marketing |
| Do assistants send shoppers to Sephora, Ulta, Amazon or the brand site? | Retailer site and category teams |
| Does live web search change the answer vs. the model's training memory? | Anyone deciding where to invest in content |
| Which sources (retailers, magazines, Reddit, TikTok) do assistants cite? | Brand PR, retail media, publishers |
| Do luxury, prestige or mass brands win budget, dupe and gift questions? | Brand strategy and pricing |
| How consistent are answers when you ask the same question twice? | Anyone reading these numbers |

## How it works
```
prompts.csv (120 shopper questions)
      │  8 intents × 15 categories: best, budget, concern, dupe, luxury gift, where to buy, Sephora vs Ulta, TikTok
      ▼
collect.py ── Claude · ChatGPT · Gemini · Perplexity, each in two modes:
      │         memory = training only   ·   web = the assistant's live web search, sources recorded
      ▼
extract.py ── 66 brands (tier + parent company) · 15 retailers · ~100 classified source domains
      ▼
metrics.py ── share of voice · mention rate · top-3 rate · rank · bootstrap 95% CIs · run-to-run stability
      ▼
build_site.py → GitHub Pages report      streamlit_app.py → interactive dashboard
      ▲
GitHub Actions: runs it all every Monday and commits the new data
```

## Run it yourself
```bash
pip install -r requirements.txt
cd src
python collect.py --limit 5 --runs 1   # smoke test (needs API keys in env vars)
python collect.py && python extract.py && python build_site.py
cd .. && streamlit run app/streamlit_app.py
```
Runs at **$0** by default: Google Gemini's free tier (key from aistudio.google.com, no billing).
ChatGPT, Claude and Perplexity are built in but switched off in `config.yaml`; turn them on and set
`OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `PERPLEXITY_API_KEY` to include them.

Demo without keys (synthetic data, kept in `data/demo/`, never used for findings):
```bash
cd src && SHELF_DEMO=1 python collect.py --mock && SHELF_DEMO=1 python extract.py
cd .. && SHELF_DEMO=1 streamlit run app/streamlit_app.py
```

## Method notes and limitations
- API answers can differ from the consumer apps, which add memory, location and shopping features.
- Answers are non-deterministic, so each question is asked twice and results carry confidence intervals.
- Brands the shopper named in the question (e.g. the product in a dupe question) are excluded.
- Brand matching uses names and aliases in `data/brands.yaml`; parent companies should be re-checked periodically.
- Gemini returns redirect links for sources; the site's domain is taken from the citation title.

## Product work
[`pm/`](pm/): PRD, metrics and roadmap for an AI-shelf visibility product (in progress).
