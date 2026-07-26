"use client";

export default function StatCard({ label, value, isPositive, badge, icon }) {
  return (
    <div className="glass-panel rounded-2xl p-5 flex flex-col justify-between hover:border-white/20 transition-all group">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-neutral-400 uppercase tracking-wider">{label}</span>
        <span className="text-xl group-hover:scale-110 transition-transform">{icon}</span>
      </div>
      <div className="mt-3">
        <p className={`text-2xl font-black font-mono tracking-tight ${isPositive ? "text-emerald-400" : (isPositive === false ? "text-red-400" : "text-white")}`}>
          {value}
        </p>
      </div>
      {badge && (
        <div className="mt-3 pt-2 border-t border-white/5 flex items-center justify-between text-[11px] text-neutral-400">
          <span>{badge}</span>
        </div>
      )}
    </div>
  );
}
