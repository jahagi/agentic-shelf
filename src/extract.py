"""Find brand, retailer and cited-source mentions in every saved answer.

Outputs (data/processed/):
  answers.csv            one row per answer
  brand_mentions.csv     brand named in an answer, with its position (rank 1 = first named)
  retailer_mentions.csv  retailer named in the answer text
  source_citations.csv   web pages the assistant cited (web mode), classified by type
"""
import json
import re
from urllib.parse import urlparse

import pandas as pd

from common import PROCESSED, RAW, load_brands, load_sources

# Short names that are also common words: match only with exact capitalisation.
CASE_SENSITIVE = {"MAC", "Target", "Merit", "Bubble", "Rhode", "ILIA", "NARS", "e.l.f.", "Essence"}


def build_patterns(mapping):
    """canonical -> compiled regex over the name and its aliases (word-bounded)."""
    pats = {}
    for canon, aliases in mapping.items():
        terms = sorted({canon, *aliases}, key=len, reverse=True)
        alt = "|".join(re.escape(t) for t in terms)
        flags = 0 if canon in CASE_SENSITIVE else re.IGNORECASE
        pats[canon] = re.compile(rf"(?<![\w]){alt}(?![\w])", flags)
    return pats


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def classify_domain(url, sources, brand_stems):
    host = (urlparse(url if "://" in url else f"https://{url}").hostname or "").lower()
    host = host.removeprefix("www.").removeprefix("m.")
    parts = host.split(".")
    for i in range(len(parts) - 1):  # longest match first: a.b.com, b.com
        d = ".".join(parts[i:])
        if d in sources:
            return host, d, *sources[d]
    root = ".".join(parts[-2:]) if len(parts) >= 2 else host
    stem = norm(parts[-2]) if len(parts) >= 2 else norm(host)
    if stem in brand_stems:
        return host, root, "brand", brand_stems[stem]
    return host, root, "other", root


def main():
    cfg = load_brands()
    sources = load_sources()
    brand_pats = build_patterns({b: v.get("aliases", []) for b, v in cfg["brands"].items()})
    shop_pats = build_patterns({r: [a for a in al if a != r] for r, al in cfg["retailers"].items()})
    tiers = {b: v["tier"] for b, v in cfg["brands"].items()}
    parents = {b: v["parent"] for b, v in cfg["brands"].items()}
    brand_stems = {norm(n): b for b, v in cfg["brands"].items() for n in [b, *v.get("aliases", [])]}

    answers, bm, rm, sc = [], [], [], []
    keys = ("date", "provider", "model", "mode", "run", "synthetic",
            "prompt_id", "department", "category", "intent")
    for path in sorted(RAW.glob("*/*.jsonl")):
        for line in path.open():
            r = json.loads(line)
            r.setdefault("mode", "memory")
            if r.get("error") or not r.get("answer"):
                continue
            aid = f"{r['date']}|{r['provider']}|{r['mode']}|{r['prompt_id']}|{r['run']}"
            text = r["answer"]
            hits = sorted((m.start(), b) for b, p in brand_pats.items() if (m := p.search(text)))
            answers.append({k: r[k] for k in keys} | {
                "answer_id": aid, "answer_chars": len(text), "n_brands": len(hits),
                "n_sources": len(r.get("sources") or [])})
            for rank, (_, b) in enumerate(hits, 1):
                bm.append({"answer_id": aid, "brand": b, "rank": rank, "tier": tiers[b],
                           "parent": parents[b],
                           # e.g. the dupe target named in the question itself
                           "named_in_prompt": bool(brand_pats[b].search(r["prompt"]))})
            for shop, p in shop_pats.items():
                if p.search(text):
                    rm.append({"answer_id": aid, "retailer": shop})
            seen = set()
            for url in r.get("sources") or []:
                host, domain, stype, owner = classify_domain(url, sources, brand_stems)
                if domain in seen:
                    continue
                seen.add(domain)
                sc.append({"answer_id": aid, "url": url, "domain": domain,
                           "source_type": stype, "owner": owner})

    PROCESSED.mkdir(parents=True, exist_ok=True)
    a = pd.DataFrame(answers)
    a.to_csv(PROCESSED / "answers.csv", index=False)
    for name, rows, cols in [("brand_mentions", bm, ["answer_id", "brand"]),
                             ("retailer_mentions", rm, ["answer_id", "retailer"]),
                             ("source_citations", sc, ["answer_id", "domain"])]:
        df = pd.DataFrame(rows, columns=None if rows else cols)
        df.merge(a, on="answer_id").to_csv(PROCESSED / f"{name}.csv", index=False)
    print(f"{len(a)} answers, {len(bm)} brand mentions, {len(rm)} retailer mentions, "
          f"{len(sc)} cited sources")


if __name__ == "__main__":
    main()
