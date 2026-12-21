import { PlayCircle } from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

export function ScenariosPanel() {
  const state = useTwinStore((s) => s.state);
  const showToast = useTwinStore((s) => s.showToast);

  if (!state) return null;

  const launch = async (id: string, name: string) => {
    try {
      await api.runScenario(id);
      showToast(`Scenario launched: ${name}`);
    } catch (e) {
      showToast(`Error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  return (
    <div className="space-y-2.5 text-xs">
      <p className="text-[11px] text-slate-400">
        Select a predefined scenario to reconfigure the fleet, tasks, routing algorithm, battery levels, and obstacles.
      </p>
      <div className="scrollbar-thin max-h-[500px] space-y-2 overflow-y-auto pr-1">
        {state.scenarios.map((sc) => {
          const active = state.active_scenario === sc.id;
          return (
            <div
              key={sc.id}
              className={`rounded-lg border p-3 transition ${
                active ? 'border-cyan-400/70 bg-cyan-950/25' : 'border-slate-800/90 bg-[#080d16] hover:border-slate-700'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-slate-100">{sc.name}</div>
                  <div className="mt-0.5 text-[10px] leading-relaxed text-slate-400">{sc.description}</div>
                </div>
                <button
                  type="button"
                  onClick={() => launch(sc.id, sc.name)}
                  className="flex shrink-0 items-center gap-1 rounded border border-cyan-500/40 bg-cyan-500/20 px-2.5 py-1 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/30"
                >
                  <PlayCircle className="h-3.5 w-3.5" /> Run
                </button>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5 font-mono text-[9px]">
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-cyan-300">{sc.robot_count} AMRs</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-blue-300">{sc.task_count} tasks</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-emerald-300">{sc.algorithm}</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-amber-300">{sc.sim_speed}x</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
