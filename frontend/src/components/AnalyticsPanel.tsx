import { useState } from 'react';
import { Download } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import { pct } from '../format';

export function AnalyticsPanel() {
  const state = useTwinStore((s) => s.state);
  const [windowFilter, setWindowFilter] = useState<'all' | '60s' | '300s'>('all');
  if (!state) return <div className="p-3 text-xs text-slate-400">Loading analytics…</div>;

  const an = state.analytics;
  const maxCong = Math.max(10, ...an.congestion_by_aisle.map((a) => a.score));
  const maxBucket = Math.max(1, ...an.throughput_timeline.map((b) => b.completed));
  const trends = (an.historical_trends ?? []).filter((pt) => {
    if (windowFilter === '60s') return pt.sim_time >= an.sim_time - 60;
    if (windowFilter === '300s') return pt.sim_time >= an.sim_time - 300;
    return true;
  });

  return (
    <div className="space-y-3 text-xs">
      {/* Header with Time Window & CSV Export */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex gap-1">
          {(['all', '60s', '300s'] as const).map((w) => (
            <button
              key={w}
              type="button"
              onClick={() => setWindowFilter(w)}
              className={`rounded px-2 py-0.5 font-mono text-[10px] ${
                windowFilter === w ? 'bg-cyan-500/25 text-cyan-200' : 'bg-slate-900 text-slate-400 hover:text-slate-200'
              }`}
            >
              {w === 'all' ? 'All' : w}
            </button>
          ))}
        </div>
        <a
          href={api.analyticsCsvUrl}
          download="warehouse_analytics.csv"
          className="flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[10px] font-semibold text-emerald-300 hover:bg-emerald-500/25"
        >
          <Download className="h-3 w-3" /> Export CSV
        </a>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-1.5">
        {[
          { k: 'Throughput / hr', v: `${an.throughput_per_hour}`, c: 'text-cyan-300' },
          { k: 'Avg Delivery', v: `${an.avg_delivery_time_s}s`, c: 'text-emerald-300' },
          { k: 'Utilization', v: `${an.fleet_utilization_pct}%`, c: 'text-blue-300' },
          { k: 'Robot Uptime', v: pct(an.avg_uptime_pct), c: 'text-emerald-300' },
          { k: 'Delivery Success', v: pct(an.delivery_success_rate_pct), c: 'text-cyan-200' },
          { k: 'Fulfillment Eff.', v: pct(an.order_fulfillment_efficiency_pct), c: 'text-purple-300' },
          { k: 'Traction Energy', v: `${an.traction_energy_wh} Wh`, c: 'text-amber-300' },
          { k: 'Standby Energy', v: `${an.idle_energy_wh} Wh`, c: 'text-amber-200' },
          { k: 'Route Efficiency', v: pct(an.route_efficiency_pct), c: 'text-emerald-300' },
        ].map((item) => (
          <div key={item.k} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">{item.k}</div>
            <div className={`mt-0.5 font-mono text-sm font-bold ${item.c}`}>{item.v}</div>
          </div>
        ))}
      </div>

      {/* Historical Efficiency Trend */}
      {trends.length >= 2 && (
        <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
          <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
            Historical Efficiency Trend ({trends.length} samples)
          </div>
          <div className="flex h-16 items-end gap-0.5">
            {trends.map((pt, i) => (
              <div
                key={i}
                className="flex-1 rounded-t bg-cyan-400/70"
                style={{ height: `${pt.efficiency_pct == null ? 4 : Math.max(4, (pt.efficiency_pct / 100) * 56)}px` }}
                title={`t=${pt.sim_time}s · eff=${pct(pt.efficiency_pct)} · util=${pt.utilization_pct}%`}
              />
            ))}
          </div>
        </div>
      )}

      {/* Throughput Bar Chart */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
        <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
          Completions per Sim Minute
        </div>
        <div className="flex h-20 items-end gap-1">
          {an.throughput_timeline.map((b) => (
            <div key={b.label} className="flex flex-1 flex-col items-center gap-0.5">
              <div
                className="w-full rounded-t bg-gradient-to-t from-blue-600 to-cyan-400"
                style={{ height: `${Math.max(3, (b.completed / maxBucket) * 60)}px` }}
              />
              <span className="font-mono text-[8px] text-slate-500">{b.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Aisle Congestion */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
        <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
          Aisle Congestion Analysis
        </div>
        <div className="space-y-1">
          {an.congestion_by_aisle.slice(0, 5).map((a) => (
            <div key={a.aisle}>
              <div className="flex justify-between text-[10px]">
                <span className="text-slate-300">{a.aisle}</span>
                <span className="font-mono text-slate-400">{a.score.toFixed(1)}</span>
              </div>
              <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-slate-800">
                <div
                  className={a.score > 65 ? 'h-full bg-rose-500' : a.score > 35 ? 'h-full bg-amber-400' : 'h-full bg-cyan-400'}
                  style={{ width: `${(a.score / maxCong) * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Robot Performance Comparison Table */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
        <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300">
          Robot Performance Comparison
        </div>
        <div className="scrollbar-thin max-h-44 overflow-auto">
          <table className="w-full text-left font-mono text-[9px]">
            <thead className="text-slate-500">
              <tr>
                <th className="py-1">AMR</th>
                <th>Done</th>
                <th>Dist</th>
                <th>Wh</th>
                <th>Hlth</th>
                <th>Up%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-300">
              {(an.robot_comparison ?? []).map((rc) => (
                <tr key={rc.robot_id}>
                  <td className="py-1 font-semibold text-cyan-300">{rc.robot_id}</td>
                  <td>{rc.completed_tasks}</td>
                  <td>{rc.distance_m}m</td>
                  <td>{rc.energy_wh}</td>
                  <td>{rc.health_score}</td>
                  <td className="text-emerald-300">{rc.uptime_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
