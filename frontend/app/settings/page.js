"use client";
import { useEffect, useState } from "react";
import { getRiskStatus, toggleKillSwitch, updateRiskLimits } from "../../lib/api";

const DEMO_USER_ID = "demo-user";

export default function SettingsPage() {
  const [killActive, setKillActive] = useState(false);
  const [maxPosSize, setMaxPosSize] = useState(10.0);
  const [maxDailyLoss, setMaxDailyLoss] = useState(500.0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      const res = await getRiskStatus(DEMO_USER_ID);
      setKillActive(res.kill_switch_active);
      setMaxPosSize(res.max_position_size || 10.0);
      setMaxDailyLoss(res.max_daily_loss || 500.0);
    } catch (e) {
      console.error("Failed to load risk settings", e);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveLimits = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await updateRiskLimits({
        max_position_size: Number(maxPosSize),
        max_daily_loss: Number(maxDailyLoss),
      }, DEMO_USER_ID);
      alert("Risk limits updated successfully!");
    } catch (err) {
      alert("Failed to update limits: " + err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleKill = async () => {
    const nextState = !killActive;
    if (nextState) {
      const confirm = window.confirm("⚠️ EMERGENCY KILL SWITCH: Are you sure you want to HALT ALL live trading across ALL accounts instantly?");
      if (!confirm) return;
    }
    try {
      await toggleKillSwitch(nextState, null, DEMO_USER_ID);
      setKillActive(nextState);
    } catch (e) {
      alert("Kill switch toggle failed: " + e.message);
    }
  };

  return (
    <div className="space-y-8 max-w-4xl">
      <div>
        <h1 className="text-3xl font-extrabold text-white">Settings & Risk Safety Controls</h1>
        <p className="text-sm text-neutral-400 mt-1">
          Non-negotiable live risk parameters enforced by the execution engine before every order placement (spec section 8).
        </p>
      </div>

      {/* Emergency Kill Switch Banner */}
      <div className={`glass-panel rounded-2xl p-6 border-l-4 ${killActive ? "border-l-red-500 bg-red-950/20 glow-red" : "border-l-indigo-500"}`}>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-xs font-mono font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-white/10 text-neutral-300">
              Emergency Safety Circuit
            </span>
            <h2 className="text-xl font-bold text-white mt-1">Global Platform Kill Switch</h2>
            <p className="text-xs text-neutral-400 mt-1 max-w-xl">
              Instantly halts all live order execution across every connected broker account (MT5 & Binance).
            </p>
          </div>

          <button
            onClick={handleToggleKill}
            className={`px-6 py-3 rounded-xl font-bold text-xs uppercase tracking-wider transition-all flex items-center justify-center gap-2 shadow-xl ${
              killActive
                ? "bg-emerald-600 hover:bg-emerald-500 text-white glow-emerald"
                : "bg-red-600 hover:bg-red-500 text-white glow-red"
            }`}
          >
            <span>⛔</span>
            <span>{killActive ? "RE-ENABLE LIVE TRADING" : "ACTIVATE KILL SWITCH NOW"}</span>
          </button>
        </div>
      </div>

      {/* Global Risk Limits Form */}
      <div className="glass-panel rounded-2xl p-6 space-y-6">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <span>🛡️</span> Engine Risk Enforcement Parameters
          </h2>
          <p className="text-xs text-neutral-400">Checked server-side before orders are sent to exchange connectors</p>
        </div>

        {loading ? (
          <div className="animate-pulse h-32 bg-white/5 rounded-xl"></div>
        ) : (
          <form onSubmit={handleSaveLimits} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-neutral-300 mb-1">
                  Global Max Position Size (Lots/Units)
                </label>
                <input
                  type="number"
                  step="0.1"
                  value={maxPosSize}
                  onChange={(e) => setMaxPosSize(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-sm font-mono focus:outline-none focus:border-indigo-500"
                  required
                />
                <p className="text-[10px] text-neutral-500 mt-1">Orders exceeding total size are auto-rejected.</p>
              </div>

              <div>
                <label className="block text-xs font-medium text-neutral-300 mb-1">
                  Global Max Daily Loss Limit ($)
                </label>
                <input
                  type="number"
                  step="10"
                  value={maxDailyLoss}
                  onChange={(e) => setMaxDailyLoss(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-sm font-mono focus:outline-none focus:border-indigo-500"
                  required
                />
                <p className="text-[10px] text-neutral-500 mt-1">Trading pauses automatically if daily loss exceeds limit.</p>
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold transition-all shadow-lg shadow-indigo-600/30"
              >
                {saving ? "Saving..." : "Save Risk Limits"}
              </button>
            </div>
          </form>
        )}
      </div>

      {/* Architecture & Multi-Tenancy Info */}
      <div className="glass-panel rounded-2xl p-6 space-y-3">
        <h2 className="text-base font-bold text-white flex items-center gap-2">
          <span>⚙️</span> SaaS & Multi-Tenancy Architecture
        </h2>
        <p className="text-xs text-neutral-400">
          User ID scoping enabled on every database table and API endpoint (<code className="text-indigo-300 font-mono">user_id = demo-user</code>). Prepared for multi-tenant SaaS deployment (Phase 2).
        </p>
      </div>
    </div>
  );
}
