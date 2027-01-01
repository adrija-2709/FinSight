import hashlib
import json
import urllib.error
import urllib.request
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from analytics import load_transactions_df

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-2.5-flash",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": "meta-llama/llama-3.3-70b-instruct:free",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
    },
    "custom": {
        "label": "Custom (OpenAI-compatible / Ollama)",
        "base_url": "http://localhost:11434/v1",
        "default_model": "llama3.2",
    },
}


def build_monthly_context(conn, currency: str = "₹") -> Dict[str, Any]:
    today = date.today()
    month_start = today.replace(day=1)
    prev_month_end = month_start - timedelta(days=1)
    prev_month_start = prev_month_end.replace(day=1)
    days_in_month = (
        31
        if today.month == 12
        else (date(today.year, today.month + 1, 1) - timedelta(days=1)).day
    )
    days_elapsed = max(1, today.day)

    df = load_transactions_df(conn, prev_month_start.isoformat(), today.isoformat())

    cur_exp = cur_inc = cur_sav = prev_exp = 0.0
    cat_breakdown: List[Dict[str, Any]] = []
    recent_expenses: List[Dict[str, Any]] = []

    if not df.empty:
        d_only = df["date"].dt.date
        mdf = df[d_only >= month_start]
        pdf = df[(d_only >= prev_month_start) & (d_only <= prev_month_end)]

        cur_exp = float(mdf[mdf["type"] == "expense"]["amount"].sum())
        cur_inc = float(mdf[mdf["type"] == "income"]["amount"].sum())
        cur_sav = float(mdf[mdf["type"] == "savings"]["amount"].sum())
        prev_exp = float(pdf[pdf["type"] == "expense"]["amount"].sum())

        m_exp = mdf[mdf["type"] == "expense"]
        if not m_exp.empty:
            grp = m_exp.groupby("category")["amount"].sum().sort_values(ascending=False)
            cats_rows = {
                r["name"]: r["monthly_budget"] / 100.0
                for r in conn.execute("SELECT name, monthly_budget FROM categories").fetchall()
            }
            for cat, amt in grp.items():
                budget = cats_rows.get(cat, 0.0)
                cat_breakdown.append(
                    {
                        "category": str(cat),
                        "spent": round(float(amt), 2),
                        "monthly_budget": round(float(budget), 2),
                        "pct_of_budget": round(float(amt) / budget * 100, 1) if budget > 0 else None,
                    }
                )

            latest = m_exp.sort_values("date", ascending=False).head(8)
            for _, row in latest.iterrows():
                recent_expenses.append(
                    {
                        "date": row["date"].strftime("%Y-%m-%d"),
                        "category": str(row["category"]),
                        "amount": round(float(row["amount"]), 2),
                        "note": str(row["note"] or "")[:60],
                    }
                )

    goals = conn.execute("SELECT name, target_cents, current_cents, target_date FROM goals ORDER BY target_date ASC").fetchall()
    goals_list = [
        {
            "name": g["name"],
            "saved": round(g["current_cents"] / 100.0, 2),
            "target": round(g["target_cents"] / 100.0, 2),
            "target_date": g["target_date"],
        }
        for g in goals
    ]

    projected = round((cur_exp / days_elapsed) * days_in_month, 2) if cur_exp > 0 else 0.0

    return {
        "month": today.strftime("%B %Y"),
        "day_of_month": today.day,
        "days_in_month": days_in_month,
        "currency": currency,
        "total_expenses": round(cur_exp, 2),
        "total_income": round(cur_inc, 2),
        "total_savings": round(cur_sav, 2),
        "net_cashflow": round(cur_inc - cur_exp, 2),
        "previous_month_expenses": round(prev_exp, 2),
        "avg_daily_spend": round(cur_exp / days_elapsed, 2) if cur_exp > 0 else 0.0,
        "projected_month_end_spend": projected,
        "categories": cat_breakdown,
        "recent_expenses": recent_expenses,
        "financial_goals": goals_list,
    }


def context_signature(ctx: Dict[str, Any], provider: str, model: str) -> str:
    raw = json.dumps({"ctx": ctx, "provider": provider, "model": model}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _build_prompt(ctx: Dict[str, Any]) -> str:
    return (
        "You are a warm, practical personal finance advisor analyzing a user's current month activity.\n"
        "Respond ONLY with valid JSON (no markdown code fences, no extra prose) in this exact schema:\n"
        '{"summary": "one concise encouraging sentence summarizing their month so far", '
        '"items": [{"kind": "positive"|"warning"|"info", "title": "short 3-5 word title", '
        '"detail": "one specific actionable suggestion referencing exact amounts in their currency"}]}\n'
        "Provide 3 to 4 items covering pacing/projection, category/budget observations, and concrete saving tips for the rest of the month.\n"
        "User's aggregated current-month financial snapshot:\n"
        f"{json.dumps(ctx, ensure_ascii=False)}"
    )


def _extract_json_object(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
        if cleaned.endswith("```"):
            cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    try:
        data = json.loads(cleaned)
    except Exception:
        raise RuntimeError("Couldn't read the suggestions right now. Please try again.")
    if not isinstance(data, dict):
        raise RuntimeError("Couldn't read the suggestions right now. Please try again.")

    summary = str(data.get("summary") or "").strip()
    raw_items = data.get("items") or []
    items = []
    for it in raw_items[:5]:
        if not isinstance(it, dict):
            continue
        kind = str(it.get("kind") or "info").lower()
        if kind not in ("positive", "warning", "info"):
            kind = "info"
        title = str(it.get("title") or "").strip()
        detail = str(it.get("detail") or "").strip()
        if title and detail:
            items.append({"kind": kind, "title": title, "detail": detail})
    if not items and summary:
        items.append({"kind": "info", "title": "Monthly Snapshot", "detail": summary})
    return {"summary": summary, "items": items}


def _http_post_json(url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: int = 30) -> Dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError("Your API key wasn't accepted. Please check it in Settings.")
        if e.code == 429:
            raise RuntimeError("Usage limit reached. Please wait a moment and try again.")
        if e.code == 404:
            raise RuntimeError("Selected model wasn't found. Please check the model name in Settings.")
        raise RuntimeError("Couldn't generate advice right now. Please try again shortly.")
    except urllib.error.URLError:
        raise RuntimeError("Could not connect to the advisor service. Please try again.")


def call_llm(
    provider: str,
    api_key: str,
    model: str,
    base_url: str,
    ctx: Dict[str, Any],
) -> Dict[str, Any]:
    provider = (provider or "gemini").lower()
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["custom"])
    eff_model = (model or preset["default_model"]).strip()
    eff_base = (base_url or preset["base_url"]).strip().rstrip("/")
    prompt = _build_prompt(ctx)

    if provider == "gemini":
        if not api_key:
            raise RuntimeError("Missing API key for Google Gemini.")
        url = f"{eff_base}/models/{eff_model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "responseMimeType": "application/json",
            },
        }
        resp = _http_post_json(url, payload, {"Content-Type": "application/json"})
        try:
            text = resp["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError):
            raise RuntimeError("Couldn't generate advice right now. Please try again.")
        return _extract_json_object(text)

    # OpenAI-compatible (Groq, OpenRouter, OpenAI, Custom / Ollama)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    elif provider != "custom":
        raise RuntimeError(f"Missing API key for {preset['label']}.")

    url = f"{eff_base}/chat/completions"
    payload: Dict[str, Any] = {
        "model": eff_model,
        "messages": [
            {"role": "system", "content": "You output concise, valid JSON financial advice only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
    }
    resp = _http_post_json(url, payload, headers)
    try:
        text = resp["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        raise RuntimeError("Couldn't generate advice right now. Please try again.")
    return _extract_json_object(text)
