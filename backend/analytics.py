import json
from datetime import date, timedelta
from typing import Any, Dict, List, Optional
import pandas as pd
import plotly.graph_objects as go


def _theme_tokens(theme: str = "dark") -> Dict[str, str]:
    if theme == "light":
        return {
            "paper": "rgba(0,0,0,0)",
            "plot": "rgba(0,0,0,0)",
            "text": "#0f172a",
            "muted": "#64748b",
            "grid": "rgba(148, 163, 184, 0.25)",
            "hover_bg": "#ffffff",
            "hover_border": "#e2e8f0",
        }
    return {
        "paper": "rgba(0,0,0,0)",
        "plot": "rgba(0,0,0,0)",
        "text": "#f1f5f9",
        "muted": "#94a3b8",
        "grid": "rgba(148, 163, 184, 0.14)",
        "hover_bg": "#1e293b",
        "hover_border": "#334155",
    }


def _apply_base_layout(fig: go.Figure, theme: str, height: int = 320, title: str = "") -> Dict[str, Any]:
    t = _theme_tokens(theme)
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color=t["text"]), x=0, xanchor="left") if title else None,
        paper_bgcolor=t["paper"],
        plot_bgcolor=t["plot"],
        font=dict(family="Inter, system-ui, -apple-system, sans-serif", color=t["muted"], size=12),
        height=height,
        margin=dict(l=48, r=18, t=36 if title else 18, b=42),
        hoverlabel=dict(bgcolor=t["hover_bg"], bordercolor=t["hover_border"], font=dict(color=t["text"], size=12)),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            font=dict(size=11, color=t["muted"]),
        ),
        xaxis=dict(gridcolor="rgba(0,0,0,0)", showline=False, tickfont=dict(color=t["muted"])),
        yaxis=dict(gridcolor=t["grid"], showline=False, zeroline=False, tickfont=dict(color=t["muted"])),
    )
    return json.loads(fig.to_json())


def load_transactions_df(conn, start_date: Optional[str] = None, end_date: Optional[str] = None) -> pd.DataFrame:
    query = """
        SELECT t.id, t.amount_cents, t.type, t.date, t.note, t.payment_method,
               c.id AS category_id, c.name AS category, c.color AS color, c.monthly_budget
        FROM transactions t
        JOIN categories c ON t.category_id = c.id
        WHERE 1=1
    """
    params: List[Any] = []
    if start_date:
        query += " AND t.date >= ?"
        params.append(start_date)
    if end_date:
        query += " AND t.date <= ?"
        params.append(end_date)
    query += " ORDER BY t.date ASC"

    df = pd.read_sql_query(query, conn, params=params)
    if df.empty:
        return df
    df["amount"] = df["amount_cents"] / 100.0
    df["budget"] = df["monthly_budget"] / 100.0
    df["date"] = pd.to_datetime(df["date"])
    return df


def resolve_date_range(period: str, start_date: Optional[str], end_date: Optional[str]):
    today = date.today()
    if start_date and end_date:
        return start_date, end_date
    if period == "daily":
        return (today - timedelta(days=29)).isoformat(), today.isoformat()
    if period == "weekly":
        return (today - timedelta(days=83)).isoformat(), today.isoformat()
    return (today - timedelta(days=180)).isoformat(), today.isoformat()


def _bucket_column(series: pd.Series, period: str) -> pd.Series:
    if period == "daily":
        return series.dt.strftime("%Y-%m-%d")
    if period == "weekly":
        # ISO week start (Monday)
        week_start = series - pd.to_timedelta(series.dt.weekday, unit="D")
        return week_start.dt.strftime("%b %d")
    return series.dt.strftime("%Y-%m")


def _bucket_sort_key(series: pd.Series, period: str) -> pd.Series:
    if period == "daily":
        return series.dt.normalize()
    if period == "weekly":
        return (series - pd.to_timedelta(series.dt.weekday, unit="D")).dt.normalize()
    return series.dt.to_period("M").dt.to_timestamp()


def _empty_chart(message: str, theme: str, height: int = 320) -> Dict[str, Any]:
    t = _theme_tokens(theme)
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=14, color=t["muted"]),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _apply_base_layout(fig, theme, height=height)


def build_spending_chart(
    conn,
    period: str = "daily",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    currency: str = "₹",
    theme: str = "dark",
) -> Dict[str, Any]:
    s, e = resolve_date_range(period, start_date, end_date)
    df = load_transactions_df(conn, s, e)
    if df.empty:
        return _empty_chart("No expenses recorded in this timeframe yet.", theme)

    exp = df[df["type"] == "expense"].copy()
    if exp.empty:
        return _empty_chart("No expenses recorded in this timeframe yet.", theme)

    exp["bucket_dt"] = _bucket_sort_key(exp["date"], period)
    exp["bucket"] = _bucket_column(exp["date"], period)

    # Complete ordered timeline
    grouped = (
        exp.groupby(["bucket_dt", "bucket", "category", "color"], as_index=False)["amount"]
        .sum()
        .sort_values("bucket_dt")
    )
    buckets_df = grouped[["bucket_dt", "bucket"]].drop_duplicates().sort_values("bucket_dt")
    ordered_labels = buckets_df["bucket"].tolist()

    # Totals for rolling average
    totals = (
        grouped.groupby(["bucket_dt", "bucket"], as_index=False)["amount"]
        .sum()
        .sort_values("bucket_dt")
    )
    win = 7 if period == "daily" else (3 if period == "weekly" else 2)
    totals["rolling"] = totals["amount"].rolling(window=win, min_periods=1).mean()

    fig = go.Figure()
    top_cats = (
        grouped.groupby("category")["amount"].sum().sort_values(ascending=False).index.tolist()
    )
    color_map = grouped.drop_duplicates("category").set_index("category")["color"].to_dict()

    for cat in top_cats:
        sub = grouped[grouped["category"] == cat].set_index("bucket")["amount"]
        y_vals = [float(sub.get(lbl, 0.0)) for lbl in ordered_labels]
        fig.add_trace(
            go.Bar(
                name=cat,
                x=ordered_labels,
                y=y_vals,
                marker=dict(color=color_map.get(cat, "#6366f1"), line=dict(width=0)),
                hovertemplate=f"<b>{cat}</b><br>%{{x}}: {currency}%{{y:,.0f}}<extra></extra>",
            )
        )

    # Rolling average trend line
    fig.add_trace(
        go.Scatter(
            name=f"{win}-period avg",
            x=totals["bucket"].tolist(),
            y=totals["rolling"].tolist(),
            mode="lines+markers",
            line=dict(color="#f8fafc" if theme == "dark" else "#0f172a", width=2, dash="dot"),
            marker=dict(size=4),
            hovertemplate=f"<b>Avg</b><br>%{{x}}: {currency}%{{y:,.0f}}<extra></extra>",
        )
    )

    fig.update_layout(barmode="stack", bargap=0.28)
    result = _apply_base_layout(fig, theme, height=340)
    result["layout"]["yaxis"]["tickprefix"] = currency
    return result


def build_category_chart(
    conn,
    period: str = "monthly",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    currency: str = "₹",
    theme: str = "dark",
) -> Dict[str, Any]:
    s, e = resolve_date_range(period, start_date, end_date)
    df = load_transactions_df(conn, s, e)
    if df.empty:
        return _empty_chart("Add expenses to see category breakdown.", theme, height=320)

    exp = df[df["type"] == "expense"]
    if exp.empty:
        return _empty_chart("Add expenses to see category breakdown.", theme, height=320)

    cat_sum = (
        exp.groupby(["category", "color"], as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
    )
    t = _theme_tokens(theme)

    fig = go.Figure(
        data=[
            go.Pie(
                labels=cat_sum["category"].tolist(),
                values=cat_sum["amount"].tolist(),
                hole=0.62,
                marker=dict(colors=cat_sum["color"].tolist(), line=dict(color=t["hover_bg"], width=2)),
                textinfo="percent",
                textposition="inside",
                textfont=dict(color="#ffffff", size=11),
                hovertemplate=f"<b>%{{label}}</b><br>{currency}%{{value:,.0f}} (%{{percent}})<extra></extra>",
                sort=False,
            )
        ]
    )
    total_spend = cat_sum["amount"].sum()
    fig.add_annotation(
        text=f"<b>{currency}{total_spend:,.0f}</b><br><span style='font-size:11px;color:{t['muted']}'>Total</span>",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=16, color=t["text"]),
    )
    result = _apply_base_layout(fig, theme, height=320)
    result["layout"]["legend"] = dict(
        orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5, font=dict(size=11, color=t["muted"])
    )
    result["layout"]["margin"] = dict(l=12, r=12, t=12, b=64)
    return result


def build_heatmap_chart(
    conn,
    days: int = 84,
    currency: str = "₹",
    theme: str = "dark",
) -> Dict[str, Any]:
    today = date.today()
    start = today - timedelta(days=days - 1)
    # Align start to Monday so rows are always Mon..Sun
    start = start - timedelta(days=start.weekday())
    df = load_transactions_df(conn, start.isoformat(), today.isoformat())

    daily_map: Dict[date, float] = {}
    if not df.empty:
        exp = df[df["type"] == "expense"]
        if not exp.empty:
            grp = exp.groupby(exp["date"].dt.date)["amount"].sum()
            daily_map = {k: float(v) for k, v in grp.items()}

    # Build grid: 7 rows (Mon=0 top ... Sun=6 bottom), N week columns
    total_days = (today - start).days + 1
    num_weeks = (total_days + 6) // 7
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    z = [[None for _ in range(num_weeks)] for _ in range(7)]
    text = [["" for _ in range(num_weeks)] for _ in range(7)]
    x_labels = []

    for w in range(num_weeks):
        week_start = start + timedelta(days=w * 7)
        x_labels.append(week_start.strftime("%b %d"))
        for r in range(7):
            d = week_start + timedelta(days=r)
            if d > today:
                continue
            val = daily_map.get(d, 0.0)
            z[r][w] = val
            text[r][w] = f"{d.strftime('%a, %b %d, %Y')}<br>Spent: {currency}{val:,.0f}"

    t = _theme_tokens(theme)
    colorscale = (
        [
            [0.0, "#1e293b"],
            [0.05, "#1e3a5f"],
            [0.3, "#0d9488"],
            [0.65, "#f59e0b"],
            [1.0, "#ef4444"],
        ]
        if theme == "dark"
        else [
            [0.0, "#f1f5f9"],
            [0.05, "#ccfbf1"],
            [0.35, "#2dd4bf"],
            [0.7, "#f59e0b"],
            [1.0, "#dc2626"],
        ]
    )

    fig = go.Figure(
        data=go.Heatmap(
            z=z,
            x=x_labels,
            y=day_names,
            text=text,
            hovertemplate="%{text}<extra></extra>",
            colorscale=colorscale,
            xgap=4,
            ygap=4,
            showscale=True,
            colorbar=dict(
                thickness=10,
                len=0.85,
                tickprefix=currency,
                tickfont=dict(size=10, color=t["muted"]),
            ),
        )
    )
    fig.update_yaxes(autorange="reversed")
    result = _apply_base_layout(fig, theme, height=270)
    result["layout"]["margin"] = dict(l=44, r=16, t=12, b=36)
    result["layout"]["yaxis"]["gridcolor"] = "rgba(0,0,0,0)"
    return result


def build_cashflow_chart(
    conn,
    period: str = "monthly",
    currency: str = "₹",
    theme: str = "dark",
) -> Dict[str, Any]:
    s, e = resolve_date_range(period, None, None)
    df = load_transactions_df(conn, s, e)
    if df.empty:
        return _empty_chart("Add income and expenses to view cashflow.", theme, height=290)

    df["bucket_dt"] = _bucket_sort_key(df["date"], period)
    df["bucket"] = _bucket_column(df["date"], period)

    piv = (
        df.groupby(["bucket_dt", "bucket", "type"], as_index=False)["amount"]
        .sum()
        .pivot(index=["bucket_dt", "bucket"], columns="type", values="amount")
        .fillna(0.0)
        .reset_index()
        .sort_values("bucket_dt")
    )
    for col in ("income", "expense", "savings"):
        if col not in piv.columns:
            piv[col] = 0.0
    piv["net"] = piv["income"] - piv["expense"]

    labels = piv["bucket"].tolist()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Income",
            x=labels,
            y=piv["income"].tolist(),
            marker_color="#10b981",
            hovertemplate=f"<b>Income</b><br>%{{x}}: {currency}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Expenses",
            x=labels,
            y=piv["expense"].tolist(),
            marker_color="#f43f5e",
            hovertemplate=f"<b>Expenses</b><br>%{{x}}: {currency}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            name="Net",
            x=labels,
            y=piv["net"].tolist(),
            mode="lines+markers",
            line=dict(color="#6366f1", width=2.5),
            marker=dict(size=6),
            hovertemplate=f"<b>Net</b><br>%{{x}}: {currency}%{{y:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(barmode="group", bargap=0.25)
    result = _apply_base_layout(fig, theme, height=290)
    result["layout"]["yaxis"]["tickprefix"] = currency
    return result


def build_goals_chart(conn, currency: str = "₹", theme: str = "dark") -> Dict[str, Any]:
    rows = conn.execute("SELECT * FROM goals ORDER BY target_date ASC").fetchall()
    if not rows:
        return _empty_chart("Create a financial goal to visualize your progress.", theme, height=260)

    names = [r["name"] for r in rows]
    saved = [r["current_cents"] / 100.0 for r in rows]
    remaining = [max(0.0, (r["target_cents"] - r["current_cents"]) / 100.0) for r in rows]
    colors = [r["color"] for r in rows]
    t = _theme_tokens(theme)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Saved",
            y=names,
            x=saved,
            orientation="h",
            marker=dict(color=colors),
            hovertemplate=f"<b>%{{y}}</b><br>Saved: {currency}%{{x:,.0f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Remaining",
            y=names,
            x=remaining,
            orientation="h",
            marker=dict(color="rgba(148,163,184,0.22)" if theme == "dark" else "rgba(148,163,184,0.32)"),
            hovertemplate=f"<b>%{{y}}</b><br>Remaining: {currency}%{{x:,.0f}}<extra></extra>",
        )
    )
    fig.update_layout(barmode="stack", bargap=0.38)
    result = _apply_base_layout(fig, theme, height=max(220, len(rows) * 62 + 80))
    result["layout"]["xaxis"]["tickprefix"] = currency
    result["layout"]["xaxis"]["gridcolor"] = t["grid"]
    result["layout"]["yaxis"]["gridcolor"] = "rgba(0,0,0,0)"
    result["layout"]["yaxis"]["autorange"] = "reversed"
    result["layout"]["margin"] = dict(l=120, r=24, t=28, b=40)
    return result


def compute_summary_and_insights(conn, period: str = "monthly", currency: str = "₹") -> Dict[str, Any]:
    today = date.today()
    month_start = today.replace(day=1)
    prev_month_end = month_start - timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)

    if period == "daily":
        cur_start = today
        cur_label = "Today"
        prev_start = prev_end = today - timedelta(days=1)
        prev_label = "Yesterday"
    elif period == "weekly":
        cur_start = today - timedelta(days=today.weekday())
        cur_label = "This Week"
        prev_start = cur_start - timedelta(days=7)
        prev_end = cur_start - timedelta(days=1)
        prev_label = "Last Week"
    else:
        cur_start = month_start
        cur_label = "This Month"
        prev_start = prev_month_start
        prev_end = prev_month_end
        prev_label = "Last Month"

    df_all = load_transactions_df(conn, (today - timedelta(days=95)).isoformat(), today.isoformat())

    cur_exp = cur_inc = cur_sav = prev_exp = 0.0
    if not df_all.empty:
        d_only = df_all["date"].dt.date
        cur_df = df_all[d_only >= cur_start]
        prev_df = df_all[(d_only >= prev_start) & (d_only <= prev_end)]

        cur_exp = float(cur_df[cur_df["type"] == "expense"]["amount"].sum())
        cur_inc = float(cur_df[cur_df["type"] == "income"]["amount"].sum())
        cur_sav = float(cur_df[cur_df["type"] == "savings"]["amount"].sum())
        prev_exp = float(prev_df[prev_df["type"] == "expense"]["amount"].sum())

    delta_pct = ((cur_exp - prev_exp) / prev_exp * 100.0) if prev_exp > 0 else None
    savings_rate = ((cur_inc - cur_exp) / cur_inc * 100.0) if cur_inc > 0 else None

    # Budget utilization for current month
    cats = conn.execute("SELECT * FROM categories WHERE type = 'expense' ORDER BY name").fetchall()
    month_cat_spend: Dict[int, float] = {}
    if not df_all.empty:
        mdf = df_all[(df_all["date"].dt.date >= month_start) & (df_all["type"] == "expense")]
        if not mdf.empty:
            grp = mdf.groupby("category_id")["amount"].sum()
            month_cat_spend = {int(k): float(v) for k, v in grp.items()}

    budgets = []
    for c in cats:
        b = c["monthly_budget"] / 100.0
        s = month_cat_spend.get(c["id"], 0.0)
        if b > 0 or s > 0:
            pct = (s / b * 100.0) if b > 0 else None
            budgets.append(
                {
                    "category_id": c["id"],
                    "name": c["name"],
                    "color": c["color"],
                    "spent": round(s, 2),
                    "budget": round(b, 2),
                    "pct": round(pct, 1) if pct is not None else None,
                }
            )
    budgets.sort(key=lambda x: (x["pct"] if x["pct"] is not None else -1, x["spent"]), reverse=True)

    # Smart Python insights
    insights: List[Dict[str, str]] = []

    # 1. Pace / projection for the month
    days_elapsed = max(1, today.day)
    if today.month == 12:
        days_in_month = 31
    else:
        days_in_month = (date(today.year, today.month + 1, 1) - timedelta(days=1)).day

    month_exp = 0.0
    if not df_all.empty:
        mdf_exp = df_all[(df_all["date"].dt.date >= month_start) & (df_all["type"] == "expense")]
        month_exp = float(mdf_exp["amount"].sum())

        if not mdf_exp.empty:
            projected = (month_exp / days_elapsed) * days_in_month
            insights.append(
                {
                    "kind": "info",
                    "title": "Projected Month-End Spend",
                    "detail": f"At your current pace ({currency}{month_exp/days_elapsed:,.0f}/day), this month is on track for {currency}{projected:,.0f}.",
                }
            )

            # Top category
            top_cat = mdf_exp.groupby("category")["amount"].sum().sort_values(ascending=False)
            top_name = top_cat.index[0]
            top_amt = float(top_cat.iloc[0])
            share = top_amt / month_exp * 100.0 if month_exp > 0 else 0
            insights.append(
                {
                    "kind": "neutral",
                    "title": f"Top Category: {top_name}",
                    "detail": f"{top_name} accounts for {share:.0f}% ({currency}{top_amt:,.0f}) of your spending this month.",
                }
            )

            # Largest single expense
            big = mdf_exp.loc[mdf_exp["amount"].idxmax()]
            note_txt = f" ({big['note']})" if big["note"] else ""
            insights.append(
                {
                    "kind": "neutral",
                    "title": "Biggest Expense This Month",
                    "detail": f"{currency}{big['amount']:,.0f} on {big['category']}{note_txt} on {big['date'].strftime('%b %d')}.",
                }
            )

        # Weekend vs weekday spending pattern (last 60 days)
        recent_exp = df_all[(df_all["date"].dt.date >= today - timedelta(days=60)) & (df_all["type"] == "expense")].copy()
        if len(recent_exp) >= 10:
            daily_totals = recent_exp.groupby(recent_exp["date"].dt.date)["amount"].sum().reset_index()
            daily_totals["is_weekend"] = pd.to_datetime(daily_totals["date"]).dt.weekday >= 5
            wkend = daily_totals[daily_totals["is_weekend"]]["amount"].mean()
            wkday = daily_totals[~daily_totals["is_weekend"]]["amount"].mean()
            if pd.notna(wkend) and pd.notna(wkday) and wkday > 0:
                diff = (wkend - wkday) / wkday * 100.0
                if abs(diff) >= 15:
                    direction = "more" if diff > 0 else "less"
                    insights.append(
                        {
                            "kind": "warning" if diff > 25 else "positive",
                            "title": "Weekend Spending Pattern",
                            "detail": f"You spend {abs(diff):.0f}% {direction} on weekends ({currency}{wkend:,.0f}/day) vs weekdays ({currency}{wkday:,.0f}/day).",
                        }
                    )

    # Budget warnings
    for b in budgets:
        if b["pct"] is not None and b["pct"] >= 85:
            status = "Over budget" if b["pct"] >= 100 else "Near budget limit"
            insights.append(
                {
                    "kind": "warning",
                    "title": f"{status}: {b['name']}",
                    "detail": f"You've used {b['pct']:.0f}% ({currency}{b['spent']:,.0f} of {currency}{b['budget']:,.0f}) this month.",
                }
            )

    # Period delta insight
    if delta_pct is not None:
        direction = "higher" if delta_pct > 0 else "lower"
        insights.insert(
            0,
            {
                "kind": "warning" if delta_pct > 15 else "positive",
                "title": f"{cur_label} vs {prev_label}",
                "detail": f"Spending is {abs(delta_pct):.1f}% {direction} than {prev_label.lower()} ({currency}{cur_exp:,.0f} vs {currency}{prev_exp:,.0f}).",
            },
        )

    # Goals summary
    goals = conn.execute("SELECT * FROM goals ORDER BY target_date ASC").fetchall()
    goals_total_saved = sum(g["current_cents"] for g in goals) / 100.0
    goals_total_target = sum(g["target_cents"] for g in goals) / 100.0

    # Recommended visualization callout based on data density
    tx_count = int(len(df_all)) if not df_all.empty else 0
    if tx_count < 15:
        chart_hint = "Showing focused daily totals while your history grows. Add more days to unlock trend insights."
    elif period == "daily":
        chart_hint = "Stacked daily bars + 7-day rolling average highlight short-term spending spikes."
    elif period == "weekly":
        chart_hint = "Weekly buckets + 3-week moving average smooth out day-to-day noise."
    else:
        chart_hint = "Monthly comparison reveals category drift and seasonal spending shifts."

    return {
        "period": period,
        "period_label": cur_label,
        "compare_label": prev_label,
        "metrics": {
            "expenses": round(cur_exp, 2),
            "income": round(cur_inc, 2),
            "savings": round(cur_sav, 2),
            "net": round(cur_inc - cur_exp, 2),
            "prev_expenses": round(prev_exp, 2),
            "expense_delta_pct": round(delta_pct, 1) if delta_pct is not None else None,
            "savings_rate_pct": round(savings_rate, 1) if savings_rate is not None else None,
            "goals_saved": round(goals_total_saved, 2),
            "goals_target": round(goals_total_target, 2),
            "month_expenses": round(month_exp, 2),
            "days_elapsed": days_elapsed,
            "days_in_month": days_in_month,
        },
        "budgets": budgets,
        "insights": insights[:6],
        "chart_hint": chart_hint,
        "transaction_count": tx_count,
    }
