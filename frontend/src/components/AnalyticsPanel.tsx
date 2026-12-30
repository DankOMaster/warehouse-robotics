import { useEffect, useRef, useState } from 'react';
import { Download, Play } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import { pct } from '../format';
import type { BenchmarkComparisonRow, BenchmarkLiveAnalytics, BenchmarkReport } from '../types';

export function AnalyticsPanel() {
  const state = useTwinStore((s) => s.state);
  const [windowFilter, setWindowFilter] = useState<'all' | '60s' | '300s'>('all');
  const [zoneFilter, setZoneFilter] = useState('');
  const [robotFilter, setRobotFilter] = useState('');
  const [liveBench, setLiveBench] = useState<BenchmarkLiveAnalytics | null>(null);
  const [reports, setReports] = useState<BenchmarkReport[]>([]);
  const [comparison, setComparison] = useState<BenchmarkComparisonRow[]>([]);
  const [benchBusy, setBenchBusy] = useState(false);
  const [refreshError, setRefreshError] = useState('');
  const [compareError, setCompareError] = useState('');
  const refreshSeq = useRef(0);

  async function refreshBench() {
    const seq = ++refreshSeq.current;
    try {
      const [la, rp] = await Promise.all([api.getBenchmarkAnalytics(), api.getBenchmarkReports()]);
      if (seq !== refreshSeq.current) return; // a newer refresh has started
      setLiveBench(la);
      setReports(rp.reports);
      setRefreshError('');
    } catch (err) {
      if (seq === refreshSeq.current) setRefreshError(err instanceof Error ? err.message : String(err));
    }
  }

  useEffect(() => {
    void refreshBench();
  }, []);

  async function handleCompare() {
    setBenchBusy(true);
    setCompareError('');
    try {
      const res = await api.compareBenchmarks();
      setComparison(res.comparison);
      await refreshBench();
    } catch (err) {
      setComparison([]);
      setCompareError(err instanceof Error ? err.message : String(err));
    } finally {
      setBenchBusy(false);
    }
  }

  if (!state) return <div className="p-3 text-xs text-slate-400">Loading analytics…</div>;

  const an = state.analytics;
  const intel = state.intelligence;
  const maxCong = Math.max(10, ...an.congestion_by_aisle.map((a) => a.score));
  const maxBucket = Math.max(1, ...an.throughput_timeline.map((b) => b.completed));
  const trends = (an.historical_trends ?? []).filter((pt) => {
    if (windowFilter === '60s') return pt.sim_time >= an.sim_time - 60;
    if (windowFilter === '300s') return pt.sim_time >= an.sim_time - 300;
    return true;
  });
  const filteredZones = (intel?.congestion.zones ?? []).filter(
    (z) => !zoneFilter || z.zone === zoneFilter
  );
  const filteredRobots = (an.robot_comparison ?? []).filter(
    (rc) => !robotFilter || rc.robot_id === robotFilter
  );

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

      {/* Robot & Zone Filters */}
      <div className="grid grid-cols-2 gap-1.5">
        <select value={robotFilter} onChange={(e) => setRobotFilter(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]">
          <option value="">All Robots</option>
          {(an.robot_comparison ?? []).map((rc) => (
            <option key={rc.robot_id} value={rc.robot_id}>{rc.robot_id}</option>
          ))}
        </select>
        <select value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]">
          <option value="">All Zones</option>
          {(intel?.zone_labels ?? []).map((z) => (
            <option key={z} value={z}>{z}</option>
          ))}
        </select>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-1.5">
        {[
          { k: 'Throughput / hr', v: `${an.throughput_per_hour}`, c: 'text-cyan-300' },
          { k: 'Avg Delivery', v: `${an.avg_delivery_time_s}s`, c: 'text-emerald-300' },
          { k: 'Utilization', v: `${an.fleet_utilization_pct}%`, c: 'text-blue-300' },
          { k: 'Robot Uptime', v: pct(an.avg_uptime_pct), c: 'text-emerald-300' },
          { k: 'Active / Idle / Off', v: `${state.overview.active_robots}/${state.overview.idle_robots}/${intel?.offline_robots ?? 0}`, c: 'text-cyan-200' },
          { k: 'Done / Active / Fail', v: `${an.tasks_completed}/${an.tasks_active}/${intel?.failed_tasks ?? 0}`, c: 'text-purple-300' },
          { k: 'Total Distance', v: `${an.total_distance_m}m`, c: 'text-sky-300' },
          { k: 'Battery Avg / Min', v: intel ? `${intel.battery.avg_pct}% / ${intel.battery.min_pct}%` : 'n/a', c: 'text-amber-300' },
          { k: 'Route Efficiency', v: pct(an.route_efficiency_pct), c: 'text-emerald-300' },
        ].map((item) => (
          <div key={item.k} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2">
            <div className="text-[9px] uppercase tracking-wider text-slate-400">{item.k}</div>
            <div className={`mt-0.5 font-mono text-sm font-bold ${item.c}`}>{item.v}</div>
          </div>
        ))}
      </div>

      {/* Predictive Congestion Severity */}
      {intel && (
        <div className="rounded-lg border border-cyan-500/25 bg-[#080d16] p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
            <span>Predicted Congestion ({intel.congestion.lookahead_seconds}s)</span>
            <span className="font-mono text-[9px] text-slate-400">
              reroutes:{intel.routing.reroute_count} · conflicts:{intel.routing.active_conflicts}
            </span>
          </div>
          <div className="mb-1.5 flex gap-1 font-mono text-[9px]">
            <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-emerald-300">LOW:{intel.congestion.severity_counts.LOW}</span>
            <span className="rounded bg-sky-500/15 px-1.5 py-0.5 text-sky-300">MED:{intel.congestion.severity_counts.MEDIUM}</span>
            <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-amber-300">HIGH:{intel.congestion.severity_counts.HIGH}</span>
            <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-rose-300">CRIT:{intel.congestion.severity_counts.CRITICAL}</span>
          </div>
          <div className="space-y-1">
            {filteredZones.slice(0, 5).map((z) => (
              <div key={z.zone} className="flex items-center justify-between font-mono text-[9px]">
                <span className="text-slate-300">{z.zone}</span>
                <span className={z.severity === 'CRITICAL' ? 'text-rose-400' : z.severity === 'HIGH' ? 'text-amber-300' : z.severity === 'MEDIUM' ? 'text-sky-300' : 'text-emerald-300'}>
                  {z.severity} ({z.current_score}→{z.predicted_score}) · {z.robots_present}r/+ {z.incoming_robots}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Live Fulfillment & Packing Station Metrics */}
      {state.fulfillment_metrics && (
        <div className="rounded-lg border border-cyan-500/25 bg-[#080d16] p-2.5">
          <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
            Order Fulfillment KPIs
          </div>
          <div className="grid grid-cols-2 gap-1 font-mono text-[10px] text-slate-300">
            <span>Total Orders: {state.fulfillment_metrics.total_orders}</span>
            <span>Pending: {state.fulfillment_metrics.pending_orders}</span>
            <span>Active: {state.fulfillment_metrics.orders_in_fulfillment}</span>
            <span>Completed: {state.fulfillment_metrics.completed_orders}</span>
            <span>Failed: {state.fulfillment_metrics.failed_orders}</span>
            <span>Orders/hr: {state.fulfillment_metrics.orders_per_hour}</span>
            <span>Avg Fulfill: {state.fulfillment_metrics.avg_fulfillment_time_s}s</span>
            <span>Inv. Util: {state.fulfillment_metrics.inventory_utilization_pct}%</span>
            <span>Pack Util: {state.fulfillment_metrics.packing_station_utilization_pct}%</span>
            <span>Reassigns: {state.fulfillment_metrics.task_reassignment_count}</span>
          </div>
        </div>
      )}

      {state.packing_stations && state.packing_stations.stations.length > 0 && (
        <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
            <span>Packing Stations ({state.packing_stations.online_count}/{state.packing_stations.station_count})</span>
            <span className="font-mono text-slate-400">q={state.packing_stations.total_queue_depth}</span>
          </div>
          <div className="space-y-1">
            {state.packing_stations.stations.map((st) => (
              <div key={st.station_id} className="flex items-center justify-between rounded border border-slate-800 px-2 py-1 font-mono text-[9px]">
                <span className={st.available ? 'text-emerald-300' : 'text-rose-400'}>
                  {st.node_id} · {st.available ? 'ON' : 'OFF'} · a={st.active_count}/{st.capacity} q={st.queue_depth} ({st.utilization_pct}%)
                </span>
                <button
                  type="button"
                  onClick={() => api.setPackingStationAvailability(st.station_id, !st.available)}
                  className="rounded border border-slate-700 px-1.5 py-0.5 text-[9px] text-slate-300 hover:border-cyan-400"
                >
                  {st.available ? 'Offline' : 'Online'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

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
              {filteredRobots.map((rc) => (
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

      {refreshError && (
        <div role="alert" className="flex justify-between rounded-lg border border-rose-500/40 p-2 text-[10px] text-rose-300">
          <span>Bottlenecks could not be loaded: {refreshError}</span>
          <button type="button" onClick={() => void refreshBench()} className="underline">
            Retry
          </button>
        </div>
      )}

      {/* Digital twin bottlenecks, energy and idle time */}
      {liveBench && (
        <div className="rounded-lg border border-cyan-500/25 bg-[#080d16] p-2.5">
          <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-cyan-300">
            <span>Digital Twin Bottlenecks ({liveBench.bottleneck_count})</span>
            <button type="button" onClick={() => void refreshBench()} className="text-[9px] text-slate-400 hover:text-cyan-200">
              Refresh
            </button>
          </div>
          <div className="mb-2 grid grid-cols-2 gap-1 font-mono text-[9px] text-slate-300">
            <span>Completion: {liveBench.metrics.task_completion_rate_pct}%</span>
            <span>Energy: {liveBench.metrics.total_energy_wh} Wh</span>
            <span>Idle: {liveBench.metrics.robot_idle_time_s}s</span>
            <span>Charging: {liveBench.metrics.charging_time_s}s</span>
            <span>Wait Time: {liveBench.metrics.waiting_time_s}s</span>
            <span>Delayed/Fail: {liveBench.metrics.failed_or_delayed_tasks}</span>
          </div>
          {liveBench.bottlenecks.length === 0 ? (
            <div className="text-[10px] text-emerald-300">No active bottlenecks detected.</div>
          ) : (
            <div className="space-y-1">
              {liveBench.bottlenecks.slice(0, 5).map((b, i) => (
                <div key={i} className="rounded border border-slate-800 p-1.5 text-[9px]">
                  <div className="flex justify-between font-mono">
                    <span className={b.severity === 'high' ? 'text-rose-300' : b.severity === 'medium' ? 'text-amber-300' : 'text-sky-300'}>
                      [{b.severity.toUpperCase()}] {b.kind} ({b.target})
                    </span>
                    <span className="text-slate-400">{b.metric_value}</span>
                  </div>
                  <div className="mt-0.5 text-slate-300">{b.explanation}</div>
                  <div className="text-emerald-300/90">Fix: {b.improvement}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Simulation benchmark comparison */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5">
        <div className="mb-2 flex items-center justify-between gap-1">
          <span className="text-[10px] font-semibold uppercase tracking-wider text-purple-300">
            Simulation Benchmarking
          </span>
          <div className="flex gap-1">
            <a href={api.benchmarkExportUrl('csv')} download="benchmark_reports.csv" className="rounded border border-slate-700 px-1.5 py-0.5 text-[9px] text-emerald-300 hover:border-emerald-400">
              CSV
            </a>
            <a href={api.benchmarkExportUrl('json')} download="benchmark_reports.json" className="rounded border border-slate-700 px-1.5 py-0.5 text-[9px] text-cyan-300 hover:border-cyan-400">
              JSON
            </a>
            <button
              type="button"
              disabled={benchBusy}
              onClick={() => void handleCompare()}
              className="inline-flex items-center gap-1 rounded bg-purple-600/80 px-2 py-0.5 text-[9px] font-semibold text-white hover:bg-purple-500 disabled:opacity-50"
            >
              <Play className="h-2.5 w-2.5" /> {benchBusy ? 'Running…' : 'Compare'}
            </button>
          </div>
        </div>
        {compareError && (
          <div role="alert" className="mb-2 text-[10px] text-rose-300">
            Comparison failed: {compareError}
          </div>
        )}
        {comparison.length > 0 && (
          <div className="mb-2 overflow-auto">
            <table className="w-full text-left font-mono text-[9px]">
              <thead className="text-slate-500">
                <tr>
                  <th>#</th>
                  <th>Config</th>
                  <th>Rate</th>
                  <th>Thr/hr</th>
                  <th>Wh</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-300">
                {comparison.map((c) => (
                  <tr key={c.report_id}>
                    <td>{c.rank}</td>
                    <td className="text-cyan-300">{c.name}</td>
                    <td>{c.completion_rate_pct}%</td>
                    <td>{c.throughput_per_hr}</td>
                    <td>{c.avg_energy_wh}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="text-[9px] text-slate-400">
          Simulation History ({reports.length} saved):{' '}
          {reports.slice(0, 3).map((r) => `${r.name} (${r.completed_tasks}/${r.task_count})`).join(' · ') || 'Click Compare to run.'}
        </div>
      </div>
    </div>
  );
}
