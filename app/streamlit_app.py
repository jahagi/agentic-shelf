"""The Agentic Shelf - interactive dashboard.   Run:  streamlit run app/streamlit_app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import charts as C  # noqa: E402
from metrics import brand_table, load, retailer_table  # noqa: E402

st.set_page_config(page_title="The Agentic Shelf", layout="wide")
W = "stretch"

a, b, r, s = load()

st.title("The Agentic Shelf")
st.caption("Which beauty brands and retailers do AI shopping assistants recommend, and which sources do they trust?")
if a["synthetic"].any():
    st.warning("Synthetic demo data. The pipeline is real; these numbers are not findings.", icon="⚠️")

c = st.columns(4)
opts = lambda col: sorted(a[col].unique())
providers = c[0].multiselect("Assistant", opts("provider"), opts("provider"))
modes = c[1].multiselect("Mode", opts("mode"), opts("mode"),
                         help="memory = answers from training; web = live web search switched on")
depts = c[2].multiselect("Department", opts("department"), opts("department"))
intents = c[3].multiselect("Shopper intent", opts("intent"), opts("intent"))
keep = lambda d: d[d.provider.isin(providers) & d["mode"].isin(modes)
                   & d.department.isin(depts) & d.intent.isin(intents)]
a, b, r, s = keep(a), keep(b), keep(r), keep(s)
if a.empty:
    st.info("No answers match these filters.")
    st.stop()

latest = a.date.max()
now_b = brand_table(a[a.date == latest], b[b.date == latest])
now_r = retailer_table(a[a.date == latest], r[r.date == latest]).set_index("retailer")["mention_rate"]
top = now_b.sort_values("share_of_voice", ascending=False).iloc[0]
k = st.columns(4)
k[0].metric("Answers analysed", f"{len(a):,}", f"{a.date.nunique()} collection days", delta_color="off")
k[1].metric("Most-recommended brand", top.brand, f"{top.share_of_voice:.1%} share of voice", delta_color="off")
k[2].metric("Answers naming Sephora", f"{now_r.get('Sephora', 0):.0%}")
k[3].metric("Answers naming Ulta Beauty", f"{now_r.get('Ulta Beauty', 0):.0%}")

tabs = st.tabs(["Brands", "Retailers", "Sources (web search)", "Assistants", "Brand drill-down", "Data"])
with tabs[0]:
    st.subheader("Brand share of voice, week by week")
    st.plotly_chart(C.brand_race(a, b), width=W)
    st.caption("Press ▶ to play. Share of voice = a brand's mentions ÷ all brand mentions that week.")
    fig = C.memory_vs_web(a, b)
    if fig:
        st.subheader("Does live web search change who gets recommended?")
        st.plotly_chart(fig, width=W)
    st.subheader("Which tier wins each kind of question")
    st.plotly_chart(C.intent_tier_stack(a, b), width=W)
with tabs[1]:
    st.subheader("Where AI tells shoppers to buy")
    st.plotly_chart(C.retailer_lines(a, r), width=W)
with tabs[2]:
    f1, f2 = C.source_types(a, s), C.top_domains(a, s)
    if f1 is None:
        st.info("No web-search answers in this selection.")
    else:
        st.subheader("What kinds of sources each assistant cites")
        st.plotly_chart(f1, width=W)
        st.subheader("Most-cited websites")
        st.plotly_chart(f2, width=W)
with tabs[3]:
    left, right = st.columns(2)
    with left:
        st.subheader("Each assistant's taste, by brand tier")
        st.plotly_chart(C.provider_tier_heatmap(a, b), width=W)
    with right:
        st.subheader("How consistent are the answers?")
        fig = C.stability_bars(a, b)
        if fig:
            st.plotly_chart(fig, width=W)
        st.caption("Same question asked twice: share of brands that appear in both answers.")
with tabs[4]:
    brands = sorted(b.brand.unique())
    brand = st.selectbox("Brand", brands, index=brands.index(top.brand))
    st.plotly_chart(C.brand_trend(a, b, brand), width=W)
with tabs[5]:
    st.dataframe(brand_table(a, b).sort_values(["date", "share_of_voice"], ascending=[False, False]),
                 width=W, hide_index=True)
