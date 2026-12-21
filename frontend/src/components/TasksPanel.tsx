import { useState } from 'react';
import { CheckCircle2, Play, Trash2, Zap } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

export function TasksPanel() {
  const state = useTwinStore((s) => s.state);
  const showToast = useTwinStore((s) => s.showToast);

  const nodes = state?.facility.nodes.map((n) => n.id) ?? [];
  const defaultPick = nodes.includes('pick_1') ? 'pick_1' : nodes[0] ?? '';
  const defaultDrop = nodes.includes('drop_1') ? 'drop_1' : nodes[nodes.length - 1] ?? '';

  const [pickup, setPickup] = useState(defaultPick);
  const [dropoff, setDropoff] = useState(defaultDrop);
  const [priority, setPriority] = useState(1);
  const [robotId, setRobotId] = useState('');
  const [sku, setSku] = useState('');

  if (!state) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTask({
        pickup_node: pickup || defaultPick,
        dropoff_node: dropoff || defaultDrop,
        priority,
        robot_id: robotId || undefined,
        sku: sku || undefined,
      });
      showToast('Task created and queued');
      setSku('');
    } catch (err) {
      showToast(`Error: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  const stateBadge = (st: string) => {
    if (st === 'COMPLETED') return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40';
    if (st === 'IN_PROGRESS') return 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40';
    if (st === 'PENDING') return 'bg-amber-500/20 text-amber-300 border-amber-500/40';
    return 'bg-slate-700/40 text-slate-300 border-slate-600/40';
  };

  return (
    <div className="space-y-3">
      {/* Create Task Form */}
      <form onSubmit={submit} className="space-y-2 rounded-lg border border-slate-800/90 bg-[#080d16] p-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">Create Task</span>
          <label className="flex items-center gap-1.5 text-[10px] text-slate-400">
            <input
              type="checkbox"
              checked={state.auto_assign}
              onChange={(e) => api.setAutoAssign(e.target.checked)}
              className="accent-cyan-400"
            />
            Auto-assign
          </label>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <label className="space-y-1">
            <span className="text-[10px] text-slate-400">Pickup</span>
            <select
              value={pickup || defaultPick}
              onChange={(e) => setPickup(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100"
            >
              {nodes.map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[10px] text-slate-400">Delivery</span>
            <select
              value={dropoff || defaultDrop}
              onChange={(e) => setDropoff(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100"
            >
              {nodes.map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid grid-cols-3 gap-2">
          <label className="space-y-1">
            <span className="text-[10px] text-slate-400">Priority</span>
            <select
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value))}
              className="w-full rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[11px]"
            >
              <option value={0}>P0 Low</option>
              <option value={1}>P1 Normal</option>
              <option value={2}>P2 High</option>
              <option value={3}>P3 Urgent</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[10px] text-slate-400">Assign Robot</span>
            <select
              value={robotId}
              onChange={(e) => setRobotId(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[11px]"
            >
              <option value="">Auto</option>
              {state.robots.map((r) => (
                <option key={r.robot_id} value={r.robot_id}>{r.robot_id}</option>
              ))}
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-[10px] text-slate-400">SKU (opt)</span>
            <input
              value={sku}
              onChange={(e) => setSku(e.target.value)}
              placeholder="SKU-102"
              className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100 placeholder:text-slate-600"
            />
          </label>
        </div>

        <div className="flex gap-1.5 pt-1">
          <button
            type="submit"
            className="flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/25 py-1.5 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/35"
          >
            <Play className="h-3 w-3" /> Dispatch Task
          </button>
          <button
            type="button"
            onClick={() => api.generateTasks(6).then(() => showToast('Generated 6 tasks'))}
            className="flex items-center gap-1 rounded border border-blue-500/40 bg-blue-500/15 px-2 py-1.5 text-[11px] text-blue-300 hover:bg-blue-500/25"
          >
            <Zap className="h-3 w-3" /> +6
          </button>
          <button
            type="button"
            onClick={() => api.clearTasks().then(() => showToast('Cleared pending tasks'))}
            className="rounded border border-slate-700 px-2 py-1.5 text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
            title="Clear pending"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </form>

      {/* Task Table */}
      <div className="scrollbar-thin max-h-[380px] space-y-1.5 overflow-y-auto pr-1">
        {state.orders.length === 0 && (
          <div className="rounded border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
            No tasks yet — create one or click +6 to generate workload.
          </div>
        )}
        {state.orders.map((o) => (
          <div key={o.order_id} className="rounded-lg border border-slate-800/90 bg-[#080d16] p-2 text-[11px]">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <span className="font-mono font-semibold text-slate-100">{o.order_id}</span>
                <span className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[9px] text-amber-300">P{o.priority}</span>
                {o.sku && <span className="font-mono text-[9px] text-cyan-400">{o.sku}</span>}
              </div>
              <span className={`rounded border px-1.5 py-0.5 font-mono text-[9px] ${stateBadge(o.state)}`}>{o.state}</span>
            </div>
            <div className="mt-1 flex items-center justify-between font-mono text-[10px] text-slate-400">
              <span>{o.pickup_node} → {o.dropoff_node}</span>
              <span className="text-slate-200">{o.robot_id ?? 'unassigned'}</span>
            </div>
            <div className="mt-1 flex items-center justify-between text-[9px] text-slate-500">
              <div className="flex gap-2">
                {o.verification?.pickup_verified && (
                  <span className="flex items-center gap-0.5 text-purple-300">
                    <CheckCircle2 className="h-2.5 w-2.5" /> Pick Verified
                  </span>
                )}
                {o.verification?.delivery_verified && (
                  <span className="flex items-center gap-0.5 text-emerald-300">
                    <CheckCircle2 className="h-2.5 w-2.5" /> Delivery Verified
                  </span>
                )}
              </div>
              {o.duration !== null && <span className="font-mono text-emerald-400">{o.duration.toFixed(1)}s</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
