import type {
  AlgorithmMode,
  BenchmarkComparisonRow,
  BenchmarkLiveAnalytics,
  BenchmarkReport,
  CoordinationSnapshot,
  CrossWarehouseReport,
  CustomerOrder,
  CustomScenarioConfig,
  InventoryItem,
  LayoutValidationResult,
  MaintenanceSnapshot,
  OptimizationReport,
  PlatformSyncSummary,
  ReplayFrame,
  ReplaySessionMeta,
  RouteCompareResult,
  SnapshotMeta,
  StockMovement,
  StockReservation,
  TwinState,
  FleetIntelligenceSnapshot,
  FulfillmentMetrics,
  PackingStationSnapshot,
  WarehouseSummary,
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
    request<{ added: number }>('/v2/inventory/replenish', { method: 'POST', body: JSON.stringify({ sku, quantity }) }),
  sendAssistant: (prompt: string) =>
    request<{ ok: boolean; mode: string; intent: string; message: string; actions: string[]; data: unknown }>(
      '/v2/assistant',
      { method: 'POST', body: JSON.stringify({ prompt }) }
    ),
  runScenario: (scenario_id: string) =>
    request('/v2/scenarios/run', { method: 'POST', body: JSON.stringify({ scenario_id }) }),
  // History, fleet, maintenance, order and analytics endpoints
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
  // Multi-warehouse digital-twin platform endpoints
  getPlatformSync: () => request<PlatformSyncSummary>('/v2/platform/sync'),
  getPlatformSessions: (warehouse_id?: string) => {
    const q = warehouse_id ? `?warehouse_id=${encodeURIComponent(warehouse_id)}` : '';
    return request<{ warehouse_id: string; sessions: ReplaySessionMeta[]; count: number }>(`/v2/platform/sessions${q}`);
  },
  startPlatformSession: (body?: { name?: string; seed?: number; warehouse_id?: string }) =>
    request<{ session: ReplaySessionMeta }>('/v2/platform/sessions/start', {
      method: 'POST',
      body: JSON.stringify(body ?? {}),
    }),
  stopPlatformSession: (session_id: string, warehouse_id?: string) =>
    request<{ session: ReplaySessionMeta }>(`/v2/platform/sessions/${encodeURIComponent(session_id)}/stop`, {
      method: 'POST',
      body: JSON.stringify({ warehouse_id: warehouse_id ?? '' }),
    }),
  getPlatformSessionFrames: (session_id: string, limit = 200, offset = 0, warehouse_id?: string) => {
    const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (warehouse_id) qs.set('warehouse_id', warehouse_id);
    return request<{
      session_id: string;
      warehouse_id: string;
      data_origin: 'replayed';
      is_live: false;
      total: number;
      offset: number;
      count: number;
      frames: ReplayFrame[];
    }>(`/v2/platform/sessions/${encodeURIComponent(session_id)}/frames?${qs.toString()}`);
  },
  getPlatformSessionExport: (session_id: string, warehouse_id?: string) => {
    const q = warehouse_id ? `?warehouse_id=${encodeURIComponent(warehouse_id)}` : '';
    return request<Record<string, unknown>>(`/v2/platform/sessions/${encodeURIComponent(session_id)}/export${q}`);
  },
  comparePlatformSessions: (session_a: string, session_b: string, warehouse_id?: string) =>
    request<Record<string, unknown>>('/v2/platform/sessions/compare', {
      method: 'POST',
      body: JSON.stringify({ session_a, session_b, warehouse_id }),
    }),
  getPlatformWarehouses: () =>
    request<{ warehouses: WarehouseSummary[]; count: number }>('/v2/platform/warehouses'),
  registerPlatformWarehouse: (body: { warehouse_id: string; name?: string; facility_path: string; robot_count?: number }) =>
    request<{ warehouse: WarehouseSummary }>('/v2/platform/warehouses', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  comparePlatformWarehouses: () => request<CrossWarehouseReport>('/v2/platform/warehouses/compare'),
  getPlatformWarehouseState: (warehouse_id: string) =>
    request<{ warehouse_id: string; data_origin: string; state: TwinState }>(
      `/v2/platform/warehouses/${encodeURIComponent(warehouse_id)}/state`
    ),
  validatePlatformLayout: (layout: unknown) =>
    request<LayoutValidationResult>('/v2/platform/layout/validate', {
      method: 'POST',
      body: JSON.stringify({ layout }),
    }),
  platformLayoutExportUrl: (format: 'json' | 'yaml' = 'json') =>
    `${BASE}/v2/platform/layout/export?format=${format}`,
  getPlatformDeployment: () => request<Record<string, unknown>>('/v2/platform/deployment'),
  analyticsCsvUrl: `${BASE}/v2/analytics/export`,
  getIntelligenceState: (params?: { zone?: string; robot?: string }) => {
    const qs = new URLSearchParams();
    if (params?.zone) qs.set('zone', params.zone);
    if (params?.robot) qs.set('robot', params.robot);
    const q = qs.toString();
    return request<FleetIntelligenceSnapshot>(`/v2/intelligence/state${q ? `?${q}` : ''}`);
  },
  sendIntelligenceAssistant: (prompt: string) =>
    request<{ ok: boolean; mode: string; intent: string; message: string; safety_note: string; data: unknown }>(
      '/v2/intelligence/assistant',
      { method: 'POST', body: JSON.stringify({ prompt }) }
    ),
  setAllocatorStrategy: (strategy: 'baseline_nearest' | 'weighted_intelligent') =>
    request<{ strategy: string }>('/v2/intelligence/strategy', {
      method: 'POST',
      body: JSON.stringify({ strategy }),
    }),
  getFulfillmentMetrics: () => request<FulfillmentMetrics>('/v2/fulfillment/metrics'),
  getFulfillmentOrders: (params?: { status?: string; priority?: string; sku?: string; zone?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.priority) qs.set('priority', params.priority);
    if (params?.sku) qs.set('sku', params.sku);
    if (params?.zone) qs.set('zone', params.zone);
    const q = qs.toString();
    return request<{ orders: CustomerOrder[]; count: number; summary: NonNullable<TwinState['oms_summary']> }>(
      `/v2/fulfillment/orders${q ? `?${q}` : ''}`
    );
  },
  createFulfillmentOrder: (body: {
    customer_name: string;
    priority: string;
    dropoff_node: string;
    items: { sku: string; quantity: number; pickup_node?: string }[];
    use_optimizer?: boolean;
  }) => request<{ order: CustomerOrder }>('/v2/fulfillment/orders', { method: 'POST', body: JSON.stringify(body) }),
  cancelFulfillmentOrder: (coid: string) =>
    request(`/v2/fulfillment/orders/${encodeURIComponent(coid)}/cancel`, { method: 'POST', body: JSON.stringify({}) }),
  retryFulfillmentOrder: (coid: string) =>
    request(`/v2/fulfillment/orders/${encodeURIComponent(coid)}/retry`, { method: 'POST', body: JSON.stringify({}) }),
  getFulfillmentReservations: (status = 'ACTIVE') =>
    request<{ reservations: StockReservation[]; count: number }>(
      `/v2/fulfillment/reservations${status ? `?status=${encodeURIComponent(status)}` : ''}`
    ),
  getInventoryConsistency: () =>
    request<{ ok: boolean; issues: { code: string; sku?: string }[]; total_reserved: number; total_available: number; accuracy_pct: number }>(
      '/v2/fulfillment/consistency'
    ),
  getFulfillmentPacking: () => request<PackingStationSnapshot>('/v2/fulfillment/packing'),
  setPackingStationAvailability: (station_id: string, available: boolean) =>
    request(`/v2/fulfillment/packing/${encodeURIComponent(station_id)}/availability`, {
      method: 'POST',
      body: JSON.stringify({ available }),
    }),
  getBenchmarkAnalytics: () => request<BenchmarkLiveAnalytics>('/v2/benchmark/analytics'),
  getBenchmarkReports: () => request<{ reports: BenchmarkReport[]; count: number }>('/v2/benchmark/reports'),
  runBenchmark: (body: {
    name?: string;
    robot_count?: number;
    task_count?: number;
    allocation_algorithm?: string;
    routing_algorithm?: string;
    charging_strategy?: string;
    traffic_strategy?: string;
  }) => request<{ report: BenchmarkReport }>('/v2/benchmark/run', { method: 'POST', body: JSON.stringify(body) }),
  compareBenchmarks: (configs?: Record<string, unknown>[]) =>
    request<{
      suite_id: string;
      baseline_name: string;
      winner_name: string;
      comparison: BenchmarkComparisonRow[];
      reports: BenchmarkReport[];
    }>('/v2/benchmark/compare', {
      method: 'POST',
      body: JSON.stringify(configs ? { configs } : {}),
    }),
  benchmarkExportUrl: (format: 'csv' | 'json') => `${BASE}/v2/benchmark/export?format=${format}`,
};
