import { useCallback, useEffect, useState } from 'react';
import { Download, Play, Save, Trash2 } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';
import type { AlgorithmMode, CustomScenarioConfig } from '../types';

export function BuilderPanel() {
  const showToast = useTwinStore((s) => s.showToast);
  const facility = useTwinStore((s) => s.state?.facility);
  const [saved, setSaved] = useState<CustomScenarioConfig[]>([]);
  const [name, setName] = useState('Custom Peak Ops');
  const [robotCount, setRobotCount] = useState(8);
  const [batteryPct, setBatteryPct] = useState(85);
  const [algorithm, setAlgorithm] = useState<AlgorithmMode>('congestion_astar');
  const [widthM, setWidthM] = useState(32);
  const [depthM, setDepthM] = useState(22);
  const [addShelf, setAddShelf] = useState(true);
  const [addObstacle, setAddObstacle] = useState(false);
  const [taskCount, setTaskCount] = useState(6);

  const refresh = useCallback(async () => {
    try {
      const res = await api.getCustomScenarios();
      setSaved(res.scenarios);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const buildConfig = (): CustomScenarioConfig => {
    // Derive pickup/dropoff nodes and obstacle edges from the loaded facility so custom
    // facilities lacking fixed names (pick_*, drop_*, e_bmid_bme) still pass strict backend
    // validation; fall back to default names only before the initial facility state loads.
    const nodeIds = facility?.nodes.map((n) => n.id) ?? [];
    const edgeIds = facility?.edges.map((e) => e.id) ?? [];
    const pickCandidates = nodeIds.filter((id) => id.startsWith('pick_'));
    const dropCandidates = nodeIds.filter((id) => id.startsWith('drop_'));
    const picks = pickCandidates.length > 0 ? pickCandidates : nodeIds;
    const obstacleEdge = edgeIds.includes('e_bmid_bme') ? 'e_bmid_bme' : edgeIds[0];

    return {
      name: name.trim() || 'Custom Scenario',
      width_m: widthM,
      depth_m: depthM,
      algorithm,
      sim_speed: 2.0,
      robots: Array.from({ length: robotCount }, (_, i) => ({
        robot_id: `amr_${String(i + 1).padStart(2, '0')}`,
        at_node: '',
        battery: Math.max(0.1, Math.min(1, batteryPct / 100)),
      })),
      shelves: addShelf ? [{ label: 'Custom Rack X', x: -10.5, y: 0.0 }] : [],
      obstacles:
        addObstacle && (obstacleEdge || !facility)
          ? [{ label: 'Builder Hazard', edge_ids: [obstacleEdge ?? 'e_bmid_bme'], node_ids: [] }]
          : [],
      tasks: Array.from({ length: taskCount }, (_, i) => {
        const pickupNode = picks.length > 0 ? picks[i % picks.length] : `pick_${(i % 4) + 1}`;
        // When using the generic node fallback (e.g. a 2-node map), step forward by 1 in
        // `picks` so pickup and dropoff stay distinct instead of colliding on the same node.
        const dropoffNode =
          dropCandidates.length > 0
            ? dropCandidates[(i + 1) % dropCandidates.length]
            : picks.length > 0
              ? picks[(i + 1) % picks.length]
              : `drop_${((i + 1) % 4) + 1}`;
        return {
          pickup_node: pickupNode,
          dropoff_node: dropoffNode,
          priority: i % 3,
          sku: `SKU-10${(i % 8) + 1}`,
        };
      }),
    };
  };

  const exportJson = (cfg: CustomScenarioConfig) => {
    const blob = new Blob([JSON.stringify(cfg, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${cfg.name.toLowerCase().replace(/\s+/g, '_')}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-3 text-xs">
      <div className="space-y-2 rounded-lg border border-slate-800 bg-[#080d16] p-3">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">Custom Scenario Builder</div>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Scenario name"
          className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"
        />
        <div className="grid grid-cols-2 gap-2 text-[10px]">
          <label>
            <span className="text-slate-400">Robots ({robotCount})</span>
            <input type="range" min={1} max={24} value={robotCount} onChange={(e) => setRobotCount(Number(e.target.value))} className="w-full accent-cyan-400" />
          </label>
          <label>
            <span className="text-slate-400">Battery ({batteryPct}%)</span>
            <input type="range" min={15} max={100} value={batteryPct} onChange={(e) => setBatteryPct(Number(e.target.value))} className="w-full accent-emerald-400" />
          </label>
          <label>
            <span className="text-slate-400">Width (m)</span>
            <input type="number" min={16} max={80} value={widthM} onChange={(e) => setWidthM(Number(e.target.value))} className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono" />
          </label>
          <label>
            <span className="text-slate-400">Depth (m)</span>
            <input type="number" min={12} max={60} value={depthM} onChange={(e) => setDepthM(Number(e.target.value))} className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono" />
          </label>
        </div>
        <div className="grid grid-cols-2 gap-2">
          <select value={algorithm} onChange={(e) => setAlgorithm(e.target.value as AlgorithmMode)} className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]">
            <option value="astar">astar</option>
            <option value="dijkstra">dijkstra</option>
            <option value="congestion_astar">congestion_astar</option>
          </select>
          <input
            type="number"
            min={0}
            max={25}
            value={taskCount}
            onChange={(e) => setTaskCount(Number(e.target.value))}
            className="rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]"
            placeholder="Tasks"
          />
        </div>
        <div className="flex gap-3 text-[10px] text-slate-300">
          <label className="flex items-center gap-1"><input type="checkbox" checked={addShelf} onChange={(e) => setAddShelf(e.target.checked)} className="accent-cyan-400" /> Custom Shelf</label>
          <label className="flex items-center gap-1"><input type="checkbox" checked={addObstacle} onChange={(e) => setAddObstacle(e.target.checked)} className="accent-orange-400" /> Dynamic Obstacle</label>
        </div>
        <div className="flex gap-1.5 pt-1">
          <button
            type="button"
            onClick={() => api.runCustomScenario(buildConfig()).then(() => showToast(`Running '${name}'`))}
            className="flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-100"
          >
            <Play className="h-3.5 w-3.5" /> Run
          </button>
          <button
            type="button"
            onClick={() => api.saveCustomScenario(buildConfig()).then(() => { showToast('Scenario saved'); refresh(); })}
            className="flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1.5 text-emerald-200"
          >
            <Save className="h-3.5 w-3.5" /> Save
          </button>
          <button
            type="button"
            onClick={() => exportJson(buildConfig())}
            className="rounded border border-slate-700 px-2 py-1.5 text-slate-300 hover:border-cyan-400"
            title="Export JSON"
          >
            <Download className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div className="space-y-1.5">
        {saved.map((sc) => (
          <div key={sc.id} className="flex items-center justify-between rounded-lg border border-slate-800 bg-[#080d16] p-2">
            <div>
              <div className="font-semibold text-slate-100">{sc.name}</div>
              <div className="font-mono text-[9px] text-slate-400">
                {sc.robots.length} AMRs · {sc.tasks.length} tasks · {sc.width_m}×{sc.depth_m}m
              </div>
            </div>
            <div className="flex gap-1">
              <button
                type="button"
                onClick={() => api.runCustomScenario(sc).then(() => showToast(`Loaded '${sc.name}'`))}
                className="rounded bg-cyan-500/20 px-2 py-1 text-[10px] text-cyan-200"
              >
                Load
              </button>
              <button
                type="button"
                onClick={() => sc.id && api.deleteCustomScenario(sc.id).then(refresh)}
                className="p-1 text-slate-500 hover:text-rose-400"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
