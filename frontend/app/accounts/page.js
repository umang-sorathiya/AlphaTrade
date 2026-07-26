"use client";
import { useEffect, useState } from "react";
import { listAccounts, createAccount, removeAccount, testAccountConnection } from "../../lib/api";

export default function AccountsPage() {
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  // Form State
  const [label, setLabel] = useState("");
  const [brokerType, setBrokerType] = useState("mt5");
  const [assetClass, setAssetClass] = useState("gold");

  // Direct Native MT5 Fields
  const [mt5Login, setMt5Login] = useState("");
  const [mt5Password, setMt5Password] = useState("");
  const [mt5Server, setMt5Server] = useState("Exness-MT5Real");

  // Binance CCXT Specific Fields
  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");

  useEffect(() => {
    loadAccounts();
  }, []);

  const loadAccounts = async () => {
    try {
      const res = await listAccounts();
      setAccounts(res.accounts || []);
    } catch (e) {
      console.error("Failed to load accounts", e);
    } finally {
      setLoading(false);
    }
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const payload = brokerType === "mt5" ? {
        broker_type: "mt5",
        mt5_login: mt5Login,
        mt5_password: mt5Password,
        mt5_server: mt5Server
      } : {
        broker_type: "binance",
        api_key: apiKey,
        api_secret: apiSecret
      };

      const res = await testAccountConnection(payload);
      setTestResult(res);
    } catch (err) {
      setTestResult({ status: "failed", error: err.message });
    } finally {
      setTesting(false);
    }
  };

  const handleCreateAccount = async (e) => {
    e.preventDefault();
    if (!label) return alert("Account Label is required");

    if (brokerType === "mt5" && (!mt5Login || !mt5Server)) {
      return alert("MT5 Login and Server Name are required");
    }
    if (brokerType === "binance" && (!apiKey || !apiSecret)) {
      return alert("API Key and Secret are required");
    }

    try {
      const payload = {
        label,
        broker_type: brokerType,
        asset_class: assetClass,
        mt5_login: mt5Login,
        mt5_password: mt5Password,
        mt5_server: mt5Server,
        api_key: apiKey || mt5Login,
        api_secret: apiSecret || mt5Server
      };

      await createAccount(payload);
      setShowModal(false);
      resetForm();
      loadAccounts();
    } catch (err) {
      alert("Failed to connect account: " + err.message);
    }
  };

  const resetForm = () => {
    setLabel("");
    setMt5Login("");
    setMt5Password("");
    setMt5Server("Exness-MT5Real");
    setApiKey("");
    setApiSecret("");
    setTestResult(null);
  };

  const handleRemoveAccount = async (id) => {
    if (!confirm("Are you sure you want to disconnect this account? Trade history will be preserved.")) return;
    try {
      await removeAccount(id);
      loadAccounts();
    } catch (e) {
      alert("Removal failed: " + e.message);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-extrabold text-white">Broker & Exchange Accounts</h1>
          <p className="text-sm text-neutral-400 mt-1">
            Connect MT5 brokers directly (Exness, FTMO, IC Markets) and Binance/CCXT crypto accounts without MetaApi subscriptions.
          </p>
        </div>
        <button
          onClick={() => { resetForm(); setShowModal(true); }}
          className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs shadow-lg shadow-indigo-600/30 transition-all flex items-center gap-2"
        >
          <span>🔑</span>
          <span>Connect Broker Account</span>
        </button>
      </div>

      {/* Account List Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 animate-pulse">
          <div className="h-44 glass-panel rounded-2xl"></div>
          <div className="h-44 glass-panel rounded-2xl"></div>
        </div>
      ) : accounts.length === 0 ? (
        <div className="text-center py-16 glass-panel rounded-2xl space-y-3">
          <p className="text-lg font-semibold text-neutral-300">No broker or exchange accounts connected</p>
          <p className="text-xs text-neutral-400 max-w-md mx-auto">
            Connect your MetaTrader 5 (MT5) broker or Binance exchange credentials directly to start automated strategy execution.
          </p>
          <button
            onClick={() => { resetForm(); setShowModal(true); }}
            className="px-4 py-2 rounded-xl bg-indigo-600 text-white text-xs font-semibold"
          >
            Connect First Account
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {accounts.map((acc) => (
            <div key={acc.id} className="glass-panel rounded-2xl p-6 flex flex-col justify-between space-y-4 hover:border-white/20 transition-all">
              <div>
                <div className="flex items-center justify-between">
                  <span className={`text-[10px] font-mono font-bold uppercase px-2.5 py-1 rounded-md border ${
                    acc.broker_type === "mt5"
                      ? "bg-amber-500/10 text-amber-400 border-amber-500/20"
                      : "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                  }`}>
                    {acc.asset_class} • {acc.broker_type.toUpperCase()} (NATIVE)
                  </span>
                  <button
                    onClick={() => handleRemoveAccount(acc.id)}
                    className="text-xs text-neutral-500 hover:text-red-400 transition-colors"
                  >
                    Disconnect
                  </button>
                </div>
                <h2 className="text-xl font-bold text-white mt-3">{acc.label}</h2>
                <p className="text-xs text-neutral-400 font-mono mt-0.5">
                  ID: {acc.id.substring(0, 13)}...
                </p>
              </div>

              <div className="pt-3 border-t border-white/10 space-y-2 text-xs text-neutral-300">
                <div className="flex justify-between">
                  <span className="text-neutral-500">Encryption:</span>
                  <span className="text-indigo-400 font-mono">AES-256 (Fernet)</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-neutral-500">Max Pos Size:</span>
                  <span className="font-mono">{acc.risk_limits?.max_position_size || 1.0} lots/units</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-neutral-500">Max Daily Loss:</span>
                  <span className="font-mono text-red-400">${acc.risk_limits?.max_daily_loss || 200.0}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Connect Account Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="glass-panel rounded-2xl max-w-lg w-full p-6 space-y-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-bold text-white">Connect Broker / Exchange</h2>
                <p className="text-xs text-neutral-400">Direct MT5 connection (native, zero subscription) or Binance crypto</p>
              </div>
              <button onClick={() => setShowModal(false)} className="text-neutral-400 hover:text-white font-bold">✕</button>
            </div>

            <form onSubmit={handleCreateAccount} className="space-y-4">
              {/* Asset Class & Integration Selection */}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-neutral-300 mb-1">Asset Class</label>
                  <select
                    value={assetClass}
                    onChange={(e) => {
                      const val = e.target.value;
                      setAssetClass(val);
                      if (val === "gold" || val === "forex") setBrokerType("mt5");
                      else setBrokerType("binance");
                    }}
                    className="w-full px-3 py-2 rounded-xl bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none"
                  >
                    <option value="gold">Forex / Gold (MT5)</option>
                    <option value="crypto">Crypto</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-neutral-300 mb-1">Broker Integration</label>
                  <select
                    value={brokerType}
                    onChange={(e) => {
                      const val = e.target.value;
                      setBrokerType(val);
                      if (val === "mt5" && assetClass === "crypto") setAssetClass("gold");
                    }}
                    className="w-full px-3 py-2 rounded-xl bg-neutral-900 border border-white/10 text-white text-xs focus:outline-none"
                  >
                    <option value="mt5">Direct MT5 (Native)</option>
                    <option value="binance">Binance (CCXT)</option>
                  </select>
                </div>
              </div>

              {/* Account Label */}
              <div>
                <label className="block text-xs font-medium text-neutral-300 mb-1">Account Label</label>
                <input
                  type="text"
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  placeholder={brokerType === "mt5" ? 'e.g. "Exness Real Gold MT5"' : 'e.g. "Binance Futures Main"'}
                  className="w-full px-3 py-2 rounded-xl bg-white/5 border border-white/10 text-white text-sm focus:outline-none focus:border-indigo-500"
                  required
                />
              </div>

              {/* Direct MT5 Form Fields */}
              {brokerType === "mt5" ? (
                <div className="space-y-3 p-4 rounded-xl bg-amber-500/5 border border-amber-500/10">
                  <div className="text-xs font-semibold text-amber-400 flex items-center gap-1.5 mb-2">
                    <span>⚡</span> Direct MetaTrader 5 Login Credentials
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-neutral-300 mb-1">MT5 Account Login (Account Number)</label>
                    <input
                      type="text"
                      value={mt5Login}
                      onChange={(e) => setMt5Login(e.target.value)}
                      placeholder="e.g. 50123984"
                      className="w-full px-3 py-2 rounded-xl bg-black/40 border border-white/10 text-white text-xs focus:outline-none font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-neutral-300 mb-1">MT5 Trader / Investor Password</label>
                    <input
                      type="password"
                      value={mt5Password}
                      onChange={(e) => setMt5Password(e.target.value)}
                      placeholder="Enter MT5 password"
                      className="w-full px-3 py-2 rounded-xl bg-black/40 border border-white/10 text-white text-xs focus:outline-none font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-neutral-300 mb-1">MT5 Broker Server Name</label>
                    <input
                      type="text"
                      value={mt5Server}
                      onChange={(e) => setMt5Server(e.target.value)}
                      placeholder="e.g. Exness-MT5Real, FTMO-Server, ICMarkets-Live"
                      className="w-full px-3 py-2 rounded-xl bg-black/40 border border-white/10 text-white text-xs focus:outline-none font-mono"
                      required
                    />
                  </div>
                </div>
              ) : (
                /* Binance (CCXT) Form Fields */
                <div className="space-y-3 p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/10">
                  <div className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5 mb-2">
                    <span>⚡</span> Binance Exchange Settings
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-neutral-300 mb-1">Exchange API Key</label>
                    <input
                      type="password"
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder="Enter Binance API key"
                      className="w-full px-3 py-2 rounded-xl bg-black/40 border border-white/10 text-white text-xs focus:outline-none focus:border-emerald-500 font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-neutral-300 mb-1">Exchange API Secret</label>
                    <input
                      type="password"
                      value={apiSecret}
                      onChange={(e) => setApiSecret(e.target.value)}
                      placeholder="Enter Binance API secret"
                      className="w-full px-3 py-2 rounded-xl bg-black/40 border border-white/10 text-white text-xs focus:outline-none focus:border-emerald-500 font-mono"
                      required
                    />
                  </div>
                </div>
              )}

              {/* Connection Test Result Badge */}
              {testResult && (
                <div className={`p-3 rounded-xl text-xs flex items-center justify-between border ${
                  testResult.status === "connected"
                    ? "bg-emerald-500/10 border-emerald-500/20 text-emerald-300"
                    : "bg-red-500/10 border-red-500/20 text-red-300"
                }`}>
                  {testResult.status === "connected" ? (
                    <div>
                      <p className="font-semibold">✅ Connection Verified ({testResult.mode})</p>
                      <p className="text-[11px] text-neutral-400">
                        {testResult.broker} • Server: {testResult.server} • Equity: ${testResult.equity?.toLocaleString()} {testResult.currency}
                      </p>
                    </div>
                  ) : (
                    <div>
                      <p className="font-semibold">❌ Connection Failed</p>
                      <p className="text-[11px] text-neutral-400">{testResult.error}</p>
                    </div>
                  )}
                </div>
              )}

              <p className="text-[11px] text-neutral-400 italic">
                🔒 All broker credentials are encrypted at rest with AES-256 before database insertion.
              </p>

              <div className="flex items-center justify-between pt-3 border-t border-white/10">
                <button
                  type="button"
                  onClick={handleTestConnection}
                  disabled={testing}
                  className="px-3 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white text-xs font-semibold flex items-center gap-1.5 transition-all"
                >
                  {testing ? (
                    <span>Testing Direct Connection...</span>
                  ) : (
                    <>
                      <span>🔍</span> Test Connection
                    </>
                  )}
                </button>

                <div className="flex gap-2">
                  <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl text-xs text-neutral-400 hover:text-white">Cancel</button>
                  <button type="submit" className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs transition-all">Save & Connect</button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
