import {
  ArrowDownRight,
  ArrowUpRight,
  Download,
  PiggyBank,
  RefreshCw,
  Settings,
  Sparkles,
  Target,
  TrendingDown,
  Wallet,
} from "lucide-react";
import SeabornChart from "./SeabornChart.jsx";
import { api, fmtMoney } from "../api.js";

export default function DashboardView({
  period,
  theme,
  chartRev,
  summary,
  advisor,
  advisorLoading,
  advisorError,
  onAnalyzeAdvisor,
  onOpenSettings,
  currency,
}) {
  const m = summary?.metrics || {};
  const delta = m.expense_delta_pct;
  const deltaPositiveSpend = delta !== null && delta !== undefined && delta > 0;
  const goalPct = m.goals_target > 0 ? Math.min(100, (m.goals_saved / m.goals_target) * 100) : 0;

  const cfPeriod = period === "daily" ? "weekly" : period;
  const spendingSrc = api.seabornUrl("spending", { period, theme, v: chartRev });
  const categorySrc = api.seabornUrl("categories", { period, theme, v: chartRev });
  const cashflowSrc = api.seabornUrl("cashflow", { period: cfPeriod, theme, v: chartRev });
  const heatmapSrc = api.seabornUrl("heatmap", { days: 84, theme, v: chartRev });

  const spendingJpg = api.seabornJpgUrl("spending", { period, theme, v: chartRev });
  const categoryJpg = api.seabornJpgUrl("categories", { period, theme, v: chartRev });
  const cashflowJpg = api.seabornJpgUrl("cashflow", { period: cfPeriod, theme, v: chartRev });
  const heatmapJpg = api.seabornJpgUrl("heatmap", { days: 84, theme, v: chartRev });

  return (
    <div>
      {summary?.chart_hint && (
        <div className="hint-banner">
          <Sparkles size={15} style={{ color: "var(--accent)", flexShrink: 0 }} />
          <span>{summary.chart_hint}</span>
        </div>
      )}

      {/* KPI Cards */}
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-top">
            <span>Expenses ({summary?.period_label || period})</span>
            <div className="stat-icon" style={{ background: "var(--red-soft)", color: "var(--red)" }}>
              <TrendingDown size={17} />
            </div>
          </div>
          <div className="stat-value">{fmtMoney(m.expenses, currency)}</div>
          <div className="stat-foot">
            {delta !== null && delta !== undefined ? (
              <>
                <span className={`badge ${deltaPositiveSpend ? "badge-red" : "badge-green"}`}>
                  {deltaPositiveSpend ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />}
                  {Math.abs(delta)}%
                </span>
                <span>vs {summary?.compare_label?.toLowerCase()}</span>
              </>
            ) : (
              <span>No prior period data yet</span>
            )}
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Income ({summary?.period_label || period})</span>
            <div className="stat-icon" style={{ background: "var(--green-soft)", color: "var(--green)" }}>
              <Wallet size={17} />
            </div>
          </div>
          <div className="stat-value">{fmtMoney(m.income, currency)}</div>
          <div className="stat-foot">
            <span>Net cashflow: </span>
            <strong style={{ color: m.net >= 0 ? "var(--green)" : "var(--red)" }}>
              {fmtMoney(m.net, currency)}
            </strong>
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Savings Rate</span>
            <div className="stat-icon" style={{ background: "var(--accent-soft)", color: "var(--accent)" }}>
              <PiggyBank size={17} />
            </div>
          </div>
          <div className="stat-value">
            {m.savings_rate_pct !== null && m.savings_rate_pct !== undefined
              ? `${m.savings_rate_pct}%`
              : "—"}
          </div>
          <div className="stat-foot">
            <span>Invested/saved: {fmtMoney(m.savings, currency)}</span>
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-top">
            <span>Financial Goals</span>
            <div className="stat-icon" style={{ background: "var(--amber-soft)", color: "var(--amber)" }}>
              <Target size={17} />
            </div>
          </div>
          <div className="stat-value">{goalPct.toFixed(0)}%</div>
          <div className="stat-foot">
            <span>
              {fmtMoney(m.goals_saved, currency)} of {fmtMoney(m.goals_target, currency)}
            </span>
          </div>
        </div>
      </div>

      {/* Main Python Seaborn Charts */}
      <div className="charts-row">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title" style={{ textTransform: "capitalize" }}>
                {period} Spending Breakdown
              </div>
              <div className="card-sub">Stacked by category with rolling average</div>
            </div>
            <a className="btn btn-sm" href={spendingJpg} download style={{ textDecoration: "none", flexShrink: 0 }} title="Download chart as JPG">
              <Download size={13} /> JPG
            </a>
          </div>
          <SeabornChart src={spendingSrc} alt={`${period} spending chart`} />
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Where Your Money Goes</div>
              <div className="card-sub">Category breakdown for {period} window</div>
            </div>
            <a className="btn btn-sm" href={categoryJpg} download style={{ textDecoration: "none", flexShrink: 0 }} title="Download chart as JPG">
              <Download size={13} /> JPG
            </a>
          </div>
          <SeabornChart src={categorySrc} alt="Category spending breakdown" />
        </div>
      </div>

      {/* Cashflow + Heatmap */}
      <div className="charts-row-equal">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Income vs. Expenses</div>
              <div className="card-sub">Income and expenses with net trend</div>
            </div>
            <a className="btn btn-sm" href={cashflowJpg} download style={{ textDecoration: "none", flexShrink: 0 }} title="Download chart as JPG">
              <Download size={13} /> JPG
            </a>
          </div>
          <SeabornChart src={cashflowSrc} alt="Income vs expenses cashflow chart" />
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Spending Intensity Heatmap</div>
              <div className="card-sub">Last 12 weeks by day of week</div>
            </div>
            <a className="btn btn-sm" href={heatmapJpg} download style={{ textDecoration: "none", flexShrink: 0 }} title="Download chart as JPG">
              <Download size={13} /> JPG
            </a>
          </div>
          <SeabornChart src={heatmapSrc} alt="Spending intensity heatmap" />
        </div>
      </div>

      {/* Budgets + Spending Advisor */}
      <div className="charts-row">
        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Monthly Spending Advisor</div>
              <div className="card-sub">
                {advisor?.configured
                  ? `Personalized analysis based on your current month${advisor?.stale ? " · new activity available" : ""}`
                  : "Connect any LLM API key in Settings for tailored monthly suggestions"}
              </div>
            </div>
            <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
              {advisor?.configured ? (
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => onAnalyzeAdvisor(true)}
                  disabled={advisorLoading}
                >
                  <RefreshCw size={13} className={advisorLoading ? "spin" : ""} />
                  {advisorLoading ? "Analyzing..." : advisor?.items?.length ? "Refresh" : "Analyze"}
                </button>
              ) : (
                <button className="btn btn-primary btn-sm" onClick={onOpenSettings}>
                  <Settings size={13} /> Set Up API
                </button>
              )}
            </div>
          </div>

          {advisorError && (
            <div className="error-banner" style={{ marginBottom: 12 }}>
              {advisorError}
            </div>
          )}

          {advisor?.summary && (
            <div className="hint-banner" style={{ borderRadius: "var(--radius-sm)", marginBottom: 14 }}>
              <Sparkles size={15} style={{ color: "var(--accent)", flexShrink: 0 }} />
              <span>{advisor.summary}</span>
            </div>
          )}

          {advisor?.items?.length ? (
            <div className="insights-grid" style={{ gridTemplateColumns: "repeat(2, minmax(0, 1fr))" }}>
              {advisor.items.map((ins, i) => (
                <div key={i} className={`insight-card ${ins.kind}`}>
                  <div className="insight-title">{ins.title}</div>
                  <div className="insight-detail">{ins.detail}</div>
                </div>
              ))}
            </div>
          ) : advisor?.configured ? (
            <p className="card-sub">
              Click <strong>Analyze</strong> to review your current month spending and get practical suggestions.
            </p>
          ) : (
            <p className="card-sub">
              Supports Google Gemini, Groq, OpenRouter (including free models), OpenAI, or any OpenAI-compatible / local Ollama endpoint.
            </p>
          )}
        </div>

        <div className="card">
          <div className="card-header">
            <div>
              <div className="card-title">Monthly Budget Watch</div>
              <div className="card-sub">Current month spend vs. target budget</div>
            </div>
          </div>
          <div className="budget-list">
            {(summary?.budgets || []).slice(0, 6).map((b) => {
              const pct = b.pct ?? 0;
              const barColor =
                b.pct !== null && pct >= 100
                  ? "var(--red)"
                  : b.pct !== null && pct >= 80
                  ? "var(--amber)"
                  : "var(--accent)";
              return (
                <div key={b.category_id}>
                  <div className="budget-item-top">
                    <span className="budget-name">
                      <span className="dot" style={{ background: b.color }} />
                      {b.name}
                    </span>
                    <span style={{ color: "var(--text-muted)" }}>
                      <strong style={{ color: "var(--text)" }}>{fmtMoney(b.spent, currency)}</strong>
                      {b.budget > 0 ? ` / ${fmtMoney(b.budget, currency)}` : ""}
                    </span>
                  </div>
                  {b.budget > 0 && (
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${Math.min(100, pct)}%`, background: barColor }}
                      />
                    </div>
                  )}
                </div>
              );
            })}
            {!summary?.budgets?.length && (
              <p className="card-sub">No monthly expense activity yet.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
