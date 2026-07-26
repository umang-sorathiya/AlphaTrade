"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { getRiskStatus, toggleKillSwitch } from "../lib/api";

export default function SidebarNav() {
  const pathname = usePathname();
  const [killActive, setKillActive] = useState(false);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchRisk();
    const interval = setInterval(fetchRisk, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchRisk = async () => {
    try {
      const res = await getRiskStatus();
      setKillActive(res.kill_switch_active);
    } catch (e) {
      console.warn("Could not fetch kill switch status", e);
    }
  };

  const handleKillToggle = async () => {
    const nextState = !killActive;
    if (nextState) {
      const confirm = window.confirm("⚠️ EMERGENCY KILL SWITCH: Are you sure you want to HALT ALL live trading across ALL accounts immediately?");
      if (!confirm) return;
    }
    setLoading(true);
    try {
      await toggleKillSwitch(nextState);
      setKillActive(nextState);
    } catch (e) {
      alert("Kill switch error: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  const links = [
    { label: "Dashboard", href: "/dashboard", icon: "📊" },
    { label: "Strategies", href: "/strategies", icon: "⚡" },
    { label: "Accounts", href: "/accounts", icon: "🔑" },
    { label: "Trade Log", href: "/trade-log", icon: "📜" },
    { label: "Settings & Risk", href: "/settings", icon: "🛡️" },
  ];

  return (
    <aside className="w-64 glass-panel border-r border-white/10 hidden md:flex flex-col justify-between p-5 h-screen sticky top-0">
      <div className="space-y-8">
        {/* Brand Header */}
        <Link href="/dashboard" className="flex items-center gap-3 group">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 via-purple-600 to-pink-500 flex items-center justify-center font-bold text-white shadow-lg shadow-indigo-500/30 group-hover:scale-105 transition-transform">
            α
          </div>
          <div className="flex flex-col">
            <span className="font-extrabold text-lg text-white tracking-tight leading-none">
              AlphaTrade
            </span>
            <span className="text-[10px] text-indigo-400 font-mono tracking-wider uppercase mt-0.5">
              Multi-Account v2.0
            </span>
          </div>
        </Link>

        {/* Navigation Links */}
        <nav className="space-y-1.5">
          {links.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30 shadow-md shadow-indigo-500/10 font-semibold"
                    : "text-neutral-400 hover:text-neutral-200 hover:bg-white/5"
                }`}
              >
                <span className="text-base">{item.icon}</span>
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Footer & Kill Switch Control */}
      <div className="space-y-4 pt-4 border-t border-white/10">
        <div className="p-3 rounded-xl bg-white/5 border border-white/5 text-xs">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-neutral-400 font-medium">Status:</span>
            <span className={`w-2 h-2 rounded-full ${killActive ? "bg-red-500 animate-ping" : "bg-emerald-400 animate-pulse"}`}></span>
          </div>
          <p className="font-mono text-[11px] text-neutral-300 font-semibold">
            {killActive ? "HALTED (Kill Switch)" : "24/7 Engine Active"}
          </p>
        </div>

        <button
          onClick={handleKillToggle}
          disabled={loading}
          className={`w-full py-2.5 rounded-xl text-xs font-extrabold uppercase tracking-wider transition-all flex items-center justify-center gap-2 shadow-lg ${
            killActive
              ? "bg-emerald-600 hover:bg-emerald-500 text-white glow-emerald"
              : "bg-red-600 hover:bg-red-500 text-white glow-red border border-red-500/50"
          }`}
        >
          <span>⛔</span>
          <span>{killActive ? "RE-ENABLE TRADING" : "KILL SWITCH"}</span>
        </button>
      </div>
    </aside>
  );
}
