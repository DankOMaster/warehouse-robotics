import { useEffect } from 'react';
import {
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  FlaskConical,
  GitMerge,
  History,
  LayoutDashboard,
  MessageSquareCode,
  Package,
  Route,
  ShoppingCart,
  SlidersHorizontal,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { api } from './api';
import { AnalyticsPanel } from './components/AnalyticsPanel';
import { AssistantPanel } from './components/AssistantPanel';
import { BuilderPanel } from './components/BuilderPanel';
import { CoordinationPanel } from './components/CoordinationPanel';
import { FleetPanel } from './components/FleetPanel';
import { InventoryPanel } from './components/InventoryPanel';
import { MaintenancePanel } from './components/MaintenancePanel';
import { OptimizationPanel } from './components/OptimizationPanel';
import { OrdersOmsPanel } from './components/OrdersOmsPanel';
import { OverviewPanel } from './components/OverviewPanel';
import { RoutingPanel } from './components/RoutingPanel';
import { ScenariosPanel } from './components/ScenariosPanel';
import { SnapshotsPanel } from './components/SnapshotsPanel';
import { TasksPanel } from './components/TasksPanel';
import { TopBar } from './components/TopBar';
import { WarehouseScene3D } from './components/WarehouseScene3D';
import { useTwinStore } from './store';
import { STATUS_COLORS, type DrawerTab } from './types';
import { pct } from './format';

const TABS: { id: DrawerTab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'fleet', label: 'Fleet', icon: Bot },
  { id: 'tasks', label: 'Tasks', icon: ClipboardList },
  { id: 'oms', label: 'OMS', icon: ShoppingCart },
  { id: 'inventory', label: 'Stock', icon: Package },
  { id: 'routing', label: 'Routing', icon: Route },
  { id: 'coordination', label: 'Coord', icon: GitMerge },
  { id: 'maintenance', label: 'Health', icon: Wrench },
  { id: 'optimize', label: 'Optim', icon: Sparkles },
  { id: 'analytics', label: 'Stats', icon: BarChart3 },
  { id: 'twin', label: 'Replay', icon: History },
  { id: 'assistant', label: 'Assist', icon: MessageSquareCode },
  { id: 'scenarios', label: 'Scen', icon: FlaskConical },
  { id: 'builder', label: 'Build', icon: SlidersHorizontal },
];

export function App() {
  const activeTab = useTwinStore((s) => s.activeTab);
  const drawerOpen = useTwinStore((s) => s.drawerOpen);
  const state = useTwinStore((s) => s.state);
  const replayMode = useTwinStore((s) => s.replayMode);
  const replayFrame = useTwinStore((s) => s.replayFrame);
  const toast = useTwinStore((s) => s.toast);
  const setActiveTab = useTwinStore((s) => s.setActiveTab);
  const setDrawerOpen = useTwinStore((s) => s.setDrawerOpen);
  const setState = useTwinStore((s) => s.setState);
  const setConnected = useTwinStore((s) => s.setConnected);

  // Poll live simulation state smoothly
  useEffect(() => {
    let alive = true;
    let timer = 0;
    const poll = async () => {
      try {
        const snap = await api.getState();
        if (alive) setState(snap);
      } catch (e) {
        if (alive) setConnected(false, e instanceof Error ? e.message : 'Disconnected');
      } finally {
        if (alive) timer = window.setTimeout(poll, 350);
      }
    };
    poll();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [setState, setConnected]);

  return (
    <div className="flex h-[calc(100vh-1.5rem)] w-screen flex-col overflow-hidden bg-[#05080d] text-slate-100">
      <TopBar />

      <div className="relative flex flex-1 overflow-hidden">
        {/* Left Compact Icon Rail (scrollable for all 14 modules) */}
        <nav className="glass-panel scrollbar-thin z-20 flex w-14 shrink-0 flex-col items-center gap-0.5 overflow-y-auto border-r border-cyan-500/15 py-1.5">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id && drawerOpen;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveTab(t.id)}
                title={t.label}
                className={`flex w-11 shrink-0 flex-col items-center gap-0.5 rounded-lg py-1 text-[8px] transition ${
                  active
                    ? 'bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50'
                    : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span className="truncate">{t.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Full-bleed 3D Warehouse Digital Twin */}
        <main className="relative flex-1 overflow-hidden">
          <WarehouseScene3D />

          {replayMode && replayFrame && (
            <div className="glass-panel absolute left-1/2 top-3 z-30 -translate-x-1/2 rounded-full border border-amber-400/60 bg-amber-950/70 px-4 py-1 font-mono text-[11px] font-semibold text-amber-200">
              REPLAY MODE · t={replayFrame.sim_time}s
            </div>
          )}

          {/* Floating Bottom-Left Legend Strip */}
          <div className="glass-panel pointer-events-none absolute bottom-3 left-3 hidden flex-wrap items-center gap-2 rounded-lg px-3 py-1.5 text-[10px] md:flex">
            {(['NAVIGATING', 'TRANSPORTING', 'PICKING', 'DELIVERING', 'CHARGING', 'IDLE', 'EMERGENCY_STOP'] as const).map((st) => (
              <span key={st} className="flex items-center gap-1 font-mono text-slate-300">
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: STATUS_COLORS[st] }} />
                {st.replace('_', ' ')}
              </span>
            ))}
          </div>

          {/* Floating Bottom-Right Mini KPI Pill */}
          {state && (
            <div className="glass-panel pointer-events-none absolute bottom-3 right-3 flex items-center gap-3 rounded-lg px-3 py-1.5 font-mono text-[11px]">
              <span className="text-slate-400">
                AMRs <strong className="text-cyan-300">{state.overview.active_robots}/{state.overview.total_robots}</strong>
              </span>
              <span className="text-slate-400">
                Done <strong className="text-emerald-300">{state.overview.completed_tasks}</strong>
              </span>
              <span className="text-slate-400">
                Eff <strong className="text-cyan-200">{pct(state.overview.warehouse_efficiency_pct)}</strong>
              </span>
              <span className="rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] text-cyan-300">
                {state.algorithm}
              </span>
            </div>
          )}

          {/* Toast Feedback */}
          {toast && (
            <div className="glass-panel absolute left-1/2 top-12 z-30 -translate-x-1/2 rounded-full border border-cyan-400/50 px-4 py-1.5 text-xs font-medium text-cyan-100 shadow-lg">
              {toast}
            </div>
          )}
        </main>

        {/* Collapsible Right Control Drawer */}
        <aside
          className={`glass-panel z-20 flex shrink-0 flex-col border-l border-cyan-500/20 transition-all duration-200 ${
            drawerOpen ? 'w-[345px] xl:w-[375px]' : 'w-0 overflow-hidden border-l-0'
          }`}
        >
          <div className="flex h-10 shrink-0 items-center justify-between border-b border-slate-800/90 px-3">
            <span className="text-xs font-bold uppercase tracking-wider text-cyan-300">
              {TABS.find((t) => t.id === activeTab)?.label}
            </span>
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-cyan-200"
              title="Collapse drawer"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <div className="scrollbar-thin flex-1 overflow-y-auto p-3">
            {activeTab === 'overview' && <OverviewPanel />}
            {activeTab === 'fleet' && <FleetPanel />}
            {activeTab === 'tasks' && <TasksPanel />}
            {activeTab === 'oms' && <OrdersOmsPanel />}
            {activeTab === 'inventory' && <InventoryPanel />}
            {activeTab === 'routing' && <RoutingPanel />}
            {activeTab === 'coordination' && <CoordinationPanel />}
            {activeTab === 'maintenance' && <MaintenancePanel />}
            {activeTab === 'optimize' && <OptimizationPanel />}
            {activeTab === 'analytics' && <AnalyticsPanel />}
            {activeTab === 'twin' && <SnapshotsPanel />}
            {activeTab === 'assistant' && <AssistantPanel />}
            {activeTab === 'scenarios' && <ScenariosPanel />}
            {activeTab === 'builder' && <BuilderPanel />}
          </div>
        </aside>

        {!drawerOpen && (
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="glass-panel absolute right-3 top-3 z-20 flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs text-cyan-200 hover:border-cyan-400/60"
          >
            <ChevronLeft className="h-3.5 w-3.5" /> Panel
          </button>
        )}
      </div>
    </div>
  );
}
export default App;
