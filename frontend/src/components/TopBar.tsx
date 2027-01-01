import {
  Activity,
  Bot,
  Camera,
  Eye,
  Flame,
  OctagonAlert,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Route,
  ShieldAlert,
  Tag,
  Trash2,
} from 'lucide-react';
import { api } from '../api';
import { useTwinStore } from '../store';

const SPEEDS = [1, 2, 5, 10];

export function TopBar() {
  const state = useTwinStore((s) => s.state);
  const connected = useTwinStore((s) => s.connected);
  const replayMode = useTwinStore((s) => s.replayMode);
  const cameraMode = useTwinStore((s) => s.cameraMode);
  const showRoutes = useTwinStore((s) => s.showRoutes);
  const showLabels = useTwinStore((s) => s.showLabels);
  const showCollisions = useTwinStore((s) => s.showCollisions);
  const showHeatmap = useTwinStore((s) => s.showHeatmap);
  const setCameraMode = useTwinStore((s) => s.setCameraMode);
  const toggleRoutes = useTwinStore((s) => s.toggleRoutes);
  const toggleLabels = useTwinStore((s) => s.toggleLabels);
  const toggleCollisions = useTwinStore((s) => s.toggleCollisions);
  const toggleHeatmap = useTwinStore((s) => s.toggleHeatmap);
  const triggerResetCamera = useTwinStore((s) => s.triggerResetCamera);
  const showToast = useTwinStore((s) => s.showToast);

  const running = state?.sim.running ?? false;
  const speed = state?.sim.speed ?? 1;
  const estop = state?.global_estop ?? false;
  const syncState = replayMode ? 'REPLAY' : state?.platform_sync?.sync_state ?? (connected ? 'SYNCED' : 'DISCONNECTED');
  const originLabel = replayMode ? 'REPLAYED' : (state?.platform_sync?.data_origin ?? 'simulated').toUpperCase();
  const syncTone =
    syncState === 'SYNCED'
      ? 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
      : syncState === 'REPLAY' || syncState === 'STALE'
        ? 'border-amber-500/40 bg-amber-500/15 text-amber-300'
        : syncState === 'DISCONNECTED'
          ? 'border-rose-500/40 bg-rose-500/15 text-rose-300'
          : 'border-slate-600/50 bg-slate-800/60 text-slate-300';

  const act = async (fn: () => Promise<unknown>, okMsg: string) => {
    try {
      await fn();
      showToast(okMsg);
    } catch (e) {
      showToast(`Error: ${e instanceof Error ? e.message : String(e)}`);
    }
  };

  return (
    <header className="glass-panel z-20 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-cyan-500/20 px-3">
      {/* Brand */}
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-cyan-400/40 bg-cyan-500/15 font-mono text-sm font-bold text-cyan-300 shadow-[0_0_16px_rgba(0,216,255,0.2)]">
          WR
        </div>
        <div className="leading-tight">
          <div className="flex items-center gap-1.5 text-sm font-bold tracking-wide text-slate-100">
            FLEET <span className="text-cyan-400">3D VIEW</span>
          </div>
          <div className="flex items-center gap-1.5 font-mono text-[10px] text-slate-400">
            <span className={`inline-block h-1.5 w-1.5 rounded-full ${connected ? 'bg-emerald-400 shadow-[0_0_6px_#34d399]' : 'bg-rose-500'}`} />
            <span>{state ? `${state.facility.name} · t=${state.sim.sim_time.toFixed(1)}s` : 'CONNECTING…'}</span>
            <span className={`rounded border px-1 py-0 text-[9px] font-semibold ${syncTone}`} title={`Data origin: ${originLabel}`}>
              {syncState} · {originLabel}
            </span>
          </div>
        </div>
      </div>

      {/* Simulation Controls */}
      <div className="flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-[#070b12]/80 px-2 py-1">
        <button
          type="button"
          onClick={() => act(() => api.simControl({ action: running ? 'pause' : 'resume' }), running ? 'Simulation paused' : 'Simulation resumed')}
          className={`flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition ${
            running ? 'bg-amber-500/15 text-amber-300 hover:bg-amber-500/25' : 'bg-cyan-500/20 text-cyan-200 hover:bg-cyan-500/30'
          }`}
          title={running ? 'Pause simulation' : 'Start / Resume simulation'}
        >
          {running ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          <span className="hidden xl:inline">{running ? 'Pause' : 'Start'}</span>
        </button>

        <button
          type="button"
          onClick={() => act(() => api.resetSim(state?.overview.total_robots ?? 6), 'Simulation reset')}
          className="rounded p-1 text-slate-300 hover:bg-slate-800 hover:text-cyan-300"
          title="Reset simulation"
        >
          <RotateCcw className="h-3.5 w-3.5" />
        </button>

        <div className="mx-1 h-4 w-px bg-slate-700/70" />

        {SPEEDS.map((sp) => (
          <button
            key={sp}
            type="button"
            onClick={() => act(() => api.simControl({ action: 'set_speed', speed: sp }), `Speed set to ${sp}x`)}
            className={`rounded px-1.5 py-0.5 font-mono text-[11px] transition ${
              Math.abs(speed - sp) < 0.1
                ? 'bg-cyan-500/25 text-cyan-200 ring-1 ring-cyan-400/50'
                : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
            }`}
          >
            {sp}x
          </button>
        ))}

        <div className="mx-1 h-4 w-px bg-slate-700/70" />

        <button
          type="button"
          onClick={() => act(() => api.addRobot(), 'Added new AMR')}
          className="flex items-center gap-1 rounded px-1.5 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/15"
          title="Add robot to fleet"
        >
          <Plus className="h-3.5 w-3.5" />
          <Bot className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={() => act(() => api.generateTasks(5), 'Generated 5 tasks')}
          className="hidden items-center gap-1 rounded px-1.5 py-1 text-[11px] text-blue-300 hover:bg-blue-500/15 lg:flex"
          title="Generate 5 random SKU delivery tasks"
        >
          <Activity className="h-3.5 w-3.5" />
          <span>+5 Tasks</span>
        </button>
        <button
          type="button"
          onClick={() => act(() => api.clearTasks(), 'Cleared pending tasks')}
          className="hidden rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-rose-300 xl:block"
          title="Clear pending tasks"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Visualization Toggles & Camera Modes */}
      <div className="hidden items-center gap-1 md:flex">
        <button
          type="button"
          onClick={toggleRoutes}
          title="Toggle planned routes"
          className={`rounded p-1.5 text-xs ${showRoutes ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-500 hover:bg-slate-800'}`}
        >
          <Route className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={toggleLabels}
          title="Toggle robot labels"
          className={`rounded p-1.5 text-xs ${showLabels ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-500 hover:bg-slate-800'}`}
        >
          <Tag className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={toggleCollisions}
          title="Toggle collision markers"
          className={`rounded p-1.5 text-xs ${showCollisions ? 'bg-amber-500/20 text-amber-300' : 'text-slate-500 hover:bg-slate-800'}`}
        >
          <ShieldAlert className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={toggleHeatmap}
          title="Toggle congestion heatmap"
          className={`rounded p-1.5 text-xs ${showHeatmap ? 'bg-rose-500/20 text-rose-300' : 'text-slate-500 hover:bg-slate-800'}`}
        >
          <Flame className="h-3.5 w-3.5" />
        </button>

        <div className="mx-1 h-4 w-px bg-slate-700/70" />

        {(['perspective', 'top', 'follow'] as const).map((mode) => (
          <button
            key={mode}
            type="button"
            onClick={() => (mode === 'perspective' ? triggerResetCamera() : setCameraMode(mode))}
            className={`flex items-center gap-1 rounded px-2 py-1 text-[11px] capitalize ${
              cameraMode === mode ? 'bg-blue-500/25 text-blue-200 ring-1 ring-blue-400/40' : 'text-slate-400 hover:bg-slate-800'
            }`}
          >
            {mode === 'perspective' ? <Camera className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
            <span className="hidden lg:inline">{mode}</span>
          </button>
        ))}
      </div>

      {/* E-Stop + Classic Views */}
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() =>
            act(
              () => (estop ? api.releaseEstop() : api.triggerEstop('Operator Header E-Stop')),
              estop ? 'Emergency stop released' : 'EMERGENCY STOP ENGAGED'
            )
          }
          className={`flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-semibold tracking-wide transition ${
            estop
              ? 'animate-pulse border-rose-400 bg-rose-600 text-white shadow-[0_0_16px_rgba(244,63,94,0.6)]'
              : 'border-rose-500/40 bg-rose-500/15 text-rose-300 hover:bg-rose-500/25'
          }`}
        >
          <OctagonAlert className="h-3.5 w-3.5" />
          <span>{estop ? 'RELEASE' : 'E-STOP'}</span>
        </button>

        <a
          href="/"
          className="hidden rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 xl:inline"
        >
          2D Graph
        </a>
        <a
          href="/wms"
          className="hidden rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 xl:inline"
        >
          WMS
        </a>
      </div>
    </header>
  );
}
