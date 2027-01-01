import { useState } from "react";
import { Download, Plus, Trash2, X } from "lucide-react";
import SeabornChart from "./SeabornChart.jsx";
import { api, fmtMoney } from "../api.js";

const COLORS = ["#ec6fa5", "#c49be8", "#f7a58d", "#72c8ae", "#8cbdf2", "#f5ca7d"];

export default function GoalsView({
  goals,
  theme,
  chartRev,
  currency,
  onCreateGoal,
  onContribute,
  onDeleteGoal,
}) {
  const [showNew, setShowNew] = useState(false);
  const [contribGoal, setContribGoal] = useState(null);
  const [form, setForm] = useState({
    name: "",
    target_amount: "",
    current_amount: "0",
    target_date: new Date(Date.now() + 180 * 86400000).toISOString().slice(0, 10),
    color: "#10b981",
  });
  const [contrib, setContrib] = useState({
    amount: "",
    date: new Date().toISOString().slice(0, 10),
    note: "",
  });

  async function handleNewSubmit(e) {
    e.preventDefault();
    await onCreateGoal({
      ...form,
      target_amount: Number(form.target_amount),
      current_amount: Number(form.current_amount || 0),
    });
    setForm({
      name: "",
      target_amount: "",
      current_amount: "0",
      target_date: new Date(Date.now() + 180 * 86400000).toISOString().slice(0, 10),
      color: "#10b981",
    });
    setShowNew(false);
  }

  async function handleContribSubmit(e) {
    e.preventDefault();
    await onContribute(contribGoal.id, {
      amount: Number(contrib.amount),
      date: contrib.date,
      note: contrib.note,
    });
    setContrib({ amount: "", date: new Date().toISOString().slice(0, 10), note: "" });
    setContribGoal(null);
  }

  return (
    <div>
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">Financial Goals Progress</div>
            <div className="card-sub">Saved vs. remaining targets</div>
          </div>
          <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
            <a
              className="btn btn-sm"
              href={api.seabornJpgUrl("goals", { theme, v: chartRev })}
              download
              style={{ textDecoration: "none" }}
              title="Download goals chart as JPG"
            >
              <Download size={13} /> JPG
            </a>
            <button className="btn btn-primary btn-sm" onClick={() => setShowNew(true)}>
              <Plus size={14} /> New Goal
            </button>
          </div>
        </div>
        <SeabornChart src={api.seabornUrl("goals", { theme, v: chartRev })} alt="Financial goals progress" />
      </div>

      <div className="goals-grid">
        {goals.map((g) => (
          <div key={g.id} className="goal-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600 }}>
                  <span className="dot" style={{ background: g.color }} />
                  {g.name}
                </div>
                <div className="card-sub">Target date: {g.target_date}</div>
              </div>
              <button
                className="icon-btn"
                style={{ width: 28, height: 28, color: "var(--red)" }}
                onClick={() => onDeleteGoal(g.id)}
                title="Delete goal"
              >
                <Trash2 size={13} />
              </button>
            </div>

            <div>
              <div className="goal-meta" style={{ marginBottom: 6 }}>
                <strong style={{ color: "var(--text)", fontSize: "1rem" }}>
                  {fmtMoney(g.current_amount, currency)}
                </strong>
                <span>{g.progress_pct}% of {fmtMoney(g.target_amount, currency)}</span>
              </div>
              <div className="progress-track" style={{ height: 10 }}>
                <div
                  className="progress-fill"
                  style={{ width: `${g.progress_pct}%`, background: g.color }}
                />
              </div>
            </div>

            <div className="goal-meta">
              <span>{g.days_left >= 0 ? `${g.days_left} days left` : "Past target date"}</span>
              <span>
                {g.remaining_amount > 0 && g.required_monthly > 0
                  ? `Need ${fmtMoney(g.required_monthly, currency)}/mo`
                  : g.remaining_amount <= 0
                  ? "Goal reached!"
                  : `${fmtMoney(g.remaining_amount, currency)} left`}
              </span>
            </div>

            <button className="btn btn-sm" onClick={() => setContribGoal(g)} style={{ justifyContent: "center" }}>
              <Plus size={14} /> Add Contribution
            </button>
          </div>
        ))}
      </div>

      {/* New Goal Modal */}
      {showNew && (
        <div className="modal-backdrop" onClick={() => setShowNew(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Create Financial Goal</h3>
              <button className="icon-btn" onClick={() => setShowNew(false)}>
                <X size={16} />
              </button>
            </div>
            <form className="form-grid" onSubmit={handleNewSubmit}>
              <div className="field">
                <label>Goal Name</label>
                <input
                  className="input"
                  required
                  placeholder="e.g. Emergency Fund, Car, Vacation"
                  value={form.name}
                  onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                />
              </div>
              <div className="form-row">
                <div className="field">
                  <label>Target Amount</label>
                  <input
                    className="input"
                    type="number"
                    min="1"
                    step="0.01"
                    required
                    value={form.target_amount}
                    onChange={(e) => setForm((f) => ({ ...f, target_amount: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label>Saved Already</label>
                  <input
                    className="input"
                    type="number"
                    min="0"
                    step="0.01"
                    value={form.current_amount}
                    onChange={(e) => setForm((f) => ({ ...f, current_amount: e.target.value }))}
                  />
                </div>
              </div>
              <div className="form-row">
                <div className="field">
                  <label>Target Date</label>
                  <input
                    className="input"
                    type="date"
                    required
                    value={form.target_date}
                    onChange={(e) => setForm((f) => ({ ...f, target_date: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label>Color</label>
                  <div style={{ display: "flex", gap: 8, paddingTop: 6 }}>
                    {COLORS.map((c) => (
                      <button
                        key={c}
                        type="button"
                        onClick={() => setForm((f) => ({ ...f, color: c }))}
                        style={{
                          width: 24,
                          height: 24,
                          borderRadius: "50%",
                          background: c,
                          border: form.color === c ? "2px solid var(--text)" : "2px solid transparent",
                          cursor: "pointer",
                        }}
                      />
                    ))}
                  </div>
                </div>
              </div>
              <div className="modal-actions">
                <button type="button" className="btn" onClick={() => setShowNew(false)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Create Goal
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Contribute Modal */}
      {contribGoal && (
        <div className="modal-backdrop" onClick={() => setContribGoal(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Contribute to {contribGoal.name}</h3>
              <button className="icon-btn" onClick={() => setContribGoal(null)}>
                <X size={16} />
              </button>
            </div>
            <form className="form-grid" onSubmit={handleContribSubmit}>
              <div className="form-row">
                <div className="field">
                  <label>Amount</label>
                  <input
                    className="input"
                    type="number"
                    min="0.01"
                    step="0.01"
                    required
                    autoFocus
                    value={contrib.amount}
                    onChange={(e) => setContrib((c) => ({ ...c, amount: e.target.value }))}
                  />
                </div>
                <div className="field">
                  <label>Date</label>
                  <input
                    className="input"
                    type="date"
                    required
                    value={contrib.date}
                    onChange={(e) => setContrib((c) => ({ ...c, date: e.target.value }))}
                  />
                </div>
              </div>
              <div className="field">
                <label>Note (optional)</label>
                <input
                  className="input"
                  placeholder="Monthly savings transfer"
                  value={contrib.note}
                  onChange={(e) => setContrib((c) => ({ ...c, note: e.target.value }))}
                />
              </div>
              <div className="modal-actions">
                <button type="button" className="btn" onClick={() => setContribGoal(null)}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary">
                  Add Contribution
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
