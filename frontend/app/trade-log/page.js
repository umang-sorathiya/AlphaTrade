"use client";
import { useEffect, useState } from "react";
import { listTrades, listAccounts } from "../../lib/api";

export default function TradeLogPage() {
  const [trades, setTrades] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [selectedAccount, setSelectedAccount] = useState("all");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 1000); // 1-second live polling
    return () => clearInterval(interval);
  }, [selectedAccount]);

  const loadData = async () => {
    try {
      const [tradeRes, accRes] = await Promise.all([
        listTrades(selectedAccount === "all" ? null : selectedAccount),
        listAccounts(),
      ]);
      setTrades(tradeRes.trades || []);
      setAccounts(accRes.accounts || []);
    } catch (e) {
      console.error("Failed to load trade log", e);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header & Filter */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-white flex items-center gap-3">
            <span>Trade Log & Audit Trail</span>
            <span className="text-[11px] font-mono font-normal px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              ● Live Sync
            </span>
          </h1>
          <p className="text-sm text-neutral-400 mt-1">
            Complete order audit trail for every signal executed across connected MT5 terminals & crypto exchanges.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs font-medium text-neutral-400">Filter Account:</label>
          <select
            value={selectedAccount}
            onChange={(e) => setSelectedAccount(e.target.value)}
            className="px-3 py-1.5 rounded-xl bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
          >
            <option value="all">All Accounts (Aggregated)</option>
            {accounts.map((acc) => (
              <option key={acc.id} value={acc.id}>
                {acc.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Trade Audit Log Table */}
      <div className="glass-panel rounded-2xl overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-neutral-400 text-sm animate-pulse">
            Loading order audit trail...
          </div>
        ) : trades.length === 0 ? (
          <div className="p-16 text-center text-neutral-400 space-y-2">
            <p className="text-base font-semibold text-neutral-300">No trades recorded yet</p>
            <p className="text-xs text-neutral-500">
              When trades are opened/closed on MT5 or live strategies generate signals, orders will appear here automatically in real time.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-white/5 text-neutral-400 uppercase font-mono tracking-wider border-b border-white/10 text-[10px]">
                <tr>
                  <th className="py-3.5 px-4">Ticket</th>
                  <th className="py-3.5 px-4">Timestamp</th>
                  <th className="py-3.5 px-4">Account</th>
                  <th className="py-3.5 px-4">Strategy</th>
                  <th className="py-3.5 px-4">Symbol</th>
                  <th className="py-3.5 px-4">Side</th>
                  <th className="py-3.5 px-4">Volume</th>
                  <th className="py-3.5 px-4">Entry / Current / Exit</th>
                  <th className="py-3.5 px-4">SL / TP</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4 text-right">P&L</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5 font-mono">
                {trades.map((t) => (
                  <tr key={t.id} className="hover:bg-white/5 transition-colors">
                    <td className="py-3 px-4 text-indigo-400 font-bold">
                      #{t.ticket || t.id.substring(0, 8)}
                    </td>
                    <td className="py-3 px-4 text-neutral-400 whitespace-nowrap text-[11px] font-sans">
                      {t.opened_at ? new Date(t.opened_at).toLocaleString() : "-"}
                    </td>
                    <td className="py-3 px-4 font-semibold text-white font-sans">
                      {t.account_label || t.account_id?.substring(0, 8)}
                    </td>
                    <td className="py-3 px-4 text-indigo-300 font-sans">
                      {t.strategy_name || "Manual / MT5 Terminal"}
                    </td>
                    <td className="py-3 px-4 font-bold text-neutral-200">
                      {t.symbol}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        t.side?.toLowerCase() === "buy"
                          ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                          : "bg-red-500/20 text-red-400 border border-red-500/30"
                      }`}>
                        {t.side}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-neutral-300 font-bold">
                      {t.quantity}
                    </td>
                    <td className="py-3 px-4 text-neutral-300 whitespace-nowrap">
                      ${t.entry_price ? t.entry_price.toFixed(2) : "-"}
                      {t.status === "open" ? (
                        <span className="text-neutral-400"> → ${t.current_price ? t.current_price.toFixed(2) : t.entry_price?.toFixed(2)}</span>
                      ) : (
                        t.exit_price ? <span className="text-neutral-400"> → ${t.exit_price.toFixed(2)}</span> : ""
                      )}
                    </td>
                    <td className="py-3 px-4 text-neutral-400">
                      {t.sl ? t.sl.toFixed(2) : "-"} / {t.tp ? t.tp.toFixed(2) : "-"}
                    </td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] uppercase font-bold ${
                        t.status === "open" ? "bg-indigo-500/20 text-indigo-300 border border-indigo-500/30" : (t.status === "closed" ? "bg-neutral-800 text-neutral-300 border border-neutral-700" : "bg-red-500/20 text-red-400")
                      }`}>
                        {t.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right font-bold font-mono">
                      {t.pnl != null ? (
                        <span className={t.pnl >= 0 ? "text-emerald-400" : "text-red-400"}>
                          {t.pnl >= 0 ? "+" : ""}${t.pnl.toFixed(2)}
                        </span>
                      ) : (
                        <span className="text-neutral-500">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
