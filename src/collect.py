"""Ask every enabled AI assistant every shopper prompt and save the raw answers.

Real run (needs API keys):
    python src/collect.py                      # all prompts, all modes in config.yaml
    python src/collect.py --limit 5 --runs 1   # smoke test
    python src/collect.py --only openai --modes web
Synthetic demo data (no keys; kept in data/demo/, never used for findings):
    SHELF_DEMO=1 python src/collect.py --mock --weeks 8

Output: data/raw/<YYYY-MM-DD>/<provider>-<mode>.jsonl, one line per answer.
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
from providers import ASK, WEB_ONLY, _key


def call_with_retry(fn, *args, tries=3):
    for i in range(tries):
        try:
            return fn(*args)
        except Exception as e:  # rate limits, timeouts
            if i == tries - 1:
                raise
            wait = 2 ** (i + 2)
            print(f"  retry in {wait}s: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
            time.sleep(wait)


def load_prompts(limit=None):
    with (DATA / "prompts.csv").open() as f:
        rows = list(csv.DictReader(f))
    return rows[:limit] if limit else rows


def collect(args):
    cfg = load_config()
    prompts = load_prompts(args.limit)
    runs = args.runs or cfg["runs_per_prompt"]
    modes = args.modes or cfg["modes"]
    max_fail = cfg.get("max_consecutive_failures", 5)
    day = dt.date.today().isoformat()
    outdir = RAW / day
    outdir.mkdir(parents=True, exist_ok=True)
    total_ok = 0
    for name, p in cfg["providers"].items():
        if not p["enabled"] or (args.only and name not in args.only):
            continue
        if not _key(p["env_key"]):
            print(f"skip {name}: {p['env_key']} not set")
            continue
        pause = p.get("seconds_between_calls", 0)
        for mode in modes:
            if name in WEB_ONLY and mode != "web":
                continue
            models = list(p["models"])   # fallbacks: drop a model if it is unavailable
            path = outdir / f"{name}-{mode}.jsonl"
            print(f"{name} [{mode}]: {len(prompts)} prompts x {runs} runs -> {path.name}")
            fails = ok = 0
            with path.open("a") as f:
                for row in prompts:
                    for run in range(runs):
                        if fails >= max_fail or not models:
                            break
                        t0 = time.time()
                        text, sources, err = "", [], None
                        while models:
                            try:
                                text, sources = call_with_retry(
                                    ASK[name], models[0], cfg["system_prompt"], row["prompt"],
                                    cfg["max_output_tokens"], mode)
                                err = None
                                break
                            except Exception as e:
                                err = f"{type(e).__name__}: {str(e)[:300]}"
                                if ok == 0 and len(models) > 1:   # nothing worked yet: try next model
                                    print(f"  {models[0]} unavailable ({err[:120]}); trying {models[1]}")
                                    models.pop(0)
                                    continue
                                break
                        fails = 0 if err is None else fails + 1
                        ok += err is None
                        if err:
                            print(f"  FAILED {row['prompt_id']}: {err}", file=sys.stderr)
                        f.write(json.dumps({
                            "date": day, "collected_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                            "provider": name, "model": models[0] if models else None, "mode": mode,
                            "run": run, "synthetic": False, "error": err,
                            "latency_s": round(time.time() - t0, 2),
                            **row, "answer": text, "sources": sources}) + "\n")
                        f.flush()
                        time.sleep(pause)
                    if fails >= max_fail:
                        hint = ("likely the free daily limit" if "429" in (err or "") or "RESOURCE_EXHAUSTED" in (err or "")
                                else "check the model names in config.yaml" if "404" in (err or "")
                                else "see the last error above")
                        print(f"  stopping {name} [{mode}] after {max_fail} failures in a row "
                              f"({hint}); partial data kept")
                        break
            print(f"  {ok} answers saved")
            total_ok += ok
    print(f"done; {total_ok} answers saved")
    if total_ok == 0:
        sys.exit("No answers collected: check API keys and model names.")


# ---------- synthetic demo data ----------
MOCK_SOURCES = ["sephora.com", "ulta.com", "amazon.com", "reddit.com", "allure.com", "byrdie.com",
                "nytimes.com", "nymag.com", "vogue.com", "youtube.com", "tiktok.com", "cerave.com",
                "healthline.com", "elle.com", "target.com", "dermstore.com"]


def mock(args):
    """Fake answers whose brand mix drifts week to week, so the pipeline and the
    dashboard can be built before real data exists."""
    if os.environ.get("SHELF_DEMO") != "1":
        sys.exit("Run mock data with SHELF_DEMO=1 so it stays in data/demo/.")
    rng = random.Random(7)
    brands = load_brands()
    names = list(brands["brands"])
    tiers = {b: v["tier"] for b, v in brands["brands"].items()}
    retailers = [r for r in brands["retailers"] if r != "Brand website"]
    base = {b: rng.lognormvariate(0, 0.9) for b in names}
    trend = {b: rng.gauss(0, 0.08) for b in names}
    src_w = {s: rng.lognormvariate(0, 0.7) for s in MOCK_SOURCES}
    bias = {"anthropic": "derm", "openai": "prestige", "gemini": "mass", "perplexity": "masstige"}
    prompts = load_prompts(args.limit)
    start = dt.date.today() - dt.timedelta(weeks=args.weeks - 1)
    for w in range(args.weeks):
        day = (start + dt.timedelta(weeks=w)).isoformat()
        outdir = RAW / day
        outdir.mkdir(parents=True, exist_ok=True)
        for prov, fav in bias.items():
            for mode in (["web"] if prov in WEB_ONLY else ["memory", "web"]):
                with (outdir / f"{prov}-{mode}.jsonl").open("w") as f:
                    for row in prompts:
                        for run in range(2):
                            weights = []
                            for b in names:
                                wgt = base[b] * (1 + trend[b]) ** w
                                if tiers[b] == fav:
                                    wgt *= 1.8
                                if mode == "web" and tiers[b] in ("masstige", "mass"):
                                    wgt *= 1.4
                                if row["intent"] in ("budget", "dupe") and tiers[b] in ("mass", "masstige", "derm"):
                                    wgt *= 3
                                if row["intent"] == "luxury" and tiers[b] in ("luxury", "prestige"):
                                    wgt *= 4
                                weights.append(wgt)
                            picks = []
                            while len(picks) < rng.randint(3, 6):
                                b = rng.choices(names, weights)[0]
                                if b not in picks:
                                    picks.append(b)
                            shops = rng.sample(retailers[:6], 2)
                            lines = [f"{i + 1}. **{b}** - a popular pick for this." for i, b in enumerate(picks)]
                            text = "Here are some options:\n" + "\n".join(lines) + \
                                f"\n\nYou can find these at {shops[0]} or {shops[1]}."
                            srcs = [] if mode == "memory" else [
                                f"https://www.{d}/article" for d in
                                set(rng.choices(MOCK_SOURCES, [src_w[s] for s in MOCK_SOURCES], k=4))]
                            f.write(json.dumps({
                                "date": day, "collected_at": day, "provider": prov, "model": "synthetic",
                                "mode": mode, "run": run, "synthetic": True, "error": None,
                                "latency_s": 0, **row, "answer": text, "sources": srcs}) + "\n")
    print(f"wrote synthetic data for {args.weeks} weeks")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--weeks", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--runs", type=int)
    ap.add_argument("--modes", nargs="*", choices=["memory", "web"])
    ap.add_argument("--only", nargs="*", help="providers to run, e.g. --only anthropic")
    a = ap.parse_args()
    mock(a) if a.mock else collect(a)
