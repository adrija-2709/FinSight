import { useEffect, useState } from "react";
import { KeyRound, X } from "lucide-react";

const CURRENCIES = [
  { code: "INR", symbol: "₹", label: "INR (₹)" },
  { code: "USD", symbol: "$", label: "USD ($)" },
  { code: "EUR", symbol: "€", label: "EUR (€)" },
  { code: "GBP", symbol: "£", label: "GBP (£)" },
  { code: "JPY", symbol: "¥", label: "JPY (¥)" },
];

const DEFAULT_PRESETS = {
  gemini: { label: "Google Gemini", base_url: "https://generativelanguage.googleapis.com/v1beta", default_model: "gemini-2.5-flash" },
  groq: { label: "Groq", base_url: "https://api.groq.com/openai/v1", default_model: "llama-3.3-70b-versatile" },
  openrouter: { label: "OpenRouter", base_url: "https://openrouter.ai/api/v1", default_model: "meta-llama/llama-3.3-70b-instruct:free" },
  openai: { label: "OpenAI", base_url: "https://api.openai.com/v1", default_model: "gpt-4o-mini" },
  custom: { label: "Custom (OpenAI-compatible / Ollama)", base_url: "http://localhost:11434/v1", default_model: "llama3.2" },
};

export default function SettingsModal({ open, onClose, settings, categories, presets, onSaveSettings, onUpdateBudget }) {
  const presetMap = presets && Object.keys(presets).length ? presets : DEFAULT_PRESETS;
  const [currencyCode, setCurrencyCode] = useState("INR");
  const [budgets, setBudgets] = useState({});
  const [provider, setProvider] = useState("gemini");
  const [model, setModel] = useState("gemini-2.5-flash");
  const [baseUrl, setBaseUrl] = useState("");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [clearKey, setClearKey] = useState(false);

  useEffect(() => {
    if (!open) return;
    setCurrencyCode(settings?.currency_code || "INR");
    const p = settings?.llm_provider || "gemini";
    setProvider(p);
    setModel(settings?.llm_model || presetMap[p]?.default_model || "");
    setBaseUrl(settings?.llm_base_url || "");
    setApiKeyInput("");
    setClearKey(false);

    const map = {};
    categories
      .filter((c) => c.type === "expense")
      .forEach((c) => {
        map[c.id] = String(c.monthly_budget || 0);
      });
    setBudgets(map);
  }, [open, settings, categories, presetMap]);

  if (!open) return null;

  function handleProviderChange(nextProvider) {
    setProvider(nextProvider);
    const p = presetMap[nextProvider];
    if (p) {
      setModel(p.default_model);
      setBaseUrl(nextProvider === "custom" ? p.base_url : "");
    }
  }

  async function handleSave(e) {
    e.preventDefault();
    const cur = CURRENCIES.find((c) => c.code === currencyCode) || CURRENCIES[0];
    const body = {
      currency_code: cur.code,
      currency_symbol: cur.symbol,
      llm_provider: provider,
      llm_model: model.trim(),
      llm_base_url: baseUrl.trim(),
    };
    if (clearKey) {
      body.llm_api_key = "";
    } else if (apiKeyInput.trim()) {
      body.llm_api_key = apiKeyInput.trim();
    }
    await onSaveSettings(body);

    for (const c of categories.filter((x) => x.type === "expense")) {
      const next = Number(budgets[c.id] || 0);
      if (next !== Number(c.monthly_budget || 0)) {
        await onUpdateBudget(c.id, next);
      }
    }
    onClose();
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 530, maxHeight: "90vh", overflowY: "auto" }}>
        <div className="modal-header">
          <h3>Settings, Budgets & Advisor</h3>
          <button className="icon-btn" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        <form className="form-grid" onSubmit={handleSave}>
          <div className="field">
            <label>Display Currency</label>
            <select
              className="select"
              value={currencyCode}
              onChange={(e) => setCurrencyCode(e.target.value)}
            >
              {CURRENCIES.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          {/* LLM Spending Advisor Configuration */}
          <div style={{ borderTop: "1px dashed var(--border-strong)", paddingTop: 14, display: "flex", flexDirection: "column", gap: 11 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ display: "flex", alignItems: "center", gap: 7, fontWeight: 700, fontSize: "0.92rem", fontFamily: "var(--font-display)" }}>
                <KeyRound size={15} style={{ color: "var(--accent)" }} /> Spending Advisor API
              </span>
              {settings?.llm_has_key && !clearKey && (
                <span className="badge badge-green">Saved ({settings.llm_key_hint})</span>
              )}
            </div>

            <div className="form-row">
              <div className="field">
                <label>Provider</label>
                <select className="select" value={provider} onChange={(e) => handleProviderChange(e.target.value)}>
                  {Object.entries(presetMap).map(([key, info]) => (
                    <option key={key} value={key}>
                      {info.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Model</label>
                <input
                  className="input"
                  placeholder={presetMap[provider]?.default_model || "model name"}
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                />
              </div>
            </div>

            <div className="field">
              <label>
                API Key {provider === "custom" ? "(optional for local Ollama)" : "(stored locally on your device)"}
              </label>
              <div style={{ display: "flex", gap: 8 }}>
                <input
                  className="input"
                  type="password"
                  placeholder={settings?.llm_has_key && !clearKey ? "Leave blank to keep saved key" : "Paste your API key..."}
                  value={apiKeyInput}
                  onChange={(e) => {
                    setApiKeyInput(e.target.value);
                    if (e.target.value) setClearKey(false);
                  }}
                />
                {settings?.llm_has_key && !clearKey && (
                  <button type="button" className="btn btn-sm" onClick={() => setClearKey(true)}>
                    Remove
                  </button>
                )}
              </div>
            </div>

            {provider === "custom" && (
              <div className="field">
                <label>Base URL (OpenAI-compatible endpoint)</label>
                <input
                  className="input"
                  placeholder="http://localhost:11434/v1"
                  value={baseUrl}
                  onChange={(e) => setBaseUrl(e.target.value)}
                />
              </div>
            )}

            <p className="card-sub" style={{ marginTop: -4 }}>
              Only your aggregated monthly totals, category budgets, and goal progress are sent when you click <strong>Analyze</strong>. Results are cached to save tokens.
            </p>
          </div>

          <div className="field" style={{ borderTop: "1px dashed var(--border-strong)", paddingTop: 14 }}>
            <label>Monthly Category Budgets</label>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, maxHeight: 200, overflowY: "auto", paddingRight: 4 }}>
              {categories
                .filter((c) => c.type === "expense")
                .map((c) => (
                  <div key={c.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
                    <span className="budget-name" style={{ fontSize: "0.84rem" }}>
                      <span className="dot" style={{ background: c.color }} />
                      {c.name}
                    </span>
                    <input
                      className="input"
                      type="number"
                      min="0"
                      step="100"
                      style={{ width: 130 }}
                      value={budgets[c.id] ?? "0"}
                      onChange={(e) => setBudgets((b) => ({ ...b, [c.id]: e.target.value }))}
                    />
                  </div>
                ))}
            </div>
          </div>

          <div className="modal-actions">
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary">
              Save Settings
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
