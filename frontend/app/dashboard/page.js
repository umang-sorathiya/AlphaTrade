"use client";
import { useEffect, useState } from "react";
import { getTradeSummary, getOpenPositions, listAccounts, listStrategies, toggleLive } from "../../lib/api";
import Link from "next/link";

export default function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [openPositions, setOpenPositions] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [strategies, setStrategies] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadDashboardData();
    const interval = setInterval(loadDashboardData, 1000); // 1-second real-time polling
    return () => clearInterval(interval);
  }, []);

  const loadDashboardData = async () => {
    try {
      const [sumRes, openRes, accRes, stratRes] = await Promise.all([
        getTradeSummary(),
        getOpenPositions(),
        listAccounts(),
        listStrategies(),
      ]);
      setSummary(sumRes);
      setOpenPositions(openRes.open_positions || []);
      setAccounts(accRes.accounts || []);
      setStrategies(stratRes.strategies || []);
    } catch (e) {
      console.error("Dashboard load failed", e);
    } finally {
      setLoading(false);
    }
  };

  const handleToggleStrategy = async (strategyId, accountId, currentLive) => {
    try {
      await toggleLive(strategyId, accountId, !currentLive);
      loadDashboardData();
    } catch (e) {
      alert("Failed to update strategy state: " + e.message);
    }
  };

  const totalBalance = summary?.total_balance || 0;
  const totalEquity = summary?.total_equity || 0;
  const totalMargin = summary?.total_margin || 0;
  const totalFreeMargin = summary?.total_free_margin || 0;
  const floatingPnl = summary?.floating_pnl || 0;

  return (
    <div className="space-y-8">
      {/* Header Title */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-white flex items-center gap-3">
            <span>Aggregated Portfolio Dashboard</span>
            <span className="flex h-3 w-3 relative">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-3 w-3 bg-emerald-500"></span>
            </span>
          </h1>
          <p className="text-sm text-neutral-400 mt-1">
            Real-time live synchronization with connected MetaTrader 5 brokers & Binance accounts.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/strategies"
            className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs tracking-wide shadow-lg shadow-indigo-600/30 transition-all flex items-center gap-2"
          >
            <span>✨</span>
            <span>New Strategy</span>
          </Link>
          <Link
            href="/accounts"
            className="px-4 py-2 rounded-xl glass-panel hover:bg-white/10 text-neutral-200 font-medium text-xs tracking-wide transition-all flex items-center gap-2"
          >
            <span>🔌</span>
            <span>Connect MT5 / Broker</span>
          </Link>
        </div>
      </div>

      {/* Real-time Account Metrics Grid */}
      {loading ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 animate-pulse">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-28 glass-panel rounded-2xl"></div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard
            label="Total Balance"
            value={`$${totalBalance.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
            isPositive={true}
            badge="Broker Capital"
            icon="💵"
          />
          <StatCard
            label="Total Equity"
            value={`$${totalEquity.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
            isPositive={totalEquity >= totalBalance}
            badge="Live Capital"
            icon="🏦"
          />
          <StatCard
            label="Floating P/L"
            value={`${floatingPnl >= 0 ? "+" : ""}$${floatingPnl.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
            isPositive={floatingPnl >= 0}
            badge="Open Trades"
            icon="📊"
            highlightColor={floatingPnl >= 0 ? "text-emerald-400" : "text-red-400"}
          />
          <StatCard
            label="Used Margin"
            value={`$${totalMargin.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`}
            isPositive={false}
            badge={`Free: $${totalFreeMargin.toLocaleString(undefined, { maximumFractionDigits: 0 })}`}
            icon="🔒"
          />
          <StatCard
            label="Open Positions"
            value={summary?.open_positions || 0}
            isPositive={true}
            badge={`${summary?.active_accounts || 0} Accounts Synced`}
            icon="⚡"
          />
        </div>
      )}

      {/* Live MT5 Open Positions Section */}
      <div className="glass-panel rounded-2xl p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <span>⚡</span> Live Open Positions (MT5 & Exchanges)
            </h2>
            <p className="text-xs text-neutral-400">Auto-detected from MT5 Desktop, Mobile, and automated strategies</p>
          </div>
          <span className="text-[11px] font-mono px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
            Realtime 1s Sync
          </span>
        </div>

        {openPositions.length === 0 ? (
          <div className="text-center py-10 border border-dashed border-white/10 rounded-xl space-y-2">
            <p className="text-neutral-300 text-sm font-semibold">No active open positions</p>
            <p className="text-neutral-500 text-xs max-w-md mx-auto">
              Trades opened on your MT5 Desktop terminal, MT5 Mobile app, or via automated strategies will automatically display here in real time.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-white/5 text-neutral-400 uppercase font-mono text-[10px]">
                <tr>
                  <th className="py-3 px-4">Ticket</th>
                  <th className="py-3 px-4">Account</th>
                  <th className="py-3 px-4">Symbol</th>
                  <th className="py-3 px-4">Side</th>
                  <th className="py-3 px-4">Volume</th>
                  <th className="py-3 px-4">Entry Price</th>
                  <th className="py-3 px-4">Current Price</th>
                  <th className="py-3 px-4">SL / TP</th>
                  <th className="py-3 px-4">Floating P/L</th>
                  <th className="py-3 px-4">Open Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 font-mono text-neutral-200">
                {openPositions.map((pos) => (
                  <tr key={pos.id || pos.ticket} className="hover:bg-white/5 transition-colors">
                    <td className="py-3 px-4 font-bold text-indigo-400">#{pos.ticket || pos.id.substring(0, 8)}</td>
                    <td className="py-3 px-4 text-neutral-300 font-sans">{pos.account_label || "MT5 Account"}</td>
                    <td className="py-3 px-4 font-bold text-white">{pos.symbol}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                        pos.side?.toUpperCase() === "BUY" ? "bg-emerald-500/20 text-emerald-400" : "bg-red-500/20 text-red-400"
                      }`}>
                        {pos.side?.toUpperCase()}
                      </span>
                    </td>
                    <td className="py-3 px-4 font-bold">{pos.quantity}</td>
                    <td className="py-3 px-4">${pos.entry_price?.toFixed(2)}</td>
                    <td className="py-3 px-4">${pos.current_price?.toFixed(2) || pos.entry_price?.toFixed(2)}</td>
                    <td className="py-3 px-4 text-neutral-400">
                      {pos.sl ? pos.sl.toFixed(2) : "-"} / {pos.tp ? pos.tp.toFixed(2) : "-"}
                    </td>
                    <td className={`py-3 px-4 font-bold ${ (pos.pnl || 0) >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                      {(pos.pnl || 0) >= 0 ? "+" : ""}${(pos.pnl || 0).toFixed(2)}
                    </td>
                    <td className="py-3 px-4 text-[11px] text-neutral-400 font-sans">
                      {pos.opened_at ? new Date(pos.opened_at).toLocaleTimeString() : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Account Breakdown & Strategies */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Multi-Account Drilldown Card */}
        <div className="glass-panel rounded-2xl p-6 flex flex-col justify-between">
          <div>
            <h2 className="text-lg font-bold text-white mb-1 flex items-center gap-2">
              <span>🏦</span> Connected MT5 Accounts
            </h2>
            <p className="text-xs text-neutral-400 mb-4">Real-time live account equity & margin metrics</p>

            <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
              {summary?.per_account?.length === 0 ? (
                <div className="text-center py-8 text-neutral-500 text-xs">
                  No accounts connected yet.
                </div>
              ) : (
                summary?.per_account?.map((acc) => (
                  <div key={acc.account_id} className="p-3.5 rounded-xl bg-white/5 border border-white/5 space-y-2">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm font-bold text-white">{acc.label}</p>
                        <p className="text-[10px] text-neutral-400 uppercase font-mono">{acc.broker_type} • {acc.asset_class}</p>
                      </div>
                      <div className="text-right font-mono">
                        <p className={`text-sm font-bold ${acc.floating_pnl >= 0 ? "text-emerald-400" : "text-red-400"}`}>
                          {acc.floating_pnl >= 0 ? "+" : ""}${acc.floating_pnl.toFixed(2)}
                        </p>
                        <p className="text-[10px] text-neutral-400">{acc.open_positions} active pos</p>
                      </div>
                    </div>

                    <div className="pt-2 border-t border-white/5 grid grid-cols-2 gap-2 text-[11px] font-mono text-neutral-300">
                      <div>
                        <span className="text-neutral-500">Balance:</span> ${acc.balance.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </div>
                      <div>
                        <span className="text-neutral-500">Equity:</span> ${acc.equity.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                      </div>
                      <div>
                        <span className="text-neutral-500">Free Margin:</span> ${acc.free_margin.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                      </div>
                      <div>
                        <span className="text-neutral-500">Margin Lvl:</span> {acc.margin_level > 0 ? `${acc.margin_level.toFixed(0)}%` : "N/A"}
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          <Link
            href="/accounts"
            className="mt-4 w-full py-2 text-center text-xs font-semibold text-indigo-400 hover:text-indigo-300 transition-colors block border-t border-white/5 pt-3"
          >
            Manage Accounts & Connections →
          </Link>
        </div>

        {/* Active Strategies Matrix */}
        <div className="lg:col-span-2 glass-panel rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-lg font-bold text-white flex items-center gap-2">
                <span>⚡</span> Active Strategies & Account Links
              </h2>
              <p className="text-xs text-neutral-400">Control strategy execution across connected MT5 accounts</p>
            </div>
            <Link href="/strategies" className="text-xs font-semibold text-indigo-400 hover:text-indigo-300">
              View All Strategies →
            </Link>
          </div>

          {strategies.length === 0 ? (
            <div className="text-center py-10 border border-dashed border-white/10 rounded-xl">
              <p className="text-neutral-400 text-sm">No strategies defined yet.</p>
              <Link href="/strategies" className="mt-2 inline-block px-4 py-1.5 rounded-lg bg-indigo-600 text-xs font-medium text-white">
                Create Strategy
              </Link>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {strategies.map((strat) => (
                <div key={strat.id} className="p-4 rounded-xl bg-white/5 border border-white/10 flex flex-col justify-between">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                        {strat.strategy_type}
                      </span>
                      <h3 className="text-base font-bold text-white mt-1.5">{strat.name}</h3>
                    </div>
                    <span className={`w-2.5 h-2.5 rounded-full ${strat.is_active ? "bg-emerald-400 animate-pulse" : "bg-neutral-600"}`}></span>
                  </div>

                  <div className="mt-4 pt-3 border-t border-white/5 space-y-2">
                    <p className="text-xs text-neutral-400 font-medium">Connected Accounts:</p>
                    {accounts.length === 0 ? (
                      <p className="text-xs text-neutral-500 italic">No connected accounts.</p>
                    ) : (
                      (() => {
                        const uniqueAccounts = [];
                        const seenLabels = new Set();
                        for (const acc of accounts) {
                          if (!seenLabels.has(acc.label)) {
                            seenLabels.add(acc.label);
                            uniqueAccounts.push(acc);
                          }
                        }
                        return uniqueAccounts.map((acc) => {
                          const link = strat.account_links?.find((l) => l.account_id === acc.id);
                          const isLive = link?.is_live;
                          return (
                            <div key={acc.id} className="flex items-center justify-between text-xs py-1">
                              <span className="text-neutral-300">{acc.label}</span>
                              <button
                                onClick={() => handleToggleStrategy(strat.id, acc.id, isLive)}
                                className={`px-3 py-1 rounded-md text-[10px] font-bold tracking-wider uppercase transition-all ${
                                  isLive
                                    ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 hover:bg-emerald-500/30"
                                    : "bg-neutral-800 text-neutral-400 border border-neutral-700 hover:bg-neutral-700 hover:text-white"
                                }`}
                              >
                                {isLive ? "● LIVE" : "PAUSED"}
                              </button>
                            </div>
                          );
                        });
                      })()
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatCard({ label, value, isPositive, badge, icon, highlightColor }) {
  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between hover:border-white/20 transition-all">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">{label}</span>
        <span className="text-lg">{icon}</span>
      </div>
      <div className="mt-2">
        <p className={`text-2xl font-black font-mono tracking-tight ${highlightColor || (isPositive ? "text-emerald-400" : "text-neutral-100")}`}>
          {value}
        </p>
      </div>
      <div className="mt-3 flex items-center justify-between text-[11px] text-neutral-500">
        <span>{badge}</span>
      </div>
    </div>
  );
}
