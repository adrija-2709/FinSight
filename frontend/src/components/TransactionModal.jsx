import { useEffect, useState } from "react";
import { X } from "lucide-react";

const METHODS = ["UPI", "Credit Card", "Debit Card", "Cash", "Net Banking"];

export default function TransactionModal({ open, onClose, onSave, categories, initial }) {
  const today = new Date().toISOString().slice(0, 10);
  const [form, setForm] = useState({
    type: "expense",
    amount: "",
    category_id: "",
    date: today,
    payment_method: "UPI",
    note: "",
  });
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!open) return;
    setErr("");
    if (initial) {
      setForm({
        type: initial.type,
        amount: String(initial.amount),
        category_id: String(initial.category_id),
        date: initial.date,
        payment_method: initial.payment_method || "UPI",
        note: initial.note || "",
      });
    } else {
      const firstExp = categories.find((c) => c.type === "expense") || categories[0];
      setForm({
        type: "expense",
        amount: "",
        category_id: firstExp ? String(firstExp.id) : "",
        date: new Date().toISOString().slice(0, 10),
        payment_method: "UPI",
        note: "",
      });
    }
  }, [open, initial, categories]);

  if (!open) return null;

  const filteredCats = categories.filter((c) => c.type === form.type);
  const catOptions = filteredCats.length ? filteredCats : categories;

  async function handleSubmit(e) {
    e.preventDefault();
    const amt = parseFloat(form.amount);
    if (!amt || amt <= 0) {
      setErr("Please enter a valid amount greater than 0.");
      return;
    }
    if (!form.category_id) {
      setErr("Please choose a category.");
      return;
    }
    setSaving(true);
    setErr("");
    try {
      await onSave({
        ...form,
        amount: amt,
        category_id: Number(form.category_id),
      });
      onClose();
    } catch (error) {
      setErr(error.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxHeight: "90dvh", overflowY: "auto" }}>
        <div className="modal-header">
          <h3>{initial ? "Edit Transaction" : "Add Transaction"}</h3>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>
        {err && <div className="error-banner">{err}</div>}
        <form className="form-grid" onSubmit={handleSubmit}>
          <div className="segmented" style={{ width: "100%", justifyContent: "space-between" }}>
            {["expense", "income", "savings"].map((t) => (
              <button
                key={t}
                type="button"
                className={`seg-btn ${form.type === t ? "active" : ""}`}
                style={{ flex: 1, textTransform: "capitalize" }}
                onClick={() => {
                  const match = categories.find((c) => c.type === t);
                  setForm((f) => ({
                    ...f,
                    type: t,
                    category_id: match ? String(match.id) : f.category_id,
                  }));
                }}
              >
                {t}
              </button>
            ))}
          </div>

          <div className="form-row">
            <div className="field">
              <label>Amount</label>
              <input
                className="input"
                type="number"
                inputMode="decimal"
                step="0.01"
                min="0.01"
                placeholder="0.00"
                value={form.amount}
                onChange={(e) => setForm((f) => ({ ...f, amount: e.target.value }))}
                required
              />
            </div>
            <div className="field">
              <label>Date</label>
              <input
                className="input"
                type="date"
                value={form.date}
                onChange={(e) => setForm((f) => ({ ...f, date: e.target.value }))}
                required
              />
            </div>
          </div>

          <div className="field">
            <label>Category</label>
            {catOptions.length ? (
              <div className="chip-grid" role="radiogroup" aria-label="Category">
                {catOptions.map((c) => {
                  const active = String(form.category_id) === String(c.id);
                  return (
                    <button
                      key={c.id}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      className={`chip-btn ${active ? "active" : ""}`}
                      onClick={() => setForm((f) => ({ ...f, category_id: String(c.id) }))}
                    >
                      <span className="dot" style={{ background: c.color }} />
                      <span>{c.name}</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <div className="error-banner" style={{ marginBottom: 0 }}>
                No categories loaded. Please check that your backend server is awake and reachable.
              </div>
            )}
          </div>

          <div className="field">
            <label>Payment Method</label>
            <div className="chip-grid" role="radiogroup" aria-label="Payment method">
              {METHODS.map((m) => {
                const active = form.payment_method === m;
                return (
                  <button
                    key={m}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    className={`chip-btn ${active ? "active" : ""}`}
                    onClick={() => setForm((f) => ({ ...f, payment_method: m }))}
                  >
                    {m}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="field">
            <label>Note (optional)</label>
            <input
              className="input"
              type="text"
              placeholder="e.g. Grocery run, metro card, dinner..."
              value={form.note}
              onChange={(e) => setForm((f) => ({ ...f, note: e.target.value }))}
            />
          </div>

          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving || !catOptions.length}>
              {saving ? "Saving..." : initial ? "Update" : "Save Transaction"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
