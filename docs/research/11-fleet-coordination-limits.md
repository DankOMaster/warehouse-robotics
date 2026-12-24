# R11 — Fleet Coordination: Guarantees, Limits and Measurements

> **Status:** Research note dated 2026-12-24, measured on commit `4077d0b`. Numbers come from the software simulator, which
> has no robot dynamics. They compare designs on one map and do not predict warehouse throughput.
> **Workstream:** R11 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source, cited file, or a result measured here · **[CALC]** calculated ·
**[EST]** estimate · **[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established.

## 1. Scope and method

R07 surveyed coordination methods. This note asks what *our* coordinator guarantees, where it stops scaling, and which
published method fits next. Measurements use the reference facility (`facilities/warehouse_ai2.yaml`, 32 nodes, 43 lanes)
on a shared 4-core virtual machine with several jobs running, so treat timings as orders of magnitude.

## 2. Findings

### 2.1 What the coordinator does

- [FACT] An order starts only if every node and lane of its complete route is free; all are reserved at once and released
  as the robot passes (`coordinator_orders.py`). Two moving orders therefore cannot hold parts of each other's route.
- [CALC] Of the 120 pairs among the 16 shortest pick-to-drop routes, 34 (28 %) share no node. At most four such routes can
  run at the same time without rerouting.

### 2.2 Throughput flattens early

Closed loop, a new order whenever a robot is free, three random seeds, zero lane violations [FACT, measured]:

| Robots | Completed orders per simulated hour | Mean orders running at once | Simulated time per seed |
|---|---|---|---|
| 1 | 44–48 | 0.76–0.79 | 1,800 s |
| 2 | 67–75 | 1.09–1.22 | 942–1,346 s |
| 4 | 89–101 | 1.34–1.58 | 366–404 s |

Four robots do about twice the work of one, because on average only 1.5 of them are moving with an order. Runs with four
robots were cut off by a wall-clock limit and rest on 9 to 11 orders each, so the last row is weak evidence.

### 2.3 Queued orders make every step slow

Median wall time of one simulation step [FACT, measured, 8 steps each]:

| Orders still queued | 3 robots | 6 robots |
|---|---|---|
| 0 | 0.6 ms | 0.5 ms |
| 3 | 60 ms | 59 ms |
| 8 | 158 ms | 207 ms |
| 18 | 330 ms | 538 ms |
| 38 | 675 ms | 1,005 ms |

- [CALC] The live simulator advances 0.25 s per step at speed 2, so a step has 125 ms. With about eight queued orders it no
  longer keeps up, and API requests wait because the step holds the service lock.
- [FACT] Profiling shows nearly all the time in `FacilityMap.search_route`. Every edge visit rebuilds a signature of all
  zones (`_zone_signature`), over a million times in twelve steps. Route search repeats for every queued order, for the
  dispatch attempt and again to explain why the order is blocked.

### 2.4 An order can be refused for good because the fleet is busy

[FACT] When every robot is carrying an order, a new order becomes `REJECTED` rather than queued. When at least one robot is
idle but blocked, the same order waits. The first behaviour is documented in `dispatch.py` as intended, but the result
depends on a detail the caller cannot see. In one run, 29 of 30 orders submitted to a single robot were rejected.

### 2.5 What published methods guarantee

- [FACT] PIBT plans one step at a time and proves that every agent reaches its goal in finite time *if* all pairs of
  adjacent nodes lie on a simple cycle, for example in a biconnected graph [R11-S01].
- [CALC] Our facility does not meet that condition: 12 of 43 lanes are bridges, one for each station and charger. Without
  those spurs, the remaining 20 aisle nodes are biconnected.
- [FACT] RHCR resolves conflicts within a bounded time window and replans; its authors report up to 1,000 simulated agents
  [R11-S02]. LaCAM is a complete search for one-shot problems [R11-S03].
- [FACT] An action dependency graph keeps the order in which robots pass shared places. While it stays acyclic, execution
  is deadlock-free even when robots are late; passing orders can be swapped online [R11-S04].
- [FACT] A November 2026 preprint separates planner and guard: any planner may propose moves, and a small local guard commits
  only those that cannot close a ring of full one-way segments. It reports deadlocks in 80 of 126 runs for three planners
  without the guard and in none with it [R11-S05].
- [FACT] SMART and its lifelong version LSMART evaluate planners with robot dynamics, delays and execution uncertainty
  [R11-S06, R11-S07]. Common benchmark definitions and maps exist [R11-S08].

## 3. Recommendations for Valtoryn

1. [REC] Fix the step cost first: compute zone state once per search, and explain a blocked order only when its situation
   changes. Add a queued-orders workload to `tools/benchmark_fleet.py` so the table above can be repeated.
2. [REC] Queue orders when the fleet is saturated, with a configurable limit, and reject only what can never run. This
   changes documented behaviour and needs an ADR.
3. [REC] Reserve a moving window of the route instead of the whole route, committed through a guard that refuses any step
   which could close a cycle. This is the change that raises the "running at once" number. Keep the present rule as the
   baseline and compare both on the same seeds.
4. [REC] Do not adopt a grid MAPF solver now. Six robots on 32 nodes do not need one, and the guarantees assume maps or
   motion models we do not have.
5. [REC] Add a facility check that reports bridges and dead-end stations, since these decide which guarantees apply.
6. [REC] Report throughput with fleet size, seed list, simulated duration and rejected orders, every time.

## 4. Limitations of this research

For [R11-S01] to [R11-S08] the abstracts were read, not the full proofs. The measurements cover one map, one order mix and
short runs, with no robot dynamics, network delay or people. The scripts were temporary; recommendation 1 replaces them
with a repeatable benchmark.

## 5. Unresolved questions

1. How much throughput does windowed reservation add on this map?
2. Does the ring-closing guard work on lanes used in both directions, as ours are? The preprint covers one-way lanes.
3. How should charging trips be prioritised against waiting orders?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R11-S01 | Priority Inheritance with Backtracking for Iterative Multi-agent Path Finding | K. Okumura, M. Machida, X. Défago, Y. Tamura | https://arxiv.org/abs/1901.11282 | v5, 2022-06-27 | 2026-12-24 | PIBT guarantee and its graph condition (abstract) |
| R11-S02 | Lifelong Multi-Agent Path Finding in Large-Scale Warehouses | J. Li, A. Tinka, S. Kiesel, J. W. Durham et al. | https://arxiv.org/abs/2005.07371 | v2, 2021-03-12 | 2026-12-24 | RHCR windowed planning (abstract) |
| R11-S03 | LaCAM: Search-Based Algorithm for Quick Multi-Agent Pathfinding | K. Okumura | https://arxiv.org/abs/2211.13432 | v1, 2022-11-24 | 2026-12-24 | Complete one-shot search (abstract) |
| R11-S04 | A Feedback Scheme to Reorder a Multi-Agent Execution Schedule by Persistently Optimizing a Switchable Action Dependency Graph | A. Berndt, N. Van Duijkeren, L. Palmieri, T. Keviczky | https://arxiv.org/abs/2010.05254 | v1, 2020-10-11 | 2026-12-24 | Acyclic dependency graph execution (abstract) |
| R11-S05 | OpenRing: Deadlock-Free Execution of Any Planner on AGV Floors with One-Way Lanes | Z. Lin, A.-T. Nguyen, H. Zhang, Y. Kawahara | https://arxiv.org/abs/2611.27127 | v1, 2026-11-20 (preprint) | 2026-12-24 | Planner and guard separation (abstract) |
| R11-S06 | Advancing MAPF Toward the Real World: A Scalable Multi-Agent Realistic Testbed (SMART) | J. Yan, Z. Li, W. Kang, K. Zheng et al. | https://arxiv.org/abs/2503.04798 | v3, 2026-04-19 | 2026-12-24 | Evaluation with dynamics and delays (abstract) |
| R11-S07 | Lifelong Scalable Multi-Agent Realistic Testbed and A Comprehensive Study on Design Choices in Lifelong AGV Fleet Management Systems | J. Yan, Y. Zhang, Z. Liu, H. Zhang et al. | https://arxiv.org/abs/2602.15721 | v1, 2026-02-17 | 2026-12-24 | Lifelong fleet evaluation (abstract) |
| R11-S08 | Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks | R. Stern, N. Sturtevant, A. Felner, S. Koenig et al. | https://arxiv.org/abs/1906.08291 | v1, 2019-06-19 | 2026-12-24 | Terminology and benchmark maps (abstract) |
