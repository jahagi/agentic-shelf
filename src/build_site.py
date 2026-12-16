"""Build the public, self-updating report page: docs/index.html (served by GitHub Pages).

Recruiters can open it without installing anything. The weekly GitHub Action rebuilds it
after each collection, so the page always shows the latest data.
    python src/build_site.py
"""
import datetime as dt
import html

from common import PROCESSED, ROOT
import charts as C
from metrics import brand_table, load, retailer_table, source_table

OUT = ROOT / "docs" / "index.html"
NAMES = {"gemini": "Google Gemini", "openai": "ChatGPT", "anthropic": "Claude", "perplexity": "Perplexity"}


def fig_html(fig, first=False):
    if fig is None:
        return "<p class='muted'>Not enough data yet.</p>"
    return fig.to_html(full_html=False, include_plotlyjs="cdn" if first else False,
                       config={"displayModeBar": False, "responsive": True})


def main():
    a, b, r, s = load()
    synthetic = bool(a["synthetic"].any())
    latest = a.date.max()
    al, bl = a[a.date == latest], b[b.date == latest]
    nb = brand_table(al, bl).sort_values("share_of_voice", ascending=False)
    nr = retailer_table(al, r[r.date == latest]).set_index("retailer")["mention_rate"]
    src = source_table(al, s[s.date == latest])
    edit = src.set_index("source_type")["cite_rate"].get("editorial", 0) if not src.empty else 0

    kpis = [
        (f"{len(a):,}", f"AI answers analysed across {a.date.nunique()} collection days"),
        (nb.iloc[0].brand, f"most-recommended brand this week ({nb.iloc[0].share_of_voice:.1%} share of voice)"),
        (f"{nr.get('Sephora', 0):.0%} vs {nr.get('Ulta Beauty', 0):.0%}", "of answers name Sephora vs Ulta Beauty"),
        (f"{edit:.0%}", "of web-search answers cite a magazine or publisher"),
    ]
    sections = [
        ("Brand share of voice, week by week", "Press ▶ to watch the ranking move.", C.brand_race(a, b)),
        ("Does live web search change who gets recommended?",
         "Each dot is the share of answers naming the brand; lines show the 95% confidence interval.",
         C.memory_vs_web(a, b)),
        ("Where AI tells shoppers to buy", "Share of answers that name each retailer.", C.retailer_lines(a, r)),
        ("What sources the assistants trust", "Web-search answers only.", C.source_types(a, s)),
        ("Most-cited websites", "Hover for the owner, e.g. Condé Nast or Hearst.", C.top_domains(a, s)),
        ("Which tier wins each kind of question", "", C.intent_tier_stack(a, b)),
        ("Each assistant's taste, by brand tier", "", C.provider_tier_heatmap(a, b)),
        ("How consistent are the answers?", "Same question asked twice: overlap of the brands named.",
         C.stability_bars(a, b)),
    ]
    body = []
    for i, (title, sub, fig) in enumerate(sections):
        body.append(f"<section><h2>{html.escape(title)}</h2><p class='muted'>{html.escape(sub)}</p>"
                    f"{fig_html(fig, first=(i == 0))}</section>")
    banner = ("<div class='banner'>Synthetic demo data: the pipeline is real, these numbers are not findings."
              "</div>") if synthetic else ""
    kpi_html = "".join(f"<div class='kpi'><div class='v'>{html.escape(v)}</div>"
                       f"<div class='l'>{html.escape(l)}</div></div>" for v, l in kpis)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Agentic Shelf: AI shopping visibility for beauty brands</title>
<meta name="description" content="Weekly tracker of which beauty brands, retailers and sources AI assistants recommend.">
<style>
:root{{--ink:#191919;--muted:#666;--line:#ececec;--accent:#257de0}}
*{{box-sizing:border-box}} body{{margin:0;font-family:{C.FONT};color:var(--ink);background:#fff;line-height:1.5}}
header{{padding:56px 24px 24px;max-width:1100px;margin:auto}}
h1{{font-size:44px;margin:0 0 8px;letter-spacing:-.02em}} h2{{font-size:24px;margin:0 0 4px}}
.lede{{font-size:19px;color:var(--muted);max-width:760px;margin:0}}
main{{max-width:1100px;margin:auto;padding:0 24px 64px}}
section{{padding:32px 0;border-top:1px solid var(--line)}}
.muted{{color:var(--muted);margin:0 0 12px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px;margin:24px 0 8px}}
.kpi{{border:1px solid var(--line);border-radius:12px;padding:16px}} .kpi .v{{font-size:28px;font-weight:700}}
.kpi .l{{color:var(--muted);font-size:14px}}
.banner{{background:#fff7e0;border:1px solid #f2d27a;border-radius:10px;padding:10px 14px;margin:16px 0}}
footer{{max-width:1100px;margin:auto;padding:24px;color:var(--muted);font-size:14px;border-top:1px solid var(--line)}}
a{{color:var(--accent)}}
</style></head><body>
<header><h1>The Agentic Shelf</h1>
<p class="lede">Shoppers now ask AI assistants what to buy. Every week this project asks AI assistants
({html.escape(', '.join(NAMES.get(x, x) for x in sorted(a.provider.unique())))}) {a.prompt_id.nunique()} beauty shopping
questions and measures which brands, retailers and sources they recommend.</p>
{banner}<div class="kpis">{kpi_html}</div>
<p class="muted">Data through {latest} · updated {dt.date.today().isoformat()} ·
<a href="https://github.com/jahagi/agentic-shelf">method and code</a></p></header>
<main>{''.join(body)}</main>
<footer>Built by Sravya Jahagirdar. Assistants are queried through their public APIs; answers in the consumer apps
can differ. Brands named in the shopper's own question are excluded.</footer>
</body></html>"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page)
    print(f"wrote {OUT} ({len(page) // 1024} KB) from {PROCESSED}")


if __name__ == "__main__":
    main()
