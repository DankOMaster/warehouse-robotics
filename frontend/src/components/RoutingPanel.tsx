import { useState } from 'react';
import { AlertOctagon, GitCompare, Trash2 } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { AlgorithmMode } from '../types';

const ALGS: { id: AlgorithmMode; label: string; desc: string }[] = [
  { id: 'astar', label: 'A* Search', desc: 'Euclidean/max-speed heuristic shortest-time route.' },
  { id: 'dijkstra', label: 'Dijkstra', desc: 'Exhaustive minimum-time baseline graph search.' },
  { id: 'congestion_astar', label: 'Congestion-Aware A*', desc: 'Penalizes busy lanes, reservations & bottlenecks.' },
];

export function RoutingPanel() {
  const state = useTwinStore((s) => s.state);
  const compareResult = useTwinStore((s) => s.compareResult);
  const setCompareResult = useTwinStore((s) => s.setCompareResult);
  const showToast = useTwinStore((s) => s.showToast);

  const nodes = state?.facility.nodes.map((n) => n.id) ?? [];
  const edges = state?.facility.edges.map((e) => e.id) ?? [];
  const [start, setStart] = useState(nodes.includes('pick_1') ? 'pick_1' : nodes[0] ?? 'pick_1');
  const [goal, setGoal] = useState(nodes.includes('drop_4') ? 'drop_4' : nodes[nodes.length - 1] ?? 'drop_1');
  const [obsEdge, setObsEdge] = useState('');

  if (!state) return null;

  const runCompare = async () => {
    try {
      const res = await api.compareRoutes(start, goal);
      setCompareResult(res);
      showToast('Algorithm comparison completed');
    } catch (e) {
      showToast(`Error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  const addObstacle = async () => {
    try {
      await api.addObstacle({
        label: obsEdge ? `Blocked Lane ${obsEdge}` : 'Dynamic Pallet Spill',
        edge_ids: obsEdge ? [obsEdge] : undefined,
      });
      showToast('Dynamic obstacle injected');
    } catch (e) {
      showToast(`Error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  return (
    <div className="space-y-3 text-xs">
      {/* Algorithm selector */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">Active Planner</div>
        <div className="space-y-1.5">
          {ALGS.map((a) => (
            <button
              key={a.id}
              type="button"
              onClick={() => api.setAlgorithm(a.id).then(() => showToast(`Planner set to ${a.label}`))}
              className={`w-full rounded-md border p-2 text-left transition ${
                state.algorithm === a.id
                  ? 'border-cyan-400/70 bg-cyan-500/15 text-cyan-100'
                  : 'border-slate-800 bg-slate-900/50 text-slate-300 hover:border-slate-700'
              }`}
            >
              <div className="font-semibold">{a.label}</div>
              <div className="text-[10px] text-slate-400">{a.desc}</div>
            </button>
          ))}
        </div>
        <div className="mt-2 text-[9px] text-amber-300/80">
          Deterministic graph-search algorithms — not ML/AI-trained models.
        </div>
      </div>

      {/* Algorithm Comparison */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300">
          <GitCompare className="h-3.5 w-3.5 text-cyan-400" /> Compare Algorithms
        </div>
        <div className="grid grid-cols-2 gap-2">
          <select value={start} onChange={(e) => setStart(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
            {nodes.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <select value={goal} onChange={(e) => setGoal(e.target.value)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
            {nodes.map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        <button
          type="button"
          onClick={runCompare}
          className="mt-2 w-full rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-500/35"
        >
          Run Benchmark
        </button>

        {compareResult && (
          <div className="mt-2.5 space-y-1.5">
            {(['dijkstra', 'astar', 'congestion_astar'] as AlgorithmMode[]).map((alg) => {
              const r = compareResult.results[alg];
              return (
                <div key={alg} className="rounded border border-slate-800 bg-slate-900/60 p-2 font-mono text-[10px]">
                  <div className="flex justify-between font-semibold text-cyan-200">
                    <span>{alg}</span>
                    <span>{r.found ? `${r.distance_m}m · ${r.estimated_time_s}s` : 'BLOCKED'}</span>
                  </div>
                  <div className="mt-0.5 flex justify-between text-slate-400">
                    <span>Expanded: {r.nodes_expanded}</span>
                    <span>Eff: {r.efficiency_pct}%</span>
                    <span>{r.compute_time_ms}ms</span>
                  </div>
                </div>
              );
            })}
            <div className="text-[10px] text-emerald-300">
              A* node reduction: {compareResult.summary.astar_node_reduction_pct}% · Rerouted:{' '}
              {compareResult.summary.congestion_rerouted ? 'Yes' : 'No'}
            </div>
          </div>
        )}
      </div>

      {/* Dynamic Obstacles */}
      <div className="rounded-lg border border-slate-800/90 bg-[#080d16] p-3">
        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-orange-300">
          <AlertOctagon className="h-3.5 w-3.5" /> Dynamic Obstacles
        </div>
        <div className="flex gap-1.5">
          <select value={obsEdge} onChange={(e) => setObsEdge(e.target.value)} className="flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]">
            <option value="">Default central lane</option>
            {edges.map((eid) => <option key={eid} value={eid}>{eid}</option>)}
          </select>
          <button
            type="button"
            onClick={addObstacle}
            className="rounded border border-orange-500/40 bg-orange-500/20 px-2.5 py-1 font-semibold text-orange-200 hover:bg-orange-500/30"
          >
            Inject
          </button>
        </div>
        <div className="mt-2 space-y-1">
          {state.obstacles.map((obs) => (
            <div key={obs.obstacle_id} className="flex items-center justify-between rounded border border-orange-500/30 bg-orange-950/20 px-2 py-1 text-[10px]">
              <div>
                <div className="font-semibold text-orange-200">{obs.label}</div>
                <div className="font-mono text-[9px] text-slate-400">{obs.edge_ids.join(', ')}</div>
              </div>
              <button
                type="button"
                onClick={() => api.deleteObstacle(obs.obstacle_id).then(() => showToast('Obstacle removed'))}
                className="text-slate-400 hover:text-rose-400"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
          {state.obstacles.length === 0 && <div className="text-[10px] text-slate-500">No active runtime obstacles.</div>}
        </div>
      </div>

      {/* Deadlock Events */}
      {state.events.deadlocks.length > 0 && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-950/15 p-2.5 text-[10px]">
          <div className="mb-1 font-semibold uppercase tracking-wider text-amber-300">Recent Deadlock Recoveries</div>
          {state.events.deadlocks.slice(0, 4).map((d, i) => (
            <div key={i} className="font-mono text-slate-300">
              t={d.t}s · {d.cycle.join(' → ')} ({d.action})
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
