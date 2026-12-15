"""Metric definitions shared by the dashboard, the public site and the write-up.

Per slice (e.g. week x assistant x mode):
  mention_rate    share of answers that name the brand at all
  share_of_voice  brand's mentions / all brand mentions
  top3_rate       share of answers where the brand is among the first three named
  avg_rank        average position when named (1 = first)
  *_lo / *_hi     95% bootstrap confidence interval (answers resampled)
  stability       how alike two runs of the same question are (Jaccard of brand sets, 0-1)
Brands the shopper named in the question (e.g. the product in a dupe question) are
excluded: being repeated back is not a recommendation.
"""
import itertools

import numpy as np
import pandas as pd

from common import PROCESSED


def load():
    a = pd.read_csv(PROCESSED / "answers.csv")
    b = pd.read_csv(PROCESSED / "brand_mentions.csv")
    r = pd.read_csv(PROCESSED / "retailer_mentions.csv")
    s = pd.read_csv(PROCESSED / "source_citations.csv")
    b = b[~b["named_in_prompt"].astype(bool)]
    return a, b, r, s


def brand_table(a, b, by=("date",)):
    by = list(by)
    n_answers = a.groupby(by).size().rename("answers")
    g = b.groupby(by + ["brand", "tier", "parent"])
    t = pd.DataFrame({
        "mentions": g.size(),
        "top3": g["rank"].apply(lambda s: (s <= 3).sum()),
        "avg_rank": g["rank"].mean(),
    }).reset_index()
    t = t.merge(n_answers.reset_index(), on=by)
    total = t.groupby(by)["mentions"].transform("sum")
    t["share_of_voice"] = t["mentions"] / total
    t["mention_rate"] = t["mentions"] / t["answers"]
    t["top3_rate"] = t["top3"] / t["answers"]
    return t


def bootstrap_brand_ci(a, b, brands, n_boot=400, seed=0):
    """95% CI for mention rate and share of voice of each brand, resampling answers."""
    rng = np.random.default_rng(seed)
    ids = a["answer_id"].to_numpy()
    # answers x brands mention matrix
    m = (b[b.brand.isin(brands)].assign(v=1)
         .pivot_table(index="answer_id", columns="brand", values="v", aggfunc="max")
         .reindex(index=ids, columns=brands).fillna(0).to_numpy())
    all_mentions = b.groupby("answer_id").size().reindex(ids).fillna(0).to_numpy()
    idx = rng.integers(0, len(ids), size=(n_boot, len(ids)))
    rate = m[idx].mean(axis=1)                                  # n_boot x brands
    sov = m[idx].sum(axis=1) / all_mentions[idx].sum(axis=1)[:, None]
    out = pd.DataFrame({"brand": brands, "mention_rate": m.mean(0),
                        "mention_rate_lo": np.percentile(rate, 2.5, 0),
                        "mention_rate_hi": np.percentile(rate, 97.5, 0),
                        "share_of_voice": m.sum(0) / all_mentions.sum(),
                        "sov_lo": np.percentile(sov, 2.5, 0),
                        "sov_hi": np.percentile(sov, 97.5, 0)})
    return out


def stability(a, b, by=("provider", "mode")):
    """Average Jaccard similarity of brand sets between runs of the same question."""
    sets = b.groupby("answer_id")["brand"].apply(frozenset)
    a = a.assign(brands=a.answer_id.map(sets).apply(lambda x: x if isinstance(x, frozenset) else frozenset()))
    rows = []
    for key, g in a.groupby(list(by) + ["date", "prompt_id"]):
        for x, y in itertools.combinations(g.brands, 2):
            if x or y:
                rows.append((*key[:len(by)], len(x & y) / len(x | y)))
    return pd.DataFrame(rows, columns=list(by) + ["stability"]).groupby(list(by))["stability"].mean().reset_index()


def retailer_table(a, r, by=("date",)):
    by = list(by)
    n = a.groupby(by).size().rename("answers").reset_index()
    t = r.groupby(by + ["retailer"]).size().rename("mentions").reset_index().merge(n, on=by)
    t["mention_rate"] = t["mentions"] / t["answers"]
    return t


def source_table(a, s, by=("source_type",)):
    """Share of web-mode answers that cite each source type / domain."""
    web = a[a["mode"] == "web"]
    n = len(web)
    if not n or s.empty:
        return pd.DataFrame(columns=list(by) + ["answers_citing", "cite_rate"])
    t = s[s.answer_id.isin(web.answer_id)].groupby(list(by))["answer_id"].nunique() \
        .rename("answers_citing").reset_index()
    t["cite_rate"] = t["answers_citing"] / n
    return t.sort_values("cite_rate", ascending=False)
