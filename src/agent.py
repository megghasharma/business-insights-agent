"""
Business Insights Agent
========================
A data analysis agent that uses Claude with tool use
to answer natural-language business questions about a CSV dataset.

Usage:
    python src/agent.py data/sales_data.csv "What are the top 5 products by revenue?"

Without an ANTHROPIC_API_KEY the script runs in demo mode and prints
summary statistics only.
"""

import sys
import json
import os
import pandas as pd
import numpy as np
from pathlib import Path

try:
    import anthropic
    HAS_API = True
except ImportError:
    HAS_API = False

# Model can be overridden with the CLAUDE_MODEL environment variable.
MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
MAX_TURNS = 10


# Tool definitions: what the agent can do

TOOLS = [
    {
        "name": "inspect_data",
        "description": "Get an overview of the dataset: columns, dtypes, shape, first 5 rows, and basic statistics. Always call this first before any analysis.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "query_data",
        "description": "Execute a pandas query on the dataset. Write Python code that uses the variable `df` (a pandas DataFrame), `pd` and `np`. Common built-ins such as len, round, sum, min, max, sorted and abs are available; imports are not. The code must end with a `result = ...` assignment. Returns the string representation of `result`.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python/Pandas code to execute. Must assign output to `result`. Example: result = df.groupby('region')['revenue'].sum().sort_values(ascending=False).head(5)"
                }
            },
            "required": ["code"]
        }
    },
    {
        "name": "calculate_metric",
        "description": "Calculate a business metric from the data. Supports: mean, median, sum, count, std, min, max, correlation, growth_rate (month-on-month change of the column's monthly total, needs a date column), percentile.",
        "input_schema": {
            "type": "object",
            "properties": {
                "metric": {
                    "type": "string",
                    "enum": ["mean", "median", "sum", "count", "std", "min", "max", "correlation", "growth_rate", "percentile"]
                },
                "column": {
                    "type": "string",
                    "description": "Column name to calculate metric on"
                },
                "group_by": {
                    "type": "string",
                    "description": "Optional column to group by"
                },
                "filter_condition": {
                    "type": "string",
                    "description": "Optional pandas query filter. Example: region == 'London'"
                }
            },
            "required": ["metric", "column"]
        }
    },
    {
        "name": "detect_anomalies",
        "description": "Detect statistical anomalies in a numeric column using IQR or Z-score method.",
        "input_schema": {
            "type": "object",
            "properties": {
                "column": {"type": "string", "description": "Numeric column to check"},
                "method": {"type": "string", "enum": ["iqr", "zscore"], "description": "Detection method (default: iqr)"}
            },
            "required": ["column"]
        }
    },
    {
        "name": "generate_summary",
        "description": "Package the key findings of the analysis into a structured summary with dataset details. Call this after running your analysis.",
        "input_schema": {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of key findings from the analysis to include in the summary"
                }
            },
            "required": ["findings"]
        }
    }
]

# Built-ins available to code written by the model in query_data.
# This keeps ordinary pandas code working but is NOT a security sandbox:
# only run the agent on your own machine and on data you trust.
SAFE_BUILTINS = {
    name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
    for name in [
        "abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "len",
        "list", "max", "min", "range", "round", "set", "sorted", "str", "sum",
        "tuple", "zip",
    ]
}


# Tool implementations

class DataTools:
    def __init__(self, csv_path: str):
        self.df = pd.read_csv(csv_path)
        self.csv_path = csv_path
        print(f"Loaded {csv_path}: {self.df.shape[0]} rows x {self.df.shape[1]} columns")

    def inspect_data(self) -> str:
        info = {
            "shape": list(self.df.shape),
            "columns": {c: str(self.df[c].dtype) for c in self.df.columns},
            "sample": self.df.head(5).to_dict(orient="records"),
            "null_counts": self.df.isnull().sum().to_dict(),
            "numeric_stats": self.df.describe().round(2).to_dict(),
        }
        return json.dumps(info, indent=2, default=str)

    def query_data(self, code: str) -> str:
        local_vars = {"df": self.df.copy(), "pd": pd, "np": np}
        try:
            exec(code, {"__builtins__": SAFE_BUILTINS}, local_vars)
            result = local_vars.get("result", "No `result` variable assigned.")
            return str(result)
        except Exception as e:
            return f"Error: {e}"

    def _date_column(self, df):
        """Return the name of the first column that parses as dates, or None."""
        for c in df.columns:
            if "date" in c.lower() or "month" in c.lower():
                parsed = pd.to_datetime(df[c], errors="coerce")
                if parsed.notna().mean() > 0.9:
                    return c
        return None

    def _growth_rate(self, df, column: str, group_by: str = None) -> str:
        date_col = self._date_column(df)
        if date_col is None:
            return "growth_rate needs a date column; none found."
        d = df.assign(_month=pd.to_datetime(df[date_col], errors="coerce").dt.to_period("M"))

        def describe(monthly: pd.Series) -> dict:
            monthly = monthly.sort_index()
            if len(monthly) < 2 or monthly.iloc[0] == 0:
                return {"months": len(monthly), "note": "not enough data"}
            return {
                "first_month": str(monthly.index[0]),
                "last_month": str(monthly.index[-1]),
                "first_to_last_change_pct": round((monthly.iloc[-1] / monthly.iloc[0] - 1) * 100, 1),
                "average_month_on_month_change_pct": round(monthly.pct_change().dropna().mean() * 100, 1),
            }

        if group_by and group_by in d.columns:
            out = {str(g): describe(sub.groupby("_month")[column].sum()) for g, sub in d.groupby(group_by)}
        else:
            out = describe(d.groupby("_month")[column].sum())
        return json.dumps(out, indent=2)

    def calculate_metric(self, metric: str, column: str, group_by: str = None,
                         filter_condition: str = None) -> str:
        df = self.df.copy()
        if filter_condition:
            try:
                df = df.query(filter_condition)
            except Exception as e:
                return f"Filter error: {e}"

        if column not in df.columns:
            return f"Column '{column}' not found. Available: {list(df.columns)}"
        if group_by and group_by not in df.columns:
            return f"Group-by column '{group_by}' not found. Available: {list(df.columns)}"

        try:
            if metric == "growth_rate":
                return self._growth_rate(df, column, group_by)
            if metric == "correlation":
                return str(df.select_dtypes(include=[np.number]).corr()[column].round(3).sort_values(ascending=False))
            if metric == "percentile":
                points = [10, 25, 50, 75, 90, 95, 99]
                if group_by:
                    table = df.groupby(group_by)[column].quantile([p / 100 for p in points]).unstack()
                    table.columns = [f"p{p}" for p in points]
                    return str(table.round(2))
                return str({f"p{p}": round(float(np.percentile(df[column].dropna(), p)), 2) for p in points})

            simple = ["mean", "median", "sum", "count", "std", "min", "max"]
            if metric in simple:
                if group_by:
                    return str(getattr(df.groupby(group_by)[column], metric)().round(2).sort_values(ascending=False))
                return f"{metric}({column}) = {round(float(getattr(df[column], metric)()), 4)}"
        except Exception as e:
            return f"Calculation error: {e}"

        return f"Metric '{metric}' not supported."

    def detect_anomalies(self, column: str, method: str = "iqr") -> str:
        if column not in self.df.columns:
            return f"Column '{column}' not found."

        col = self.df[column].dropna()
        if method == "zscore":
            z = np.abs((col - col.mean()) / col.std())
            mask = z > 3
        else:
            q1, q3 = col.quantile(0.25), col.quantile(0.75)
            iqr = q3 - q1
            mask = (col < q1 - 1.5 * iqr) | (col > q3 + 1.5 * iqr)

        anomalies = self.df.loc[mask[mask].index]
        return json.dumps({
            "method": method,
            "total_records": len(col),
            "anomalies_found": int(mask.sum()),
            "percentage": f"{mask.mean():.1%}",
            "sample_anomalies": anomalies.head(5).to_dict(orient="records"),
        }, indent=2, default=str)

    def generate_summary(self, findings: list) -> str:
        return json.dumps({
            "dataset": self.csv_path,
            "records": self.df.shape[0],
            "columns": self.df.shape[1],
            "key_findings": findings,
        }, indent=2)


# Agent loop

SYSTEM = """You are a senior Business Analyst assistant. You have access to tools that let you
inspect, query, and analyse a business dataset. Always start by inspecting the data, then
use the appropriate tools to answer the user's question thoroughly. Only state figures that
came from a tool result. End with a short summary of the answer. Use UK English."""


def run_agent(csv_path: str, question: str):
    tools = DataTools(csv_path)
    client = anthropic.Anthropic()

    messages = [{"role": "user", "content": question}]

    print(f"\n{'='*60}")
    print(f"QUESTION: {question}")
    print(f"MODEL: {MODEL}")
    print(f"{'='*60}\n")

    for turn in range(MAX_TURNS):
        try:
            response = client.beta.messages.create(
                model=MODEL,
                max_tokens=8000,
                system=SYSTEM,
                tools=TOOLS,
                messages=messages,
                # If the model declines a request, the API retries it on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.APIError as e:
            print(f"Claude API error: {e}")
            return

        if response.stop_reason == "refusal":
            print("The model declined this request. Try rephrasing the question.")
            return

        # Pass the full content back unchanged so the conversation stays valid.
        messages.append({"role": "assistant", "content": response.content})

        tool_uses = [b for b in response.content if b.type == "tool_use"]
        if not tool_uses:
            for block in response.content:
                if block.type == "text":
                    print(block.text)
            print(f"\n{'='*60}")
            print("Analysis complete.")
            return

        tool_results = []
        for tu in tool_uses:
            print(f"  Calling: {tu.name}({json.dumps(tu.input)[:80]})")
            handler = getattr(tools, tu.name, None) if tu.name in {t["name"] for t in TOOLS} else None
            is_error = False
            if handler is None:
                result, is_error = f"Unknown tool: {tu.name}", True
            else:
                try:
                    result = handler(**tu.input)
                except Exception as e:
                    result, is_error = f"Tool error: {e}", True
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tu.id,
                "content": str(result)[:3000],
                "is_error": is_error,
            })

        messages.append({"role": "user", "content": tool_results})

    print(f"\nStopped after {MAX_TURNS} turns without a final answer.")


# Demo mode (no API key needed)

def run_demo(csv_path: str, question: str):
    """Show dataset statistics without calling the API."""
    tools = DataTools(csv_path)

    print(f"\n{'='*60}")
    print(f"DEMO MODE (no API key). Question received: {question}")
    print(f"{'='*60}\n")

    print("Dataset overview:")
    print(f"   Rows: {tools.df.shape[0]} | Columns: {tools.df.shape[1]}")
    print(f"   Columns: {', '.join(tools.df.columns[:10])}{'...' if len(tools.df.columns) > 10 else ''}")

    numeric = tools.df.select_dtypes(include=[np.number])
    if len(numeric.columns) > 0:
        print("\nKey statistics:")
        for col in numeric.columns[:5]:
            print(f"   {col}: mean={numeric[col].mean():.2f}, std={numeric[col].std():.2f}")

    print("\nTo run the full AI agent, set: export ANTHROPIC_API_KEY=your_key")
    print(f"   Then: python src/agent.py {csv_path} \"{question}\"")


def main():
    if len(sys.argv) < 3:
        print("Usage: python src/agent.py <csv_file> \"<question>\"")
        print("Example: python src/agent.py data/sales_data.csv \"What are the top products by revenue?\"")
        sys.exit(1)

    csv_path = sys.argv[1]
    question = sys.argv[2]

    if not Path(csv_path).exists():
        print(f"File not found: {csv_path}")
        sys.exit(1)

    if HAS_API and os.environ.get("ANTHROPIC_API_KEY"):
        run_agent(csv_path, question)
    else:
        run_demo(csv_path, question)


if __name__ == "__main__":
    main()
