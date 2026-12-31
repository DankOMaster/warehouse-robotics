# Fleet Intelligence & Multi-Robot Optimization

> Status: **implemented and software-simulated only**. Not physically validated, not safety-rated, and not trained on real-world warehouse telemetry. See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

## Architecture

The fleet intelligence layer attaches cleanly to `TwinEngine` as `self.intelligence` (`FleetIntelligence`) without altering existing `TwinEngine` mixin methods, `WarehouseAssistant` rule ordering, or `FleetCoordinator` safety/reservation guarantees:

| File | Responsibility |
|---|---|
| `config/intelligence/fleet-intelligence.yaml` | Tunable parameters for EWMA forecasting, severity thresholds, allocator weights, and dynamic rerouting cooldowns. |
| `src/valtoryn_facility/valtoryn_facility/congestion_predictor.py` | Deterministic EWMA + reserved-route inflow congestion predictor (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), congestion duration tracking, hot-edge weights, and alternative route suggestions. |
| `src/valtoryn_facility/valtoryn_facility/fleet_optimizer.py` | Extensible `FleetOptimizationEngine` and `OptimizationPolicy` registry supporting `shortest_distance`, `battery_aware`, `priority_aware`, `congestion_aware`, and `multi_objective` (plus future ML scorers). |
| `src/valtoryn_facility/valtoryn_facility/task_allocator.py` | Modular task allocator supporting all 5 optimization policies, payload capacity filtering, deadline/urgency awareness, duplicate guards, reassignment cooldowns, and assignment rationale explanations. |
| `src/valtoryn_facility/valtoryn_facility/dynamic_router.py` | Multi-robot route conflict detection and safe congestion-aware recalculation delegating through `FleetCoordinator.reroute_robot` (never bypassing holds, pauses, or e-stop). |
| `src/valtoryn_facility/valtoryn_facility/intelligence_assistant.py` | Read-only grounded query engine answering operational questions from live state, refusing safety-bypass prompts, with an optional modular LLM adapter callable (default: `deterministic_query_engine`). |
| `src/valtoryn_facility/valtoryn_facility/fleet_intelligence.py` | Orchestrator integrating predictor, allocator, router, assistant, battery analytics, delayed task detection, zone occupancy, and unavailable-robot reassignment. |
| `src/valtoryn_facility/valtoryn_facility/intelligence_scenarios.py` | Nine reproducible simulation scenarios kept separate from the seven legacy `scenarios.py` specs. |

## API Endpoints (under `/api/v1/v2/intelligence`)

| Method | Path | Scope | Purpose |
|---|---|---|---|
| `GET` | `/intelligence/state` | any authenticated | Combined congestion forecast, allocator, routing, battery, delayed tasks, and zone occupancy (`?zone=`, `?robot=`) |
| `GET` | `/intelligence/congestion` | any authenticated | Zone severity levels, hot edges, and alternative route suggestions |
| `GET` | `/intelligence/allocator` | any authenticated | Active strategy, recent decisions, and reassignment history |
| `GET` | `/intelligence/explain/{order_id}` | any authenticated | Rationale for why a task was assigned to its robot |
| `POST` | `/intelligence/allocate` | `wms`, `operator` | Score eligible robots and create a task |
| `POST` | `/intelligence/strategy` | `operator` | Switch between `baseline_nearest` and `weighted_intelligent` |
| `POST` | `/intelligence/route-recommend` | compute (unscoped) | Compare A* vs congestion-aware A* using live predicted edge penalties |
| `POST` | `/intelligence/assistant` | read-only (unscoped) | Answer operational questions from live state (never bypasses safety) |
| `GET` | `/intelligence/scenarios` | any authenticated | List the 9 reproducible intelligence scenarios |
| `POST` | `/intelligence/scenarios/run` | `operator` | Execute one intelligence scenario |

## Commands

```bash
# Run intelligence unit, integration, scenario, optimizer, and HTTP tests
python -m unittest tests.test_fleet_intelligence tests.test_fleet_optimizer -v

# List or run all 9 reproducible intelligence scenarios
python tools/run_intelligence_scenarios.py --list
python tools/run_intelligence_scenarios.py --all

# Compare baseline vs intelligent and all 5 optimization policies (JSON, CSV, Markdown, SVG)
python tools/benchmark_intelligence.py --all-strategies --seed 42

# Compare the robot choice and the rerouting limits with those from before #488
python tools/benchmark_allocation.py
```

Generated reports (`generated/intelligence_benchmark_report.json`, `.csv`, `.md`, and `.svg`) stay untracked and contain software-simulation measurements only.

## Measured Simulation Benchmark Summary (Seed 42)

Running `python tools/benchmark_intelligence.py --all-strategies --seed 42` across `multiple_simultaneous_tasks`, `high_traffic`, `blocked_aisle`, and `high_congestion` on `warehouse_ai2.yaml` yields:

- `shortest_distance` (`baseline`): `27/30 (90.8%)` completed, `47.02s` avg cycle, `155.3/hr` throughput, `3099.10 Wh`, `408` conflicts, `0` deadlocks, `0` reroutes.
- `battery_aware`: `26/30 (87.7%)` completed, `47.09s` avg cycle, `2960.08 Wh` (`-4.5%` energy), `376` conflicts (`-7.8%`), `0` deadlocks, `8` reroutes.
- `congestion_aware`: `26/30 (87.7%)` completed, `47.87s` avg cycle, `3032.81 Wh`, `383` conflicts (`-6.1%`), `0` deadlocks, `11` reroutes.
- `multi_objective` (`intelligent`): `26/30 (87.7%)` completed, `47.34s` avg cycle, `3040.22 Wh` (`-1.9%` energy), `406` conflicts, `0` deadlocks, `7` reroutes.

## Reasons for the Default Values

All values below are engineering estimates **[EST]**. No measurement was recorded when they were chosen.

| Value | Before #488 | Now | Reason |
|---|---|---|---|
| Weights for distance, battery, workload and congestion | 0.38, 0.22, 0.18, 0.14 | the same | [EST] |
| Battery cost | `1 - headroom` | `(1 - headroom)^2` | [EST], no measured advantage (see below) |
| Urgency | no effect on the choice | distance weight up to `+40 %` and `+priority_bonus` (0.08), workload weight up to `-30 %` | [EST], no measured advantage (see below) |
| Payload weight | none | 0.08 | [EST], no measured advantage (see below) |
| `min_penalty_threshold` | 3.0 (fixed in the code) | 0.8 | [EST], no measured advantage (see below) |
| `reroute_cooldown_s` | 4.0 s | 3.0 s | [EST], no measured advantage (see below) |

### Comparison with the Values Before #488

`python tools/benchmark_allocation.py` runs the same random work with the old and the current formula of `multi_objective`, and with the old and the current rerouting limits. The number of seeds and the main measure were fixed before the run:

- **Seeds:** 100. A trial with 8 seeds showed differences of about one order between two runs of the same seed. With 100 seeds, the mean difference is then known to about 0.2 orders.
- **Main measure:** completed orders in 300 simulated seconds.
- **Rule:** a current value has a measured advantage only if the whole 95 % interval of its effect on the completed orders is above zero. With fewer than 30 seeds the command gives no verdict.

Each run has 6 robots on `warehouse_ai2.yaml` and 16 tasks that are all there from the start. Stations, priorities (0 to 3), payloads (5 to 50 kg), payload capacities (50 or 100 kg) and start batteries (30 to 100 %) are random, but the same in all four variants of a seed.

Average per run **[CALC]**: the mean over the 100 simulated seeds:

| Formula | Limits | Completed orders | Distance (m) | New routes |
|---|---|---|---|---|
| old | old | 9.38 | 740.9 | 8.09 |
| current | old | 9.36 | 736.8 | 7.55 |
| old | current | 9.37 | 742.0 | 8.63 |
| current | current | 9.32 | 737.9 | 8.59 |

Effect of each change **[CALC]**: the mean of the differences per seed, and in brackets its 95 % interval (1.96 standard errors to each side):

| Current minus old | Completed orders | Distance (m) | New routes |
|---|---|---|---|
| Formula | -0.04 (-0.18 to +0.11) | -4.1 (-12.3 to +4.1) | -0.29 (-0.75 to +0.17) |
| Limits | -0.03 (-0.12 to +0.07) | +1.1 (-2.9 to +5.1) | +0.79 (+0.48 to +1.10) |

Neither the formula nor the limits have a measured advantage. The current limits give about 0.8 more new routes per run, without more completed orders or a shorter distance.

**Proposal [REC]:** go back to the old values, for the formula and for the limits. With the old formula, `priority_bonus` has no effect any more, so this setting would have to go too. The payload weight would then only count for `priority_aware`.

What this comparison does not show:

- It is only valid with today's congestion penalties and their update every 4 steps. #488 changed both, and all four variants use the new ones.
- The workload has no effect in it, because only a robot without an order can get one.
- It has one map, one fleet size and no deadlines. A deadline also changes the urgency in the current formula.
- The formula is tested as a whole. The effect of the battery, urgency and payload parts alone is not measured.

## Known Limitations

- Congestion prediction uses deterministic statistical EWMA + reserved-route inflow rather than a trained ML model.
- Dynamic rerouting delegates to `FleetCoordinator.reroute_robot`, which safely declines to reroute when no conflict-free path exists or a robot is held/paused/e-stopped.
- ROS 2 / Gazebo live physics verification is run separately in CI workflows and was not executed on this Windows host.
