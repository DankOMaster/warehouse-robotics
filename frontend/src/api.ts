import type {
  AlgorithmMode,
  CoordinationSnapshot,
  CustomerOrder,
  CustomScenarioConfig,
  InventoryItem,
  MaintenanceSnapshot,
  OptimizationReport,
  ReplayFrame,
  RouteCompareResult,
  SnapshotMeta,
  StockMovement,
  TwinState,
} from './types';

const BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err?.error?.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getState: () => request<TwinState>('/v2/state'),
  simControl: (body: { action: 'start' | 'pause' | 'resume' | 'step' | 'set_speed'; speed?: number; steps?: number }) =>
    request('/sim/control', { method: 'POST', body: JSON.stringify(body) }),
  resetSim: (robot_count?: number) =>
    request('/v2/sim/reset', { method: 'POST', body: JSON.stringify({ robot_count }) }),
  setAutoAssign: (enabled: boolean) =>
    request('/v2/auto-assign', { method: 'POST', body: JSON.stringify({ enabled }) }),
  addRobot: (body?: { at_node?: string; battery?: number }) =>
    request('/v2/robots/add', { method: 'POST', body: JSON.stringify(body ?? {}) }),
  removeRobot: (robot_id?: string) =>
    request('/v2/robots/remove', { method: 'POST', body: JSON.stringify({ robot_id }) }),
  setRobotEstop: (robot_id: string, active: boolean) =>
    request(`/v2/robots/${encodeURIComponent(robot_id)}/estop`, {
      method: 'POST',
      body: JSON.stringify({ active }),
    }),
  triggerEstop: (reason?: string) =>
    request('/v2/estop', { method: 'POST', body: JSON.stringify({ reason }) }),
  releaseEstop: () => request('/v2/estop/release', { method: 'POST', body: JSON.stringify({}) }),
  createTask: (body: {
    pickup_node: string;
    dropoff_node: string;
    priority: number;
    robot_id?: string;
    sku?: string;
  }) => request('/v2/tasks', { method: 'POST', body: JSON.stringify(body) }),
  generateTasks: (count = 6) =>
    request('/v2/tasks/generate', { method: 'POST', body: JSON.stringify({ count }) }),
  clearTasks: () => request('/v2/tasks/clear', { method: 'POST', body: JSON.stringify({}) }),
  setAlgorithm: (algorithm: AlgorithmMode) =>
    request('/v2/routing/algorithm', { method: 'POST', body: JSON.stringify({ algorithm }) }),
  compareRoutes: (start: string, goal: string) =>
    request<RouteCompareResult>('/v2/routing/compare', {
      method: 'POST',
      body: JSON.stringify({ start, goal }),
    }),
  addObstacle: (body: { label?: string; kind?: string; edge_ids?: string[]; node_ids?: string[] }) =>
    request('/v2/obstacles', { method: 'POST', body: JSON.stringify(body) }),
  deleteObstacle: (obstacle_id: string) =>
    request(`/v2/obstacles/${encodeURIComponent(obstacle_id)}`, { method: 'DELETE' }),
  getInventory: (params?: { search?: string; low_stock?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set('search', params.search);
    if (params?.low_stock) qs.set('low_stock', 'true');
    const q = qs.toString();
    return request<{
      items: InventoryItem[];
      summary: TwinState['inventory_summary'];
      alerts: InventoryItem[];
      movements: StockMovement[];
    }>(`/v2/inventory${q ? `?${q}` : ''}`);
  },
  addInventoryItem: (body: {
    sku: string;
    name: string;
    category: string;
    location_node: string;
    shelf_code: string;
    quantity: number;
    min_threshold: number;
    max_capacity: number;
    unit_weight_kg: number;
  }) => request('/v2/inventory/items', { method: 'POST', body: JSON.stringify(body) }),
  replenishItem: (sku: string, quantity = 20) =>
    request('/v2/inventory/replenish', { method: 'POST', body: JSON.stringify({ sku, quantity }) }),
  sendAssistant: (prompt: string) =>
    request<{ ok: boolean; mode: string; intent: string; message: string; actions: string[]; data: unknown }>(
      '/v2/assistant',
      { method: 'POST', body: JSON.stringify({ prompt }) }
    ),
  runScenario: (scenario_id: string) =>
    request('/v2/scenarios/run', { method: 'POST', body: JSON.stringify({ scenario_id }) }),
  // Phases 6-12 endpoints
  getReplayFrames: (limit = 180) =>
    request<{ frames: ReplayFrame[]; count: number }>(`/v2/replay/frames?limit=${limit}`),
  getSnapshots: () => request<{ snapshots: SnapshotMeta[]; count: number }>('/v2/snapshots'),
  saveSnapshot: (name: string) =>
    request<{ snapshot: SnapshotMeta }>('/v2/snapshots', { method: 'POST', body: JSON.stringify({ name }) }),
  restoreSnapshot: (snapshot_id: string) =>
    request(`/v2/snapshots/${encodeURIComponent(snapshot_id)}/restore`, { method: 'POST', body: JSON.stringify({}) }),
  deleteSnapshot: (snapshot_id: string) =>
    request(`/v2/snapshots/${encodeURIComponent(snapshot_id)}`, { method: 'DELETE' }),
  getCoordination: () => request<CoordinationSnapshot>('/v2/coordination'),
  reassignStalled: () =>
    request<{ count: number }>('/v2/coordination/reassign', { method: 'POST', body: JSON.stringify({}) }),
  getMaintenance: () => request<MaintenanceSnapshot>('/v2/maintenance'),
  simulateFault: (robot_id: string, fault_kind: string) =>
    request('/v2/maintenance/fault', { method: 'POST', body: JSON.stringify({ robot_id, fault_kind }) }),
  scheduleMaintenance: (robot_id: string, task_type: string, note: string) =>
    request('/v2/maintenance/schedule', { method: 'POST', body: JSON.stringify({ robot_id, task_type, note }) }),
  startMaintenance: (robot_id: string) =>
    request(`/v2/maintenance/${encodeURIComponent(robot_id)}/start`, { method: 'POST', body: JSON.stringify({}) }),
  completeMaintenance: (robot_id: string) =>
    request(`/v2/maintenance/${encodeURIComponent(robot_id)}/complete`, { method: 'POST', body: JSON.stringify({}) }),
  getOptimization: () => request<OptimizationReport>('/v2/optimization'),
  applyPriorityOpt: () =>
    request<{ optimized_pending: number; algorithm: string }>('/v2/optimization/apply-priority', {
      method: 'POST',
      body: JSON.stringify({}),
    }),
  getOmsOrders: () =>
    request<{ orders: CustomerOrder[]; summary: NonNullable<TwinState['oms_summary']> }>('/v2/oms/orders'),
  createOmsOrder: (body: {
    customer_name: string;
    priority: string;
    dropoff_node: string;
    items: { sku: string; quantity: number; pickup_node?: string }[];
  }) => request<{ order: CustomerOrder }>('/v2/oms/orders', { method: 'POST', body: JSON.stringify(body) }),
  cancelOmsOrder: (coid: string) =>
    request(`/v2/oms/orders/${encodeURIComponent(coid)}/cancel`, { method: 'POST', body: JSON.stringify({}) }),
  retryOmsOrder: (coid: string) =>
    request(`/v2/oms/orders/${encodeURIComponent(coid)}/retry`, { method: 'POST', body: JSON.stringify({}) }),
  getCustomScenarios: () => request<{ scenarios: CustomScenarioConfig[] }>('/v2/builder/scenarios'),
  saveCustomScenario: (cfg: CustomScenarioConfig) =>
    request<{ scenario: CustomScenarioConfig }>('/v2/builder/scenarios', {
      method: 'POST',
      body: JSON.stringify(cfg),
    }),
  runCustomScenario: (cfg: CustomScenarioConfig) =>
    request('/v2/builder/run', { method: 'POST', body: JSON.stringify(cfg) }),
  deleteCustomScenario: (sid: string) =>
    request(`/v2/builder/scenarios/${encodeURIComponent(sid)}`, { method: 'DELETE' }),
  analyticsCsvUrl: `${BASE}/v2/analytics/export`,
};
