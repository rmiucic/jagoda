# Project Cost Dashboard

A Streamlit app that combines Clockify time-tracking data with fee calculation spreadsheets to visualise project costs by task, tag, and team member.

## Features

- Upload files at runtime — no hardcoded paths
- Hourly rates pulled from the **FeeCalc** sheet (RSD) and converted to EUR (1 EUR = 118 RSD)
- Person → role mapping via the **roles** sheet
- Cost computed as `duration (h) × hourly rate (EUR)` per Clockify entry
- Blank tasks shown as **Unassigned**, blank tags shown as **Untagged**
- Three dashboard tabs:
  - **By Task** — total cost bar chart + stacked-by-person bar chart + pivot table
  - **By Tags** — same layout for tag groupings
  - **By Person** — hours and cost side-by-side, with hourly rate in the summary table
- Top KPI strip: total cost (EUR), total hours, number of team members

## Requirements

- Python 3.10+
- Dependencies listed in `requirements.txt`

## Installation

```bash
pip install -r requirements.txt
```

## Running the app

```bash
python -m streamlit run app.py
```

Then open [http://localhost:8501](http://localhost:8501) in your browser.

## File inputs

Upload both files in the sidebar when the app starts:

| Uploader | Expected file | Key sheets used |
|---|---|---|
| FeeCalculation Excel | `FeeCalculation Sajam ID.xlsx` | `FeeCalc` (hourly rates), `roles` (person → role mapping) |
| Clockify Time Report | `Clockify_Time_Report_Detailed_*.xlsx` | `Detailed Report` |

### FeeCalc sheet expectations

- Column A: role title (e.g. `Partner`, `Senior Architect`, `Architect 1`)
- Column C: hourly rate in RSD
- Data rows start at Excel row 33 (rows above are project-level overhead)

### Roles sheet expectations

| Column | Content |
|---|---|
| Team Member | Full name as it appears in Clockify `User` column |
| Title | Role title matching an entry in the FeeCalc sheet |

### Clockify sheet expectations

Columns used: `User`, `Task`, `Tags`, `Duration (decimal)`
