# FinSight — Personal Finance Tracker (React + Python Plotly)

A full-stack personal finance tracker built with:
- **Frontend:** React 18 + Vite (`frontend/`)
- **Backend & Analytics:** Python + FastAPI + SQLite + Pandas + Plotly (`backend/`)

All charts (daily/weekly/monthly stacked spending + rolling average, category donut, cashflow comparison, 12-week spending heatmap, and goal progress bars) are generated as **interactive Plotly JSON specs in Python** and rendered natively in React.

## Run Locally

### 1. Start the Python Backend (port 8000)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```
On first run, `finance.db` is created automatically with default categories and an empty ledger ready for your own data. The local database is ignored by Git and is not included when publishing the source.

### 2. Start the React Frontend (port 5173)
```powershell
cd frontend
npm run dev
```
Open http://localhost:5173 in your browser. Vite proxies `/api/*` directly to `http://127.0.0.1:8000`.

## Features
- **Day / Week / Month views** with adaptive rolling averages and period-over-period comparisons
- **Python Plotly visualizations** rendered interactively (hover, responsive resize, light/dark themes)
- **Smart Insights engine** (projected month-end spend, top category, biggest expense, weekend vs. weekday pattern, budget warnings)
- **Transactions ledger** with search, type/category filters, add/edit/delete, and CSV import/export
- **Financial goals** with contribution logging, days remaining, and required monthly savings
- **Settings modal** to switch display currency (`INR`, `USD`, `EUR`, `GBP`, `JPY`) and edit monthly category budgets
