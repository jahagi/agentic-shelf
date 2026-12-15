"""The Agentic Shelf - interactive dashboard.   Run:  streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from metrics import brand_table, load, retailer_table  # noqa: E402

st.set_page_config(page_title="The Agentic Shelf", layout="wide")

# Categorical slots in fixed order (validated reference palette); colour follows the entity.
TIER_ORDER = ["luxury", "prestige", "masstige", "mass", "derm"]
TIER_COLORS = dict(zip(TIER_ORDER, ["#6a4ce2", "#257de0", "#00b894", "#f47230", "#ee7fac"]))
SHOP_COLORS = {"Sephora": "#257de0", "Ulta Beauty": "#f47230", "Amazon": "#00b894",
               "Target": "#f2a600", "Other": "#999999"}
SEQ = ["#e8f1fc", "#9cc4f2", "#257de0", "#0f4a8c"]  # one hue, light -> dark
LAYOUT = dict(font_family="Inter, system-ui, sans-serif", plot_bgcolor="rgba(0,0,0,0)",
              margin=dict(l=10, r=10, t=40, b=10))

a, b, r = load()
synthetic = bool(a["synthetic"].any())

# ---------------- header & filters ----------------
st.title("The Agentic Shelf")
st.caption("How visible are beauty brands and retailers when shoppers ask AI assistants for recommendations?")
if synthetic:
    st.warning("Synthetic demo data. The pipeline is real; these numbers are not findings.", icon="⚠️")

c1, c2, c3 = st.columns(3)
providers = c1.multiselect("Assistant", sorted(a.provider.unique()), sorted(a.provider.unique()))
depts = c2.multiselect("Department", sorted(a.department.unique()), sorted(a.department.unique()))
intents = c3.multiselect("Shopper intent", sorted(a.intent.unique()), sorted(a.intent.unique()))
keep = lambda d: d[d.provider.isin(providers) & d.department.isin(depts) & d.intent.isin(intents)]
a, b, r = keep(a), keep(b), keep(r)
if a.empty:
    st.stop()

latest = a.date.max()
bt = brand_table(a, b)
rt = retailer_table(a, r)
now_b, now_r = bt[bt.date == latest], rt[rt.date == latest].set_index("retailer")

# ---------------- headline numbers ----------------
k = st.columns(4)
top = now_b.sort_values("share_of_voice", ascending=False).iloc[0]
k[0].metric("Answers analysed", f"{len(a):,}")
k[1].metric("Most-recommended brand", top.brand, f"{top.share_of_voice:.1%} share of voice", delta_color="off")
for col, shop in zip(k[2:], ["Sephora", "Ulta Beauty"]):
    v = now_r["mention_rate"].get(shop, 0)
    col.metric(f"Answers naming {shop}", f"{v:.0%}")

# ---------------- 1. animated brand race ----------------
st.subheader("Brand share of voice, week by week")
top_brands = bt.groupby("brand")["mentions"].sum().nlargest(12).index
race = bt[bt.brand.isin(top_brands)].sort_values(["date", "share_of_voice"])
fig = px.bar(race, x="share_of_voice", y="brand", color="tier", orientation="h",
             animation_frame="date", category_orders={"tier": TIER_ORDER},
             color_discrete_map=TIER_COLORS, range_x=[0, race.share_of_voice.max() * 1.15],
             hover_data={"mention_rate": ":.1%", "avg_rank": ":.1f", "share_of_voice": ":.1%"},
             labels={"share_of_voice": "Share of voice", "brand": "", "tier": "Tier"})
fig.update_layout(height=520, xaxis_tickformat=".0%", **LAYOUT)
fig.update_yaxes(categoryorder="total ascending")
st.plotly_chart(fig, width='stretch')
st.caption("Press ▶ to play. Share of voice = brand's mentions ÷ all brand mentions in that week's answers.")

# ---------------- 2. retailer visibility ----------------
left, right = st.columns(2)
with left:
    st.subheader("Where AI tells shoppers to buy")
    rt2 = rt.assign(retailer=rt.retailer.where(rt.retailer.isin(SHOP_COLORS), "Other"))
    rt2 = rt2.groupby(["date", "retailer"], as_index=False)["mentions"].sum() \
             .merge(a.groupby("date").size().rename("answers").reset_index(), on="date")
    rt2["mention_rate"] = rt2.mentions / rt2.answers
    f2 = px.line(rt2, x="date", y="mention_rate", color="retailer", markers=True,
                 color_discrete_map=SHOP_COLORS, category_orders={"retailer": list(SHOP_COLORS)},
                 labels={"mention_rate": "Share of answers naming retailer", "date": ""})
    f2.update_traces(line_width=2, marker_size=8)
    f2.update_layout(height=380, yaxis_tickformat=".0%", hovermode="x unified", **LAYOUT)
    st.plotly_chart(f2, width='stretch')

# ---------------- 3. assistant x tier ----------------
with right:
    st.subheader("Each assistant's taste, by brand tier")
    pt = brand_table(a, b, by=["provider"]).groupby(["provider", "tier"])["share_of_voice"].sum().reset_index()
    hm = pt.pivot(index="provider", columns="tier", values="share_of_voice")[TIER_ORDER]
    f3 = px.imshow(hm, text_auto=".0%", color_continuous_scale=SEQ, aspect="auto",
                   labels={"color": "Share of voice", "x": "", "y": ""})
    f3.update_layout(height=380, coloraxis_showscale=False, **LAYOUT)
    st.plotly_chart(f3, width='stretch')

# ---------------- 4. who wins which question ----------------
st.subheader("Which tier wins each kind of question")
it = brand_table(a, b, by=["intent"]).groupby(["intent", "tier"])["share_of_voice"].sum().reset_index()
f4 = px.bar(it, x="share_of_voice", y="intent", color="tier", orientation="h",
            category_orders={"tier": TIER_ORDER}, color_discrete_map=TIER_COLORS,
            labels={"share_of_voice": "Share of voice", "intent": "", "tier": "Tier"})
f4.update_traces(marker_line_width=2, marker_line_color="white")
f4.update_layout(height=380, xaxis_tickformat=".0%", barmode="stack", **LAYOUT)
st.plotly_chart(f4, width='stretch')

# ---------------- 5. brand drill-down ----------------
st.subheader("Brand drill-down")
brand = st.selectbox("Brand", sorted(b.brand.unique()),
                     index=sorted(b.brand.unique()).index(top.brand))
bd = brand_table(a, b, by=["date", "provider"])
bd = bd[bd.brand == brand]
f5 = px.line(bd, x="date", y="mention_rate", color="provider", markers=True,
             color_discrete_sequence=["#257de0", "#f47230", "#00b894", "#f2a600"],
             labels={"mention_rate": f"Share of answers naming {brand}", "date": ""})
f5.update_traces(line_width=2, marker_size=8)
f5.update_layout(height=360, yaxis_tickformat=".0%", hovermode="x unified", **LAYOUT)
st.plotly_chart(f5, width='stretch')

with st.expander("Data table"):
    st.dataframe(bt.sort_values(["date", "share_of_voice"], ascending=[False, False]),
                 width='stretch', hide_index=True)
