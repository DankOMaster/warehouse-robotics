import { GitMerge, Radio, RefreshCw, ShieldAlert } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

export function CoordinationPanel() {
  const state = useTwinStore((s) => s.state);
  const showToast = useTwinStore((s) => s.showToast);

  const coord = state?.coordination;
  if (!coord) return <div className="p-3 text-xs text-slate-400">Loading coordination telemetry…</div>;

  const reassign = async () => {
    const res = await api.reassignStalled();
    showToast(`Reassigned ${res.count} stalled task(s)`);
  };

  return (
    <div className="space-y-3 text-xs">
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-lg border border-slate-800 bg-[#080d16] p-2.5">
          <div className="text-[10px] uppercase text-slate-400">Shared Map</div>
          <div className="mt-0.5 font-mono text-base font-bold text-cyan-300">v{coord.shared_map_version}</div>
        </div>
        <div className="rounded-lg border border-slate-800 bg-[#080d16] p-2.5">
          <div className="text-[10px] uppercase text-slate-400">Intersections</div>
          <div className="mt-0.5 font-mono text-base font-bold text-blue-300">{coord.intersection_count}</div>
        </div>
      </div>

      <button
        type="button"
        onClick={reassign}
        className="flex w-full items-center justify-center gap-1.5 rounded border border-cyan-500/40 bg-cyan-500/15 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-500/25"
      >
        <RefreshCw className="h-3.5 w-3.5" /> Dynamic Task Reassignment
      </button>

      {/* Predicted Horizon Conflicts */}
      <div className="rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-300">
          <ShieldAlert className="h-3.5 w-3.5" /> Predicted Conflicts (3-Step Horizon)
        </div>
        <div className="space-y-1.5">
          {coord.predicted_conflicts.slice(0, 6).map((c) => (
            <div key={c.node_id} className="rounded border border-amber-500/30 bg-amber-950/15 px-2 py-1.5 font-mono text-[10px]">
              <div className="flex justify-between">
                <span className="font-semibold text-amber-200">{c.node_id}</span>
                <span className={c.risk === 'high' ? 'text-rose-400' : 'text-amber-300'}>{c.risk.toUpperCase()}</span>
              </div>
              <div className="text-slate-400">
                Winner: <span className="text-emerald-300">{c.winner}</span> · {c.contenders.map((x) => `${x.robot_id}(P${x.priority})`).join(', ')}
              </div>
            </div>
          ))}
          {coord.predicted_conflicts.length === 0 && (
            <div className="text-[11px] text-emerald-400/80">No near-horizon path conflicts predicted.</div>
          )}
        </div>
      </div>

      {/* Intersection Tokens */}
      <div className="rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300">
          <GitMerge className="h-3.5 w-3.5 text-cyan-400" /> Active Intersection Priority Tokens
        </div>
        <div className="flex flex-wrap gap-1.5">
          {coord.active_intersection_tokens.map((tok) => (
            <span key={tok.node_id} className="rounded border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              {tok.node_id}: <strong className="text-cyan-300">{tok.holder}</strong>
            </span>
          ))}
          {coord.active_intersection_tokens.length === 0 && (
            <span className="text-[11px] text-slate-500">All intersections clear.</span>
          )}
        </div>
      </div>

      {/* Simulated Robot-to-Robot Comms */}
      <div className="rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300">
          <Radio className="h-3.5 w-3.5 text-emerald-400" /> Robot-to-robot message log (simulated)
        </div>
        <div className="scrollbar-thin max-h-48 space-y-1 overflow-y-auto pr-1 font-mono text-[10px]">
          {coord.comms_log.map((m, i) => (
            <div key={i} className="rounded border border-slate-800/80 bg-slate-900/50 px-2 py-1">
              <div className="flex justify-between text-[9px]">
                <span className="text-cyan-400">{m.type}</span>
                <span className="text-slate-500">t={m.t}s</span>
              </div>
              <div className="text-slate-300">
                {m.from} → {m.to}: {m.summary}
              </div>
            </div>
          ))}
          {coord.comms_log.length === 0 && (
            <div className="text-[11px] text-slate-500">No coordination messages yet.</div>
          )}
        </div>
      </div>
    </div>
  );
}
