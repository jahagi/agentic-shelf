"""Every figure in one place, used by both the Streamlit app and the static site."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from metrics import bootstrap_brand_ci, brand_table, retailer_table, source_table, stability

# Categorical slots in fixed order (validated reference palette); colour follows the entity.
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET = \
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"
GREY = "#9a9a9a"
TIER_ORDER = ["luxury", "prestige", "masstige", "mass", "derm"]
TIER_COLORS = dict(zip(TIER_ORDER, [VIOLET, BLUE, AQUA, ORANGE, MAGENTA]))
SHOP_COLORS = {"Sephora": BLUE, "Ulta Beauty": ORANGE, "Amazon": AQUA, "Target": YELLOW, "Other": GREY}
PROVIDER_COLORS = {"anthropic": BLUE, "openai": ORANGE, "gemini": AQUA, "perplexity": YELLOW}
MODE_COLORS = {"memory": BLUE, "web": ORANGE}
SOURCE_ORDER = ["retailer", "editorial", "social", "brand", "reference", "other"]
SOURCE_COLORS = dict(zip(SOURCE_ORDER, [BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREY]))
SEQ = ["#e8f1fc", "#9cc4f2", "#257de0", "#0f4a8c"]  # one hue, light -> dark
FONT = "Inter, system-ui, -apple-system, Segoe UI, sans-serif"


def style(fig, height=420, pct_x=False, pct_y=False):
    fig.update_layout(height=height, font_family=FONT, font_color="#191919",
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=30, b=10), legend_title_text="",
                      hoverlabel=dict(font_family=FONT))
    fig.update_xaxes(gridcolor="#ececec", zeroline=False, **({"tickformat": ".0%"} if pct_x else {}))
    fig.update_yaxes(gridcolor="#ececec", zeroline=False, **({"tickformat": ".0%"} if pct_y else {}))
    return fig


def brand_race(a, b, n=12):
    bt = brand_table(a, b)
    top = bt.groupby("brand")["mentions"].sum().nlargest(n).index
    meta = bt[bt.brand.isin(top)].drop_duplicates("brand").set_index("brand")["tier"]
    grid = pd.MultiIndex.from_product([sorted(bt.date.unique()), top], names=["date", "brand"])
    race = bt.set_index(["date", "brand"])["share_of_voice"].reindex(grid).fillna(0).reset_index()
    race["tier"] = race.brand.map(meta)
    race = race.sort_values(["date", "share_of_voice"])
    fig = px.bar(race, x="share_of_voice", y="brand", color="tier", orientation="h",
                 animation_frame="date", category_orders={"tier": TIER_ORDER},
                 color_discrete_map=TIER_COLORS, range_x=[0, race.share_of_voice.max() * 1.15],
                 hover_data={"share_of_voice": ":.1%", "date": False},
                 labels={"share_of_voice": "Share of voice", "brand": "", "tier": "Tier"})
    fig.update_yaxes(categoryorder="total ascending")
    if fig.layout.updatemenus:   # Plotly adds the play button only when there are 2+ weeks
        fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 900
        fig.layout.updatemenus[0].buttons[0].args[1]["transition"]["duration"] = 600
    return style(fig, 540, pct_x=True)


def memory_vs_web(a, b, n=15):
    """Dumbbell: does switching on live web search change which brands get recommended?"""
    latest = a.date.max()
    a, b = a[a.date == latest], b[b.date == latest]
    if a["mode"].nunique() < 2:
        return None
    top = b.groupby("brand").size().nlargest(n).index.tolist()
    rows = []
    for mode in ("memory", "web"):
        am = a[a["mode"] == mode]
        ci = bootstrap_brand_ci(am, b[b.answer_id.isin(am.answer_id)], top)
        rows.append(ci.assign(mode=mode))
    d = pd.concat(rows)
    order = d[d["mode"] == "web"].sort_values("mention_rate").brand.tolist()
    fig = go.Figure()
    for brand in order:
        x = d[d.brand == brand].set_index("mode")["mention_rate"]
        fig.add_trace(go.Scatter(x=[x["memory"], x["web"]], y=[brand, brand], mode="lines",
                                 line=dict(color="#d0d0d0", width=2), showlegend=False, hoverinfo="skip"))
    for mode in ("memory", "web"):
        m = d[d["mode"] == mode].set_index("brand").loc[order]
        fig.add_trace(go.Scatter(
            x=m.mention_rate, y=order, mode="markers", name="From training memory" if mode == "memory" else "With live web search",
            marker=dict(size=11, color=MODE_COLORS[mode], line=dict(color="white", width=2)),
            error_x=dict(type="data", symmetric=False, array=m.mention_rate_hi - m.mention_rate,
                         arrayminus=m.mention_rate - m.mention_rate_lo, color=MODE_COLORS[mode], thickness=1.2, width=0),
            hovertemplate="%{y}: %{x:.1%} of answers<extra>" + mode + "</extra>"))
    fig.update_layout(xaxis_title="Share of answers naming the brand (95% CI)",
                      legend=dict(orientation="h", y=1.06, x=0))
    return style(fig, 560, pct_x=True)


def retailer_lines(a, r):
    rt = retailer_table(a, r)
    rt = rt.assign(retailer=rt.retailer.where(rt.retailer.isin(SHOP_COLORS), "Other"))
    rt = rt.groupby(["date", "retailer"], as_index=False)["mentions"].sum() \
           .merge(a.groupby("date").size().rename("answers").reset_index(), on="date")
    rt["mention_rate"] = rt.mentions / rt.answers
    fig = px.line(rt, x="date", y="mention_rate", color="retailer", markers=True,
                  color_discrete_map=SHOP_COLORS, category_orders={"retailer": list(SHOP_COLORS)},
                  labels={"mention_rate": "Share of answers naming retailer", "date": ""})
    fig.update_traces(line_width=2, marker_size=8)
    fig.update_layout(hovermode="x unified")
    return style(fig, 400, pct_y=True)


def provider_tier_heatmap(a, b):
    pt = brand_table(a, b, by=["provider"]).groupby(["provider", "tier"])["share_of_voice"].sum().reset_index()
    hm = pt.pivot(index="provider", columns="tier", values="share_of_voice") \
           .reindex(columns=TIER_ORDER).fillna(0)
    fig = px.imshow(hm, text_auto=".0%", color_continuous_scale=SEQ, aspect="auto",
                    labels={"color": "Share of voice", "x": "", "y": ""})
    fig.update_layout(coloraxis_showscale=False)
    return style(fig, 400)


def intent_tier_stack(a, b):
    it = brand_table(a, b, by=["intent"]).groupby(["intent", "tier"])["share_of_voice"].sum().reset_index()
    fig = px.bar(it, x="share_of_voice", y="intent", color="tier", orientation="h",
                 category_orders={"tier": TIER_ORDER}, color_discrete_map=TIER_COLORS,
                 hover_data={"share_of_voice": ":.1%"},
                 labels={"share_of_voice": "Share of voice", "intent": "", "tier": "Tier"})
    fig.update_traces(marker_line_width=2, marker_line_color="white")
    fig.update_layout(barmode="stack", legend=dict(orientation="h", y=1.08, x=0))
    return style(fig, 420, pct_x=True)


def source_types(a, s):
    t = source_table(a, s, by=["provider", "source_type"])
    if t.empty:
        return None
    n = a[a["mode"] == "web"].groupby("provider").size()
    t["cite_rate"] = t.answers_citing / t.provider.map(n)
    fig = px.bar(t, x="cite_rate", y="provider", color="source_type", barmode="group", orientation="h",
                 category_orders={"source_type": SOURCE_ORDER}, color_discrete_map=SOURCE_COLORS,
                 hover_data={"cite_rate": ":.0%"},
                 labels={"cite_rate": "Share of web-search answers citing this type", "provider": "",
                         "source_type": "Source"})
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=0), bargap=0.25, bargroupgap=0.08)
    return style(fig, 460, pct_x=True)


def top_domains(a, s, n=15):
    t = source_table(a, s, by=["domain", "source_type", "owner"])
    if t.empty:
        return None
    t = t.head(n).sort_values("cite_rate")
    fig = px.bar(t, x="cite_rate", y="domain", color="source_type", orientation="h",
                 category_orders={"source_type": SOURCE_ORDER}, color_discrete_map=SOURCE_COLORS,
                 hover_data={"owner": True, "cite_rate": ":.1%"},
                 labels={"cite_rate": "Share of web-search answers citing the site", "domain": "",
                         "source_type": "Source"})
    fig.update_yaxes(categoryorder="total ascending")
    fig.update_layout(legend=dict(orientation="h", y=1.08, x=0))
    return style(fig, 500, pct_x=True)


def stability_bars(a, b):
    st = stability(a, b)
    if st.empty:
        return None
    fig = px.bar(st, x="provider", y="stability", color="mode", barmode="group",
                 color_discrete_map=MODE_COLORS, text_auto=".0%",
                 labels={"stability": "Overlap of brands between two runs", "provider": "", "mode": ""})
    fig.update_traces(textposition="outside", marker_line_width=2, marker_line_color="white")
    fig.update_layout(yaxis_range=[0, 1.1], legend=dict(orientation="h", y=1.1, x=0))
    return style(fig, 380, pct_y=True)


def brand_trend(a, b, brand):
    bd = brand_table(a, b, by=["date", "provider"])
    bd = bd[bd.brand == brand]
    fig = px.line(bd, x="date", y="mention_rate", color="provider", markers=True,
                  color_discrete_map=PROVIDER_COLORS,
                  labels={"mention_rate": f"Share of answers naming {brand}", "date": ""})
    fig.update_traces(line_width=2, marker_size=8)
    fig.update_layout(hovermode="x unified")
    return style(fig, 380, pct_y=True)
