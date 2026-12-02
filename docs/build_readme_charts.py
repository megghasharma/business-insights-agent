"""
Build the chart in README.md from data/sales_data.csv.

Run from the repository root:

    python docs/build_readme_charts.py

Writes light and dark SVGs to docs/images/charts/.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "docs"))

from svgcharts import columns, write_pair  # noqa: E402

df = pd.read_csv(ROOT / "data" / "sales_data.csv")
g = df.groupby("region")[["revenue", "profit"]].sum()
g["margin"] = g["profit"] / g["revenue"] * 100
g = g.sort_values("margin", ascending=False)
rows = [(region, round(float(m), 1)) for region, m in g["margin"].items()]
sub = [f"£{r / 1000:,.0f}k revenue" for r in g["revenue"]]
write_pair(ROOT / "docs" / "images" / "charts", "margin-by-region", columns,
           "Profit margin by region, the walkthrough's first question",
           f"Every region sits between {rows[-1][1]}% and {rows[0][1]}%, so the agent warns that the gap is small",
           "Source: data/sales_data.csv (synthetic). Cost is drawn at random as 35% to 65% of revenue.",
           rows, f"Column chart of profit margin by region, from {rows[-1][1]}% to {rows[0][1]}%",
           60, sublabels=sub, axis_title="Region")
print(rows)
