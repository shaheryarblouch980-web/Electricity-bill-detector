import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Electricity Bill Detector | Electricity Dashboard", page_icon="⚡", layout="wide")
st.markdown("""<style>
.hero{background:linear-gradient(110deg,#064E3B,#0E7490);padding:26px 30px;border-radius:16px;margin-bottom:14px}
.hero h1{color:#FDE68A;margin:0;padding:0}.hero p{color:#ECFEFF;margin:6px 0 0}
div[data-testid="stMetric"]{background:#132A33;border:1px solid #1F4B57;border-radius:12px;padding:14px}
</style><div class="hero"><h1>⚡ Electricity Bill Detector</h1>
<p>See where your electricity money goes, and what you can save.</p></div>""", unsafe_allow_html=True)

COLORS = ["#34D399", "#22D3EE", "#FBBF24", "#F472B6", "#A78BFA", "#FB7185", "#60A5FA"]
NUMS = ["Watts", "Qty", "Hours per day"]
DEFAULT = pd.DataFrame(
    [["AC", "Bedroom", 1500, 1, 6.0], ["Fridge", "Kitchen", 200, 1, 10.0],
     ["Fan", "Living room", 80, 3, 12.0], ["LED bulb", "Living room", 12, 6, 6.0],
     ["Iron", "Bedroom", 1000, 1, 0.5], ["Water pump", "Outside", 750, 1, 1.0]],
    columns=["Appliance", "Room"] + NUMS)

with st.sidebar:
    st.header("Bill settings")
    rate = st.number_input("Rate per unit (Rs)", 1.0, 500.0, 50.0, help="Check your bill")
    fixed = st.number_input("Fixed charges (Rs)", 0.0, 100000.0, 0.0)
    tax = st.slider("Taxes (%)", 0, 60, 18)
    budget = st.number_input("Monthly budget (Rs)", 1000, 1000000, 20000, step=1000)
    upload = st.file_uploader("Load saved appliances (CSV)", type="csv")

start = DEFAULT
if upload is not None:
    try:
        saved = pd.read_csv(upload)
        start = saved[list(DEFAULT.columns)].astype({c: float for c in NUMS})
    except Exception:
        st.sidebar.error("This CSV does not match. Use a file downloaded from this app.")


def bill(units):
    return (units * rate + fixed) * (1 + tax / 100)


overview, appliances, savings, forecast = st.tabs(["Overview", "Appliances", "Savings lab", "Forecast"])

with appliances:
    st.subheader("Your appliances")
    st.caption("Edit any cell, or add a row at the bottom. Wattage values are estimates.")
    raw = st.data_editor(
        start, num_rows="dynamic", hide_index=True, width="stretch",
        column_config={"Watts": st.column_config.NumberColumn(min_value=0),
                       "Qty": st.column_config.NumberColumn(min_value=0, step=1),
                       "Hours per day": st.column_config.NumberColumn(min_value=0, max_value=24)})
    st.download_button("Download CSV", raw.to_csv(index=False), "appliances.csv")

df = raw.dropna().copy()
df["Units"] = df["Watts"] * df["Qty"] * df["Hours per day"] * 30 / 1000
total = df["Units"].sum()
if total <= 0:
    st.info("Add at least one appliance with hours in the Appliances tab.")
    st.stop()
df["Cost"] = df["Units"] * rate * (1 + tax / 100)
amount = bill(total)


def style(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", margin=dict(l=10, r=10, t=50, b=10))
    return fig


with overview:
    top = df.loc[df["Units"].idxmax()]
    a, b, c, d = st.columns(4)
    a.metric("Monthly units", f"{total:,.0f} kWh")
    b.metric("Estimated bill", f"Rs {amount:,.0f}")
    c.metric("Budget left", f"Rs {budget - amount:,.0f}")
    d.metric("Biggest user", str(top["Appliance"]))
    left, right = st.columns(2)
    left.plotly_chart(style(px.pie(df, names="Appliance", values="Units", hole=0.6,
                      title="Share of units", color_discrete_sequence=COLORS)))
    right.plotly_chart(style(px.bar(df.groupby("Room", as_index=False)["Cost"].sum(),
                       x="Room", y="Cost", color="Room", title="Cost by room (Rs)",
                       color_discrete_sequence=COLORS)))
    gauge = go.Figure(go.Indicator(
        mode="gauge+number", value=amount, title={"text": "Bill against budget (Rs)"},
        gauge={"axis": {"range": [0, max(budget, amount) * 1.2]}, "bar": {"color": "#FBBF24"},
               "threshold": {"value": budget, "line": {"color": "#FB7185", "width": 5}}}))
    st.plotly_chart(style(gauge))

with savings:
    st.subheader("What if you use things less?")
    name = st.selectbox("Appliance", df.index, format_func=lambda i: f"{df.at[i, 'Appliance']} ({df.at[i, 'Room']})")
    row = df.loc[name]
    cut = st.slider("Hours to cut per day", 0.0, float(max(row["Hours per day"], 0.5)), 0.0, 0.5)
    cut = min(cut, row["Hours per day"])
    saved_units = row["Watts"] * row["Qty"] * cut * 30 / 1000
    saved_money = saved_units * rate * (1 + tax / 100)
    x, y, z = st.columns(3)
    x.metric("Units saved per month", f"{saved_units:,.0f}")
    y.metric("Money saved per month", f"Rs {saved_money:,.0f}")
    z.metric("Money saved per year", f"Rs {saved_money * 12:,.0f}")

with forecast:
    st.subheader("12 month outlook")
    st.caption("Assumption: summer use is higher and winter use is lower. Move the sliders to match your home.")
    s = st.slider("Summer change (May to Sep, %)", 0, 100, 30)
    w = st.slider("Winter change (Nov to Feb, %)", -60, 20, -20)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    factor = [1 + (s if 4 <= i <= 8 else w if i in (0, 1, 10, 11) else 0) / 100 for i in range(12)]
    year = pd.DataFrame({"Month": months, "Bill": [bill(total * f) for f in factor]})
    st.plotly_chart(style(px.area(year, x="Month", y="Bill", markers=True,
                    title="Expected bill (Rs)", color_discrete_sequence=["#22D3EE"])))
    st.metric("Expected yearly total", f"Rs {year['Bill'].sum():,.0f}")

st.caption("Estimates only. Real bills use slab rates and extra charges. | M.Shaheryar, Creator of App")

