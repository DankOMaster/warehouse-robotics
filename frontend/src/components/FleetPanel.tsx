import { Battery, Crosshair, OctagonAlert, Plus, Trash2 } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import { STATUS_COLORS } from '../types';

export function FleetPanel() {
  const state = useTwinStore((s) => s.state);
  const selectedRobotId = useTwinStore((s) => s.selectedRobotId);
  const selectRobot = useTwinStore((s) => s.selectRobot);
  const showToast = useTwinStore((s) => s.showToast);

  if (!state) return null;
  const selected = state.robots.find((r) => r.robot_id === selectedRobotId) ?? null;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-xs text-slate-400">
          Fleet Size: <strong className="font-mono text-cyan-300">{state.robots.length}</strong> / 30
        </span>
        <div className="flex gap-1.5">
          <button
            type="button"
            onClick={() => api.addRobot().then((r) => showToast(`Added ${(r as { robot_id: string }).robot_id}`))}
            className="flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/25"
          >
            <Plus className="h-3 w-3" /> Add AMR
          </button>
          <button
            type="button"
            onClick={() => api.removeRobot().then(() => showToast('Removed AMR')).catch((e) => showToast(e.message))}
            className="flex items-center gap-1 rounded border border-slate-700 bg-slate-800/60 px-2 py-1 text-[11px] text-slate-300 hover:border-rose-500/40 hover:text-rose-300"
          >
            <Trash2 className="h-3 w-3" /> Remove
          </button>
        </div>
      </div>

      {/* Selected Robot Detail Card */}
      {selected && (
        <div className="rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-3 text-xs">
          <div className="flex items-center justify-between">
            <div className="font-mono text-sm font-bold text-cyan-200">{selected.robot_id}</div>
            <span
              className="rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold"
              style={{
                backgroundColor: `${STATUS_COLORS[selected.status]}22`,
                color: STATUS_COLORS[selected.status],
                border: `1px solid ${STATUS_COLORS[selected.status]}66`,
              }}
            >
              {selected.status}
            </span>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px]">
            <span className="text-slate-400">Node: <span className="text-slate-100">{selected.at_node}</span></span>
            <span className="text-slate-400">Dest: <span className="text-slate-100">{selected.destination || '—'}</span></span>
            <span className="text-slate-400">Speed: <span className="text-cyan-300">{selected.speed_mps} m/s</span></span>
            <span className="text-slate-400">Load: <span className="text-slate-100">{selected.load_kg}/{selected.load_capacity_kg} kg</span></span>
            <span className="text-slate-400">Dist: <span className="text-slate-100">{selected.distance_traveled_m} m</span></span>
            <span className="text-slate-400">Energy: <span className="text-amber-300">{selected.energy_consumed_wh} Wh</span></span>
            <span className="text-slate-400">SKU: <span className="text-slate-100">{selected.carried_sku || '—'}</span></span>
            <span className="text-slate-400">ETA: <span className="text-emerald-300">{selected.eta_seconds !== null ? `${selected.eta_seconds}s` : '—'}</span></span>
          </div>
          <div className="mt-2.5 flex gap-1.5">
            <button
              type="button"
              onClick={() => selectRobot(selected.robot_id, true)}
              className="flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/20 py-1 text-[11px] text-cyan-200 hover:bg-cyan-500/30"
            >
              <Crosshair className="h-3 w-3" /> Follow Cam
            </button>
            <button
              type="button"
              onClick={() =>
                api
                  .setRobotEstop(selected.robot_id, !selected.estop)
                  .then(() => showToast(`${selected.robot_id} ${selected.estop ? 'resumed' : 'e-stopped'}`))
              }
              className={`flex flex-1 items-center justify-center gap-1 rounded py-1 text-[11px] ${
                selected.estop ? 'bg-emerald-500/20 text-emerald-300' : 'bg-rose-500/20 text-rose-300'
              }`}
            >
              <OctagonAlert className="h-3 w-3" /> {selected.estop ? 'Clear E-Stop' : 'E-Stop'}
            </button>
          </div>
          {selected.task_history.length > 0 && (
            <div className="mt-2.5 border-t border-slate-800 pt-2">
              <div className="mb-1 text-[10px] uppercase tracking-wider text-slate-400">Task History</div>
              <div className="space-y-1">
                {selected.task_history.slice(0, 4).map((h) => (
                  <div key={h.order_id} className="flex justify-between font-mono text-[10px] text-slate-300">
                    <span>{h.order_id} ({h.pickup_node}→{h.dropoff_node})</span>
                    <span className="text-emerald-400">{h.duration_s}s</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Fleet List */}
      <div className="scrollbar-thin max-h-[420px] space-y-1.5 overflow-y-auto pr-1">
        {state.robots.map((bot) => {
          const isSel = selectedRobotId === bot.robot_id;
          const color = STATUS_COLORS[bot.status] ?? '#64748b';
          const battColor = bot.battery_pct < 25 ? 'bg-rose-500' : bot.battery_pct < 45 ? 'bg-amber-400' : 'bg-emerald-400';
          return (
            <div
              key={bot.robot_id}
              onClick={() => selectRobot(bot.robot_id)}
              className={`cursor-pointer rounded-lg border p-2 transition ${
                isSel ? 'border-cyan-400/70 bg-cyan-500/10' : 'border-slate-800/90 bg-[#080d16] hover:border-slate-700'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color, boxShadow: `0 0 6px ${color}` }} />
                  <span className="font-mono text-xs font-semibold text-slate-100">{bot.robot_id}</span>
                  <span className="font-mono text-[10px] text-slate-500">@{bot.at_node}</span>
                </div>
                <span className="font-mono text-[9px] uppercase tracking-wider" style={{ color }}>
                  {bot.status.replace('_', ' ')}
                </span>
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <Battery className="h-3 w-3 text-slate-500" />
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div className={`h-full transition-all ${battColor}`} style={{ width: `${bot.battery_pct}%` }} />
                </div>
                <span className="w-10 text-right font-mono text-[10px] text-slate-300">{bot.battery_pct}%</span>
              </div>
              {bot.current_order_id && (
                <div className="mt-1 flex justify-between font-mono text-[10px] text-slate-400">
                  <span>{bot.current_order_id} {bot.carried_sku ? `· ${bot.carried_sku}` : ''}</span>
                  <span className="text-cyan-300">→ {bot.destination}</span>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
