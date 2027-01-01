import { useState } from "react";
import { Heart, Lock } from "lucide-react";

export default function LockScreen({ onUnlock }) {
  const [pin, setPin] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!pin.trim()) return;
    setLoading(true);
    setErr("");
    try {
      await onUnlock(pin.trim());
    } catch (error) {
      setErr(error.message || "Incorrect PIN");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 20,
      }}
    >
      <div className="modal" style={{ maxWidth: 380, textAlign: "center" }}>
        <div
          className="brand-icon"
          style={{ width: 52, height: 52, borderRadius: 18, margin: "0 auto 14px" }}
        >
          <Heart size={24} fill="currentColor" />
        </div>
        <h2 style={{ fontSize: "1.4rem", marginBottom: 4 }}>FinSight</h2>
        <p className="card-sub" style={{ marginBottom: 20 }}>
          Enter your access PIN to unlock your finances.
        </p>
        {err && <div className="error-banner">{err}</div>}
        <form onSubmit={handleSubmit} className="form-grid">
          <div className="field">
            <input
              className="input"
              type="password"
              placeholder="Enter PIN or password"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              autoFocus
              style={{ textAlign: "center", fontSize: "1rem", letterSpacing: "0.08em" }}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading} style={{ justifyContent: "center" }}>
            <Lock size={15} /> {loading ? "Unlocking..." : "Unlock"}
          </button>
        </form>
      </div>
    </div>
  );
}
