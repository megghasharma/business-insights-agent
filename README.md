<p align="center">
  <img src="docs/images/banner.svg" alt="Business Insights Agent: ask a question in plain English and Claude picks the pandas tools" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white" alt="pandas">
  <img src="https://img.shields.io/badge/Claude_API-tool_use-D97757?style=flat-square&logo=anthropic&logoColor=white" alt="Claude API tool use">
  <img src="https://img.shields.io/badge/Data-synthetic-64748b?style=flat-square" alt="Synthetic data">
  <img src="https://img.shields.io/badge/Licence-MIT-2ea44f?style=flat-square" alt="MIT licence">
</p>

<p align="center">
  <a href="https://megghasharma.github.io/business-insights-agent/"><b>Open the interactive walkthrough</b></a> ·
  <a href="#-architecture">Architecture</a> ·
  <a href="#-quick-start">Quick start</a>
</p>

A data analysis agent that answers plain-English business questions about a CSV file. Claude decides which analysis tools to call (inspect, query, metrics, anomaly detection), the tools run locally in pandas, and the results go back to Claude until it can answer.

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.svg">
  <img src="docs/images/cover-light.svg" alt="Illustration: a friendly robot agent is asked which region has the highest profit margin, calls pandas tools on a sales table and answers with a bar chart of margin by region." width="760">
</picture>
</p>

## <img src="docs/images/icons/play.svg" width="26" height="26" align="absmiddle" alt=""> Demo

<p align="center">
  <a href="https://megghasharma.github.io/business-insights-agent/"><img src="docs/images/demo.gif" alt="Recording of the walkthrough page: two sample questions answered with real tool calls, then the architecture and dataset tabs" width="880"></a>
  <br><sub>A recording of the <a href="https://megghasharma.github.io/business-insights-agent/">walkthrough page</a>. The tool calls and their outputs are real; the questions and the agent's wording are scripted.</sub>
</p>

## <img src="docs/images/icons/bot.svg" width="26" height="26" align="absmiddle" alt=""> What it does

```bash
python src/agent.py data/sales_data.csv "Which region has the highest profit margin?"
```

The agent typically:
1. **Inspects** the dataset structure and statistics
2. **Queries** the data with pandas code it writes
3. **Calculates** metrics such as means, correlations, percentiles and month-on-month growth
4. **Detects** outliers in numeric columns
5. **Summarises** what it found

Claude chooses the tools and their order. The loop ends when Claude replies without calling a tool, or after 10 turns.

The first walkthrough question shows why the final step matters. Wales has the highest margin, but the agent also says that every region is within a point of it:

<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/charts/margin-by-region-dark.svg">
  <img src="docs/images/charts/margin-by-region-light.svg" alt="Column chart of profit margin by region: Wales 50.2%, London 49.4%, all others between them" width="800">
</picture>
</p>

## <img src="docs/images/icons/workflow.svg" width="26" height="26" align="absmiddle" alt=""> Architecture

1. The question goes to the Claude API together with the tool definitions.
2. Claude replies with tool calls, which run locally in Python and pandas.
3. The tool results go back to Claude, and the loop repeats until Claude answers without calling a tool.

```mermaid
sequenceDiagram
    actor U as User
    participant A as agent.py
    participant C as Claude API
    participant T as DataTools (pandas)
    U->>A: question and CSV path
    A->>C: question and tool definitions
    loop until Claude answers without a tool call (at most 10 turns)
        C-->>A: tool calls
        A->>T: run each tool on the data
        T-->>A: results as JSON
        A->>C: tool results
    end
    C-->>A: final answer
    A-->>U: printed answer
```

### <img src="docs/images/icons/wrench.svg" width="26" height="26" align="absmiddle" alt=""> Tools

| Tool | What it does |
|------|-------------|
| `inspect_data` | Shape, column types, null counts, summary statistics and sample rows |
| `query_data` | Runs a pandas expression on the data (no imports, a short list of safe built-ins) |
| `calculate_metric` | mean, median, sum, count, std, min, max, correlation, percentile or growth_rate, with optional group_by and filter |
| `detect_anomalies` | Flags outliers with the IQR rule or a z-score above 3 |
| `generate_summary` | Packages the findings into a structured summary |

## <img src="docs/images/icons/rocket.svg" width="26" height="26" align="absmiddle" alt=""> Quick start

```bash
git clone https://github.com/megghasharma/business-insights-agent.git
cd business-insights-agent
pip install -r requirements.txt

# Optional: regenerate the sample data (the same file is already committed)
python data/generate_data.py

# Set your API key
export ANTHROPIC_API_KEY=your_key_here

# Ask questions
python src/agent.py data/sales_data.csv "What are the top 5 products by profit?"
python src/agent.py data/sales_data.csv "Is there seasonality in our revenue?"
python src/agent.py data/sales_data.csv "Which sales reps have the lowest average order value?"
python src/agent.py data/sales_data.csv "Are there unusual orders in revenue?"
```

The model defaults to `claude-opus-5-5`. Set `CLAUDE_MODEL` to use another one. Requests use the API's server-side fallback (beta): if the primary model's safety classifier declines a request, the API retries it on a fallback model. To turn this off, remove the `betas` and `fallbacks` arguments in `run_agent` in `src/agent.py`.

### <img src="docs/images/icons/terminal.svg" width="26" height="26" align="absmiddle" alt=""> Demo mode (no API key)

Without an API key the script prints basic dataset statistics and explains how to run the full agent.

## <img src="docs/images/icons/database.svg" width="26" height="26" align="absmiddle" alt=""> Sample data

`data/sales_data.csv` is synthetic. `data/generate_data.py` creates it with a fixed random seed: 2,000 orders across 2024, 7 products, 6 UK regions, 4 channels and 15 sales reps. Cost is drawn at random as 35% to 65% of revenue and satisfaction scores are random integers from 1 to 10, so margin and satisfaction differences between groups are mostly noise. The data is for showing how the agent works, not for drawing business conclusions.

## <img src="docs/images/icons/monitor-play.svg" width="26" height="26" align="absmiddle" alt=""> Walkthrough page

`docs/index.html` is a static page, so it does not call Claude. The three questions and the agent's wording are written by hand. The tool calls shown are real calls to the agent's tools, and their outputs and every figure on the page are produced by `docs/build_demo_data.py` from `data/sales_data.csv`. After changing the data or the tools, run:

```bash
python docs/build_demo_data.py
python docs/build_readme_charts.py   # the chart in this README
```

## <img src="docs/images/icons/triangle-alert.svg" width="26" height="26" align="absmiddle" alt=""> Limitations

- `query_data` runs model-written Python with `exec`. Imports are blocked and only a few built-ins are available, but this is not a security sandbox. Use it only on data and machines you trust.
- The agent sends the tool outputs (including sample rows) to the Claude API. Do not use it on data you are not allowed to share.
- `growth_rate` needs a date column and compares monthly totals.

## <img src="docs/images/icons/puzzle.svg" width="26" height="26" align="absmiddle" alt=""> Extending the agent

Add a tool by:
1. Adding its definition (name, description, JSON schema) to the `TOOLS` list
2. Adding a method with the same name to the `DataTools` class

Claude sees the new tool on the next request. The tool definitions are plain JSON schemas, so the same functions could be exposed through an MCP server; that is not implemented here.

## <img src="docs/images/icons/boxes.svg" width="26" height="26" align="absmiddle" alt=""> Tech stack

Python, pandas, NumPy, Anthropic Claude API (tool use)

## <img src="docs/images/icons/user.svg" width="26" height="26" align="absmiddle" alt=""> Author

**Megha Sharma**, MSc Management (Business Analytics), Swansea University
- [Portfolio](https://megghasharma.github.io) · [LinkedIn](https://www.linkedin.com/in/megha-sharma-6a47861a9/)

## <img src="docs/images/icons/scroll-text.svg" width="26" height="26" align="absmiddle" alt=""> Licence

MIT. See [LICENSE](LICENSE).
