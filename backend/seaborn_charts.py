import io
from datetime import date, timedelta
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch
from PIL import Image
import numpy as np
import pandas as pd
import seaborn as sns

from analytics import (
    load_transactions_df,
    resolve_date_range,
    _bucket_column,
    _bucket_sort_key,
)

# Cute curated pastel palette for baby-pink aesthetic
PASTEL_PALETTE = [
    "#ec6fa5",  # Baby berry pink
    "#c49be8",  # Soft lavender
    "#f7a58d",  # Peach blossom
    "#72c8ae",  # Mint sage
    "#8cbdf2",  # Pastel sky
    "#f5ca7d",  # Buttercream
    "#e58fb8",  # Dusty rose
    "#9ed5c5",  # Seafoam
    "#f4978e",  # Coral blush
    "#b8a9e6",  # Periwinkle
]


def _tokens(theme: str = "light") -> Dict[str, str]:
    if theme == "dark":
        # Cozy Dusty Rose dark mode
        return {
            "bg": "#241720",
            "surface": "#2e1d28",
            "text": "#fce7f0",
            "muted": "#c99eb1",
            "grid": "#4b3041",
            "empty_fill": "#3a2533",
            "empty_edge": "#664057",
            "accent": "#f48fb8",
            "accent_soft": "#f48fb8",
            "income": "#7dd3b5",
            "expense": "#f47fb0",
            "net": "#d0b3f5",
            "track": "#452d3c",
        }
    # Default Cute Baby Pink light mode
    return {
        "bg": "#fff7fa",
        "surface": "#ffffff",
        "text": "#592b41",
        "muted": "#9c6b82",
        "grid": "#f6dbe7",
        "empty_fill": "#fff0f6",
        "empty_edge": "#f3c1d6",
        "accent": "#e85d99",
        "accent_soft": "#f9a8c9",
        "income": "#5ebfa0",
        "expense": "#eb6fa5",
        "net": "#9d7ed6",
        "track": "#f9e3ed",
    }


def _setup_style(theme: str) -> Dict[str, str]:
    t = _tokens(theme)
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Quicksand", "Nunito", "Segoe UI", "DejaVu Sans"],
            "axes.edgecolor": t["grid"],
            "axes.linewidth": 0.8,
            "axes.facecolor": t["surface"],
            "figure.facecolor": t["surface"],
            "axes.labelcolor": t["muted"],
            "xtick.color": t["muted"],
            "ytick.color": t["muted"],
            "grid.color": t["grid"],
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "grid.alpha": 0.85,
            "text.color": t["text"],
            "legend.frameon": False,
        }
    )
    return t


def _fig_to_png_bytes(fig: plt.Figure, bg: str) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight", pad_inches=0.22, facecolor=bg)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def png_to_jpg_bytes(png_bytes: bytes, theme: str = "light") -> bytes:
    t = _tokens(theme)
    img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    bg = Image.new("RGBA", img.size, t["surface"])
    composed = Image.alpha_composite(bg, img).convert("RGB")
    out = io.BytesIO()
    composed.save(out, format="JPEG", quality=95, subsampling=0)
    out.seek(0)
    return out.getvalue()


def _empty_png(title: str, subtitle: str, theme: str, figsize=(7.2, 3.6)) -> bytes:
    t = _setup_style(theme)
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5)
    ax.axis("off")

    pill = FancyBboxPatch(
        (1.0, 1.05),
        8.0,
        2.9,
        boxstyle="round,pad=0.25,rounding_size=0.55",
        facecolor=t["empty_fill"],
        edgecolor=t["empty_edge"],
        linewidth=1.5,
        linestyle="--",
    )
    ax.add_patch(pill)

    # Decorative soft pastel dots
    for x, y, r, c in [
        (2.1, 3.15, 0.16, t["accent_soft"]),
        (2.55, 3.35, 0.10, "#c49be8"),
        (7.85, 1.75, 0.14, "#72c8ae"),
        (7.45, 1.52, 0.09, t["accent_soft"]),
    ]:
        circle = plt.Circle((x, y), r, color=c, alpha=0.65)
        ax.add_patch(circle)

    ax.text(5.0, 2.75, title, ha="center", va="center", fontsize=13.5, fontweight="bold", color=t["text"])
    ax.text(5.0, 2.08, subtitle, ha="center", va="center", fontsize=9.8, color=t["muted"])

    return _fig_to_png_bytes(fig, t["surface"])


def _fmt_k(val: float, currency: str) -> str:
    if abs(val) >= 100000:
        return f"{currency}{val/100000:.1f}L" if currency == "₹" else f"{currency}{val/1000:.0f}k"
    if abs(val) >= 1000:
        return f"{currency}{val/1000:.1f}k"
    return f"{currency}{val:,.0f}"


def render_spending_png(
    conn,
    period: str = "daily",
    currency: str = "₹",
    theme: str = "light",
) -> bytes:
    s, e = resolve_date_range(period, None, None)
    df = load_transactions_df(conn, s, e)
    if df.empty or df[df["type"] == "expense"].empty:
        return _empty_png(
            f"No {period} expenses yet",
            "Click '+ Add Entry' to start tracking your spending.",
            theme,
            figsize=(7.6, 3.9),
        )

    t = _setup_style(theme)
    exp = df[df["type"] == "expense"].copy()
    exp["bucket_dt"] = _bucket_sort_key(exp["date"], period)
    exp["bucket"] = _bucket_column(exp["date"], period)

    totals = (
        exp.groupby(["bucket_dt", "bucket"], as_index=False)["amount"]
        .sum()
        .sort_values("bucket_dt")
    )
    top_cats = exp.groupby("category")["amount"].sum().sort_values(ascending=False).index.tolist()
    pivot = (
        exp.groupby(["bucket_dt", "bucket", "category"], as_index=False)["amount"]
        .sum()
        .pivot(index=["bucket_dt", "bucket"], columns="category", values="amount")
        .fillna(0.0)
        .reset_index()
        .sort_values("bucket_dt")
    )

    labels = pivot["bucket"].tolist()
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(7.8, 3.95))

    bottom = np.zeros(len(labels))
    for i, cat in enumerate(top_cats[:6]):
        vals = pivot[cat].to_numpy(dtype=float) if cat in pivot.columns else np.zeros(len(labels))
        color = PASTEL_PALETTE[i % len(PASTEL_PALETTE)]
        ax.bar(
            x,
            vals,
            bottom=bottom,
            color=color,
            width=0.62,
            edgecolor=t["surface"],
            linewidth=0.8,
            label=cat,
            zorder=3,
        )
        bottom += vals

    # Rolling average smooth line
    win = 7 if period == "daily" else (3 if period == "weekly" else 2)
    rolling = totals["amount"].rolling(window=win, min_periods=1).mean().to_numpy(dtype=float)
    ax.plot(
        x,
        rolling,
        color=t["text"],
        linewidth=2.2,
        linestyle="-",
        marker="o",
        markersize=5,
        markerfacecolor=t["surface"],
        markeredgecolor=t["accent"],
        markeredgewidth=1.8,
        label=f"{win}-period avg",
        zorder=5,
    )

    # Label peaks nicely when bars aren't too crowded
    if len(labels) <= 14:
        ymax = max(bottom.max(), 1)
        for xi, val in zip(x, bottom):
            if val > 0:
                ax.text(xi, val + ymax * 0.025, _fmt_k(val, currency), ha="center", va="bottom", fontsize=7.8, fontweight="bold", color=t["text"])

    ax.set_xticks(x)
    if len(labels) > 12:
        step = max(1, len(labels) // 8)
        ax.set_xticklabels([lbl if i % step == 0 else "" for i, lbl in enumerate(labels)], rotation=25, ha="right", fontsize=8.5)
    else:
        ax.set_xticklabels(labels, rotation=20 if len(labels) > 6 else 0, ha="right" if len(labels) > 6 else "center", fontsize=8.8)

    ax.yaxis.set_major_formatter(lambda v, _: _fmt_k(v, currency))
    ax.xaxis.grid(False)
    ax.set_ylim(0, max(bottom.max(), 1) * 1.18)
    sns.despine(ax=ax, left=True, bottom=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=min(4, len(top_cats[:6]) + 1), fontsize=8.2)
    return _fig_to_png_bytes(fig, t["surface"])


def render_category_png(
    conn,
    period: str = "monthly",
    currency: str = "₹",
    theme: str = "light",
) -> bytes:
    s, e = resolve_date_range(period, None, None)
    df = load_transactions_df(conn, s, e)
    if df.empty or df[df["type"] == "expense"].empty:
        return _empty_png(
            "No categories yet",
            "Your spending split will appear here as a pastel donut.",
            theme,
            figsize=(5.0, 3.9),
        )

    t = _setup_style(theme)
    exp = df[df["type"] == "expense"]
    cat_sum = (
        exp.groupby("category", as_index=False)["amount"]
        .sum()
        .sort_values("amount", ascending=False)
        .head(7)
    )
    vals = cat_sum["amount"].to_numpy(dtype=float)
    labels = cat_sum["category"].tolist()
    total = vals.sum()
    colors = [PASTEL_PALETTE[i % len(PASTEL_PALETTE)] for i in range(len(labels))]

    fig, ax = plt.subplots(figsize=(5.1, 3.95))
    wedges, _, autotexts = ax.pie(
        vals,
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops=dict(width=0.40, edgecolor=t["surface"], linewidth=2.5),
        autopct=lambda pct: f"{pct:.0f}%" if pct >= 6 else "",
        pctdistance=0.80,
    )
    for at in autotexts:
        at.set_color("#ffffff")
        at.set_fontsize(8.5)
        at.set_fontweight("bold")

    # Center total callout
    ax.text(0, 0.08, _fmt_k(total, currency), ha="center", va="center", fontsize=15.5, fontweight="bold", color=t["text"])
    ax.text(0, -0.14, "total spent", ha="center", va="center", fontsize=8.5, color=t["muted"])

    legend_labels = [f"{lbl}  ·  {_fmt_k(v, currency)}" for lbl, v in zip(labels, vals)]
    ax.legend(
        wedges,
        legend_labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.02),
        ncol=2,
        fontsize=8.2,
        handlelength=1.1,
        handleheight=0.9,
    )
    ax.set_aspect("equal")
    return _fig_to_png_bytes(fig, t["surface"])


def render_heatmap_png(
    conn,
    days: int = 84,
    currency: str = "₹",
    theme: str = "light",
) -> bytes:
    today = date.today()
    start = today - timedelta(days=days - 1)
    start = start - timedelta(days=start.weekday())
    df = load_transactions_df(conn, start.isoformat(), today.isoformat())

    daily_map: Dict[date, float] = {}
    if not df.empty:
        exp = df[df["type"] == "expense"]
        if not exp.empty:
            grp = exp.groupby(exp["date"].dt.date)["amount"].sum()
            daily_map = {k: float(v) for k, v in grp.items()}

    if not daily_map:
        return _empty_png(
            "Spending heatmap is waiting",
            "Log a few days of expenses to reveal your daily rhythm.",
            theme,
            figsize=(6.4, 3.2),
        )

    t = _setup_style(theme)
    total_days = (today - start).days + 1
    num_weeks = (total_days + 6) // 7
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    mat = np.full((7, num_weeks), np.nan)
    x_labels = []
    for w in range(num_weeks):
        wstart = start + timedelta(days=w * 7)
        x_labels.append(wstart.strftime("%b %d") if w % 2 == 0 else "")
        for r in range(7):
            d = wstart + timedelta(days=r)
            if d <= today:
                mat[r, w] = daily_map.get(d, 0.0)

    cmap_colors = (
        ["#36212f", "#5e334d", "#a64c78", "#ec6fa5", "#ffb6d5"]
        if theme == "dark"
        else ["#fff0f6", "#ffd6e7", "#faa6ca", "#eb6fa5", "#b8326a"]
    )
    pink_cmap = LinearSegmentedColormap.from_list("babypink", cmap_colors)

    fig, ax = plt.subplots(figsize=(6.5, 3.35))
    hm = sns.heatmap(
        mat,
        ax=ax,
        cmap=pink_cmap,
        linewidths=2.8,
        linecolor=t["surface"],
        square=False,
        xticklabels=x_labels,
        yticklabels=day_names,
        cbar_kws={"shrink": 0.85, "pad": 0.03},
    )
    cbar = hm.collections[0].colorbar
    cbar.ax.yaxis.set_major_formatter(lambda v, _: _fmt_k(v, currency))
    cbar.ax.tick_params(labelsize=7.8, colors=t["muted"], length=0)
    cbar.outline.set_visible(False)

    ax.tick_params(axis="x", rotation=0, labelsize=8.2, length=0)
    ax.tick_params(axis="y", rotation=0, labelsize=8.4, length=0)
    return _fig_to_png_bytes(fig, t["surface"])


def render_cashflow_png(
    conn,
    period: str = "monthly",
    currency: str = "₹",
    theme: str = "light",
) -> bytes:
    s, e = resolve_date_range(period, None, None)
    df = load_transactions_df(conn, s, e)
    if df.empty:
        return _empty_png(
            "No cashflow data yet",
            "Add both income and expenses to compare them side by side.",
            theme,
            figsize=(6.4, 3.3),
        )

    t = _setup_style(theme)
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
    for col in ("income", "expense"):
        if col not in piv.columns:
            piv[col] = 0.0
    piv["net"] = piv["income"] - piv["expense"]

    labels = piv["bucket"].tolist()
    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(6.5, 3.35))
    ax.bar(x - width / 2, piv["income"], width, color=t["income"], label="Income", edgecolor=t["surface"], linewidth=0.8, zorder=3)
    ax.bar(x + width / 2, piv["expense"], width, color=t["expense"], label="Expenses", edgecolor=t["surface"], linewidth=0.8, zorder=3)
    ax.plot(
        x,
        piv["net"],
        color=t["net"],
        linewidth=2.3,
        marker="o",
        markersize=5.5,
        markerfacecolor=t["surface"],
        markeredgecolor=t["net"],
        markeredgewidth=2,
        label="Net",
        zorder=5,
    )
    ax.axhline(0, color=t["muted"], linewidth=0.8, alpha=0.4)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20 if len(labels) > 6 else 0, ha="right" if len(labels) > 6 else "center", fontsize=8.4)
    ax.yaxis.set_major_formatter(lambda v, _: _fmt_k(v, currency))
    ax.xaxis.grid(False)
    sns.despine(ax=ax, left=True, bottom=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.15), ncol=3, fontsize=8.6)
    return _fig_to_png_bytes(fig, t["surface"])


def render_goals_png(conn, currency: str = "₹", theme: str = "light") -> bytes:
    rows = conn.execute("SELECT * FROM goals ORDER BY target_date ASC").fetchall()
    if not rows:
        return _empty_png(
            "No financial goals yet",
            "Create your first savings goal to track your progress.",
            theme,
            figsize=(7.8, 2.9),
        )

    t = _setup_style(theme)
    names = [r["name"] for r in rows]
    saved = np.array([r["current_cents"] / 100.0 for r in rows])
    target = np.array([r["target_cents"] / 100.0 for r in rows])
    pcts = np.where(target > 0, np.minimum(100.0, saved / target * 100.0), 0.0)
    colors = [PASTEL_PALETTE[i % len(PASTEL_PALETTE)] for i in range(len(rows))]

    fig_h = max(2.6, len(rows) * 0.85 + 1.0)
    fig, ax = plt.subplots(figsize=(7.8, fig_h))
    y = np.arange(len(names))

    # Background tracks
    ax.barh(y, target, color=t["track"], height=0.52, edgecolor="none", zorder=2, label="Remaining")
    ax.barh(y, saved, color=colors, height=0.52, edgecolor="none", zorder=3, label="Saved")

    xmax = max(target.max(), 1.0)
    for yi, sv, tg, pct in zip(y, saved, target, pcts):
        ax.text(
            tg + xmax * 0.02,
            yi,
            f"{pct:.0f}%  ({_fmt_k(sv, currency)} / {_fmt_k(tg, currency)})",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
            color=t["text"],
        )

    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=9.5, fontweight="bold", color=t["text"])
    ax.invert_yaxis()
    ax.set_xlim(0, xmax * 1.38)
    ax.xaxis.set_major_formatter(lambda v, _: _fmt_k(v, currency))
    ax.yaxis.grid(False)
    sns.despine(ax=ax, left=True, bottom=True)
    ax.tick_params(axis="both", length=0)
    return _fig_to_png_bytes(fig, t["surface"])
