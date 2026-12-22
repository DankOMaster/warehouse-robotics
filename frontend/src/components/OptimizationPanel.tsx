import { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Sparkles, TrendingUp } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { OptimizationReport } from '../types';
import { pct } from '../format';

export function OptimizationPanel() {
  const showToast = useTwinStore((s) => s.showToast);
  const [report, setReport] = useState<OptimizationReport | null>(null);

  const refresh = useCallback(async () => {
    try {
      setReport(await api.getOptimization());
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (!report) return <div className="p-3 text-xs text-slate-400">Calculating warehouse optimization…</div>;

  const applyPriority = async () => {
    const res = await api.applyPriorityOpt();
    showToast(`Optimized ${res.optimized_pending} pending task(s) with ${res.algorithm}`);
    refresh();
  };

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-3">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-[10px] uppercase tracking-wider text-cyan-300">Warehouse Efficiency Score</div>
            <div className="font-mono text-2xl font-bold text-cyan-100">{pct(report.efficiency_score)}</div>
          </div>
          <button
            type="button"
            onClick={refresh}
            className="rounded border border-slate-700 p-1.5 text-slate-300 hover:border-cyan-400"
            title="Recalculate"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="mt-2 grid grid-cols-2 gap-1 font-mono text-[10px] text-slate-300">
          <span>Route Eff: {pct(report.breakdown.route_efficiency_pct)}</span>
          <span>Traffic Flow: {report.breakdown.traffic_flow_score}%</span>
          <span>Fleet Health: {report.breakdown.fleet_health_score}%</span>
          <span>Fulfillment: {pct(report.breakdown.fulfillment_rate_pct)}</span>
        </div>
      </div>

      <button
        type="button"
        onClick={applyPriority}
        className="flex w-full items-center justify-center gap-1.5 rounded bg-cyan-500/25 py-2 font-semibold text-cyan-100 hover:bg-cyan-500/35"
      >
        <Sparkles className="h-3.5 w-3.5" /> Apply Priority &amp; Congestion Optimization
      </button>

      {/* Shelf Placement Recommendations */}
      <div className="rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
          <TrendingUp className="h-3.5 w-3.5" /> Optimal Shelf Placement
        </div>
        <div className="space-y-1.5">
          {report.shelf_placement_recommendations.map((rec) => (
            <div key={rec.sku} className="rounded border border-slate-800 bg-slate-900/50 p-2 text-[10px]">
              <div className="flex justify-between font-mono font-semibold text-cyan-300">
                <span>{rec.sku}</span>
                <span className="text-emerald-300">Save {rec.distance_saving_per_trip_m}m/trip</span>
              </div>
              <div className="mt-0.5 text-slate-300">
                Move <strong>{rec.current_node}</strong> → <strong>{rec.recommended_node}</strong> ({rec.demand_score} picks)
              </div>
            </div>
          ))}
          {report.shelf_placement_recommendations.length === 0 && (
            <div className="text-[11px] text-slate-500">Current SKU placement is already near-optimal for observed demand.</div>
          )}
        </div>
      </div>

      {/* Order Batching */}
      <div className="rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="mb-1.5 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-blue-300">
          <span>Order Batching Candidates</span>
          <span className="font-mono text-[10px] text-emerald-300">~{report.estimated_batch_distance_saving_m}m saved</span>
        </div>
        <div className="space-y-1.5">
          {report.order_batches.map((b) => (
            <div key={b.batch_id} className="rounded border border-blue-500/30 bg-blue-950/15 p-2 font-mono text-[10px]">
              <div className="flex justify-between text-blue-200">
                <span>{b.batch_id} ({b.size} orders)</span>
                <span>-{b.estimated_saving_m}m</span>
              </div>
              <div className="text-slate-400">{b.order_ids.join(', ')}</div>
            </div>
          ))}
          {report.order_batches.length === 0 && (
            <div className="text-[11px] text-slate-500">No pending orders share pickup nodes right now.</div>
          )}
        </div>
      </div>

      <div className="text-[9px] text-slate-500">{report.data_source}</div>
    </div>
  );
}
