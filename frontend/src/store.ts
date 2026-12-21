import { create } from 'zustand';
import type {
  AssistantMessage,
  CameraMode,
  DrawerTab,
  InventoryItem,
  ReplayFrame,
  RouteCompareResult,
  StockMovement,
  TwinState,
} from './types';

interface TwinStore {
  state: TwinState | null;
  connected: boolean;
  error: string | null;
  activeTab: DrawerTab;
  drawerOpen: boolean;
  selectedRobotId: string | null;
  cameraMode: CameraMode;
  showRoutes: boolean;
  showLabels: boolean;
  showCollisions: boolean;
  showHeatmap: boolean;
  resetCameraSignal: number;
  compareResult: RouteCompareResult | null;
  inventoryItems: InventoryItem[];
  inventoryAlerts: InventoryItem[];
  inventoryMovements: StockMovement[];
  assistantMessages: AssistantMessage[];
  replayMode: boolean;
  replayFrame: ReplayFrame | null;
  toast: string | null;

  setState: (s: TwinState) => void;
  setConnected: (ok: boolean, err?: string | null) => void;
  setActiveTab: (tab: DrawerTab) => void;
  setDrawerOpen: (open: boolean) => void;
  selectRobot: (rid: string | null, follow?: boolean) => void;
  setCameraMode: (mode: CameraMode) => void;
  toggleRoutes: () => void;
  toggleLabels: () => void;
  toggleCollisions: () => void;
  toggleHeatmap: () => void;
  triggerResetCamera: () => void;
  setCompareResult: (r: RouteCompareResult | null) => void;
  setInventory: (items: InventoryItem[], alerts: InventoryItem[], movements: StockMovement[]) => void;
  pushAssistantMessage: (m: AssistantMessage) => void;
  setReplay: (active: boolean, frame: ReplayFrame | null) => void;
  showToast: (msg: string) => void;
}

export const useTwinStore = create<TwinStore>((set) => ({
  state: null,
  connected: false,
  error: null,
  activeTab: 'overview',
  drawerOpen: true,
  selectedRobotId: null,
  cameraMode: 'perspective',
  showRoutes: true,
  showLabels: true,
  showCollisions: true,
  showHeatmap: true,
  resetCameraSignal: 0,
  compareResult: null,
  inventoryItems: [],
  inventoryAlerts: [],
  inventoryMovements: [],
  replayMode: false,
  replayFrame: null,
  assistantMessages: [
    {
      id: 'welcome',
      role: 'assistant',
      mode: 'local_rule_parser',
      intent: 'ready',
      text: "Warehouse Robotics AI 2.0 Assistant ready (local deterministic rule parser — no fabricated LLM claims). Try asking: 'Which robot is currently idle?', 'Show all robots with low battery', 'Create a delivery task for Package 102', or 'Optimize the warehouse routes'.",
      ts: Date.now(),
    },
  ],
  toast: null,

  setState: (state) => set({ state, connected: true, error: null }),
  setConnected: (connected, error = null) => set({ connected, error }),
  setActiveTab: (activeTab) => set({ activeTab, drawerOpen: true }),
  setDrawerOpen: (drawerOpen) => set({ drawerOpen }),
  selectRobot: (selectedRobotId, follow = false) =>
    set((prev) => ({
      selectedRobotId,
      cameraMode: follow && selectedRobotId ? 'follow' : prev.cameraMode,
    })),
  setCameraMode: (cameraMode) => set({ cameraMode }),
  toggleRoutes: () => set((s) => ({ showRoutes: !s.showRoutes })),
  toggleLabels: () => set((s) => ({ showLabels: !s.showLabels })),
  toggleCollisions: () => set((s) => ({ showCollisions: !s.showCollisions })),
  toggleHeatmap: () => set((s) => ({ showHeatmap: !s.showHeatmap })),
  triggerResetCamera: () => set((s) => ({ resetCameraSignal: s.resetCameraSignal + 1, cameraMode: 'perspective' })),
  setCompareResult: (compareResult) => set({ compareResult }),
  setInventory: (inventoryItems, inventoryAlerts, inventoryMovements) =>
    set({ inventoryItems, inventoryAlerts, inventoryMovements }),
  pushAssistantMessage: (m) =>
    set((s) => ({ assistantMessages: [...s.assistantMessages.slice(-40), m] })),
  setReplay: (replayMode, replayFrame) => set({ replayMode, replayFrame }),
  showToast: (toast) => {
    set({ toast });
    window.setTimeout(() => {
      set((s) => (s.toast === toast ? { toast: null } : s));
    }, 3200);
  },
}));
