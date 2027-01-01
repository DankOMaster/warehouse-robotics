# Digital twin analytics and simulation benchmarking

Status: implemented and tested in the software simulation. The results compare strategies with each
other. They say nothing about a physical fleet, radio delays or Gazebo sensor physics.

## Parts

| Part | File | What it does |
|---|---|---|
| Collector and KPIs | `twin_benchmark_analytics.py` | Counts distance, energy, utilization, waiting, charging and reassignments, and reports bottlenecks with a suggested action |
| Benchmark runner | `twin_benchmarking.py` | Runs one configuration, or compares several, and exports JSON and CSV |
| HTTP routes | `api_routes_v2_benchmark.py` | The five routes below |
| Dashboard | `frontend/src/components/AnalyticsPanel.tsx` | Bottlenecks, comparison table, history and exports |
| Command line | `tools/benchmark_digital_twin.py` | The same comparison without a server |

The Python files are in `src/valtoryn_facility/valtoryn_facility/`.

## What each strategy changes

| Setting | Values | Effect in the run |
|---|---|---|
| `allocation_algorithm` | `baseline_nearest`, `weighted_intelligent` | How `IntelligentTaskAllocator` chooses a robot: shortest time to the pickup, or a score that also uses battery and predicted congestion |
| `routing_algorithm` | `dijkstra`, `congestion_astar` | The coordinator plans with Dijkstra. `congestion_astar` also allows rerouting around predicted congestion |
| `charging_strategy` | `proactive`, `reactive_low`, `disabled` | An idle robot goes to charge below 35 %, below 27 %, or never |
| `traffic_strategy` | `deadlock_avoidance`, `fifo_basic` | With or without keeping clear of parked robots and resolving deadlocks |

`astar` is refused. It finds routes of the same cost as Dijkstra, and the coordinator does not use it.

Two settings can give the same result. With few robots, for example, there may be no congestion to
reroute around. That is a result for this workload, not proof that the settings are equal.

All tasks exist from the start. A task waits until the allocator finds a free robot for it, and this
time counts as waiting time. Robots start with 92 %, 60 % and 33 % battery in turn. The same
configuration always gives the same result, apart from the report ID and the computing time.

A comparison is only accepted when all configurations use the same layout, number of tasks, seed,
time step and time limit. The default comparison changes one setting at a time against the baseline.

## HTTP routes

| Route | Scope when credentials are set |
|---|---|
| `GET /api/v1/v2/benchmark/analytics` | any valid credential |
| `GET /api/v1/v2/benchmark/reports` | any valid credential |
| `GET /api/v1/v2/benchmark/export?format=csv` (or `json`) | any valid credential |
| `POST /api/v1/v2/benchmark/run` | `operator` |
| `POST /api/v1/v2/benchmark/compare` | `operator` |

Limits, because a benchmark runs in the same process as the fleet API:

- One benchmark at a time. A second request gets `409 BENCHMARK_BUSY`.
- 120 seconds of computing time per request. After that the answer is `400 BENCHMARK_TOO_LARGE`.
- At most 24 robots, 200 tasks, 600 simulated seconds and 8 configurations.
- Only layouts in `facilities/` can be opened.

A running benchmark still slows down other requests. Use the command line on another computer for large
comparisons. The server keeps the last 50 reports in memory and loses them on a restart; the report list
and the exports contain the newest 25.

`avg_travel_distance_m` is `null` in the live analytics, because only a benchmark run follows every
simulation step.

## Commands

```bash
python tools/benchmark_digital_twin.py --quick
python -m unittest tests.test_digital_twin_analytics tests.test_twin_benchmark_rules
```
