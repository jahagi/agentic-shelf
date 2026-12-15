"""Find brand and retailer mentions in every saved answer.

For each answer we record which brands appear and in what order (rank 1 = first
brand named), plus which retailers are named.
Output: data/processed/brand_mentions.csv, data/processed/retailer_mentions.csv,
        data/processed/answers.csv
"""
import json
import re

import pandas as pd

from common import PROCESSED, RAW, load_brands


def build_patterns(mapping):
    """canonical -> compiled regex over the name and its aliases (word-bounded)."""
    pats = {}
    for canon, aliases in mapping.items():
        terms = sorted({canon, *aliases}, key=len, reverse=True)
        alt = "|".join(re.escape(t) for t in terms)
        pats[canon] = re.compile(rf"(?<![\w]){alt}(?![\w])", re.IGNORECASE if canon not in CASE_SENSITIVE else 0)
    return pats


# Short names that are also common words: match only with exact capitalisation.
CASE_SENSITIVE = {"MAC", "Target", "Merit", "Bubble", "Rhode", "ILIA", "NARS", "e.l.f.", "Essence"}


def first_hit(pattern, text):
    m = pattern.search(text)
    return m.start() if m else None


def main():
    cfg = load_brands()
    brand_pats = build_patterns({b: v.get("aliases", []) for b, v in cfg["brands"].items()})
    shop_pats = build_patterns({r: [a for a in al if a != r] for r, al in cfg["retailers"].items()})
    tiers = {b: v["tier"] for b, v in cfg["brands"].items()}
    parents = {b: v["parent"] for b, v in cfg["brands"].items()}

    answers, bm, rm = [], [], []
    for path in sorted(RAW.glob("*/*.jsonl")):
        for line in path.open():
            r = json.loads(line)
            if r.get("error"):
                continue
            aid = f"{r['date']}|{r['provider']}|{r['prompt_id']}|{r['run']}"
            text = r["answer"]
            answers.append({k: r[k] for k in ("date", "provider", "model", "run", "synthetic",
                                              "prompt_id", "department", "category", "intent")}
                           | {"answer_id": aid, "answer_chars": len(text)})
            hits = sorted((pos, b) for b, p in brand_pats.items() if (pos := first_hit(p, text)) is not None)
            for rank, (_, b) in enumerate(hits, 1):
                bm.append({"answer_id": aid, "brand": b, "rank": rank, "n_brands": len(hits),
                           "tier": tiers[b], "parent": parents[b],
                           # e.g. the dupe target named in the question itself
                           "named_in_prompt": bool(brand_pats[b].search(r["prompt"]))})
            for shop, p in shop_pats.items():
                if p.search(text):
                    rm.append({"answer_id": aid, "retailer": shop})

    PROCESSED.mkdir(parents=True, exist_ok=True)
    a = pd.DataFrame(answers)
    a.to_csv(PROCESSED / "answers.csv", index=False)
    pd.DataFrame(bm).merge(a, on="answer_id").to_csv(PROCESSED / "brand_mentions.csv", index=False)
    pd.DataFrame(rm).merge(a, on="answer_id").to_csv(PROCESSED / "retailer_mentions.csv", index=False)
    print(f"{len(a)} answers, {len(bm)} brand mentions, {len(rm)} retailer mentions")


if __name__ == "__main__":
    main()
