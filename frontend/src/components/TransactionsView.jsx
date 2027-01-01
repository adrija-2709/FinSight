import { useRef, useState } from "react";
import { Download, Pencil, Search, Trash2, Upload } from "lucide-react";
import { api, fmtMoney } from "../api.js";

export default function TransactionsView({
  transactions,
  categories,
  currency,
  onEdit,
  onDelete,
  onFilterChange,
  onImported,
}) {
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [catId, setCatId] = useState("");
  const [importMsg, setImportMsg] = useState("");
  const fileRef = useRef(null);

  function applyFilter(next) {
    const merged = { search, type, category_id: catId, ...next };
    onFilterChange(merged);
  }

  async function handleFile(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.importCsv(file);
      setImportMsg(`Imported ${res.imported} transaction(s).`);
      onImported();
    } catch (err) {
      setImportMsg(`Import failed: ${err.message}`);
    } finally {
      e.target.value = "";
    }
  }

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <div className="card-title">All Transactions</div>
          <div className="card-sub">Search, filter, edit, or import/export CSV</div>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <input ref={fileRef} type="file" accept=".csv" hidden onChange={handleFile} />
          <button className="btn btn-sm" onClick={() => fileRef.current?.click()}>
            <Upload size={14} /> Import CSV
          </button>
          <a className="btn btn-sm" href={api.exportCsvUrl()} download style={{ textDecoration: "none" }}>
            <Download size={14} /> Export CSV
          </a>
        </div>
      </div>

      {importMsg && (
        <div className="hint-banner" style={{ marginBottom: 12 }}>
          <span>{importMsg}</span>
        </div>
      )}

      <div className="table-toolbar">
        <div style={{ position: "relative", flex: "1 1 220px" }}>
          <Search
            size={14}
            style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)", color: "var(--text-subtle)" }}
          />
          <input
            className="input"
            style={{ width: "100%", paddingLeft: 32 }}
            placeholder="Search notes, categories, methods..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              applyFilter({ search: e.target.value });
            }}
          />
        </div>
        <select
          className="select"
          value={type}
          onChange={(e) => {
            setType(e.target.value);
            applyFilter({ type: e.target.value });
          }}
        >
          <option value="">All Types</option>
          <option value="expense">Expenses</option>
          <option value="income">Income</option>
          <option value="savings">Savings</option>
        </select>
        <select
          className="select"
          value={catId}
          onChange={(e) => {
            setCatId(e.target.value);
            applyFilter({ category_id: e.target.value });
          }}
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Category</th>
              <th>Note</th>
              <th>Method</th>
              <th>Type</th>
              <th style={{ textAlign: "right" }}>Amount</th>
              <th style={{ textAlign: "right" }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {transactions.map((tx) => (
              <tr key={tx.id}>
                <td style={{ whiteSpace: "nowrap", color: "var(--text-muted)" }}>{tx.date}</td>
                <td>
                  <span className="budget-name">
                    <span className="dot" style={{ background: tx.category_color }} />
                    {tx.category_name}
                  </span>
                </td>
                <td style={{ color: "var(--text-muted)" }}>{tx.note || "—"}</td>
                <td style={{ color: "var(--text-muted)" }}>{tx.payment_method}</td>
                <td>
                  <span
                    className={`badge ${
                      tx.type === "income"
                        ? "badge-green"
                        : tx.type === "savings"
                        ? "badge-accent"
                        : "badge-amber"
                    }`}
                    style={{ textTransform: "capitalize" }}
                  >
                    {tx.type}
                  </span>
                </td>
                <td
                  style={{ textAlign: "right", whiteSpace: "nowrap" }}
                  className={
                    tx.type === "income"
                      ? "amount-pos"
                      : tx.type === "savings"
                      ? "amount-sav"
                      : "amount-neg"
                  }
                >
                  {tx.type === "income" ? "+" : tx.type === "expense" ? "-" : ""}
                  {fmtMoney(tx.amount, currency)}
                </td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  <button
                    className="icon-btn"
                    style={{ width: 28, height: 28, marginRight: 6 }}
                    onClick={() => onEdit(tx)}
                    title="Edit"
                  >
                    <Pencil size={13} />
                  </button>
                  <button
                    className="icon-btn"
                    style={{ width: 28, height: 28, color: "var(--red)" }}
                    onClick={() => onDelete(tx.id)}
                    title="Delete"
                  >
                    <Trash2 size={13} />
                  </button>
                </td>
              </tr>
            ))}
            {!transactions.length && (
              <tr>
                <td colSpan={7} style={{ textAlign: "center", padding: 32, color: "var(--text-subtle)" }}>
                  No matching transactions found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
