import { useCallback, useEffect, useState } from "react";
import {
  Heart,
  LayoutDashboard,
  ListOrdered,
  Lock,
  Moon,
  Plus,
  Settings,
  Sun,
  Target,
} from "lucide-react";
import { api, onUnauthorized, setToken } from "./api.js";
import DashboardView from "./components/DashboardView.jsx";
import TransactionsView from "./components/TransactionsView.jsx";
import GoalsView from "./components/GoalsView.jsx";
import TransactionModal from "./components/TransactionModal.jsx";
import SettingsModal from "./components/SettingsModal.jsx";
import LockScreen from "./components/LockScreen.jsx";

export default function App() {
  const [authChecked, setAuthChecked] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const [unlocked, setUnlocked] = useState(false);
  const [tab, setTab] = useState("dashboard");
  const [period, setPeriod] = useState("daily");
  const [theme, setTheme] = useState("light");
  const [chartRev, setChartRev] = useState(1);
  const [settings, setSettings] = useState({ currency_code: "INR", currency_symbol: "₹" });
  const [categories, setCategories] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [txFilters, setTxFilters] = useState({});
  const [goals, setGoals] = useState([]);
  const [summary, setSummary] = useState(null);
  const [advisor, setAdvisor] = useState(null);
  const [advisorPresets, setAdvisorPresets] = useState({});
  const [advisorLoading, setAdvisorLoading] = useState(false);
  const [advisorError, setAdvisorError] = useState("");
  const [txModalOpen, setTxModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    onUnauthorized(() => {
      setToken("");
      setAuthRequired(true);
      setUnlocked(false);
    });
    api
      .authStatus()
      .then((res) => {
        setAuthRequired(Boolean(res.auth_required));
        setUnlocked(!res.auth_required || Boolean(res.authenticated));
      })
      .catch(() => {
        setUnlocked(true);
        setError("Could not connect to the backend server. Please make sure it is running.");
      })
      .finally(() => setAuthChecked(true));
  }, []);

  const loadBase = useCallback(async () => {
    try {
      const [s, cats, presets, adv] = await Promise.all([
        api.getSettings(),
        api.getCategories(),
        api.getAdvisorPresets(),
        api.getAdvisor(),
      ]);
      setSettings(s);
      setCategories(cats);
      setAdvisorPresets(presets);
      setAdvisor(adv);
      if (s.theme === "light" || s.theme === "dark") setTheme(s.theme);
      setError("");
    } catch {
      setError("Could not connect to the backend server. Please make sure it is running.");
    }
  }, []);

  const loadDashboard = useCallback(async (p) => {
    try {
      const sum = await api.getSummary(p);
      setSummary(sum);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadTransactions = useCallback(async (filters = {}) => {
    try {
      const rows = await api.getTransactions(filters);
      setTransactions(rows);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadGoals = useCallback(async () => {
    try {
      const g = await api.getGoals();
      setGoals(g);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    if (!authChecked || !unlocked) return;
    loadBase();
  }, [authChecked, unlocked, loadBase]);

  useEffect(() => {
    if (!authChecked || !unlocked) return;
    loadDashboard(period);
  }, [authChecked, unlocked, period, loadDashboard]);

  useEffect(() => {
    if (!authChecked || !unlocked) return;
    loadTransactions(txFilters);
  }, [authChecked, unlocked, txFilters, loadTransactions]);

  useEffect(() => {
    if (!authChecked || !unlocked) return;
    loadGoals();
  }, [authChecked, unlocked, loadGoals]);

  async function handleUnlock(pin) {
    const res = await api.login(pin);
    setToken(res.token || "");
    setUnlocked(true);
    setError("");
  }

  function handleLock() {
    setToken("");
    setUnlocked(false);
  }

  async function refreshAll() {
    setChartRev((r) => r + 1);
    await Promise.all([
      loadDashboard(period),
      loadTransactions(txFilters),
      loadGoals(),
      api.getCategories().then(setCategories),
      api.getAdvisor().then(setAdvisor),
    ]);
  }

  async function handleAnalyzeAdvisor(force = false) {
    setAdvisorLoading(true);
    setAdvisorError("");
    try {
      const res = await api.analyzeAdvisor(force);
      setAdvisor(res);
    } catch (err) {
      setAdvisorError(err.message);
    } finally {
      setAdvisorLoading(false);
    }
  }

  async function handleSaveTx(payload) {
    if (editingTx) {
      await api.updateTransaction(editingTx.id, payload);
    } else {
      await api.createTransaction(payload);
    }
    setEditingTx(null);
    await refreshAll();
  }

  async function handleDeleteTx(id) {
    await api.deleteTransaction(id);
    await refreshAll();
  }

  async function handleToggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    try {
      await api.updateSettings({ theme: next });
    } catch {}
  }

  async function handleSaveSettings(body) {
    const updated = await api.updateSettings(body);
    setSettings(updated);
    await refreshAll();
  }

  async function handleUpdateBudget(catId, monthlyBudget) {
    await api.updateCategory(catId, { monthly_budget: monthlyBudget });
    await refreshAll();
  }

  async function handleCreateGoal(body) {
    await api.createGoal(body);
    setChartRev((r) => r + 1);
    await Promise.all([loadGoals(), loadDashboard(period)]);
  }

  async function handleContribute(goalId, body) {
    await api.contributeGoal(goalId, body);
    setChartRev((r) => r + 1);
    await Promise.all([loadGoals(), loadDashboard(period)]);
  }

  async function handleDeleteGoal(goalId) {
    await api.deleteGoal(goalId);
    setChartRev((r) => r + 1);
    await Promise.all([loadGoals(), loadDashboard(period)]);
  }

  const currency = settings.currency_symbol || "₹";

  const pageMeta = {
    dashboard: {
      title: "Overview",
      sub: "Daily, weekly & monthly spending at a glance.",
    },
    transactions: {
      title: "Transactions",
      sub: "Keep your spending, income & savings ledger neat and tidy.",
    },
    goals: {
      title: "Financial Goals",
      sub: "Track your savings milestones and celebrate every step.",
    },
  }[tab];

  if (!authChecked) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "var(--text-muted)", fontWeight: 600 }}>
        Loading FinSight...
      </div>
    );
  }

  if (authRequired && !unlocked) {
    return <LockScreen onUnlock={handleUnlock} />;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Heart size={18} fill="currentColor" />
          </div>
          <div>
            <span className="brand-name">FinSight</span>
            <span className="brand-sub">Personal Finance</span>
          </div>
        </div>

        <nav className="nav-list">
          <button
            className={`nav-btn ${tab === "dashboard" ? "active" : ""}`}
            onClick={() => setTab("dashboard")}
          >
            <LayoutDashboard size={17} /> Dashboard
          </button>
          <button
            className={`nav-btn ${tab === "transactions" ? "active" : ""}`}
            onClick={() => setTab("transactions")}
          >
            <ListOrdered size={17} /> Transactions
          </button>
          <button
            className={`nav-btn ${tab === "goals" ? "active" : ""}`}
            onClick={() => setTab("goals")}
          >
            <Target size={17} /> Goals
          </button>
        </nav>

        {authRequired && (
          <div className="sidebar-footer">
            <button className="nav-btn" onClick={handleLock} style={{ width: "100%" }}>
              <Lock size={16} /> Lock App
            </button>
          </div>
        )}
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h1 className="page-title">{pageMeta.title}</h1>
            <p className="page-sub">{pageMeta.sub}</p>
          </div>
          <div className="topbar-actions">
            {tab === "dashboard" && (
              <div className="segmented">
                {["daily", "weekly", "monthly"].map((p) => (
                  <button
                    key={p}
                    className={`seg-btn ${period === p ? "active" : ""}`}
                    style={{ textTransform: "capitalize" }}
                    onClick={() => setPeriod(p)}
                  >
                    {p}
                  </button>
                ))}
              </div>
            )}
            <button
              className="icon-btn"
              onClick={handleToggleTheme}
              title={theme === "light" ? "Switch to dark mode" : "Switch to light mode"}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <button className="icon-btn" onClick={() => setSettingsOpen(true)} title="Settings & Budgets">
              <Settings size={16} />
            </button>
            <button
              className="btn btn-primary"
              onClick={() => {
                setEditingTx(null);
                setTxModalOpen(true);
              }}
            >
              <Plus size={16} /> Add Entry
            </button>
          </div>
        </header>

        {error && <div className="error-banner">{error}</div>}

        {tab === "dashboard" && (
          <DashboardView
            period={period}
            theme={theme}
            chartRev={chartRev}
            summary={summary}
            advisor={advisor}
            advisorLoading={advisorLoading}
            advisorError={advisorError}
            onAnalyzeAdvisor={handleAnalyzeAdvisor}
            onOpenSettings={() => setSettingsOpen(true)}
            currency={currency}
          />
        )}

        {tab === "transactions" && (
          <TransactionsView
            transactions={transactions}
            categories={categories}
            currency={currency}
            onEdit={(tx) => {
              setEditingTx(tx);
              setTxModalOpen(true);
            }}
            onDelete={handleDeleteTx}
            onFilterChange={setTxFilters}
            onImported={refreshAll}
          />
        )}

        {tab === "goals" && (
          <GoalsView
            goals={goals}
            theme={theme}
            chartRev={chartRev}
            currency={currency}
            onCreateGoal={handleCreateGoal}
            onContribute={handleContribute}
            onDeleteGoal={handleDeleteGoal}
          />
        )}
      </main>

      <TransactionModal
        open={txModalOpen}
        onClose={() => {
          setTxModalOpen(false);
          setEditingTx(null);
        }}
        onSave={handleSaveTx}
        categories={categories}
        initial={editingTx}
      />

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        categories={categories}
        presets={advisorPresets}
        onSaveSettings={handleSaveSettings}
        onUpdateBudget={handleUpdateBudget}
      />
    </div>
  );
}
