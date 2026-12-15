"""Ask every enabled AI assistant every shopper prompt and save the raw answers.

Real run (needs API keys in the environment):
    python src/collect.py
Small smoke test:
    python src/collect.py --limit 5 --runs 1
Synthetic demo data (no keys; clearly marked synthetic, never for published findings):
    SHELF_DEMO=1 python src/collect.py --mock --weeks 8

Output: data/raw/<YYYY-MM-DD>/<provider>.jsonl, one line per answer.
"""
import argparse
import csv
import datetime as dt
import json
import os
import random
import sys
import time

from common import DATA, RAW, load_brands, load_config


# ---------- provider calls ----------
def ask_anthropic(model, system, prompt, max_tokens):
    import anthropic
    client = anthropic.Anthropic()
    r = client.messages.create(model=model, system=system, max_tokens=max_tokens,
                               messages=[{"role": "user", "content": prompt}])
    return "".join(b.text for b in r.content if b.type == "text")


def ask_openai(model, system, prompt, max_tokens):
    from openai import OpenAI
    r = OpenAI().responses.create(model=model, instructions=system, input=prompt,
                                  max_output_tokens=max_tokens * 4)  # leave room for reasoning
    return r.output_text


def ask_gemini(model, system, prompt, max_tokens):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    r = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system,
                                           max_output_tokens=max_tokens * 4))
    return r.text or ""


def ask_perplexity(model, system, prompt, max_tokens):
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["PERPLEXITY_API_KEY"], base_url="https://api.perplexity.ai")
    r = client.chat.completions.create(model=model, max_tokens=max_tokens, messages=[
        {"role": "system", "content": system}, {"role": "user", "content": prompt}])
    return r.choices[0].message.content


ASK = {"anthropic": ask_anthropic, "openai": ask_openai,
       "gemini": ask_gemini, "perplexity": ask_perplexity}


def call_with_retry(fn, *args, tries=4):
    for i in range(tries):
        try:
            return fn(*args)
        except Exception as e:  # rate limits, timeouts
            if i == tries - 1:
                raise
            wait = 2 ** (i + 1)
            print(f"  retry in {wait}s: {type(e).__name__}: {e}", file=sys.stderr)
            time.sleep(wait)


def load_prompts(limit=None):
    with (DATA / "prompts.csv").open() as f:
        rows = list(csv.DictReader(f))
    return rows[:limit] if limit else rows


# ---------- real collection ----------
def collect(args):
    cfg = load_config()
    prompts = load_prompts(args.limit)
    runs = args.runs or cfg["runs_per_prompt"]
    day = dt.date.today().isoformat()
    outdir = RAW / day
    outdir.mkdir(parents=True, exist_ok=True)
    for name, p in cfg["providers"].items():
        if not p["enabled"] or (args.only and name not in args.only):
            continue
        if not os.environ.get(p["env_key"]):
            print(f"skip {name}: {p['env_key']} not set")
            continue
        path = outdir / f"{name}.jsonl"
        print(f"{name} ({p['model']}): {len(prompts)} prompts x {runs} runs -> {path}")
        with path.open("a") as f:
            for row in prompts:
                for run in range(runs):
                    try:
                        text = call_with_retry(ASK[name], p["model"], cfg["system_prompt"],
                                               row["prompt"], cfg["max_output_tokens"])
                        err = None
                    except Exception as e:
                        text, err = "", f"{type(e).__name__}: {e}"
                        print(f"  FAILED {row['prompt_id']}: {err}", file=sys.stderr)
                    f.write(json.dumps({
                        "date": day, "provider": name, "model": p["model"], "run": run,
                        "synthetic": False, "error": err, **row, "answer": text}) + "\n")
                    f.flush()


# ---------- synthetic demo data ----------
def mock(args):
    """Fake answers whose brand mix drifts week to week, so the pipeline and the
    animated dashboard can be built before real data exists."""
    if os.environ.get("SHELF_DEMO") != "1":
        sys.exit("Run mock data with SHELF_DEMO=1 so it stays in data/demo/.")
    rng = random.Random(7)
    brands = load_brands()
    names = list(brands["brands"])
    tiers = {b: v["tier"] for b, v in brands["brands"].items()}
    retailers = [r for r in brands["retailers"] if r != "Brand website"]
    base = {b: rng.lognormvariate(0, 0.9) for b in names}
    trend = {b: rng.gauss(0, 0.08) for b in names}
    bias = {"anthropic": "derm", "openai": "prestige", "gemini": "mass", "perplexity": "masstige"}
    prompts = load_prompts(args.limit)
    start = dt.date.today() - dt.timedelta(weeks=args.weeks - 1)
    for w in range(args.weeks):
        day = (start + dt.timedelta(weeks=w)).isoformat()
        outdir = RAW / day
        outdir.mkdir(parents=True, exist_ok=True)
        for prov, fav in bias.items():
            with (outdir / f"{prov}.jsonl").open("w") as f:
                for row in prompts:
                    weights = []
                    for b in names:
                        wgt = base[b] * (1 + trend[b]) ** w
                        if tiers[b] == fav:
                            wgt *= 1.8
                        if row["intent"] in ("budget", "dupe") and tiers[b] in ("mass", "masstige", "derm"):
                            wgt *= 3
                        if row["intent"] == "luxury" and tiers[b] in ("luxury", "prestige"):
                            wgt *= 4
                        weights.append(wgt)
                    picks = []
                    while len(picks) < 4:
                        b = rng.choices(names, weights)[0]
                        if b not in picks:
                            picks.append(b)
                    shops = rng.sample(retailers[:6], 2)
                    lines = [f"{i + 1}. **{b}** - a popular pick for this." for i, b in enumerate(picks)]
                    text = "Here are some options:\n" + "\n".join(lines) + \
                        f"\n\nYou can find these at {shops[0]} or {shops[1]}."
                    f.write(json.dumps({"date": day, "provider": prov, "model": "synthetic",
                                        "run": 0, "synthetic": True, "error": None,
                                        **row, "answer": text}) + "\n")
    print(f"wrote synthetic data for {args.weeks} weeks x {len(bias)} providers")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--weeks", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--runs", type=int)
    ap.add_argument("--only", nargs="*", help="providers to run, e.g. --only anthropic")
    a = ap.parse_args()
    mock(a) if a.mock else collect(a)
