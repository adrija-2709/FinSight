import csv
import hashlib
import hmac
import io
import json
import os
import time
from datetime import date, timedelta
from typing import Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response, JSONResponse
from pydantic import BaseModel

from database import get_conn, init_db
from models import (
    TransactionCreate,
    TransactionUpdate,
    CategoryCreate,
    CategoryUpdate,
    GoalCreate,
    GoalUpdate,
    GoalContributionCreate,
    SettingsUpdate,
)
from analytics import (
    build_spending_chart,
    build_category_chart,
    build_heatmap_chart,
    build_cashflow_chart,
    build_goals_chart,
    compute_summary_and_insights,
)
from seaborn_charts import (
    render_spending_png,
    render_category_png,
    render_heatmap_png,
    render_cashflow_png,
    render_goals_png,
    png_to_jpg_bytes,
)
from llm_advisor import (
    PROVIDER_PRESETS,
    build_monthly_context,
    context_signature,
    call_llm,
)

init_db(seed_if_empty=False)

app = FastAPI(title="FinSight API", version="1.0.0")

_allowed_origins_env = os.environ.get("FINSIGHT_ALLOWED_ORIGINS", "*").strip()
_allowed_origins = ["*"] if _allowed_origins_env == "*" else [o.strip() for o in _allowed_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Optional PIN/password protection (enabled automatically when FINSIGHT_ACCESS_PIN is set)
_ACCESS_PIN = os.environ.get("FINSIGHT_ACCESS_PIN", "").strip()
_TOKEN_SECRET = (os.environ.get("FINSIGHT_SECRET") or f"finsight::{_ACCESS_PIN}").encode("utf-8")
_TOKEN_TTL_SECONDS = 30 * 24 * 3600  # 30 days
_PUBLIC_PATHS = {"/api/health", "/api/auth/status", "/api/auth/login"}


def _make_token() -> str:
    exp = str(int(time.time()) + _TOKEN_TTL_SECONDS)
    sig = hmac.new(_TOKEN_SECRET, exp.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def _verify_token(token: str) -> bool:
    if not token or "." not in token:
        return False
    exp_str, sig = token.split(".", 1)
    if not exp_str.isdigit() or int(exp_str) < int(time.time()):
        return False
    expected = hmac.new(_TOKEN_SECRET, exp_str.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def _extract_request_token(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return (request.query_params.get("token") or "").strip()


@app.middleware("http")
async def pin_auth_middleware(request: Request, call_next):
    path = request.url.path
    if (
        not _ACCESS_PIN
        or request.method == "OPTIONS"
        or not path.startswith("/api/")
        or path in _PUBLIC_PATHS
    ):
        return await call_next(request)
    token = _extract_request_token(request)
    if not _verify_token(token):
        return JSONResponse(status_code=401, content={"detail": "Unauthorized. Please unlock with your PIN."})
    return await call_next(request)


class LoginPayload(BaseModel):
    pin: str


def _get_settings(conn) -> dict:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


def _public_settings(raw: dict) -> dict:
    key = raw.get("llm_api_key", "") or ""
    hint = f"••••{key[-4:]}" if len(key) >= 4 else ("••••" if key else "")
    out = {k: v for k, v in raw.items() if k != "llm_api_key"}
    out["llm_provider"] = out.get("llm_provider") or "gemini"
    out["llm_model"] = out.get("llm_model") or PROVIDER_PRESETS.get(out["llm_provider"], {}).get("default_model", "")
    out["llm_base_url"] = out.get("llm_base_url") or ""
    out["llm_has_key"] = bool(key)
    out["llm_key_hint"] = hint
    return out


def _to_cents(amount: float) -> int:
    return int(round(amount * 100))


def _row_to_tx(r) -> dict:
    return {
        "id": r["id"],
        "amount": r["amount_cents"] / 100.0,
        "type": r["type"],
        "category_id": r["category_id"],
        "category_name": r["category_name"],
        "category_color": r["category_color"],
        "date": r["date"],
        "note": r["note"] or "",
        "payment_method": r["payment_method"] or "",
    }


def _row_to_goal(r) -> dict:
    target = r["target_cents"] / 100.0
    current = r["current_cents"] / 100.0
    remaining = max(0.0, target - current)
    pct = round((current / target * 100.0) if target > 0 else 0.0, 1)

    today = date.today()
    tdate = date.fromisoformat(r["target_date"])
    days_left = (tdate - today).days
    months_left = max(1, round(days_left / 30.44)) if days_left > 0 else 0
    required_monthly = round(remaining / months_left, 2) if (remaining > 0 and months_left > 0) else 0.0

    return {
        "id": r["id"],
        "name": r["name"],
        "target_amount": target,
        "current_amount": current,
        "remaining_amount": round(remaining, 2),
        "progress_pct": min(100.0, pct),
        "target_date": r["target_date"],
        "days_left": days_left,
        "required_monthly": required_monthly,
        "color": r["color"],
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/auth/status")
def auth_status(request: Request):
    if not _ACCESS_PIN:
        return {"auth_required": False, "authenticated": True}
    return {
        "auth_required": True,
        "authenticated": _verify_token(_extract_request_token(request)),
    }


@app.post("/api/auth/login")
def auth_login(payload: LoginPayload):
    if not _ACCESS_PIN:
        return {"token": "", "auth_required": False}
    if not hmac.compare_digest(payload.pin.strip(), _ACCESS_PIN):
        raise HTTPException(status_code=401, detail="Incorrect PIN. Please try again.")
    return {"token": _make_token(), "auth_required": True}


# --- Settings ---
@app.get("/api/settings")
def get_settings():
    conn = get_conn()
    try:
        return _public_settings(_get_settings(conn))
    finally:
        conn.close()


@app.put("/api/settings")
def update_settings(payload: SettingsUpdate):
    conn = get_conn()
    try:
        updates = {k: str(v).strip() for k, v in payload.model_dump(exclude_none=True).items()}
        for k, v in updates.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
        return _public_settings(_get_settings(conn))
    finally:
        conn.close()


# --- Categories ---
@app.get("/api/categories")
def list_categories():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM categories ORDER BY type, name").fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "color": r["color"],
                "type": r["type"],
                "monthly_budget": r["monthly_budget"] / 100.0,
            }
            for r in rows
        ]
    finally:
        conn.close()


@app.post("/api/categories")
def create_category(payload: CategoryCreate):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO categories (name, color, type, monthly_budget) VALUES (?, ?, ?, ?)",
            (payload.name.strip(), payload.color, payload.type, _to_cents(payload.monthly_budget)),
        )
        conn.commit()
        r = conn.execute("SELECT * FROM categories WHERE id = ?", (cur.lastrowid,)).fetchone()
        return {
            "id": r["id"],
            "name": r["name"],
            "color": r["color"],
            "type": r["type"],
            "monthly_budget": r["monthly_budget"] / 100.0,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not create category: {exc}")
    finally:
        conn.close()


@app.put("/api/categories/{cat_id}")
def update_category(cat_id: int, payload: CategoryUpdate):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM categories WHERE id = ?", (cat_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Category not found")
        name = payload.name.strip() if payload.name is not None else row["name"]
        color = payload.color if payload.color is not None else row["color"]
        budget = _to_cents(payload.monthly_budget) if payload.monthly_budget is not None else row["monthly_budget"]
        conn.execute(
            "UPDATE categories SET name = ?, color = ?, monthly_budget = ? WHERE id = ?",
            (name, color, budget, cat_id),
        )
        conn.commit()
        return {"id": cat_id, "name": name, "color": color, "type": row["type"], "monthly_budget": budget / 100.0}
    finally:
        conn.close()


# --- Transactions ---
@app.get("/api/transactions")
def list_transactions(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category_id: Optional[int] = None,
    type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=200, le=1000),
):
    conn = get_conn()
    try:
        q = """
            SELECT t.*, c.name AS category_name, c.color AS category_color
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE 1=1
        """
        params = []
        if start_date:
            q += " AND t.date >= ?"
            params.append(start_date)
        if end_date:
            q += " AND t.date <= ?"
            params.append(end_date)
        if category_id:
            q += " AND t.category_id = ?"
            params.append(category_id)
        if type:
            q += " AND t.type = ?"
            params.append(type)
        if search:
            q += " AND (LOWER(t.note) LIKE ? OR LOWER(c.name) LIKE ? OR LOWER(t.payment_method) LIKE ?)"
            like = f"%{search.lower()}%"
            params.extend([like, like, like])
        q += " ORDER BY t.date DESC, t.id DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(q, params).fetchall()
        return [_row_to_tx(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/transactions")
def create_transaction(payload: TransactionCreate):
    conn = get_conn()
    try:
        cat = conn.execute("SELECT id FROM categories WHERE id = ?", (payload.category_id,)).fetchone()
        if not cat:
            raise HTTPException(status_code=404, detail="Category not found")
        cur = conn.execute(
            """
            INSERT INTO transactions (amount_cents, type, category_id, date, note, payment_method)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                _to_cents(payload.amount),
                payload.type,
                payload.category_id,
                payload.date,
                payload.note or "",
                payload.payment_method or "UPI",
            ),
        )
        conn.commit()
        r = conn.execute(
            """
            SELECT t.*, c.name AS category_name, c.color AS category_color
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
        return _row_to_tx(r)
    finally:
        conn.close()


@app.put("/api/transactions/{tx_id}")
def update_transaction(tx_id: int, payload: TransactionUpdate):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Transaction not found")
        amount_cents = _to_cents(payload.amount) if payload.amount is not None else existing["amount_cents"]
        tx_type = payload.type if payload.type is not None else existing["type"]
        cat_id = payload.category_id if payload.category_id is not None else existing["category_id"]
        tx_date = payload.date if payload.date is not None else existing["date"]
        note = payload.note if payload.note is not None else existing["note"]
        method = payload.payment_method if payload.payment_method is not None else existing["payment_method"]
        conn.execute(
            """
            UPDATE transactions
            SET amount_cents = ?, type = ?, category_id = ?, date = ?, note = ?, payment_method = ?
            WHERE id = ?
            """,
            (amount_cents, tx_type, cat_id, tx_date, note, method, tx_id),
        )
        conn.commit()
        r = conn.execute(
            """
            SELECT t.*, c.name AS category_name, c.color AS category_color
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            WHERE t.id = ?
            """,
            (tx_id,),
        ).fetchone()
        return _row_to_tx(r)
    finally:
        conn.close()


@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int):
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return {"deleted": True, "id": tx_id}
    finally:
        conn.close()


@app.get("/api/transactions/export")
def export_transactions_csv():
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT t.date, t.type, c.name AS category, t.amount_cents, t.payment_method, t.note
            FROM transactions t
            JOIN categories c ON t.category_id = c.id
            ORDER BY t.date DESC
            """
        ).fetchall()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["date", "type", "category", "amount", "payment_method", "note"])
        for r in rows:
            writer.writerow([r["date"], r["type"], r["category"], f"{r['amount_cents']/100:.2f}", r["payment_method"], r["note"]])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=finsight-transactions.csv"},
        )
    finally:
        conn.close()


@app.post("/api/transactions/import")
async def import_transactions_csv(file: UploadFile = File(...)):
    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    conn = get_conn()
    imported = 0
    try:
        cats = {r["name"].lower(): r["id"] for r in conn.execute("SELECT id, name FROM categories").fetchall()}
        for row in reader:
            try:
                amt = float(row.get("amount", 0))
                if amt <= 0:
                    continue
                tx_type = (row.get("type") or "expense").strip().lower()
                if tx_type not in ("expense", "income", "savings"):
                    tx_type = "expense"
                cat_name = (row.get("category") or "Shopping").strip()
                cat_id = cats.get(cat_name.lower())
                if not cat_id:
                    cur = conn.execute(
                        "INSERT INTO categories (name, color, type, monthly_budget) VALUES (?, ?, ?, 0)",
                        (cat_name, "#6366f1", tx_type),
                    )
                    cat_id = cur.lastrowid
                    cats[cat_name.lower()] = cat_id
                tx_date = (row.get("date") or date.today().isoformat()).strip()
                note = (row.get("note") or "").strip()
                method = (row.get("payment_method") or "Imported").strip()
                conn.execute(
                    "INSERT INTO transactions (amount_cents, type, category_id, date, note, payment_method) VALUES (?, ?, ?, ?, ?, ?)",
                    (_to_cents(amt), tx_type, cat_id, tx_date, note, method),
                )
                imported += 1
            except Exception:
                continue
        conn.commit()
        return {"imported": imported}
    finally:
        conn.close()


# --- Financial Goals ---
@app.get("/api/goals")
def list_goals():
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM goals ORDER BY target_date ASC").fetchall()
        goals = []
        for r in rows:
            g = _row_to_goal(r)
            contribs = conn.execute(
                "SELECT id, amount_cents, date, note FROM goal_contributions WHERE goal_id = ? ORDER BY date DESC",
                (r["id"],),
            ).fetchall()
            g["contributions"] = [
                {"id": c["id"], "amount": c["amount_cents"] / 100.0, "date": c["date"], "note": c["note"] or ""}
                for c in contribs
            ]
            goals.append(g)
        return goals
    finally:
        conn.close()


@app.post("/api/goals")
def create_goal(payload: GoalCreate):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO goals (name, target_cents, current_cents, target_date, color) VALUES (?, ?, ?, ?, ?)",
            (payload.name.strip(), _to_cents(payload.target_amount), _to_cents(payload.current_amount), payload.target_date, payload.color or "#10b981"),
        )
        gid = cur.lastrowid
        if payload.current_amount > 0:
            conn.execute(
                "INSERT INTO goal_contributions (goal_id, amount_cents, date, note) VALUES (?, ?, ?, ?)",
                (gid, _to_cents(payload.current_amount), date.today().isoformat(), "Starting balance"),
            )
        conn.commit()
        r = conn.execute("SELECT * FROM goals WHERE id = ?", (gid,)).fetchone()
        return _row_to_goal(r)
    finally:
        conn.close()


@app.put("/api/goals/{goal_id}")
def update_goal(goal_id: int, payload: GoalUpdate):
    conn = get_conn()
    try:
        r = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Goal not found")
        name = payload.name.strip() if payload.name is not None else r["name"]
        target = _to_cents(payload.target_amount) if payload.target_amount is not None else r["target_cents"]
        tdate = payload.target_date if payload.target_date is not None else r["target_date"]
        color = payload.color if payload.color is not None else r["color"]
        conn.execute(
            "UPDATE goals SET name = ?, target_cents = ?, target_date = ?, color = ? WHERE id = ?",
            (name, target, tdate, color, goal_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        return _row_to_goal(updated)
    finally:
        conn.close()


@app.post("/api/goals/{goal_id}/contribute")
def contribute_goal(goal_id: int, payload: GoalContributionCreate):
    conn = get_conn()
    try:
        r = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="Goal not found")
        cents = _to_cents(payload.amount)
        conn.execute(
            "INSERT INTO goal_contributions (goal_id, amount_cents, date, note) VALUES (?, ?, ?, ?)",
            (goal_id, cents, payload.date, payload.note or ""),
        )
        conn.execute(
            "UPDATE goals SET current_cents = current_cents + ? WHERE id = ?",
            (cents, goal_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        return _row_to_goal(updated)
    finally:
        conn.close()


@app.delete("/api/goals/{goal_id}")
def delete_goal(goal_id: int):
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM goals WHERE id = ?", (goal_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Goal not found")
        return {"deleted": True, "id": goal_id}
    finally:
        conn.close()


# --- Python Analytics & Plotly Visualizations ---
@app.get("/api/dashboard/summary")
def dashboard_summary(period: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$")):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return compute_summary_and_insights(conn, period=period, currency=s.get("currency_symbol", "₹"))
    finally:
        conn.close()


@app.get("/api/charts/spending")
def chart_spending(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    theme: str = Query(default="dark", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return build_spending_chart(conn, period=period, start_date=start_date, end_date=end_date, currency=s.get("currency_symbol", "₹"), theme=theme)
    finally:
        conn.close()


@app.get("/api/charts/categories")
def chart_categories(
    period: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    theme: str = Query(default="dark", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return build_category_chart(conn, period=period, start_date=start_date, end_date=end_date, currency=s.get("currency_symbol", "₹"), theme=theme)
    finally:
        conn.close()


@app.get("/api/charts/heatmap")
def chart_heatmap(
    days: int = Query(default=84, ge=28, le=365),
    theme: str = Query(default="dark", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return build_heatmap_chart(conn, days=days, currency=s.get("currency_symbol", "₹"), theme=theme)
    finally:
        conn.close()


@app.get("/api/charts/cashflow")
def chart_cashflow(
    period: str = Query(default="monthly", pattern="^(weekly|monthly)$"),
    theme: str = Query(default="dark", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return build_cashflow_chart(conn, period=period, currency=s.get("currency_symbol", "₹"), theme=theme)
    finally:
        conn.close()


@app.get("/api/charts/goals")
def chart_goals(theme: str = Query(default="dark", pattern="^(light|dark)$")):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        return build_goals_chart(conn, currency=s.get("currency_symbol", "₹"), theme=theme)
    finally:
        conn.close()


# --- Python Seaborn Chart Endpoints (High-DPI PNG) ---
_PNG_HEADERS = {"Cache-Control": "no-store, max-age=0"}


@app.get("/api/seaborn/spending.png")
def seaborn_spending(
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    theme: str = Query(default="light", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        png = render_spending_png(conn, period=period, currency=s.get("currency_symbol", "₹"), theme=theme)
        return Response(content=png, media_type="image/png", headers=_PNG_HEADERS)
    finally:
        conn.close()


@app.get("/api/seaborn/categories.png")
def seaborn_categories(
    period: str = Query(default="monthly", pattern="^(daily|weekly|monthly)$"),
    theme: str = Query(default="light", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        png = render_category_png(conn, period=period, currency=s.get("currency_symbol", "₹"), theme=theme)
        return Response(content=png, media_type="image/png", headers=_PNG_HEADERS)
    finally:
        conn.close()


@app.get("/api/seaborn/heatmap.png")
def seaborn_heatmap(
    days: int = Query(default=84, ge=28, le=365),
    theme: str = Query(default="light", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        png = render_heatmap_png(conn, days=days, currency=s.get("currency_symbol", "₹"), theme=theme)
        return Response(content=png, media_type="image/png", headers=_PNG_HEADERS)
    finally:
        conn.close()


@app.get("/api/seaborn/cashflow.png")
def seaborn_cashflow(
    period: str = Query(default="monthly", pattern="^(weekly|monthly)$"),
    theme: str = Query(default="light", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        png = render_cashflow_png(conn, period=period, currency=s.get("currency_symbol", "₹"), theme=theme)
        return Response(content=png, media_type="image/png", headers=_PNG_HEADERS)
    finally:
        conn.close()


@app.get("/api/seaborn/goals.png")
def seaborn_goals(theme: str = Query(default="light", pattern="^(light|dark)$")):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        png = render_goals_png(conn, currency=s.get("currency_symbol", "₹"), theme=theme)
        return Response(content=png, media_type="image/png", headers=_PNG_HEADERS)
    finally:
        conn.close()


@app.get("/api/seaborn/{chart_name}.jpg")
def seaborn_download_jpg(
    chart_name: str,
    period: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    days: int = Query(default=84, ge=28, le=365),
    theme: str = Query(default="light", pattern="^(light|dark)$"),
):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        currency = s.get("currency_symbol", "₹")
        if chart_name == "spending":
            png = render_spending_png(conn, period=period, currency=currency, theme=theme)
            fname = f"finsight-spending-{period}.jpg"
        elif chart_name == "categories":
            png = render_category_png(conn, period=period, currency=currency, theme=theme)
            fname = f"finsight-categories-{period}.jpg"
        elif chart_name == "heatmap":
            png = render_heatmap_png(conn, days=days, currency=currency, theme=theme)
            fname = f"finsight-heatmap-{days}d.jpg"
        elif chart_name == "cashflow":
            cf_period = "weekly" if period == "daily" else period
            png = render_cashflow_png(conn, period=cf_period, currency=currency, theme=theme)
            fname = f"finsight-cashflow-{cf_period}.jpg"
        elif chart_name == "goals":
            png = render_goals_png(conn, currency=currency, theme=theme)
            fname = "finsight-goals.jpg"
        else:
            raise HTTPException(status_code=404, detail="Chart not found")

        jpg = png_to_jpg_bytes(png, theme=theme)
        return Response(
            content=jpg,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-store, max-age=0",
                "Content-Disposition": f'attachment; filename="{fname}"',
            },
        )
    finally:
        conn.close()


# --- AI Spending Advisor ---
@app.get("/api/advisor/presets")
def advisor_presets():
    return PROVIDER_PRESETS


@app.get("/api/advisor")
def get_advisor():
    conn = get_conn()
    try:
        s = _get_settings(conn)
        provider = s.get("llm_provider") or "gemini"
        model = s.get("llm_model") or PROVIDER_PRESETS.get(provider, {}).get("default_model", "")
        has_key = bool(s.get("llm_api_key"))
        configured = has_key or provider == "custom"
        currency = s.get("currency_symbol", "₹")

        ctx = build_monthly_context(conn, currency=currency)
        sig = context_signature(ctx, provider, model)
        row = conn.execute("SELECT * FROM advisor_cache WHERE id = 1").fetchone()
        if not row:
            return {
                "configured": configured,
                "provider": provider,
                "model": model,
                "cached": False,
                "stale": False,
                "updated_at": None,
                "summary": "",
                "items": [],
            }
        parsed = json.loads(row["payload"])
        return {
            "configured": configured,
            "provider": provider,
            "model": model,
            "cached": True,
            "stale": row["signature"] != sig,
            "updated_at": row["updated_at"],
            "summary": parsed.get("summary", ""),
            "items": parsed.get("items", []),
        }
    finally:
        conn.close()


@app.post("/api/advisor/analyze")
def analyze_advisor(force: bool = Query(default=False)):
    conn = get_conn()
    try:
        s = _get_settings(conn)
        provider = s.get("llm_provider") or "gemini"
        api_key = s.get("llm_api_key") or ""
        model = s.get("llm_model") or PROVIDER_PRESETS.get(provider, {}).get("default_model", "")
        base_url = s.get("llm_base_url") or ""
        currency = s.get("currency_symbol", "₹")

        if not api_key and provider != "custom":
            raise HTTPException(status_code=400, detail="Add an API key in Settings to generate spending advice.")

        ctx = build_monthly_context(conn, currency=currency)
        sig = context_signature(ctx, provider, model)

        if not force:
            cached = conn.execute("SELECT * FROM advisor_cache WHERE id = 1 AND signature = ?", (sig,)).fetchone()
            if cached:
                parsed = json.loads(cached["payload"])
                return {
                    "configured": True,
                    "provider": provider,
                    "model": model,
                    "cached": True,
                    "stale": False,
                    "updated_at": cached["updated_at"],
                    "summary": parsed.get("summary", ""),
                    "items": parsed.get("items", []),
                }

        try:
            result = call_llm(provider=provider, api_key=api_key, model=model, base_url=base_url, ctx=ctx)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=str(exc))

        conn.execute(
            """
            INSERT INTO advisor_cache (id, signature, provider, model, payload, updated_at)
            VALUES (1, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO UPDATE SET
                signature = excluded.signature,
                provider = excluded.provider,
                model = excluded.model,
                payload = excluded.payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            (sig, provider, model, json.dumps(result, ensure_ascii=False)),
        )
        conn.commit()
        saved = conn.execute("SELECT updated_at FROM advisor_cache WHERE id = 1").fetchone()
        return {
            "configured": True,
            "provider": provider,
            "model": model,
            "cached": False,
            "stale": False,
            "updated_at": saved["updated_at"] if saved else None,
            "summary": result.get("summary", ""),
            "items": result.get("items", []),
        }
    finally:
        conn.close()
