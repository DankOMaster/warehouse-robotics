export type RobotStatus =
  | 'IDLE'
  | 'ASSIGNED'
  | 'NAVIGATING'
  | 'PICKING'
  | 'TRANSPORTING'
  | 'DELIVERING'
  | 'COMPLETED'
  | 'CHARGING'
  | 'WAITING'
  | 'EMERGENCY_STOP'
  | 'OBSTACLE_AVOIDANCE'
  | 'ERROR';

export type AlgorithmMode = 'astar' | 'dijkstra' | 'congestion_astar';
export type CameraMode = 'perspective' | 'top' | 'follow';
export type DrawerTab =
  | 'overview'
  | 'fleet'
  | 'tasks'
  | 'oms'
  | 'inventory'
  | 'routing'
  | 'coordination'
  | 'maintenance'
  | 'optimize'
  | 'analytics'
  | 'twin'
  | 'assistant'
  | 'scenarios'
  | 'builder';

export interface Pose2D {
  x: number;
  y: number;
  theta: number;
}

export interface FacilityNode {
  id: string;
  node_type: string;
  pose: Pose2D;
}

export interface FacilityEdge {
  id: string;
  start_node: string;
  end_node: string;
  max_velocity?: number | null;
  bidirectional: boolean;
  edge_type: string;
}

export interface FacilityZone {
  id: string;
  zone_type: string;
  polygon: [number, number][];
  speed_limit?: number | null;
  active: boolean;
}

export interface FacilityAsset {
  id: string;
  asset_type: string;
  asset_version: number;
  pose: Pose2D;
  parent_node: string;
  available: boolean;
}

export interface FacilityMap {
  name: string;
  facility_map_version: number;
  frame: string;
  default_speed: number;
  nodes: FacilityNode[];
  edges: FacilityEdge[];
  zones: FacilityZone[];
  assets: FacilityAsset[];
}

export interface TaskHistoryEntry {
  order_id: string;
  sku: string;
  pickup_node: string;
  dropoff_node: string;
  duration_s: number;
  distance_m: number;
  efficiency_pct: number;
  completed_at: number;
  state: string;
}

export interface RobotSnapshot {
  robot_id: string;
  status: RobotStatus;
  at_node: string;
  pose: Pose2D;
  speed_mps: number;
  battery: number;
  battery_pct: number;
  low_battery: boolean;
  available: boolean;
  estop: boolean;
  load_kg: number;
  load_capacity_kg: number;
  carried_sku: string;
  destination: string;
  current_order_id: string | null;
  charging: boolean;
  charging_docked: boolean;
  distance_traveled_m: number;
  energy_consumed_wh: number;
  eta_seconds: number | null;
  route_nodes: string[];
  planned_points: [number, number][];
  actual_trail: [number, number][];
  task_history: TaskHistoryEntry[];
}

export interface OrderSnapshot {
  order_id: string;
  task_type: string;
  pickup_node: string;
  dropoff_node: string;
  state: string;
  robot_id: string | null;
  priority: number;
  sku: string;
  created_at: number;
  started_at: number | null;
  completed_at: number | null;
  duration: number | null;
  rejection_reason?: string;
  queue_detail?: string;
  verification?: {
    pickup_verified: boolean;
    delivery_verified: boolean;
    sku: string | null;
  };
}

export interface DynamicObstacle {
  obstacle_id: string;
  label: string;
  kind: string;
  edge_ids: string[];
  node_ids: string[];
  x: number;
  y: number;
  radius: number;
  active: boolean;
  created_at: number;
}

export interface InventoryItem {
  sku: string;
  name: string;
  category: string;
  location_node: string;
  shelf_code: string;
  quantity: number;
  min_threshold: number;
  max_capacity: number;
  unit_weight_kg: number;
  barcode: string;
  low_stock: boolean;
  utilization_pct: number;
}

export interface StockMovement {
  movement_id: string;
  timestamp: number;
  sku: string;
  movement_type: string;
  delta: number;
  quantity_after: number;
  robot_id: string;
  order_id: string;
  location_node: string;
  barcode_scanned: string;
  verified: boolean;
  note: string;
}

export interface ScenarioSpec {
  id: string;
  name: string;
  description: string;
  robot_count: number;
  algorithm: string;
  sim_speed: number;
  task_count: number;
  low_battery_robots: number;
  inject_obstacle: boolean;
  trigger_estop: boolean;
  highlight: string;
}

export interface AisleCongestion {
  aisle: string;
  active_robots: number;
  wait_events: number;
  traversals: number;
  score: number;
}

export interface AnalyticsSnapshot {
  sim_time: number;
  tasks_completed: number;
  tasks_pending: number;
  tasks_active: number;
  throughput_per_hour: number;
  avg_delivery_time_s: number;
  fleet_utilization_pct: number;
  avg_uptime_pct?: number;
  delivery_success_rate_pct?: number | null;
  order_fulfillment_efficiency_pct?: number | null;
  total_distance_m: number;
  avg_distance_m: number;
  total_energy_wh: number;
  traction_energy_wh: number;
  idle_energy_wh: number;
  total_charged_wh: number;
  route_efficiency_pct: number | null;
  warehouse_efficiency_pct: number | null;
  collision_events_count: number;
  deadlock_events_count: number;
  charging_queue_size: number;
  congestion_by_aisle: AisleCongestion[];
  throughput_timeline: { label: string; completed: number }[];
  robot_comparison?: {
    robot_id: string;
    completed_tasks: number;
    distance_m: number;
    energy_wh: number;
    avg_speed_mps: number;
    health_score: number;
    battery_pct: number;
    downtime_s: number;
    uptime_pct: number;
  }[];
  historical_trends?: {
    sim_time: number;
    efficiency_pct: number | null;
    utilization_pct: number;
    energy_wh: number;
    throughput_per_hr: number;
  }[];
  edge_heat: Record<string, number>;
}

export interface SnapshotMeta {
  snapshot_id: string;
  name: string;
  created_at: number;
  sim_time: number;
  algorithm: string;
  active_scenario: string;
  robot_count: number;
  order_count: number;
}

export interface ReplayFrame {
  sim_time: number;
  ts: number;
  overview: TwinState['overview'];
  robots: {
    robot_id: string;
    status: RobotStatus;
    at_node: string;
    pose: Pose2D;
    battery_pct: number;
    carried_sku: string;
    destination: string;
  }[];
  obstacles: { obstacle_id: string; label: string; x: number; y: number; active: boolean }[];
}

export interface CoordinationSnapshot {
  shared_map_version: number;
  intersection_count: number;
  active_intersection_tokens: { node_id: string; holder: string; wait_events: number }[];
  predicted_conflicts: {
    node_id: string;
    is_intersection: boolean;
    winner: string;
    risk: string;
    contenders: { robot_id: string; steps_ahead: number; priority: number }[];
  }[];
  recent_reassignments: { t: number; order_id: string; from_robot: string; to_robot: string; reason: string }[];
  comms_log: { t: number; from: string; to: string; type: string; summary: string }[];
}

export interface MaintenanceSnapshot {
  disclaimer: string;
  summary: {
    avg_health_score: number;
    healthy_count: number;
    monitor_count: number;
    service_due_count: number;
    in_maintenance_count: number;
    total_downtime_s: number;
  };
  profiles: {
    robot_id: string;
    health_score: number;
    battery_soh: number;
    motor_health: number;
    wheel_wear_pct: number;
    motor_temp_c: number;
    downtime_s: number;
    active_faults: string[];
    in_maintenance: boolean;
    maintenance_status: string;
    predicted_rul_hours: number;
  }[];
  alerts: { robot_id: string; status: string; health_score: number; faults: string[]; predicted_rul_hours: number }[];
  scheduled: { job_id: string; robot_id: string; task_type: string; note: string; status: string; created_at: number }[];
  history: { event_id: string; robot_id: string; kind: string; detail: string; sim_time: number }[];
}

export interface OptimizationReport {
  efficiency_score: number | null;
  breakdown: {
    route_efficiency_pct: number | null;
    traffic_flow_score: number;
    fleet_utilization_pct: number;
    fleet_health_score: number;
    fulfillment_rate_pct: number | null;
  };
  shelf_placement_recommendations: {
    sku: string;
    name: string;
    demand_score: number;
    current_node: string;
    recommended_node: string;
    distance_saving_per_trip_m: number;
    estimated_total_saving_m: number;
    reason: string;
  }[];
  high_demand_skus: { sku: string; picks: number; location: string }[];
  order_batches: { batch_id: string; pickup_node: string; order_ids: string[]; dropoff_nodes: string[]; size: number; estimated_saving_m: number }[];
  estimated_batch_distance_saving_m: number;
  congestion_recommendations: { aisle: string; score: number; recommendation: string }[];
  pending_optimizable_count: number;
  data_source: string;
}

export interface CustomerOrder {
  customer_order_id: string;
  customer_name: string;
  priority: string;
  dropoff_node: string;
  status: string;
  progress_pct: number;
  item_count: number;
  completed_items: number;
  retry_count: number;
  created_at: number;
  items: {
    sku: string;
    name: string;
    quantity: number;
    pickup_node: string;
    dropoff_node: string;
    task_id: string | null;
    status: string;
  }[];
  history: string[];
  packing_station?: string;
  zone?: string;
  failure_reason?: string;
  fulfillment_time_s?: number | null;
}

export interface PackingStation {
  station_id: string;
  node_id: string;
  capacity: number;
  pack_time_per_unit_s: number;
  available: boolean;
  queue_depth: number;
  active_count: number;
  completed_count: number;
  failed_count: number;
  utilization_pct: number;
  avg_wait_s: number;
  avg_pack_s: number;
  downtime_s: number;
}

export interface PackingStationSnapshot {
  station_count: number;
  online_count: number;
  total_queue_depth: number;
  total_active: number;
  total_completed: number;
  total_failed: number;
  utilization_pct: number;
  stations: PackingStation[];
}

export interface InventoryHeatmapEntry {
  node_id: string;
  zone: string;
  sku_count: number;
  total_qty: number;
  reserved_qty: number;
  available_qty: number;
  max_capacity: number;
  fill_pct: number;
  low_stock_skus: string[];
  pick_events: number;
}

export interface ZoneOccupancyEntry {
  zone: string;
  robots_present: number;
  robots_active: number;
  utilization_pct: number;
}

export interface FulfillmentMetrics {
  sim_time: number;
  total_orders: number;
  pending_orders: number;
  orders_in_fulfillment: number;
  picking_orders: number;
  packing_orders: number;
  completed_orders: number;
  failed_orders: number;
  cancelled_orders: number;
  avg_fulfillment_time_s: number;
  avg_picking_time_s: number;
  picking_efficiency_pct: number | null;
  inventory_utilization_pct: number;
  inventory_accuracy_pct: number;
  packing_station_utilization_pct: number;
  orders_per_hour: number;
  robot_utilization_pct: number;
  failed_order_rate_pct: number;
  task_reassignment_count: number;
  active_reservations: number;
  consistency_ok: boolean;
}

export interface StockReservation {
  reservation_id: string;
  order_id: string;
  sku: string;
  quantity: number;
  location_node: string;
  status: string;
  committed_qty: number;
}

export interface CustomScenarioConfig {
  id?: string;
  name: string;
  description?: string;
  width_m: number;
  depth_m: number;
  algorithm: AlgorithmMode;
  sim_speed: number;
  random_seed?: number;
  traffic_density?: 'low' | 'medium' | 'high';
  robots: { robot_id: string; at_node: string; battery: number }[];
  shelves: { label: string; x: number; y: number }[];
  obstacles: { label: string; edge_ids: string[]; node_ids: string[] }[];
  tasks: { pickup_node: string; dropoff_node: string; priority: number; sku: string }[];
}

export interface TwinSyncHealth {
  warehouse_id: string;
  sync_state: 'SYNCED' | 'STALE' | 'DISCONNECTED' | 'REPLAY' | 'WAITING';
  data_origin: 'simulated' | 'replayed' | 'physical';
  is_live_physical: boolean;
  stale: boolean;
  update_hz: number;
  stale_after_s: number;
  disconnect_after_s: number;
  sequence: number;
  age_seconds: number | null;
  last_sim_time: number | null;
  state_checksum: string;
  avg_ingest_ms: number;
  p95_ingest_ms: number;
  dropped_updates: number;
  reconnect_count: number;
  consistency_ok: boolean;
  consistency_issues: string[];
  recent_events: { ts: number; kind: string; detail: string }[];
}

export interface PlatformSyncSummary {
  warehouse_id: string;
  sync: TwinSyncHealth;
  active_session_id: string | null;
  warehouse_count: number;
  session_count: number;
  deployment: Record<string, unknown>;
}

export interface ReplaySessionMeta {
  session_id: string;
  warehouse_id: string;
  name: string;
  recorded_origin: string;
  seed: number | null;
  config: Record<string, unknown>;
  status: 'RECORDING' | 'COMPLETED';
  started_at: number;
  ended_at: number | null;
  frame_count: number;
  event_count: number;
}

export interface WarehouseSummary {
  warehouse_id: string;
  name: string;
  facility_ref: string;
  data_origin: string;
  is_primary: boolean;
  robot_count: number;
  active_robots: number;
  idle_robots: number;
  tasks_completed: number;
  tasks_pending: number;
  throughput_per_hour: number;
  fleet_utilization_pct: number;
  avg_delivery_time_s: number;
  total_energy_wh: number;
  avg_uptime_pct: number;
  top_congestion_zone: string;
  top_congestion_score: number;
  inventory_units: number;
  low_stock_count: number;
  sim_time_s: number;
}

export interface CrossWarehouseReport {
  evidence: string;
  warehouse_count: number;
  totals: {
    total_robots: number;
    total_tasks_completed: number;
    avg_fleet_utilization_pct: number;
    avg_equipment_availability_pct: number;
    total_energy_wh: number;
  };
  warehouses: WarehouseSummary[];
  recommendations: string[];
}

export interface LayoutValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
  summary: {
    name?: string;
    nodes?: number;
    edges?: number;
    zones?: number;
    assets?: number;
  };
}

export interface TwinState {
  sim: {
    enabled: boolean;
    running: boolean;
    sim_time: number;
    speed: number;
    dt: number;
  };
  facility: FacilityMap;
  algorithm: AlgorithmMode;
  auto_assign: boolean;
  global_estop: boolean;
  estop_reason: string;
  active_scenario: string;
  scenarios: ScenarioSpec[];
  robots: RobotSnapshot[];
  orders: OrderSnapshot[];
  obstacles: DynamicObstacle[];
  inventory_summary: {
    sku_count: number;
    total_units: number;
    low_stock_count: number;
    categories: string[];
    verified_pickups: number;
    verified_deliveries: number;
    movements_count: number;
  };
  analytics: AnalyticsSnapshot;
  overview: {
    total_robots: number;
    active_robots: number;
    idle_robots: number;
    charging_robots: number;
    estop_robots: number;
    waiting_robots: number;
    pending_tasks: number;
    completed_tasks: number;
    total_packages_transported: number;
    warehouse_efficiency_pct: number | null;
  };
  events: {
    collisions: { t: number; robot_a: string; robot_b: string; distance_m: number; x: number; y: number; severity: string }[];
    deadlocks: { t: number; cycle: string[]; action: string }[];
    activity: { t: number; ts: number; kind: string; robot_id: string; message: string }[];
  };
  custom_shelves?: { label: string; x: number; y: number }[];
  warehouse_dims?: { width_m: number; depth_m: number };
  coordination?: CoordinationSnapshot;
  maintenance_summary?: MaintenanceSnapshot['summary'];
  oms_summary?: {
    total: number;
    active: number;
    queued?: number;
    picking?: number;
    packing?: number;
    fulfilled: number;
    failed: number;
    cancelled: number;
    avg_fulfillment_time_s?: number | null;
    fulfillment_rate_pct: number | null;
    failed_rate_pct?: number;
    delivery_success_rate_pct: number | null;
  };
  intelligence?: FleetIntelligenceSnapshot;
  fulfillment_metrics?: FulfillmentMetrics;
  packing_stations?: PackingStationSnapshot;
  inventory_heatmap?: InventoryHeatmapEntry[];
  zone_occupancy?: ZoneOccupancyEntry[];
  snapshots_count?: number;
  replay_frames_count?: number;
  platform_sync?: TwinSyncHealth;
  assistant_mode: string;
  disclaimer: string;
}

export interface RouteCompareResult {
  start: string;
  goal: string;
  algorithm_note: string;
  results: Record<
    AlgorithmMode,
    {
      algorithm: string;
      found: boolean;
      node_ids: string[];
      edge_ids: string[];
      distance_m: number;
      estimated_time_s: number;
      nodes_expanded: number;
      compute_time_ms: number;
      efficiency_pct: number;
      congestion_penalty: number;
      blocked_reason: string;
    }
  >;
  summary: {
    astar_node_reduction_pct: number;
    congestion_rerouted: boolean;
    blocked_edges_count: number;
    blocked_nodes_count: number;
  };
}

export interface AssistantMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  intent?: string;
  mode?: string;
  actions?: string[];
  ts: number;
}

export interface CongestionZoneSnapshot {
  zone: string;
  current_score: number;
  predicted_score: number;
  ewma_score: number;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  robots_present: number;
  avg_speed_mps: number;
  incoming_robots: number;
  wait_events_delta: number;
  congestion_duration_s: number;
}

export interface FleetIntelligenceSnapshot {
  congestion: {
    model: string;
    note: string;
    lookahead_seconds: number;
    samples: number;
    total_high_congestion_s: number;
    severity_counts: Record<'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL', number>;
    zones: CongestionZoneSnapshot[];
    hot_edges: { edge_id: string; score: number }[];
    alternative_routes: {
      zone: string;
      severity: string;
      predicted_score: number;
      start: string;
      goal: string;
      rerouted: boolean;
      baseline_time_s: number;
      suggested_time_s: number;
    }[];
  };
  allocator: {
    strategy: string;
    decisions_count: number;
    reassignment_count: number;
    recent_decisions: { order_id: string; robot_id: string; score: number; reason: string }[];
  };
  routing: {
    reroute_count: number;
    active_conflicts: number;
  };
  battery: {
    avg_pct: number;
    min_pct: number;
    max_pct: number;
    below_35_count: number;
    below_25_count: number;
  };
  offline_robots: number;
  failed_tasks: number;
  delayed_tasks: { order_id: string; state: string; robot_id: string | null; priority: number; wait_s: number }[];
  zone_occupancy: { zone: string; robots_present: number; severity: string; predicted_score: number }[];
  zone_labels: string[];
  assistant_mode: string;
}

export interface BenchmarkBottleneck {
  kind: string;
  severity: 'high' | 'medium' | 'low';
  target: string;
  metric_value: number;
  threshold: number;
  explanation: string;
  improvement: string;
}

export interface BenchmarkReport {
  report_id: string;
  name: string;
  algorithm: string;
  total_sim_duration_s: number;
  wall_time_ms: number;
  robot_count: number;
  task_count: number;
  completed_tasks: number;
  completion_rate_pct: number;
  avg_task_completion_time_s: number;
  total_throughput_per_hr: number;
  avg_energy_consumption_wh: number;
  robot_utilization_pct: number;
  failure_count: number;
  avg_travel_distance_m: number;
  robot_idle_time_s: number;
  charging_time_s: number;
  waiting_time_s: number;
  congestion_events: number;
  bottleneck_count: number;
  bottlenecks: BenchmarkBottleneck[];
}

export interface BenchmarkComparisonRow {
  rank: number;
  report_id: string;
  name: string;
  algorithm: string;
  robot_count: number;
  completed_tasks: number;
  completion_rate_pct: number;
  throughput_per_hr: number;
  throughput_delta_vs_baseline: number;
  avg_completion_time_s: number;
  avg_energy_wh: number;
  utilization_pct: number;
  failure_count: number;
  bottleneck_count: number;
}

export interface BenchmarkLiveAnalytics {
  metrics: {
    sim_duration_s: number;
    robot_count: number;
    total_tasks: number;
    tasks_completed: number;
    task_completion_rate_pct: number;
    avg_task_completion_time_s: number;
    robot_utilization_pct: number;
    avg_travel_distance_m: number | null;
    fleet_throughput_per_hr: number;
    robot_idle_time_s: number;
    charging_time_s: number;
    total_energy_wh: number;
    avg_energy_wh: number;
    failed_or_delayed_tasks: number;
    congestion_events: number;
    waiting_time_s: number;
  };
  bottlenecks: BenchmarkBottleneck[];
  bottleneck_count: number;
}

export const STATUS_COLORS: Record<RobotStatus, string> = {
  IDLE: '#64748b',
  ASSIGNED: '#38bdf8',
  NAVIGATING: '#00d8ff',
  PICKING: '#a855f7',
  TRANSPORTING: '#3b82f6',
  DELIVERING: '#10b981',
  COMPLETED: '#22c55e',
  CHARGING: '#f59e0b',
  WAITING: '#eab308',
  EMERGENCY_STOP: '#ef4444',
  OBSTACLE_AVOIDANCE: '#f97316',
  ERROR: '#dc2626',
};
