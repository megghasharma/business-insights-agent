"""
Build the data for the static demo page (docs/index.html).

The walkthrough questions and the agent's wording are written by hand, but
every tool output on the page is the real output of the agent's own tools
(src/agent.py) run on data/sales_data.csv, and every figure in the wording is
computed here from the same data. Run from the repository root after
changing the data or the tools:

    python docs/build_demo_data.py

Writes docs/demo_data.js.
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agent import DataTools  # noqa: E402

tools = DataTools(str(ROOT / "data" / "sales_data.csv"))
df = tools.df.copy()


def money(x):
    return f"£{x:,.0f}"


def run(name, keep=None, **params):
    """Call one of the agent's tools and return it as a walkthrough step.

    For tools that return long JSON, `keep` lists the keys to show; the
    others are named in a note so the page stays readable.
    """
    out = getattr(tools, name)(**params)
    if keep:
        obj = json.loads(out)
        shown = {k: obj[k] for k in keep}
        hidden = [k for k in obj if k not in keep]
        out = json.dumps(shown, indent=1) + (f"\n(also returned: {', '.join(hidden)})" if hidden else "")
    return {"name": name, "params": json.dumps(params), "result": out}


# Dataset overview tab
month = pd.to_datetime(df["date"]).dt.to_period("M")
monthly = df.groupby([month, "channel"])["revenue"].sum().unstack(fill_value=0)
overview = {
    "rows": int(df.shape[0]),
    "columns": int(df.shape[1]),
    "total_revenue": round(float(df["revenue"].sum()), 2),
    "avg_satisfaction": round(float(df["satisfaction_score"].mean()), 1),
    "revenue_by_region": df.groupby("region")["revenue"].sum().sort_values(ascending=False).round(0).to_dict(),
    "revenue_by_product": df.groupby("product")["revenue"].sum().sort_values(ascending=False).round(0).to_dict(),
    "months": [m.strftime("%b %Y") for m in monthly.index],
    "monthly_revenue_by_channel": {c: monthly[c].round(0).tolist() for c in monthly.columns},
    "satisfaction_by_channel": df.groupby("channel")["satisfaction_score"].mean().round(2).to_dict(),
}

# Walkthrough 1: profit margin by region
reg = df.groupby("region")[["revenue", "profit"]].sum()
reg["margin_pct"] = reg["profit"] / reg["revenue"] * 100
reg = reg.sort_values("margin_pct", ascending=False)
top, bottom = reg.index[0], reg.index[-1]
demo1 = [
    {"role": "user", "text": "Which region has the highest profit margin?"},
    {"role": "agent", "text": "Checking margins by region.", "tools": [
        run("inspect_data", keep=["shape"]),
        run("query_data", code=(
            "g = df.groupby('region')[['revenue', 'profit']].sum(); "
            "g['margin_pct'] = g.profit / g.revenue * 100; "
            "result = g.sort_values('margin_pct', ascending=False).round(1)")),
    ]},
    {"role": "agent", "text": (
        f"{top} has the highest margin at {reg.loc[top, 'margin_pct']:.1f}%, but the spread is small: "
        f"every region sits between {reg['margin_pct'].min():.1f}% and {reg['margin_pct'].max():.1f}%.\n\n"
        f"• Largest region by revenue: {reg['revenue'].idxmax()} ({money(reg['revenue'].max())})\n"
        f"• Lowest margin: {bottom} ({reg.loc[bottom, 'margin_pct']:.1f}%)\n\n"
        "A gap this small is unlikely to justify a regional pricing change on its own."
    )},
]

# Walkthrough 2: online vs in-store
ch = df.groupby("channel").agg(revenue=("revenue", "sum"), profit=("profit", "sum"),
                               orders=("revenue", "size"), satisfaction=("satisfaction_score", "mean"))
ch["margin_pct"] = ch["profit"] / ch["revenue"] * 100
ch["avg_order"] = ch["revenue"] / ch["orders"]
on, st = ch.loc["Online"], ch.loc["In-Store"]
demo2 = [
    {"role": "user", "text": "Compare online vs in-store performance"},
    {"role": "agent", "text": "Comparing the two channels.", "tools": [
        run("query_data", code=(
            "g = df.groupby('channel').agg(revenue=('revenue', 'sum'), profit=('profit', 'sum'), "
            "orders=('revenue', 'size'), satisfaction=('satisfaction_score', 'mean')); "
            "g['margin_pct'] = g.profit / g.revenue * 100; "
            "result = g.loc[['Online', 'In-Store'], ['revenue', 'orders', 'margin_pct', 'satisfaction']].round(2)")),
        run("calculate_metric", metric="mean", column="revenue", group_by="channel"),
    ]},
    {"role": "agent", "text": (
        f"Online brings in more revenue ({money(on.revenue)} against {money(st.revenue)}) because it has more orders "
        f"({int(on.orders)} against {int(st.orders)}).\n\n"
        f"• Margin: Online {on.margin_pct:.1f}%, In-Store {st.margin_pct:.1f}%\n"
        f"• Average order: Online {money(on.avg_order)}, In-Store {money(st.avg_order)}\n"
        f"• Satisfaction (1 to 10): Online {on.satisfaction:.2f}, In-Store {st.satisfaction:.2f}\n\n"
        "Margins are close, so most of the revenue gap comes from order volume."
    )},
]

# Walkthrough 3: unusually large orders
q1, q3 = df["revenue"].quantile([0.25, 0.75])
fence = q3 + 1.5 * (q3 - q1)
anom = df[df["revenue"] > fence]
prod_counts = anom["product"].value_counts()
top_two_prices = set(df.groupby("product")["unit_price"].median().nlargest(2).index)
assert set(prod_counts.index) <= top_two_prices, "wording below assumes only the two highest-priced products"
demo3 = [
    {"role": "user", "text": "Are there unusual orders in revenue?"},
    {"role": "agent", "text": "Running anomaly detection on revenue.", "tools": [
        run("detect_anomalies", keep=["method", "total_records", "anomalies_found", "percentage"],
            column="revenue", method="iqr"),
        run("query_data", code=(
            "q1, q3 = df.revenue.quantile([0.25, 0.75]); fence = q3 + 1.5 * (q3 - q1); "
            "big = df[df.revenue > fence]; "
            "result = {'upper_fence': float(round(fence, 2)), "
            "'by_product': big['product'].value_counts().to_dict(), "
            "'share_of_revenue_pct': float(round(big.revenue.sum() / df.revenue.sum() * 100, 1)), "
            "'median_quantity': float(big.quantity.median())}")),
    ]},
    {"role": "agent", "text": (
        f"{len(anom)} orders ({len(anom) / len(df):.1%}) are unusually large, each above {money(fence)}. "
        f"Together they are {anom['revenue'].sum() / df['revenue'].sum():.1%} of revenue.\n\n"
        + "".join(f"• {p}: {n} orders\n" for p, n in prod_counts.items())
        + f"• Median quantity in these orders: {anom['quantity'].median():.0f} units\n\n"
        "All of them are the two highest-priced products bought in larger quantities, "
        "so they look like genuine large orders rather than data errors."
    )},
]

data = {
    "overview": overview,
    "demos": {d[0]["text"]: d for d in (demo1, demo2, demo3)},
    "source": "data/sales_data.csv (synthetic, generated by data/generate_data.py)",
}

out = ROOT / "docs" / "demo_data.js"
out.write_text(
    "// Generated by docs/build_demo_data.py from data/sales_data.csv. Do not edit by hand.\n"
    "window.DEMO_DATA = " + json.dumps(data, indent=1, ensure_ascii=False) + ";\n",
    encoding="utf-8",
)
print(f"Wrote {out}")
