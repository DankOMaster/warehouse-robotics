import { useEffect, useState } from 'react';
import { BatteryCharging, Bot, Building2, CheckCircle2, Clock, PackageCheck, Zap } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import { pct } from '../format';
import type { CrossWarehouseReport } from '../types';

export function OverviewPanel() {
  const state = useTwinStore((s) => s.state);
  const showToast = useTwinStore((s) => s.showToast);
  const [multiSite, setMultiSite] = useState<CrossWarehouseReport | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await api.comparePlatformWarehouses();
        if (active) setMultiSite(res);
      } catch {
        /* ignore transient */
      }
    };
    load();
    const id = window.setInterval(load, 5000);
    return () => {
      active = false;
      window.clearInterval(id);
    };
  }, []);

  if (!state) return <div className="p-4 text-xs text-slate-400">Loading simulation telemetry…</div>;

  const ov = state.overview;
  const an = state.analytics;
  const cards = [
    { label: 'Total Robots', value: ov.total_robots, icon: Bot, color: 'text-cyan-300' },
    { label: 'Active', value: ov.active_robots, icon: Zap, color: 'text-blue-300' },
    { label: 'Idle', value: ov.idle_robots, icon: Clock, color: 'text-slate-300' },
    { label: 'Charging', value: ov.charging_robots, icon: BatteryCharging, color: 'text-amber-300' },
    { label: 'Pending Tasks', value: ov.pending_tasks, icon: Clock, color: 'text-yellow-300' },
    { label: 'Completed', value: ov.completed_tasks, icon: CheckCircle2, color: 'text-emerald-300' },
    { label: 'Packages Moved', value: ov.total_packages_transported, icon: PackageCheck, color: 'text-cyan-200' },
    { label: 'Efficiency', value: pct(ov.warehouse_efficiency_pct), icon: Zap, color: 'text-emerald-300' },
  ];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
              <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400">
                <span>{c.label}</span>
                <Icon className={`h-3.5 w-3.5 ${c.color}`} />
              </div>
              <div className={`mt-1 font-mono text-lg font-bold ${c.color}`}>{c.value}</div>
            </div>
          );
        })}
      </div>

      {/* Live Quick Actions */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-300">Auto-Dispatch &amp; Planner</span>
          <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300">{state.algorithm}</span>
        </div>
        <div className="flex items-center justify-between gap-2 text-xs">
          <label className="flex cursor-pointer items-center gap-2 text-slate-300">
            <input
              type="checkbox"
              checked={state.auto_assign}
              onChange={(e) => {
                api.setAutoAssign(e.target.checked).then(() => showToast(`Auto-assign ${e.target.checked ? 'enabled' : 'disabled'}`));
              }}
              className="accent-cyan-400"
            />
            <span>Automatic task assignment</span>
          </label>
          <button
            type="button"
            onClick={() => api.generateTasks(6).then(() => showToast('Generated 6 SKU delivery tasks'))}
            className="rounded border border-cyan-500/35 bg-cyan-500/15 px-2 py-1 text-[11px] font-medium text-cyan-200 hover:bg-cyan-500/25"
          >
            + Generate Tasks
          </button>
        </div>
      </div>

      {/* Energy & Safety summary */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3 text-xs">
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-300">Energy &amp; Safety Snapshot</div>
        <div className="space-y-1.5 font-mono text-[11px]">
          <div className="flex justify-between">
            <span className="text-slate-400">Traction Energy</span>
            <span className="text-amber-300">{an.traction_energy_wh.toFixed(1)} Wh</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Standby Energy</span>
            <span className="text-amber-200">{an.idle_energy_wh.toFixed(1)} Wh</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Total Distance</span>
            <span className="text-cyan-300">{an.total_distance_m.toFixed(1)} m</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Near-Miss / Collision Alerts</span>
            <span className={an.collision_events_count > 0 ? 'text-rose-400' : 'text-emerald-400'}>{an.collision_events_count}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Deadlocks Detected</span>
            <span className={an.deadlock_events_count > 0 ? 'text-amber-300' : 'text-emerald-400'}>{an.deadlock_events_count}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Charging Queue</span>
            <span className="text-slate-200">{an.charging_queue_size}</span>
          </div>
          <div className="flex justify-between">
            <span className="text-slate-400">Low-Stock SKUs</span>
            <span className={state.inventory_summary.low_stock_count > 0 ? 'text-rose-400' : 'text-emerald-400'}>
              {state.inventory_summary.low_stock_count}
            </span>
          </div>
        </div>
      </div>

      {/* Multi-Warehouse Overview */}
      {multiSite && (
        <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3 text-xs">
          <div className="mb-2 flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
              <Building2 className="h-3.5 w-3.5" /> Multi-Warehouse ({multiSite.warehouse_count})
            </span>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[9px] uppercase text-slate-300">
              {multiSite.evidence}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px]">
            <div className="flex justify-between">
              <span className="text-slate-400">Total Robots</span>
              <span className="text-cyan-200">{multiSite.totals.total_robots}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Tasks Done</span>
              <span className="text-emerald-300">{multiSite.totals.total_tasks_completed}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Avg Util</span>
              <span className="text-blue-200">{multiSite.totals.avg_fleet_utilization_pct.toFixed(1)}%</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">Energy</span>
              <span className="text-amber-300">{multiSite.totals.total_energy_wh.toFixed(1)} Wh</span>
            </div>
          </div>
          {multiSite.recommendations.length > 0 && (
            <div className="mt-2 border-t border-slate-800/80 pt-1.5 text-[10px] text-slate-400">
              {multiSite.recommendations[0]}
            </div>
          )}
        </div>
      )}

      {/* Live Activity Feed */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-300">Event Log</div>
        <div className="scrollbar-thin max-h-56 space-y-1.5 overflow-y-auto pr-1 text-[11px]">
          {state.events.activity.map((ev, i) => (
            <div key={i} className="rounded border border-slate-800/70 bg-slate-900/50 px-2 py-1">
              <div className="flex items-center justify-between font-mono text-[9px] text-slate-500">
                <span className="uppercase text-cyan-400/90">{ev.kind}</span>
                <span>t={ev.t.toFixed(1)}s</span>
              </div>
              <div className="mt-0.5 text-slate-300">{ev.message}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded border border-amber-500/25 bg-amber-500/5 px-2.5 py-2 text-[10px] leading-relaxed text-amber-200/80">
        {state.disclaimer}
      </div>
    </div>
  );
}
