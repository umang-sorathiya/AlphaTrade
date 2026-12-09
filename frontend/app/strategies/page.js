"use client";
import { useEffect, useState } from "react";
import { listStrategies, createStrategy, updateStrategy, deleteStrategy, listAccounts, toggleLive, runBacktest } from "../../lib/api";

const DEMO_USER_ID = "demo-user";

export default function StrategiesPage() {
  const [strategies, setStrategies] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editingStrategyId, setEditingStrategyId] = useState(null);

  // New Strategy Form State
  const [name, setName] = useState("");
  const [strategyType, setStrategyType] = useState("indicator");
  const [indicator, setIndicator] = useState("rsi");
  const [period, setPeriod] = useState(14);
  const [buyBelow, setBuyBelow] = useState(30);
  const [sellAbove, setSellAbove] = useState(70);
  const [fastPeriod, setFastPeriod] = useState(10);
  const [slowPeriod, setSlowPeriod] = useState(50);
  const [customScript, setCustomScript] = useState(`def generate_signal(bars, config):\n    if len(bars) < 2:\n        return 'hold'\n    if bars[-1].close > bars[-2].close * 1.01:\n        return 'buy'\n    elif bars[-1].close < bars[-2].close * 0.99:\n        return 'sell'\n    return 'hold'`);
  const [mlConfidence, setMlConfidence] = useState(0.70);
  const [lotSize, setLotSize] = useState(0.1);
  const [sl, setSl] = useState(0.0);
  const [tp, setTp] = useState(0.0);
  const [symbol, setSymbol] = useState("XAUUSD");
  const [timeframe, setTimeframe] = useState("M5");
  const [slAmount, setSlAmount] = useState(0.0);
  const [tpAmount, setTpAmount] = useState(0.0);

  // Backtest result modal state
  const [backtestResult, setBacktestResult] = useState(null);
  const [runningBacktest, setRunningBacktest] = useState(false);

  const openCreateModal = () => {
    setEditingStrategyId(null);
    setName("");
    setStrategyType("indicator");
    setIndicator("rsi");
    setPeriod(14);
    setBuyBelow(30);
    setSellAbove(70);
    setFastPeriod(10);
    setSlowPeriod(50);
    setCustomScript(`def generate_signal(bars, config):\n    if len(bars) < 2:\n        return 'hold'\n    if bars[-1].close > bars[-2].close * 1.01:\n        return 'buy'\n    elif bars[-1].close < bars[-2].close * 0.99:\n        return 'sell'\n    return 'hold'`);
    setMlConfidence(0.70);
    setLotSize(0.1);
    setSl(0.0);
    setTp(0.0);
    setSymbol("XAUUSD");
    setTimeframe("M5");
    setSlAmount(0.0);
    setTpAmount(0.0);
    setShowModal(true);
  };

  const openEditModal = (strat) => {
    setEditingStrategyId(strat.id);
    setName(strat.name);
    setStrategyType(strat.strategy_type);

    const config = strat.config || {};
    if (strat.strategy_type === "indicator") {
      setIndicator(config.indicator || "rsi");
      setPeriod(config.period || 14);
      setBuyBelow(config.buy_below || 30);
      setSellAbove(config.sell_above || 70);
      setFastPeriod(config.fast_period || 10);
      setSlowPeriod(config.slow_period || 50);
    } else if (strat.strategy_type === "custom_script") {
      setCustomScript(config.script || "");
    } else if (strat.strategy_type === "ml_model") {
      setMlConfidence(config.confidence_threshold || 0.70);
    }

    setLotSize(config.lot_size ?? 0.1);
    setSl(config.sl ?? 0.0);
    setTp(config.tp ?? 0.0);
    setSymbol(config.symbol || "XAUUSD");
    setTimeframe(config.timeframe || "M5");
    setSlAmount(config.sl_amount ?? 0.0);
    setTpAmount(config.tp_amount ?? 0.0);
    setShowModal(true);
  };

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [stratRes, accRes] = await Promise.all([
        listStrategies(DEMO_USER_ID),
        listAccounts(DEMO_USER_ID),
      ]);
      setStrategies(stratRes.strategies || []);
      setAccounts(accRes.accounts || []);
    } catch (e) {
      console.error("Failed to load strategy data", e);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveStrategy = async (e) => {
    e.preventDefault();
    if (!name) return alert("Strategy name required");

    let config = {};
    if (strategyType === "indicator") {
      config = { indicator, period: Number(period), buy_below: Number(buyBelow), sell_above: Number(sellAbove), fast_period: Number(fastPeriod), slow_period: Number(slowPeriod) };
    } else if (strategyType === "custom_script") {
      config = { script: customScript };
    } else {
      config = { model_type: "mean_reversion_ml", confidence_threshold: Number(mlConfidence) };
    }

    config.lot_size = Number(lotSize);
    config.sl = Number(sl);
    config.tp = Number(tp);
    config.symbol = symbol;
    config.timeframe = timeframe;
    config.sl_amount = Number(slAmount);
    config.tp_amount = Number(tpAmount);

    try {
      if (editingStrategyId) {
        await updateStrategy(editingStrategyId, { user_id: DEMO_USER_ID, name, strategy_type: strategyType, config });
      } else {
        await createStrategy({ user_id: DEMO_USER_ID, name, strategy_type: strategyType, config });
      }
      setShowModal(false);
      setName("");
      setEditingStrategyId(null);
      loadData();
    } catch (err) {
      alert("Failed to save strategy: " + err.message);
    }
  };

  const handleDeleteStrategy = async (id) => {
    if (!confirm("Are you sure you want to delete this strategy?")) return;
    try {
      await deleteStrategy(id, DEMO_USER_ID);
      loadData();
    } catch (e) {
      alert("Delete failed: " + e.message);
    }
  };

  const handleToggle = async (strategyId, accountId, currentLive) => {
    try {
      await toggleLive(strategyId, accountId, !currentLive);
      loadData();
    } catch (e) {
      alert("Toggle failed: " + e.message);
    }
  };

  const handleRunBacktest = async (strat) => {
    setRunningBacktest(true);
    setBacktestResult(null);
    try {
      const res = await runBacktest({
        user_id: DEMO_USER_ID,
        strategy_id: strat.id,
        strategy_type: strat.strategy_type,
        config: strat.config,
        symbol: "BTC/USDT",
        bars_count: 200,
      });
      setBacktestResult(res);
    } catch (e) {
      alert("Backtest failed: " + e.message);
    } finally {
      setRunningBacktest(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-extrabold text-white">Strategy Management</h1>
          <p className="text-sm text-neutral-400 mt-1">
            Build indicator rules, sandboxed scripts, or ML models and run backtests before enabling live trading.
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs shadow-lg shadow-indigo-600/30 transition-all flex items-center gap-2"
        >
          <span>+</span>
          <span>Build Strategy</span>
        </button>
      </div>

      {/* Strategy List */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 animate-pulse">
          <div className="h-48 glass-panel rounded-2xl"></div>
          <div className="h-48 glass-panel rounded-2xl"></div>
        </div>
      ) : strategies.length === 0 ? (
        <div className="text-center py-16 glass-panel rounded-2xl space-y-3">
          <p className="text-lg font-semibold text-neutral-300">No trading strategies created yet</p>
          <p className="text-xs text-neutral-400 max-w-md mx-auto">
            Design an indicator-based strategy, write a custom Python script, or configure an AI model.
          </p>
          <button
            onClick={openCreateModal}
            className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold"
          >
            Create Your First Strategy
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {strategies.map((strat) => (
            <div key={strat.id} className="glass-panel rounded-2xl p-6 flex flex-col justify-between space-y-4">
              <div>
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono font-bold uppercase px-2.5 py-1 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    {strat.strategy_type}
                  </span>
                  <div className="flex gap-3">
                    <button
                      onClick={() => openEditModal(strat)}
                      className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDeleteStrategy(strat.id)}
                      className="text-xs text-neutral-500 hover:text-red-400 transition-colors"
                    >
                      Delete
                    </button>
                  </div>
                </div>
                <h2 className="text-xl font-bold text-white mt-2">{strat.name}</h2>

                {/* Config Details Preview */}
                <div className="mt-3 p-3 rounded-xl bg-black/30 border border-white/5 text-xs text-neutral-300 font-mono space-y-1">
                  {strat.strategy_type === "indicator" && (
                    <>
                      <p>Indicator: <span className="text-indigo-400">{strat.config.indicator?.toUpperCase()}</span></p>
                      <p>Period: {strat.config.period} | Buy Below: {strat.config.buy_below} | Sell Above: {strat.config.sell_above}</p>
                    </>
                  )}
                  {strat.strategy_type === "custom_script" && (
                    <p className="truncate">Python Script: {strat.config.script?.split("\n")[0]}</p>
                  )}
                  {strat.strategy_type === "ml_model" && (
                    <p>Model: MeanReversion ML | Conf Threshold: {strat.config.confidence_threshold}</p>
                  )}
                  {(strat.config.lot_size !== undefined || strat.config.sl !== undefined || strat.config.tp !== undefined || strat.config.symbol !== undefined || strat.config.timeframe !== undefined || strat.config.sl_amount !== undefined || strat.config.tp_amount !== undefined) && (
                    <div className="pt-1.5 mt-1.5 border-t border-white/5 text-[11px] text-neutral-400">
                      Sym: <span className="text-neutral-200">{strat.config.symbol ?? "XAUUSD"}</span> | TF: <span className="text-neutral-200">{strat.config.timeframe ?? "M5"}</span> | Lot: <span className="text-neutral-200">{strat.config.lot_size ?? "N/A"}</span> | SL: <span className="text-neutral-200">{strat.config.sl_amount ? `$${strat.config.sl_amount}` : (strat.config.sl ?? 0)}</span> | TP: <span className="text-neutral-200">{strat.config.tp_amount ? `$${strat.config.tp_amount}` : (strat.config.tp ?? 0)}</span>
                    </div>
                  )}
                </div>
              </div>

              {/* Action Buttons & Account Toggles */}
              <div className="space-y-3 pt-3 border-t border-white/10">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-neutral-400">Account Live Toggles:</span>
                  <button
                    onClick={() => handleRunBacktest(strat)}
                    disabled={runningBacktest}
                    className="px-3 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-white text-xs font-medium transition-all"
                  >
                    {runningBacktest ? "Backtesting..." : "🧪 Run Backtest"}
                  </button>
                </div>

                {accounts.length === 0 ? (
                  <p className="text-xs text-neutral-500 italic">No connected broker accounts available.</p>
                ) : (
                  accounts.map((acc) => {
                    const link = strat.account_links?.find((l) => l.account_id === acc.id);
                    const isLive = link?.is_live;
                    return (
                      <div key={acc.id} className="flex items-center justify-between p-2 rounded-lg bg-white/5 border border-white/5 text-xs">
                        <span className="text-neutral-200 font-medium">{acc.label} ({acc.asset_class})</span>
                        <button
                          onClick={() => handleToggle(strat.id, acc.id, isLive)}
                          className={`px-3 py-1 rounded-md text-[10px] font-bold uppercase transition-all ${
                            isLive
                              ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40"
                              : "bg-neutral-800 text-neutral-400 border border-neutral-700 hover:text-white"
                          }`}
                        >
                          {isLive ? "LIVE ENABLED" : "ENABLE LIVE"}
                        </button>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Backtest Result Modal */}
      {backtestResult && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="glass-panel-glow rounded-2xl max-w-2xl w-full p-6 space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-white flex items-center gap-2">
                  <span>🧪</span> Event-Driven Backtest Results
                </h2>
                <p className="text-xs text-neutral-400">Simulated bar-by-bar walk on 200 historical candles</p>
              </div>
              <button
                onClick={() => setBacktestResult(null)}
                className="text-neutral-400 hover:text-white font-bold text-lg"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="p-3 rounded-xl bg-white/5 border border-white/10 text-center">
                <p className="text-[10px] text-neutral-400 uppercase">Win Rate</p>
                <p className="text-lg font-bold font-mono text-emerald-400">
                  {((backtestResult.win_rate || 0) * 100).toFixed(1)}%
                </p>
              </div>
              <div className="p-3 rounded-xl bg-white/5 border border-white/10 text-center">
                <p className="text-[10px] text-neutral-400 uppercase">Max Drawdown</p>
                <p className="text-lg font-bold font-mono text-red-400">
                  {((backtestResult.max_drawdown || 0) * 100).toFixed(1)}%
                </p>
              </div>
              <div className="p-3 rounded-xl bg-white/5 border border-white/10 text-center">
                <p className="text-[10px] text-neutral-400 uppercase">Sharpe Ratio</p>
                <p className="text-lg font-bold font-mono text-indigo-400">
                  {(backtestResult.sharpe_ratio || 0).toFixed(2)}
                </p>
              </div>
            </div>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-neutral-300">Trade Execution Log ({backtestResult.trades?.length || 0} Trades):</h3>
              <div className="max-h-44 overflow-y-auto space-y-1.5 pr-1">
                {backtestResult.trades?.map((t, idx) => (
                  <div key={idx} className="p-2 rounded-lg bg-black/40 border border-white/5 text-xs flex items-center justify-between font-mono">
                    <span className="text-neutral-400">Entry: ${t.entry} → Exit: ${t.exit}</span>
                    <span className={t.pnl >= 0 ? "text-emerald-400 font-bold" : "text-red-400 font-bold"}>
                      {t.pnl >= 0 ? "+" : ""}${t.pnl.toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <button
              onClick={() => setBacktestResult(null)}
              className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs tracking-wide"
            >
              Close Results
            </button>
          </div>
        </div>
      )}

      {/* Create Strategy Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="glass-panel rounded-2xl max-w-lg w-full p-6 space-y-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-bold text-white">{editingStrategyId ? "Edit Strategy" : "Create Trading Strategy"}</h2>
              <button onClick={() => setShowModal(false)} className="text-neutral-400 hover:text-white font-bold">✕</button>
            </div>

            <form onSubmit={handleSaveStrategy} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-neutral-300 mb-1">Strategy Name</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. BTC Golden Cross / RSI Scalper"
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-sm focus:outline-none focus:border-indigo-500"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-neutral-300 mb-1">Strategy Type (3 Supported Types)</label>
                <select
                  value={strategyType}
                  onChange={(e) => setStrategyType(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-neutral-900 border border-white/10 text-white text-sm focus:outline-none focus:border-indigo-500"
                >
                  <option value="indicator">1. Indicator-based Rules (RSI, MA, MACD, BB)</option>
                  <option value="custom_script">2. Custom Script (Sandboxed Python)</option>
                  <option value="ml_model">3. ML / AI Signal Strategy</option>
                </select>
              </div>

              {strategyType === "indicator" && (
                <div className="space-y-3 p-4 rounded-xl bg-white/5 border border-white/5">
                  <div>
                    <label className="block text-xs font-medium text-neutral-400 mb-1">Indicator Selection</label>
                    <select
                      value={indicator}
                      onChange={(e) => setIndicator(e.target.value)}
                      className="w-full px-3 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs"
                    >
                      <option value="rsi">Relative Strength Index (RSI)</option>
                      <option value="ma_cross">Moving Average Crossover (SMA/EMA)</option>
                      <option value="macd">MACD (Moving Average Convergence Divergence)</option>
                      <option value="bollinger">Bollinger Bands</option>
                    </select>
                  </div>

                  {indicator === "rsi" && (
                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="text-[10px] text-neutral-400">Period</label>
                        <input type="number" value={period} onChange={(e) => setPeriod(e.target.value)} className="w-full px-2 py-1 rounded bg-neutral-900 text-xs text-white border border-white/10" />
                      </div>
                      <div>
                        <label className="text-[10px] text-neutral-400">Buy Below</label>
                        <input type="number" value={buyBelow} onChange={(e) => setBuyBelow(e.target.value)} className="w-full px-2 py-1 rounded bg-neutral-900 text-xs text-white border border-white/10" />
                      </div>
                      <div>
                        <label className="text-[10px] text-neutral-400">Sell Above</label>
                        <input type="number" value={sellAbove} onChange={(e) => setSellAbove(e.target.value)} className="w-full px-2 py-1 rounded bg-neutral-900 text-xs text-white border border-white/10" />
                      </div>
                    </div>
                  )}
                </div>
              )}

              {strategyType === "custom_script" && (
                <div>
                  <label className="block text-xs font-medium text-neutral-300 mb-1">Sandboxed Python Script Code</label>
                  <textarea
                    rows={6}
                    value={customScript}
                    onChange={(e) => setCustomScript(e.target.value)}
                    className="w-full p-3 rounded-xl bg-black/50 border border-white/10 font-mono text-xs text-indigo-300 focus:outline-none focus:border-indigo-500"
                  />
                </div>
              )}

              {strategyType === "ml_model" && (
                <div className="space-y-3 p-4 rounded-xl bg-white/5 border border-white/5">
                  <p className="text-xs text-neutral-300 font-medium">AI Feature Predictor Configuration</p>
                  <div>
                    <label className="block text-[10px] text-neutral-400">Confidence Threshold ({mlConfidence})</label>
                    <input
                      type="range" min="0.5" max="0.95" step="0.05"
                      value={mlConfidence}
                      onChange={(e) => setMlConfidence(e.target.value)}
                      className="w-full accent-indigo-500"
                    />
                  </div>
                </div>
              )}

              <div className="border-t border-white/10 pt-4 space-y-3">
                <p className="text-xs font-semibold text-neutral-300">Asset & Timeframe Selection</p>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Symbol</label>
                    <select
                      value={symbol}
                      onChange={(e) => setSymbol(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    >
                      <option value="XAUUSD">XAUUSD</option>
                      <option value="BTCUSD">BTCUSD</option>
                      <option value="ETHUSD">ETHUSD</option>
                      <option value="EURUSD">EURUSD</option>
                      <option value="GBPUSD">GBPUSD</option>
                      <option value="USDJPY">USDJPY</option>
                      <option value="NAS100">NAS100</option>
                      <option value="US30">US30</option>
                      <option value="US500">US500</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Timeframe</label>
                    <select
                      value={timeframe}
                      onChange={(e) => setTimeframe(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    >
                      <option value="M1">M1</option>
                      <option value="M5">M5</option>
                      <option value="M15">M15</option>
                      <option value="M30">M30</option>
                      <option value="H1">H1</option>
                      <option value="H4">H4</option>
                      <option value="D1">D1</option>
                    </select>
                  </div>
                </div>
              </div>

              <div className="border-t border-white/10 pt-4 space-y-3">
                <p className="text-xs font-semibold text-neutral-300">Execution Parameters</p>
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Lot Size</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={lotSize}
                      onChange={(e) => setLotSize(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Stop Loss (Points)</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      value={sl}
                      onChange={(e) => setSl(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Take Profit (Points)</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      value={tp}
                      onChange={(e) => setTp(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 mt-2">
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Stop Loss (Monetary Risk, e.g. $10)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={slAmount}
                      onChange={(e) => setSlAmount(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] text-neutral-400 mb-1">Take Profit (Target Profit, e.g. $20)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0"
                      value={tpAmount}
                      onChange={(e) => setTpAmount(e.target.value)}
                      className="w-full px-2.5 py-1.5 rounded-lg bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none focus:border-indigo-500"
                    />
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl text-xs text-neutral-400 hover:text-white">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-semibold text-xs">Save Strategy</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
