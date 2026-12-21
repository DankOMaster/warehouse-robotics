# Language, runtime, and migration strategy

> **Status:** Proposed engineering strategy (`ADR-017` `Status: Proposed`; baseline commit `d839f46`, 2026-12-21). No language, framework, runtime, or dependency has been added, migrated, or removed by this document.
> **Evidence tags:** `[FACT]` primary-source or measured repo value, `[CALC]` derived calculation, `[EST]` engineering estimate or 3–5 year outlook, `[REC]` Valtoryn recommendation, `[UNRESOLVED]` open item.
> **Sources:** Primary/official references `[LRS-S01]`–`[LRS-S35]` in [Consolidated source register](../references/SOURCES.md), opened and verified 2026-12-21; prior architecture records in [Architecture decision records](ARCHITECTURE_DECISION_RECORDS.md).

---

## 1. Current language inventory by component

Line counts measured over `git ls-files` (`352` files, excluding minified `digital_twin/assets/*`, `frontend/package-lock.json`, and binary images/PGMs) `[FACT]`:

| Component / package | Languages (measured lines `[FACT]`) | Role today | Why that language is here |
|---|---|---|---|
| `src/valtoryn_diff_drive/` | C++ (`1,190` `.cpp`, `406` `.hpp`), CMake/XML (`119`) | `ros2_control` `SystemInterface` plugin (`DiffDriveHardware`), TCP drive-daemon client, `json_minimal.hpp`, GoogleTest unit tests | Runs inside `ros2_control`'s deterministic `controller_manager` loop; `pluginlib` requires C++ `[LRS-S05]`. |
| `src/valtoryn_task_bt/` | C++ (`221` `.cpp`, `180` `.hpp`), BT XML/CMake/XML (`175`) | BehaviorTree.CPP executor (`valtoryn_task_executor`) and `NavigateToPose` client + fail-closed stubs | Links `BehaviorTree.CPP` and `nav2_msgs` C++ action interfaces `[FACT]`. |
| `src/valtoryn_interfaces/` | ROS IDL (`.msg` `119`, `.srv` `47`, CMake/XML `67`) | Custom ROS 2 messages/services (`SafetyStatus`, `SafetyGateStatus`, `ChassisCalibration`, etc.) | Language-neutral `rosidl` code generation to C++ and Python `[FACT]`. |
| `src/valtoryn_facility/` (excl. UI) | Python (`12,828` `.py`), XML/cfg (`34`) | Facility graph, Dijkstra/A* routing, coordinator, deadlock resolver, HTTP `OrderService`/`FleetApiHandler`, VDA 5050 gateway, `LocalMqttBroker`, SQLite `ShiftRecorder`, `TwinEngine` | Rapid prototyping without ROS/compile overhead; single-process stdlib deployment `[FACT]`. |
| `src/valtoryn_drive/` | Python (`2,350` `.py`), XML/cfg (`23`) | CiA 402 PDO/SDO codec, virtual CAN bus/drive, `PhysicalCiA402Drive`, TCP JSON-lines daemon | Offline unit testability and `python-can` convenience (`ADR-014`); virtual bus only today `[FACT]`. |
| `src/valtoryn_safety/` | Python (`855` `.py`), XML/cfg (`25`) | Software safety-gate verdict logic, `safety_monitor_node`, `safety_gate_consumer_node` | Quick ROS node prototyping; explicitly non-protective groundwork `[FACT]`. |
| `src/valtoryn_lifecycle/` | Python (`626` `.py`), XML/cfg (`31`) | `LifecycleSupervisor` managing Nav2/subsystem transitions | ROS lifecycle service orchestration (`rclpy`) `[FACT]`. |
| `src/valtoryn_bringup/` | YAML (`1,360`), Python launch (`1,060`), SDF (`651`), XML/txt (`63`) | Nav2/SLAM/controller configs, Gazebo worlds, ROS launch files | Standard ROS 2 declarative YAML and `launch` Python API `[FACT]`. |
| `tools/` (excl. `wms_dashboard.html`) | Python (`11,166` `.py`) | Generators (`gen_urdf.py`, `gen_launch.py`), checkers (`check_docs.py`), Gazebo/ROS bridges (`fleet_ros_bridge.py`), commissioning/eval scripts, `serve_fleet_api.py` | Scripting, CI validation, and ROS 2 CLI orchestration `[FACT]`. |
| `tests/` | Python (`14,024` `.py`) | Unit tests, HTTP loopback API tests, mocked ROS bridge tests, metadata/workflow guards | `unittest` stdlib runner matching `tools/` and `src/` `[FACT]`. |
| `dashboard/` (`/`) | JavaScript (`2,233`), CSS (`1,453`), HTML (`475`) | Vanilla 2D SVG control room served by `api.py` | Added as zero-build UI over stdlib HTTP server `[FACT]`. |
| `tools/wms_dashboard.html` (`/wms`) | HTML/CSS/JS inline (`1,035`) | Standalone WMS order builder and SQLite shift replay | Added independently in PR #206-era work `[FACT]`. |
| `frontend/` (`/twin`) | TSX (`3,513`), TS (`782`), CSS/JS/HTML/JSON (`147`) + committed bundle (`4,122` lines JS) | React 18 + Three.js + Zustand + Tailwind 3D visualizer | Added in PR #208/`ADR-016` for WebGL 3D scene `[FACT]`. |
| `.github/` | YAML (`640`), Bash (`181`) | CI, weekly simulation, `pip-audit`, tagged release CD | GitHub Actions automation `[FACT]`. |

**Totals `[CALC]`:** Python accounts for `42,909` lines (`158` files, `~77%` of hand-authored code), hand-authored web UI accounts for `9,638` lines (`dashboard/` + `wms_dashboard.html` + `frontend/`), C++ accounts for `1,997` lines (`12` files), and Shell accounts for `181` lines (`2` files). No Rust or Go exists in the repository `[FACT]`.

---

## 2. Selection criteria

Every language or runtime choice is evaluated against seven operational constraints of this repository:

1. **Real-time determinism:** `ros2_control`'s `ControllerManager` runs periodic `read()`/`update()`/`write()` cycles (configured at `100 Hz` in `HARDWARE_ABSTRACTION.md`, optionally scheduled via `thread_priority` / `lock_memory` `[LRS-S05]`). Loops on this path avoid garbage collection pauses, dynamic heap allocations, and interpreter GIL contention `[FACT]`. Fleet dispatch, HTTP APIs, and offline tooling tolerate millisecond jitter and do not require hard determinism `[EST]`.
2. **Memory safety:** Network-facing gateways (`api.py`, `vda_mqtt.py`), CAN/TCP daemons (`daemon.py`, `drive_daemon_client.cpp`), and C++ ROS nodes handle untrusted or malformed payloads. Memory-safe languages (Python, Rust, TypeScript, Go) eliminate spatial/temporal memory corruption by default; C++ requires strict compiler flags (`-Wall -Wextra -Wpedantic`), static analysis (`cppcheck`), bounds-checked types, and sanitizers `[FACT]`.
3. **ROS 2 support tier:** `REP-2000` grants Tier 1 binary support on `Ubuntu 24.04 (amd64 & arm64)` for **Jazzy Jalisco** (EOL May 2029) and Tier 1 on `Ubuntu 26.04` for **Lyrical Luth** (EOL May 2031) `[LRS-S02]`, `[LRS-S03]`. `rclcpp` is Quality Level 1 `[LRS-S04]`; any client library absent from `rosdistro` binary feeds (`ros2_rust`, `rclgo`) incurs source-build and ABI maintenance costs `[FACT LRS-S08]`.
4. **Two-maintainer team capacity:** [README.md](../../README.md) names `2` maintainers (`Ram Bhogesara` and `Pandit Bhavik`). Maintaining `3` active ecosystems (`Python + C++ + TypeScript`) already produces `27` suppressed `mypy` modules and an unverified frontend build (`REPO_QUALITY_AUDIT.md`). Adding a fourth compiled runtime requires clear, measurable payoff to avoid starving core robotics validation `[EST]`.
5. **AGPL-3.0-only compatibility:** Project-authored files use `AGPL-3.0-only` ([LICENSE](../../LICENSE)). Per FSF license guidance `[LRS-S16]`, `Apache-2.0`, `MIT` (`Expat`), `BSD-3-Clause`, `LGPL-3.0`, `MPL-2.0`, `PostgreSQL`, and `Public Domain` (`SQLite` `[LRS-S24]`) are compatible with `GPLv3`/`AGPLv3`. Non-free or source-available restrictions such as the **Timescale License (`TSL`)** (`§2.1` restricting external access/wrappers `[LRS-S25]`) are **incompatible** and excluded `[FACT]`.
6. **ARM64 cross-compilation and CI cost:** Target robot compute (`Jetson Orin Nano`, `ADR-013`) runs `linux/arm64`, and `release.yml` builds multi-arch `linux/amd64,linux/arm64` containers for `fleet-api` while `ros-runtime` builds `linux/amd64` only `[FACT]`. Pure-Python packages deploy architecture-independently (when pure-Python), whereas native Rust (`PyO3`/`maturin`) or C++ additions require `arm64` cross-compilation or QEMU/native `arm64` runners in CI `[EST]`.
7. **Safety-adjacent coding standards:** Per `ADR-010`, the protective safety domain (`domain S`) sits outside ROS 2 on certified hardware; ROS consumes safety state read-only `[FACT]`. Even so, safety-adjacent C++ (`valtoryn_diff_drive`) benefits from MISRA/AUTOSAR-style deterministic subset discipline, while Rust offers formal toolchain qualification paths (`Ferrocene` ISO 26262 ASIL D / IEC 61508 SIL 3/4 `[LRS-S10]`, Safety-Critical Rust Consortium `[LRS-S11]`) should non-certified supervisory firmware ever move in-house `[FACT]`.

---

## 3. Language evaluation: present state and 3–5 year outlook (`2026–2031`)

### 3.1 C++ (`C++17` / `C++20`)

- **Present state:** `CMakeLists.txt` in `valtoryn_diff_drive` and `valtoryn_task_bt` sets `CMAKE_CXX_STANDARD 17`, whereas `ADR-011` proposed `C++20`. `rclcpp` is Quality Level 1 `[LRS-S04]`, `ros2_control` and `Nav2` plugin APIs are C++-native, and CI already checks `cppcheck --std=c++17` and `colcon test` `[FACT]`. Currently `valtoryn_diff_drive` implements a custom `261`-line JSON parser (`json_minimal.hpp`) with no ADR `[FACT]`.
- **3–5 year outlook (`2026–2031`) `[EST]`:** C++ (`C++20`/`C++23`) remains the primary Tier-1 language for `ros2_control`, `Nav2`, `BehaviorTree.CPP`, and `gz_ros2_control` through both Jazzy (`2029`) and Lyrical (`2031`) `[LRS-S02]`. Profiles and static analyzers tighten, while safety-critical modules still require disciplined memory handling.
- **Fit in this repository `[REC]`:** Keep and consolidate C++ strictly on the robot real-time and ROS-plugin path (`ros2_control` `HardwareInterface`, custom controllers, Nav2 planner/controller plugins, BT executor nodes). Do not write fleet REST APIs, dashboards, or offline tooling in C++. Consider replacing `json_minimal.hpp` with header-only `nlohmann/json` (`MIT` `[LRS-S34]`) or a binary framed protocol if the drive daemon protocol evolves `[REC]`.

### 3.2 Rust

- **Present state (`2026-12-21`):**
  - **ROS 2 client (`ros2_rust` / `rclrs`):** Actively maintained (`v0.8.0` released `2026-09-23`, Apache-2.0, Rust `1.85+`, supports Humble, Jazzy, Kilted, Lyrical, and Rolling `[LRS-S06]`, `[LRS-S07]`). However, `rclrs` is **absent from `rosdistro` binary feeds** (`jazzy/distribution.yaml` and `lyrical/distribution.yaml` `[LRS-S08]`), requires `colcon-cargo`, `colcon-ros-cargo`, and `libclang-dev` source builds, and its own README states: *"Since the client library is still rapidly evolving, there are no stability guarantees for the moment"* `[LRS-S06]`.
  - **Python-native core (`PyO3` / `maturin`):** Mature (`PyO3 v0.30.1`, `maturin v1.16.0`, Apache-2.0, supports CPython `>=3.9` and `abi3` wheels `[LRS-S09]`), enabling a Rust graph/coordination crate to expose a typed Python extension cleanly.
  - **Drive daemon & MQTT/VDA:** Mature crates exist (`socketcan-rs v4.0.0` `MIT`, `rumqttc v0.25.1` `Apache-2.0`, `axum v0.8.9` `MIT` `[LRS-S34]`).
  - **Safety ecosystem:** `Ferrocene 26.11.0` holds TÜV SÜD qualification for ISO 26262 ASIL D and IEC 61508 SIL 3/4 `[LRS-S10]`, backed by the Rust Foundation's Safety-Critical Rust Consortium `[LRS-S11]`.
- **3–5 year outlook (`2026–2031`) `[EST]`:** Rust is likely to gain `rosdistro` binary packaging and `rclrs` 1.0 API stability within `2–4` years, alongside stronger safety-critical linting/MISRA-equivalent guidelines from the Consortium. `PyO3` + `maturin` is already production-stable and will stay the standard bridge to Python.
- **Fit in this repository `[REC]`:**
  - **ROS 2 robot nodes (`rclrs`):** Keep **out** of the ROS 2 robot path for now (`ADR-011` remains valid given `rclrs` instability and lack of `rosdistro` packages `[LRS-S06]`, `[LRS-S08]`), revisiting only when `rclrs` reaches `>= 1.0` or binary `apt` availability `[REC]`.
  - **Non-ROS hotspots (measured triggers only):** Rust is the top candidate (`[REC]`) if benchmarks prove Python bottlenecks in **(a)** the route/MAPF planner & reservation core (exposed via `PyO3`/`maturin`), **(b)** the CiA 402 `SocketCAN` drive daemon (eliminating Python GC/GIL jitter at `>= 100 Hz` without C++ memory-safety hazards), or **(c)** a standalone VDA 5050 MQTT/HTTP gateway if scale exceeds single-host Python capacity.

### 3.3 Python

- **Present state (`2026-12-21`):** Python drives `77%` `[CALC]` of hand-authored code (`42,909` lines), yet suffers from two immediate liabilities:
  1. **EOL floor:** `pyproject.toml` declares `requires-python = ">=3.10"` (`ruff.toml` `target-version = "py310"`). Per `devguide.python.org/versions/` `[LRS-S01]`, **Python `3.10` (`PEP 619`) reached end-of-life on `2026-10-01`**. Meanwhile `Dockerfile` pins `python:3.15-slim`, `ci.yml` tests `3.12`, and Ubuntu 24.04 / ROS 2 Jazzy ships `3.12` (supported to `2028-10`).
  2. **Sprawl and type debt:** `src/valtoryn_facility` (`12,828` lines) and `tools/` (`11,166` lines) duplicate helpers, mix web UIs/servers/CLI scripts, and suppress `mypy` across `27` modules `[FACT]`.
- **3–5 year outlook (`2026–2031`) `[EST]`:** Python `3.12` (`2028-10`) through `3.15` (`2031-10`) `[LRS-S01]` plus Rust-backed tooling (`ruff v0.17.8` MIT, `uv v0.14.0` Apache-2.0 `[LRS-S33]`) and optional free-threading (`3.13+`/`3.14+`) keep Python dominant for robotics glue, CI verification, test harnesses, and analysis, while single-threaded CPU-bound graph/MAPF loops remain slower than compiled code.
- **Fit in this repository `[REC]`:** Limit Python explicitly to **tooling, configuration/URDF/launch generation, unit/integration tests, ROS lifecycle/supervision glue, and offline analysis**. Define a clear boundary: no hard real-time motor loops (`> 50 Hz` deterministic actuation stays C++ or future Rust), no monolithic >600-line multi-concern modules, and clear all `27` `mypy` ignores in `QUALITY_ROADMAP.md` Phase 4 `[REC]`.

### 3.4 Go

- **Present state (`2026-12-21`):**
  - `bluenviron/goroslib` (`MIT`) was **archived on `2025-08-31`** following ROS 1 EOL, with no ROS 2 path `[LRS-S12]`.
  - `tiiuae/rclgo` (`Apache-2.0`, `131` stars, last push `2026-02-25`, no tagged releases) wraps ROS 2's C `rcl` library via `cgo`, requires local ROS C headers + `rclgo-gen`, and is absent from `rosdistro` `[LRS-S08]`, `[LRS-S13]`; community activity appears fragmented into small forks (`merlindrones/rclgo`, `14` stars).
  - Go's tracing garbage collector (`tip.golang.org/doc/gc-guide` `[LRS-S14]`) trades deterministic hard-RT guarantees for throughput and simplicity in networked services.
- **3–5 year outlook (`2026–2031`) `[EST]`:** Go will remain strong for multi-tenant cloud microservices, proxies, and DevOps infrastructure, but ROS 2 robotics adoption appears unlikely to overtake C++ or Rust (`ros2_rust` has `~12x` more stars and active Jazzy/Lyrical releases `[FACT]`).
- **Fit in this repository `[REC]`:** Out of scope for robot onboard software, drive daemon, and ROS nodes. Consider Go **only** if a distinct multi-facility cloud control plane or stateless network proxy emerges with dedicated deployment needs `[REC]`.

### 3.5 TypeScript and WebAssembly

- **Present state (`2026-12-21`):** `frontend/` holds `4,442` source lines (React 18 + TypeScript + Three.js + Zustand + Tailwind) compiled via Vite into a `794 kB` JS bundle (`digital_twin/`), alongside `4,161` lines of Vanilla JS/CSS/HTML (`/`) and `1,035` lines in `tools/wms_dashboard.html` (`/wms`). WebAssembly (`[LRS-S28]`) is unused today.
- **3–5 year outlook (`2026–2031`) `[EST]`:** TypeScript + WebGL/WebGPU remains standard for rich browser visualization (`Three.js`), while Rust-to-Wasm (`wasm-bindgen` Apache-2.0 `[LRS-S28]`) allows sharing deterministic geometry/path-preview logic without duplicating TypeScript and Python implementations.
- **Fit in this repository `[REC]`:** Maintain **one** browser UI stack (consolidating `/`, `/wms`, `/twin`). Adopt TypeScript only if the single UI retains 3D Three.js rendering and strict CI bundle verification (`QUALITY_ROADMAP.md` Step 6.3); otherwise plain modular ES2022 JS + SVG removes the `2,912`-line npm lockfile entirely. Defer WebAssembly (`[REC]`) unless client-side path preview or collision checking duplicates complex Rust/Python planner code.

### 3.6 Other languages, IPC, and storage layers

| Candidate | Scope decision `[REC]` | Evidence and primary reason |
|---|---|---|
| **C (`C11`/`C17`)** | **Out of scope** (except C ABI shims / MCU firmware) | C++17 (`ros2_control`) and Rust cover systems needs with stronger type/memory safety `[EST]`. |
| **Zig** | **Out of scope** | Pre-1.0 language/stdlib churn, no ROS 2 client tier, recent infrastructure shift to Codeberg `[LRS-S29]`. |
| **Ada / SPARK** | **Out of scope** | Strong safety pedigree (`ada-lang.io` `[LRS-S30]`), but zero ROS 2 ecosystem and prohibitive ramp-up for two maintainers `[EST]`. |
| **Julia** | **Out of scope** | Dynamic JIT warmup and runtime footprint (`docs.julialang.org` `[LRS-S31]`) conflict with embedded `arm64` robotics and ROS 2 Tier 1 `[EST]`. |
| **Kotlin / Java** | **Out of scope** | `ros2_java` (`Apache-2.0`) has no commits since `2022-09-09` `[LRS-S35]`. |
| **Dart / Flutter** | **Out of scope** (robot & backend); evaluated for UI below | Impeller engine (`[LRS-S22]`) does not reuse WebGL/Three.js; introduces Dart for a two-maintainer team `[EST]`. |
| **Elixir** | **Out of scope** | BEAM VM brings no ROS 2 client support or deterministic RT capability `[EST]`. |
| **Protobuf / gRPC** | **Consider later** (daemon / multi-host IPC) | `BSD-3-Clause` (`v37.1`) / `Apache-2.0` `[LRS-S27]`; only warranted if HTTP/JSON or TCP JSON-lines throughput/framing becomes a measured bottleneck `[REC]`. |
| **FlatBuffers** | **Not now** | `Apache-2.0` (`v26.12.11`); zero-copy overhead is unnecessary for discrete order/state messages at `< 100 Hz` `[EST]`. |
| **SQLite (WAL)** | **Keep** (single-host telemetry & state) | `Public Domain` `[LRS-S24]`; stdlib `sqlite3` with WAL already backs `telemetry_store.py` (`ShiftRecorder`) with zero daemon overhead `[FACT]`. |
| **PostgreSQL** | **Consider later** (multi-host / HA fleet) | `PostgreSQL` license is AGPL-compatible `[LRS-S16]`, `[LRS-S26]`; reopen only when multi-writer or cross-shift durability exceeds SQLite `[REC]`. |
| **TimescaleDB (`TSL`)** | **Reject `TSL` features** (Apache-2.0 core only if needed) | `LICENSE-TIMESCALE` §2.1 restricts external/managed access `[LRS-S25]`, creating incompatibility with `AGPL-3.0-only` `[LRS-S16]`. |

---

## 4. Operator and desktop runtime options

Comparison for delivering the consolidated operator console (`3D/2D map`, dispatch, shift replay):

| Option | License (`AGPL-3.0-only` check `[LRS-S16]`) | Footprint `[EST]` | Security model (CSP, sandboxing, updates) | Offline use | 3D WebGL (`Three.js`) | Verdict `[REC]` |
|---|---|---|---|---|---|---|
| **Plain Web / PWA served by device** | None beyond existing MIT/ISC frontend deps (**compatible**) | `~0 MB` extra client binary (`~820 kB` built bundle `[FACT]`) | Standard browser origin sandbox; HTTP `Content-Security-Policy` headers; zero local binary update burden | Service Worker + Cache API (`[LRS-S23]`) when server reachable on LAN or cached offline shell | Native hardware-accelerated WebGL in user's browser | **Keep & standardize** (`[REC]`) |
| **Tauri v2** | `Apache-2.0 OR MIT` (**compatible**) | Small (`~3–15 MB` installer, `30–50 MB` RAM; `[profile.release]` LTO/strip `[LRS-S17]`) | Explicit Rust-vs-WebView trust boundary; compile-time CSP nonce/hash injection `[LRS-S17]` | Bundled local static assets inside binary | Windows WebView2 (Chromium) strong; **Linux `webkit2gtk` `[LRS-S18]` WebGL behavior varies across distros/drivers** | **Consider later** if native desktop app required |
| **Electron** | `MIT` (**compatible**) | Heavy (`~80–150+ MB` binary, `150–300+ MB` RAM; bundles Chromium + Node) | Requires strict `contextIsolation`, disabled `nodeIntegration`, and continuous Chromium security tracking `[LRS-S19]` | Full offline local bundle | Consistent Chromium WebGL everywhere | **Reject** (excessive footprint and Chromium CVE churn for 2 maintainers) |
| **Embedded Chromium (CEF)** | `BSD-3-Clause` (**compatible** `[LRS-S20]`) | Heavy (`~100–200+ MB` binary + build artifacts) | Developer-managed sandbox & Chromium patching | Full offline local bundle | Consistent Chromium WebGL | **Reject** (prohibitive C++/Chromium build maintenance) |
| **Qt 6 / QML / Qt WebEngine / PySide6** | `LGPL-3.0` / `GPL-3.0` / Commercial (**LGPL-3.0 compatible**; WebEngine pulls Chromium **`LGPL-2.1`** duties `[LRS-S21]`) | Moderate (`~20–50 MB` QML; larger with WebEngine) | Native process model (no JS bridge unless WebEngine enabled) | Native offline binary | Native Qt Quick 3D (OpenGL/Vulkan) replaces WebGL; WebEngine duplicates Chromium | **Not now** (splits UI from LAN browser access and adds LGPL packaging compliance) |
| **Flutter** | `BSD-3-Clause` (**compatible**) | Moderate (`~30–60 MB` binary) | Native sandboxed desktop app | Native offline binary | Impeller precompiled shaders `[LRS-S22]`; cannot reuse `Three.js` / browser SVG | **Reject** (adds Dart ecosystem and forces full 3D rewrite) |

**Selection `[REC]`:** Keep **Plain Web / PWA served by the local/fleet API server** (`/`). It requires zero installer packaging across Linux/Windows operators, enforces AGPL-3.0-only section 13 source disclosure directly in HTML, avoids Chromium CVE redistribution (`Electron`/`CEF`/`Qt WebEngine`), and runs `Three.js` natively.

---

## 5. Component-by-component recommendations and measure-first plans

No language migration is approved without first collecting profile/benchmark measurements on the cleaned Python baseline (`QUALITY_ROADMAP.md` Phase 7).

| Component | Recommendation `[REC]` | Trigger metric for revisiting (`[EST]`) | Measure-first plan (command / method) |
|---|---|---|---|
| `valtoryn_diff_drive` (C++ `ros2_control` plugin) | **Keep C++** (`C++17` or align `C++20` with `ADR-011`) | N/A (permanent C++ boundary for `ros2_control` `[LRS-S05]`) | Measure cycle jitter (`controller_manager` loop period p99 vs `10 ms` at `100 Hz`) on target compute once Phase 5 hardware/HIL runs. |
| `valtoryn_task_bt` (C++ BT executor) | **Keep C++** | N/A (`BehaviorTree.CPP` + `nav2_msgs` native) | Verify mission cycle latency in `simulation.yml` logs. |
| `valtoryn_facility` — planner & coordinator (`coordinator.py`, `pathfinding.py`) | **Keep Python** through Phase 4–7; **consider Rust (`PyO3`/`maturin`)** if scaling triggers fire | Coordinator `assign_pending` + `resolve_deadlocks` step `p99 > 20 ms` at `30` AMRs, or target fleet expands to `>= 50` AMRs with CBS/SIPP MAPF | Run `python tools/benchmark_fleet.py --report generated/bench.json` (extended to `30` AMRs on `warehouse_ai2.yaml`) + `cProfile` on `on_tick`/`resolve_deadlocks`; record host CPU, Python version, and commit SHA before prototyping Rust crate. |
| `valtoryn_facility` — HTTP API (`api.py`) | **Keep stdlib HTTP** for dev/sim through Phase 4; **consider ASGI/FastAPI** (or Rust `axum` only if gateway moves) | Concurrent `/api/v1` + `/api/v1/v2` `p99 > 50 ms` at `50 req/s`, or need for WebSockets/OpenAPI | Profile `benchmark_fleet.py` HTTP concurrent workload + payload byte rate of `/api/v1/v2/state` at `350 ms` polling across `24` robots. |
| `valtoryn_facility` — VDA MQTT (`vda_mqtt.py`, `mqtt_broker.py`) | **Keep `vda_mqtt.py`** (`paho-mqtt`); **consider retiring custom `mqtt_broker.py`** in favor of Mosquitto (`EPL-2.0 OR BSD-3-Clause` `[LRS-S32]`) for integration, or **move to Rust (`rumqttc`)** only at scale | Multi-robot (`>= 20` physical/sim connections) MQTT loop CPU `> 15%` of single core or packet drop under QoS 1 bursts | Benchmark `mosquitto_smoke_check.py` extended to `20` virtual vehicles publishing `state` at `10 Hz` against Mosquitto; record CPU/latency. |
| `valtoryn_facility` — Telemetry (`telemetry_store.py`) | **Keep SQLite (WAL)** | Sustained write lock contention (`SQLITE_BUSY`) or multi-host horizontal writers | Benchmark `ShiftRecorder.record_snapshot()` write latency (`p99`) over `10,000` ticks on disk-backed WAL SQLite (`[LRS-S24]`). |
| `valtoryn_drive` — CiA 402 daemon (`daemon.py`) | **Keep Python** during E1 virtual testing and E2 bench bring-up; **consider Rust (`socketcan-rs`) or C++** for production robot path | Control-loop period jitter `> 2 ms` (`20%` of `10 ms` tick at `100 Hz`) or missed heartbeat/PDO deadlines on real `can0` (`[UNRESOLVED]` until issue `#18`) | Profile real SocketCAN round-trip and loop jitter in `tools/run_drive_bench_check.py --bus socketcan:can0` on Jetson Orin (`arm64`) once hardware bench exists. |
| `valtoryn_safety` & `valtoryn_lifecycle` | **Keep Python** for ROS lifecycle/diagnostic supervision (`valtoryn_safety` is non-protective groundwork only) | Certified domain `S` hardware arrives (`issue #20`); protective logic stays on certified safety PLC/controller (`ADR-010`) | Measure lifecycle transition latency and `/safety_gate_status` staleness margin in `run_safety_gate_check.py`. |
| `tools/` & `tests/` | **Keep Python** | Test suite runtime `> 120 s` in CI (`pytest-xdist` / `uv` revisit) | Record `python-checks.sh` wall-clock stage timings at Phase 7. |
| Web UI (`/`, `/wms`, `/twin`) | **Consolidate to one UI at `/`** (`ADR-017` evaluates Vanilla SVG+optional 3D vs unified Vite/TS SPA) | Bundle `> 1 MB` gzipped, `p95` frame time `> 16.7 ms` at `24` robots, or `ScrollWidth > InnerWidth` | Profile unified UI via Chrome DevTools Performance trace at `6` and `24` robots (`1440x900` & `390x844`). |

---

## 6. "Little migrations" (ordered, small, reversible changes)

Each change below is scoped as a small standalone PR after Phase 0–4 groundwork, with no large-bang rewrite:

1. **Raise Python floor from `>=3.10` (EOL) to `>=3.12`** (`pyproject.toml`, `ruff.toml`, `setup.py` files, `Dockerfile` aligned from `3.15-slim` to `3.12-slim` matching `ci.yml`).
   - *Entry:* All packages currently pass CI on Python `3.12` (`ci.yml` `[FACT]`) while `3.10` reached EOL `2026-10-01` `[LRS-S01]`.
   - *Exit:* `pyproject.toml`, `ruff.toml`, `setup.py`, and `Dockerfile` declare `3.12`; `tests/test_project_metadata.py` updated and passing; `python-checks.sh` + `docker-build` green.
   - *Rollback:* Single-commit `git revert`.
2. **Test and packaging ergonomics (`tools/` -> `valtoryn_tooling` consistency & `pytest` runner evaluation).**
   - *Entry:* `tools/check_params.py` fixed and `tools/` helpers unified (`QUALITY_ROADMAP.md` Phase 3).
   - *Exit:* Evaluate `pytest` (`MIT` `[LRS-S33]`) alongside `unittest` (all existing `unittest.TestCase` classes run unmodified under `pytest`); verify `python -m pytest` or `unittest` passes `100%` of existing suites with `>= 75%` coverage.
   - *Rollback:* Revert `requirements-ci.txt` and `python-checks.sh` change; `unittest` files remain untouched.
3. **Consolidate the three UIs (`/`, `/wms`, `/twin`) onto `/` (`QUALITY_ROADMAP.md` Phase 5 & `ADR-017`).**
   - *Entry:* Phase 1–4 truthfulness and backend splits complete; `/api/v1` contract frozen by unit tests.
   - *Exit:* `tools/wms_dashboard.html` deleted; `/` serves unified interface; `tests/test_project_metadata.py`, `tests/test_fleet_dashboard_api.py`, and browser viewport checks pass.
   - *Rollback:* Restore `/wms` HTML route via `git revert`.
4. **Replace `json_minimal.hpp` (`261` lines) with `nlohmann/json` (`MIT`) or keep explicitly scoped with fuzz/edge tests.**
   - *Entry:* `colcon test --packages-select valtoryn_diff_drive` green; `rosdep` availability of `nlohmann-json3-dev` on Ubuntu 24.04 verified.
   - *Exit:* `test_drive_daemon_client.cpp` and `test_diff_drive_hardware.cpp` pass `100%` under `colcon test` and `cppcheck`.
   - *Rollback:* Restore `json_minimal.hpp` header via `git revert`.
5. **Decide `LocalMqttBroker` (`mqtt_broker.py`) scope: test-double only vs retire in favor of Mosquitto.**
   - *Entry:* `ADR` recorded for `mqtt_broker.py` (`QUALITY_ROADMAP.md` Step 3.4); `vda-mosquitto` job already runs Mosquitto `2` (`EPL-2.0 OR BSD-3-Clause` `[LRS-S32]`) in `ci.yml`.
   - *Exit:* Either narrow `mqtt_broker.py` strictly to an explicitly documented test fixture or migrate `run_vda_bridge.py` `--local-broker` docs to Mosquitto container; `test_vda_mqtt.py` and `test_vda_mqtt_live.py` pass.
   - *Rollback:* `git revert`.
6. **ROS 2 distribution pin review (`Jazzy` -> `Lyrical`) scheduled ahead of 2029 EOL.**
   - *Entry:* Gate condition from `ADR-013` triggers: NVIDIA ships an official Jetson BSP on Ubuntu `26.04` AND all shortlisted sensor/drive packages exist on Lyrical (`LRS-S02`, `LRS-S15`).
   - *Exit:* Updated `Dockerfile.ros`, `ci.yml`, `ros2_control` `6.x` API verification (`G-D`), and green `ros-build-and-test` + `simulation.yml` runs.
   - *Rollback:* Keep `Jazzy` CI branch until Lyrical passes full simulation suite.

---

## 7. "Not now" list, unresolved questions, and research log

### 7.1 "Not now" list (with reopening triggers)

- **Migrating `valtoryn_facility` or `valtoryn_drive` to Rust today:** Reopen only when measured `benchmark_fleet.py` latency breaches `20 ms` p99 (`coordinator`) or physical CAN bench (`issue #18`) proves Python daemon jitter breaches `2 ms` at `100 Hz` `[REC]`.
- **Adopting `rclrs` (`ros2_rust`) on the robot path:** Reopen only when `rclrs` reaches `>= 1.0` with API stability guarantees AND binary packages ship in `rosdistro` for the pinned LTS `[REC]`.
- **Building a Go cloud fleet service:** Reopen only if multi-warehouse cloud tenancy or external SaaS fleet routing becomes an active requirement `[REC]`.
- **Wrapping the UI in Tauri, Electron, CEF, or Qt Desktop:** Reopen only if browser-served PWA cannot satisfy an explicit offline multi-facility OS integration requirement `[REC]`.
- **Switching from HTTP/JSON (`/api/v1`) to gRPC/Protobuf/FlatBuffers:** Reopen only when measured API serialization/polling bandwidth saturates the robot Wi-Fi or host CPU `[REC]`.
- **Adopting PostgreSQL or TimescaleDB:** Reopen only when multi-writer fleet concurrency exceeds single-node WAL SQLite (and avoid TSL-licensed extensions under `AGPL-3.0-only`) `[REC]`.

### 7.2 Unresolved questions

1. `[UNRESOLVED]` Measured CPU, memory, and `p99` tick latency of `TwinEngine` + `FleetCoordinator` at `24–30` AMRs on target `arm64` Jetson Orin compute.
2. `[UNRESOLVED]` Real SocketCAN round-trip jitter of the Python `valtoryn_drive` daemon against a physical CiA 402 drive (`issue #18`).
3. `[UNRESOLVED]` Whether consolidated single-UI rendering retains Three.js 3D (keeping TypeScript/Vite with CI rebuild verification) or standardizes on lightweight Vanilla SVG 2D (`ADR-017` choice).
4. `[UNRESOLVED]` Whether `nlohmann-json3-dev` is already present in the `osrf/ros:jazzy-desktop` base image or adds a `rosdep` install step.
5. `[UNRESOLVED]` Timeline for NVIDIA JetPack Ubuntu `26.04` BSP support affecting the Jazzy-to-Lyrical migration window (`ADR-013`).

### 7.3 Research log

Every external source `[LRS-S01]`–`[LRS-S35]` listed in [Consolidated source register](../references/SOURCES.md) was fetched, opened, and inspected directly via HTTPS on `2026-12-21` (Python `devguide.python.org`, Open Robotics `ros2_documentation`/`rep`/`rclcpp`/`rosdistro`, `ros2_control` Jazzy docs, `ros2-rust`, `PyO3`, `ferrocene.dev`, Rust Foundation Safety-Critical Consortium, `bluenviron/goroslib`, `tiiuae/rclgo`, `go.dev`, `ros-industrial/ros2_canopen`, `gnu.org/licenses/license-list.html`, `tauri.app`, `electronjs.org`, `chromiumembedded/cef`, `doc.qt.io`, `docs.flutter.dev`, MDN PWA docs, `sqlite.org`, `timescale/timescaledb`, `postgres`, `protobuf`/`gRPC`, `webassembly.org`, `ziglang.org`, `ada-lang.io`, `docs.julialang.org`, `eclipse-mosquitto`, `astral-sh/uv`, `bytebeamio/rumqtt`, `socketcan-rs`, `tokio-rs/axum`, `nlohmann/json`, `ros2-java`). No paywalled standards were relied upon.
