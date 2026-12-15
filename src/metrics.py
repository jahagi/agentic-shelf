"""Metric definitions shared by the dashboard and the write-up.

Definitions (per slice, e.g. per week x assistant):
  mention_rate   share of answers that name the brand at all
  share_of_voice brand's mentions / all brand mentions
  top3_rate      share of answers where the brand is among the first three named
  avg_rank       average position when named (1 = first)
Brands that the shopper named in the question (e.g. the product in a dupe
question) are excluded: being repeated back is not a recommendation.
"""
import pandas as pd

from common import PROCESSED


def load():
    a = pd.read_csv(PROCESSED / "answers.csv")
    b = pd.read_csv(PROCESSED / "brand_mentions.csv")
    r = pd.read_csv(PROCESSED / "retailer_mentions.csv")
    b = b[~b["named_in_prompt"]]
    return a, b, r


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


def retailer_table(a, r, by=("date",)):
    by = list(by)
    n = a.groupby(by).size().rename("answers").reset_index()
    t = r.groupby(by + ["retailer"]).size().rename("mentions").reset_index().merge(n, on=by)
    t["mention_rate"] = t["mentions"] / t["answers"]
    return t
