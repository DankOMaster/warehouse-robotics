(() => {
  "use strict";

  const API_BASE = "/api/v1";
  const ROBOT_PALETTE = ["#22d3ee", "#a78bfa", "#34d399", "#f472b6", "#38bdf8", "#fb923c"];
  const STORAGE_TOKEN_KEY = "valtoryn_dashboard_token";
  const STORAGE_PRESETS_KEY = "valtoryn_dashboard_token_presets";

  const state = {
    token: sessionStorage.getItem(STORAGE_TOKEN_KEY) || "",
    presets: loadPresets(),
    whoami: { auth_enabled: false, credential: null, scopes: ["admin"] },
    facilityMap: null,
    live: null,
    intelligence: null,
    opsOverview: null,
    opsIncidents: [],
    opsSla: null,
    opsNotifications: [],
    lastOpsFetchAt: 0,
    predOverview: null,
    predWarehouses: null,
    lastPredFetchAt: 0,
    audit: [],
    auditError: null,
    orderFilter: "ALL",
    activeTab: "wms",
    activeSubtab: "audit",
    pollMs: 1000,
    pollTimer: null,
    inFlight: false,
    selectedNodeId: null,
    baseViewBox: { x: -11, y: -8, w: 22, h: 14 },
    viewBox: { x: -11, y: -8, w: 22, h: 14 },
    robotAnim: {}, // robot_id -> { x, y, theta, targetX, targetY, targetTheta }
    showLabels: true,
    showZones: true,
    showHeatmap: false,
    pickMode: false,
    stopSequence: [],
    bottleneckKind: "edges",
    showGatewayControls: false,
    lastAuditFetchAt: 0,
  };

  // ---- DOM Helpers --------------------------------------------------
  const $ = (id) => document.getElementById(id);

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function loadPresets() {
    try {
      const raw = sessionStorage.getItem(STORAGE_PRESETS_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function savePresets() {
    try {
      sessionStorage.setItem(STORAGE_PRESETS_KEY, JSON.stringify(state.presets));
    } catch {
      // ignore storage quota failures
    }
  }

  function robotColor(robotId, indexHint = 0) {
    if (!state.live || !state.live.robots) {
      return ROBOT_PALETTE[indexHint % ROBOT_PALETTE.length];
    }
    const idx = state.live.robots.findIndex((r) => r.robot_id === robotId);
    const useIdx = idx >= 0 ? idx : indexHint;
    return ROBOT_PALETTE[useIdx % ROBOT_PALETTE.length];
  }

  function newIdempotencyKey() {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return `wms:${crypto.randomUUID()}`;
    }
    const rand = Math.random().toString(36).slice(2, 10);
    return `wms:${Date.now()}:${rand}`;
  }

  // ---- HTTP Client --------------------------------------------------
  async function apiFetch(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (options.body !== undefined && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }
    if (state.token) {
      headers["Authorization"] = `Bearer ${state.token}`;
    }
    const resp = await fetch(`${API_BASE}${path}`, {
      method: options.method || "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      signal: options.signal,
    });
    const text = await resp.text();
    let data = {};
    if (text) {
      try {
        data = JSON.parse(text);
      } catch {
        data = { raw: text };
      }
    }
    return { status: resp.status, ok: resp.ok, data };
  }

  function showBanner(elId, kind, text) {
    const el = $(elId);
    if (!el) return;
    el.className = `feedback-banner ${kind}`;
    el.textContent = text;
    el.hidden = false;
  }

  function hideBanner(elId) {
    const el = $(elId);
    if (el) el.hidden = true;
  }

  // ---- Data Sync ----------------------------------------------------
  async function loadFacilityMap() {
    const res = await apiFetch("/facility/map");
    if (res.status === 401) {
      handleUnauthorized();
      return false;
    }
    if (!res.ok) return false;
    state.facilityMap = res.data;
    computeBaseViewBox();
    populateNodeSelects();
    renderFacilityStaticLayers();
    $("map-version-badge").textContent = `map v${res.data.facility_map_version}`;
    $("facility-meta").textContent =
      `${res.data.name} · v${res.data.facility_map_version} · frame: ${res.data.frame} · ${res.data.nodes.length} nodes / ${res.data.edges.length} lanes`;
    return true;
  }

  async function refreshWhoami() {
    const res = await apiFetch("/auth/whoami");
    if (res.status === 401) {
      state.whoami = { auth_enabled: true, credential: null, scopes: [] };
      updateAuthButton();
      return false;
    }
    if (res.ok) {
      state.whoami = res.data;
      updateAuthButton();
      return true;
    }
    return false;
  }

  function updateAuthButton() {
    const btn = $("open-auth-btn");
    const lbl = $("auth-btn-label");
    if (!state.whoami.auth_enabled) {
      btn.classList.remove("locked");
      lbl.textContent = "Auth: Open (Dev)";
      return;
    }
    if (!state.whoami.credential && state.whoami.scopes.length === 0) {
      btn.classList.add("locked");
      lbl.textContent = "Auth: Locked (401)";
      return;
    }
    btn.classList.remove("locked");
    const scopes = state.whoami.scopes.join(", ");
    lbl.textContent = `${state.whoami.credential || "token"} (${scopes})`;
  }

  function handleUnauthorized() {
    $("conn-dot").className = "status-dot error";
    $("conn-label").textContent = "401 AUTH";
    $("map-auth-banner").hidden = false;
    state.whoami = { auth_enabled: true, credential: null, scopes: [] };
    updateAuthButton();
  }

  async function pollOnce(forceAudit = false) {
    if (state.inFlight) return;
    state.inFlight = true;
    try {
      if (!state.facilityMap) {
        const okMap = await loadFacilityMap();
        if (!okMap) return;
        await refreshWhoami();
      }
      const res = await apiFetch("/dashboard/state");
      if (res.status === 401) {
        handleUnauthorized();
        return;
      }
      if (!res.ok) {
        $("conn-dot").className = "status-dot error";
        $("conn-label").textContent = `ERR ${res.status}`;
        return;
      }
      $("map-auth-banner").hidden = true;
      $("conn-dot").className = "status-dot live";
      // The data is simulated whenever the server runs a simulator; "LIVE" would suggest a real fleet.
      const simulated = Boolean(res.data.sim && res.data.sim.enabled);
      $("conn-label").textContent = state.pollMs > 0 ? `${simulated ? "SIMULATION" : "LIVE"} · poll ${state.pollMs}ms` : "MANUAL";

      if (
        state.facilityMap &&
        res.data.facility &&
        res.data.facility.facility_map_version !== state.facilityMap.facility_map_version
      ) {
        await loadFacilityMap();
      }

      state.live = res.data;
      try {
        const intelRes = await apiFetch("/v2/intelligence/state");
        if (intelRes.ok) state.intelligence = intelRes.data;
      } catch {
        // Optional v2 intelligence endpoint; keep dashboard resilient if disabled.
      }
      syncRobotAnimationTargets();
      renderAll();

      // Refresh audit log when Operator Override tab is open (or forced)
      const now = Date.now();
      if (
        forceAudit ||
        (state.activeTab === "operator" && state.activeSubtab === "audit" && now - state.lastAuditFetchAt > 1800)
      ) {
        await fetchAuditLog();
      }
      if (forceAudit || (state.activeTab === "operator" && now - state.lastOpsFetchAt > 1800)) {
        await fetchEnterpriseOps();
      }
      if (forceAudit || (state.activeTab === "intelligence" && now - state.lastPredFetchAt > 2500)) {
        await fetchPredictiveIntelligence();
      }
    } catch {
      $("conn-dot").className = "status-dot error";
      $("conn-label").textContent = "OFFLINE";
    } finally {
      state.inFlight = false;
    }
  }

  async function fetchAuditLog() {
    state.lastAuditFetchAt = Date.now();
    const statusFilter = $("audit-status-filter").value;
    const methodFilter = $("audit-method-filter").value;
    const params = new URLSearchParams({ limit: "150" });
    if (statusFilter) params.set("status", statusFilter);
    if (methodFilter) params.set("method", methodFilter);
    const res = await apiFetch(`/audit?${params.toString()}`);
    if (res.status === 403) {
      state.auditError = res.data?.error?.detail || "operator or admin scope required to read audit logs";
      state.audit = [];
      renderAuditLog();
      return;
    }
    if (res.ok) {
      state.auditError = null;
      state.audit = res.data.entries || [];
      renderAuditLog();
    }
  }

  // ---- Map Geometry & SVG Rendering ---------------------------------
  function toSvg(x, y) {
    return { x, y: -y };
  }

  function computeBaseViewBox() {
    if (!state.facilityMap) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of state.facilityMap.nodes) {
      const p = toSvg(n.pose.x, n.pose.y);
      minX = Math.min(minX, p.x);
      maxX = Math.max(maxX, p.x);
      minY = Math.min(minY, p.y);
      maxY = Math.max(maxY, p.y);
    }
    for (const z of state.facilityMap.zones || []) {
      for (const pt of z.polygon || []) {
        const p = toSvg(pt[0], pt[1]);
        minX = Math.min(minX, p.x);
        maxX = Math.max(maxX, p.x);
        minY = Math.min(minY, p.y);
        maxY = Math.max(maxY, p.y);
      }
    }
    if (!Number.isFinite(minX)) {
      minX = -10; maxX = 10; minY = -7; maxY = 7;
    }
    const padX = 2.4;
    const padY = 2.0;
    state.baseViewBox = {
      x: minX - padX,
      y: minY - padY,
      w: Math.max(8, maxX - minX + padX * 2),
      h: Math.max(6, maxY - minY + padY * 2),
    };
    state.viewBox = { ...state.baseViewBox };
    applyViewBox();
  }

  function applyViewBox() {
    const vb = state.viewBox;
    $("facility-svg").setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
  }

  function svgEl(tag, attrs = {}) {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, String(v));
    }
    return el;
  }

  function renderFacilityStaticLayers() {
    const map = state.facilityMap;
    if (!map) return;

    const nodesById = Object.fromEntries(map.nodes.map((n) => [n.id, n]));

    // Zones layer
    const zLayer = $("layer-zones");
    zLayer.innerHTML = "";
    if (state.showZones) {
      for (const z of map.zones || []) {
        const pts = (z.polygon || []).map((p) => {
          const s = toSvg(p[0], p[1]);
          return `${s.x},${s.y}`;
        });
        if (pts.length < 3) continue;
        let fill = "rgba(148, 163, 184, 0.08)";
        let stroke = "rgba(148, 163, 184, 0.45)";
        let dash = "0.22 0.16";
        let labelText = z.id;
        if (z.zone_type === "keep_out") {
          fill = "url(#hatch-keepout)";
          stroke = z.active ? "rgba(239, 68, 68, 0.78)" : "rgba(239, 68, 68, 0.3)";
          dash = z.active ? "none" : "0.2 0.2";
          labelText = `KEEP-OUT: ${z.id}`;
        } else if (z.zone_type === "speed_limit") {
          fill = "url(#hatch-slow)";
          stroke = z.active ? "rgba(245, 158, 11, 0.65)" : "rgba(245, 158, 11, 0.25)";
          dash = "0.28 0.16";
          labelText = `SPEED <= ${z.speed_limit} m/s`;
        } else if (z.zone_type === "blocked") {
          fill = z.active ? "rgba(239, 68, 68, 0.2)" : "rgba(100, 116, 139, 0.05)";
          stroke = z.active ? "#ef4444" : "rgba(100, 116, 139, 0.42)";
          dash = "0.25 0.18";
          labelText = z.active ? `BLOCKED: ${z.id}` : `${z.id} (inactive)`;
        }
        zLayer.appendChild(
          svgEl("polygon", {
            points: pts.join(" "),
            fill,
            stroke,
            "stroke-width": 0.07,
            "stroke-dasharray": dash,
            rx: 0.15,
          })
        );
        const xs = z.polygon.map((p) => p[0]);
        const ys = z.polygon.map((p) => -p[1]);
        const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
        const topY = Math.min(...ys) + 0.32;
        const lbl = svgEl("text", {
          x: cx,
          y: topY,
          "text-anchor": "middle",
          "font-size": 0.28,
          "font-family": "var(--font-mono)",
          fill: stroke,
          opacity: z.active ? 0.9 : 0.6,
        });
        lbl.textContent = labelText;
        zLayer.appendChild(lbl);
      }
    }

    // Base Edges layer
    const eLayer = $("layer-edges");
    eLayer.innerHTML = "";
    for (const edge of map.edges) {
      const a = nodesById[edge.start_node];
      const b = nodesById[edge.end_node];
      if (!a || !b) continue;
      const p1 = toSvg(a.pose.x, a.pose.y);
      const p2 = toSvg(b.pose.x, b.pose.y);
      eLayer.appendChild(
        svgEl("line", {
          x1: p1.x,
          y1: p1.y,
          x2: p2.x,
          y2: p2.y,
          stroke: "#29384f",
          "stroke-width": 0.16,
          "stroke-linecap": "round",
        })
      );
      if (!edge.bidirectional) {
        const mx = (p1.x + p2.x) / 2;
        const my = (p1.y + p2.y) / 2;
        const ang = (Math.atan2(p2.y - p1.y, p2.x - p1.x) * 180) / Math.PI;
        const arrow = svgEl("polygon", {
          points: "0.22,0 -0.14,-0.14 -0.14,0.14",
          fill: "#64748b",
          transform: `translate(${mx}, ${my}) rotate(${ang})`,
        });
        eLayer.appendChild(arrow);
      }
    }
  }

  function renderDynamicMapLayers() {
    const map = state.facilityMap;
    const live = state.live;
    if (!map) return;

    const nodesById = Object.fromEntries(map.nodes.map((n) => [n.id, n]));
    const edgesById = Object.fromEntries(map.edges.map((e) => [e.id, e]));
    const resNodes = live?.reservations?.nodes || {};
    const resEdges = live?.reservations?.edges || {};
    const holds = live?.holds || {};

    const heldNodesSet = new Set();
    const heldEdgesSet = new Set();
    for (const h of Object.values(holds)) {
      for (const n of h.held_nodes || []) heldNodesSet.add(n);
      for (const e of h.held_edges || []) heldEdgesSet.add(e);
    }

    // Reservations & Active Route Flows
    const rLayer = $("layer-reservations");
    rLayer.innerHTML = "";

    // Optional Bottleneck Heatmap Overlay
    const hLayer = $("layer-heatmap");
    if (hLayer) {
      hLayer.innerHTML = "";
      if (state.showHeatmap && live?.analytics?.bottlenecks) {
        const bnEdges = live.analytics.bottlenecks.edges || [];
        const bnNodes = live.analytics.bottlenecks.nodes || [];
        const maxEdgeScore = Math.max(
          1e-3,
          ...bnEdges.map((e) => (e.wait_time_s || 0) + 0.15 * (e.reserved_time_s || 0))
        );
        for (const item of bnEdges) {
          const score = (item.wait_time_s || 0) + 0.15 * (item.reserved_time_s || 0);
          if (score <= 0) continue;
          const edge = edgesById[item.edge_id];
          if (!edge) continue;
          const a = nodesById[edge.start_node];
          const b = nodesById[edge.end_node];
          if (!a || !b) continue;
          const p1 = toSvg(a.pose.x, a.pose.y);
          const p2 = toSvg(b.pose.x, b.pose.y);
          const ratio = Math.min(1, score / maxEdgeScore);
          const color = ratio > 0.6 ? "#ef4444" : "#f59e0b";
          hLayer.appendChild(
            svgEl("line", {
              x1: p1.x,
              y1: p1.y,
              x2: p2.x,
              y2: p2.y,
              stroke: color,
              "stroke-width": 0.42 + ratio * 0.48,
              "stroke-opacity": 0.18 + ratio * 0.38,
              "stroke-linecap": "round",
            })
          );
        }
        const maxNodeScore = Math.max(
          1e-3,
          ...bnNodes.map((n) => (n.wait_time_s || 0) + 0.15 * (n.reserved_time_s || 0))
        );
        for (const item of bnNodes) {
          const score = (item.wait_time_s || 0) + 0.15 * (item.reserved_time_s || 0);
          if (score <= 0) continue;
          const node = nodesById[item.node_id];
          if (!node) continue;
          const p = toSvg(node.pose.x, node.pose.y);
          const ratio = Math.min(1, score / maxNodeScore);
          hLayer.appendChild(
            svgEl("circle", {
              cx: p.x,
              cy: p.y,
              r: 0.48 + ratio * 0.42,
              fill: ratio > 0.6 ? "rgba(239, 68, 68, 0.28)" : "rgba(245, 158, 11, 0.24)",
            })
          );
        }
      }
    }

    // Planned Multi-Stop Graph Route Preview
    const pLayer = $("layer-preview");
    if (pLayer) {
      pLayer.innerHTML = "";
      if (state.stopSequence.length >= 2) {
        const pts = state.stopSequence
          .map((nid) => nodesById[nid])
          .filter(Boolean)
          .map((n) => {
            const p = toSvg(n.pose.x, n.pose.y);
            return `${p.x},${p.y}`;
          });
        if (pts.length >= 2) {
          pLayer.appendChild(
            svgEl("polyline", {
              points: pts.join(" "),
              fill: "none",
              stroke: "#fbbf24",
              "stroke-width": 0.16,
              "stroke-dasharray": "0.3 0.2",
              "stroke-linecap": "round",
              "stroke-linejoin": "round",
            })
          );
        }
      }
      state.stopSequence.forEach((nid, idx) => {
        const node = nodesById[nid];
        if (!node) return;
        const p = toSvg(node.pose.x, node.pose.y);
        pLayer.appendChild(
          svgEl("circle", {
            cx: p.x + 0.34,
            cy: p.y - 0.34,
            r: 0.22,
            fill: "#f59e0b",
            stroke: "#0b1220",
            "stroke-width": 0.05,
          })
        );
        const badgeTxt = svgEl("text", {
          x: p.x + 0.34,
          y: p.y - 0.25,
          "text-anchor": "middle",
          "font-size": 0.26,
          "font-weight": "700",
          fill: "#0b1220",
        });
        badgeTxt.textContent = String(idx + 1);
        pLayer.appendChild(badgeTxt);
      });
    }

    for (const [edgeId, owner] of Object.entries(resEdges)) {
      const edge = edgesById[edgeId];
      if (!edge) continue;
      const a = nodesById[edge.start_node];
      const b = nodesById[edge.end_node];
      if (!a || !b) continue;
      const p1 = toSvg(a.pose.x, a.pose.y);
      const p2 = toSvg(b.pose.x, b.pose.y);
      const isHeld = heldEdgesSet.has(edgeId);
      const color = isHeld ? "#ef4444" : robotColor(owner);

      rLayer.appendChild(
        svgEl("line", {
          x1: p1.x,
          y1: p1.y,
          x2: p2.x,
          y2: p2.y,
          stroke: color,
          "stroke-width": isHeld ? 0.34 : 0.26,
          "stroke-opacity": isHeld ? 0.85 : 0.45,
          "stroke-linecap": "round",
          filter: isHeld ? "url(#glow-red)" : "url(#glow-cyan)",
          class: isHeld ? "svg-hold-pulse" : "",
        })
      );
    }

    // Directional animated dashes along active robot routes
    for (const robot of live?.robots || []) {
      const routeNodes = robot.route_nodes || [];
      const idx = robot.route_index || 0;
      const color = robot.hold ? "#ef4444" : robotColor(robot.robot_id);
      for (let i = idx; i < routeNodes.length - 1; i++) {
        const a = nodesById[routeNodes[i]];
        const b = nodesById[routeNodes[i + 1]];
        if (!a || !b) continue;
        const p1 = toSvg(a.pose.x, a.pose.y);
        const p2 = toSvg(b.pose.x, b.pose.y);
        rLayer.appendChild(
          svgEl("line", {
            x1: p1.x,
            y1: p1.y,
            x2: p2.x,
            y2: p2.y,
            stroke: color,
            "stroke-width": 0.14,
            "stroke-linecap": "round",
            class: "svg-lane-reserved",
          })
        );
      }
    }

    // Nodes layer
    const nLayer = $("layer-nodes");
    const lLayer = $("layer-labels");
    nLayer.innerHTML = "";
    lLayer.innerHTML = "";

    const chargerAssets = new Map();
    for (const a of map.assets || []) {
      if (a.asset_type === "charging_station") {
        chargerAssets.set(a.parent_node, a);
      }
    }

    for (const node of map.nodes) {
      const p = toSvg(node.pose.x, node.pose.y);
      const owner = resNodes[node.id];
      const isHeld = heldNodesSet.has(node.id);
      const isSelected = state.selectedNodeId === node.id;

      const g = svgEl("g", {
        class: "svg-node-interactive",
        transform: `translate(${p.x}, ${p.y})`,
      });
      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        if (state.pickMode) {
          addStopNode(node.id);
          return;
        }
        selectNode(node.id);
      });

      // Reservation or Hold Ring
      if (owner || isHeld || isSelected) {
        const ringColor = isHeld ? "#ef4444" : owner ? robotColor(owner) : "#ffffff";
        g.appendChild(
          svgEl("circle", {
            cx: 0,
            cy: 0,
            r: 0.52,
            fill: "none",
            stroke: ringColor,
            "stroke-width": isSelected ? 0.1 : 0.08,
            "stroke-dasharray": isSelected && !owner ? "0.15 0.12" : "none",
            class: isHeld ? "svg-hold-pulse" : "",
          })
        );
      }

      // Hit ring
      g.appendChild(
        svgEl("circle", {
          cx: 0,
          cy: 0,
          r: 0.44,
          fill: "transparent",
          stroke: "transparent",
          "stroke-width": 0.08,
          class: "node-hit-ring",
        })
      );

      if (node.node_type === "station") {
        const isPick = node.id.startsWith("pick");
        g.appendChild(
          svgEl("rect", {
            x: -0.32,
            y: -0.32,
            width: 0.64,
            height: 0.64,
            rx: 0.12,
            fill: isPick ? "rgba(56, 189, 248, 0.22)" : "rgba(16, 185, 129, 0.22)",
            stroke: isPick ? "#38bdf8" : "#10b981",
            "stroke-width": 0.07,
          })
        );
        const tag = svgEl("text", {
          x: 0,
          y: 0.11,
          "text-anchor": "middle",
          "font-size": 0.29,
          "font-weight": 700,
          "font-family": "var(--font-mono)",
          fill: "#e2e8f0",
        });
        tag.textContent = isPick ? "P" : "D";
        g.appendChild(tag);
      } else if (node.node_type === "charging") {
        g.appendChild(
          svgEl("polygon", {
            points: "0,-0.38 0.36,0 0,0.38 -0.36,0",
            fill: "rgba(245, 158, 11, 0.24)",
            stroke: "#f59e0b",
            "stroke-width": 0.07,
          })
        );
        const bolt = svgEl("text", {
          x: 0,
          y: 0.12,
          "text-anchor": "middle",
          "font-size": 0.34,
          fill: "#fbbf24",
        });
        bolt.textContent = "⚡";
        g.appendChild(bolt);
      } else {
        g.appendChild(
          svgEl("circle", {
            cx: 0,
            cy: 0,
            r: node.node_type === "junction" ? 0.21 : 0.16,
            fill: owner ? robotColor(owner) : "#1e293b",
            stroke: owner ? "#ffffff" : "#64748b",
            "stroke-width": 0.06,
          })
        );
      }
      nLayer.appendChild(g);

      if (state.showLabels) {
        const lbl = svgEl("text", {
          x: p.x,
          y: p.y + (node.node_type === "station" || node.node_type === "charging" ? 0.65 : 0.48),
          "text-anchor": "middle",
          "font-size": 0.28,
          "font-family": "var(--font-mono)",
          fill: owner ? robotColor(owner) : "#94a3b8",
        });
        lbl.textContent = owner ? `${node.id} [${owner}]` : node.id;
        lLayer.appendChild(lbl);
      }
    }
  }

  function syncRobotAnimationTargets() {
    if (!state.live || !state.facilityMap) return;
    const nodesById = Object.fromEntries(state.facilityMap.nodes.map((n) => [n.id, n]));
    for (const robot of state.live.robots) {
      const nodePose = nodesById[robot.at_node]?.pose || { x: 0, y: 0, theta: 0 };
      const rawPose = robot.pose || nodePose;
      const svgPt = toSvg(rawPose.x, rawPose.y);
      const deg = -((rawPose.theta || 0) * 180) / Math.PI;
      const cur = state.robotAnim[robot.robot_id];
      if (!cur) {
        state.robotAnim[robot.robot_id] = {
          x: svgPt.x,
          y: svgPt.y,
          deg,
          targetX: svgPt.x,
          targetY: svgPt.y,
          targetDeg: deg,
        };
      } else {
        cur.targetX = svgPt.x;
        cur.targetY = svgPt.y;
        cur.targetDeg = deg;
      }
    }
  }

  function renderRobotsLayer() {
    const rLayer = $("layer-robots");
    if (!rLayer || !state.live) return;
    rLayer.innerHTML = "";

    for (let i = 0; i < state.live.robots.length; i++) {
      const robot = state.live.robots[i];
      const anim = state.robotAnim[robot.robot_id];
      if (!anim) continue;

      const baseColor = robotColor(robot.robot_id, i);
      const isHeld = Boolean(robot.hold);
      const isOffline = Boolean(robot.offline);
      const isCharging = Boolean(robot.charging);
      const ringColor = isHeld ? "#ef4444" : isOffline ? "#f59e0b" : isCharging ? "#fbbf24" : baseColor;

      const g = svgEl("g", {
        transform: `translate(${anim.x}, ${anim.y})`,
      });

      // Status aura
      g.appendChild(
        svgEl("circle", {
          cx: 0,
          cy: 0,
          r: 0.56,
          fill: isHeld ? "rgba(239, 68, 68, 0.18)" : "rgba(34, 211, 238, 0.08)",
          stroke: ringColor,
          "stroke-width": isHeld || isCharging ? 0.09 : 0.05,
          "stroke-dasharray": isOffline ? "0.14 0.1" : "none",
          class: isHeld ? "svg-hold-pulse" : "",
        })
      );

      // Rotated AMR chassis
      const body = svgEl("g", { transform: `rotate(${anim.deg})` });
      // Wheels
      body.appendChild(svgEl("rect", { x: -0.22, y: -0.34, width: 0.44, height: 0.09, rx: 0.03, fill: "#475569" }));
      body.appendChild(svgEl("rect", { x: -0.22, y: 0.25, width: 0.44, height: 0.09, rx: 0.03, fill: "#475569" }));
      // Chassis
      body.appendChild(
        svgEl("rect", {
          x: -0.34,
          y: -0.27,
          width: 0.68,
          height: 0.54,
          rx: 0.11,
          fill: "#0f172a",
          stroke: baseColor,
          "stroke-width": 0.08,
        })
      );
      // Heading arrow
      body.appendChild(
        svgEl("polygon", {
          points: "0.26,0 -0.06,-0.14 -0.06,0.14",
          fill: baseColor,
        })
      );
      g.appendChild(body);

      // Floating Robot HUD Tag
      const hud = svgEl("g", { transform: "translate(0, -0.82)" });
      const pct = Math.round((robot.battery || 0) * 100);
      const statusTag = isHeld
        ? "HELD"
        : robot.paused
        ? "PAUSED"
        : isOffline
        ? "OFFLINE"
        : robot.charge_docked
        ? "DOCKED"
        : isCharging
        ? "CHARGING"
        : robot.progress && robot.progress.eta_seconds !== null
        ? `ETA ${robot.progress.eta_seconds.toFixed(0)}s`
        : robot.active_order_id || "IDLE";

      hud.appendChild(
        svgEl("rect", {
          x: -1.15,
          y: -0.36,
          width: 2.3,
          height: 0.62,
          rx: 0.12,
          fill: "rgba(8, 12, 19, 0.9)",
          stroke: ringColor,
          "stroke-width": 0.04,
        })
      );
      const txt = svgEl("text", {
        x: 0,
        y: -0.1,
        "text-anchor": "middle",
        "font-size": 0.24,
        "font-weight": 700,
        "font-family": "var(--font-mono)",
        fill: "#f8fafc",
      });
      txt.textContent = `${robot.robot_id} · ${pct}%`;
      hud.appendChild(txt);

      const sub = svgEl("text", {
        x: 0,
        y: 0.16,
        "text-anchor": "middle",
        "font-size": 0.2,
        "font-family": "var(--font-mono)",
        fill: ringColor,
      });
      sub.textContent = statusTag;
      hud.appendChild(sub);

      g.appendChild(hud);
      rLayer.appendChild(g);
    }
  }

  function startAnimationLoop() {
    function tick() {
      let moved = false;
      for (const anim of Object.values(state.robotAnim)) {
        const dx = anim.targetX - anim.x;
        const dy = anim.targetY - anim.y;
        if (Math.hypot(dx, dy) > 0.004) {
          anim.x += dx * 0.28;
          anim.y += dy * 0.28;
          moved = true;
        } else if (anim.x !== anim.targetX || anim.y !== anim.targetY) {
          anim.x = anim.targetX;
          anim.y = anim.targetY;
          moved = true;
        }
        // Shortest-angle lerp
        let dDeg = ((anim.targetDeg - anim.deg + 540) % 360) - 180;
        if (Math.abs(dDeg) > 0.3) {
          anim.deg += dDeg * 0.28;
          moved = true;
        } else {
          anim.deg = anim.targetDeg;
        }
      }
      if (moved) {
        renderRobotsLayer();
      }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  // ---- Node Inspector & Popover -------------------------------------
  function selectNode(nodeId) {
    state.selectedNodeId = nodeId;
    const node = state.facilityMap?.nodes.find((n) => n.id === nodeId);
    if (!node) return;
    const owner = state.live?.reservations?.nodes?.[nodeId] || "unreserved";
    $("popover-node-id").textContent = `${node.id} (${node.node_type})`;
    $("popover-node-details").innerHTML =
      `<div>Pose: x=${node.pose.x.toFixed(2)}m, y=${node.pose.y.toFixed(2)}m</div>` +
      `<div>Reservation: ${escapeHtml(owner)}</div>`;
    $("node-popover").hidden = false;
    renderDynamicMapLayers();
  }

  // ---- UI Rendering -------------------------------------------------
  function renderAll() {
    if (!state.live) return;
    renderTopbar();
    renderDynamicMapLayers();
    renderRobotsLayer();
    renderRobotCards();
    renderStopBuilder();
    renderOrders();
    renderAnalyticsPanel();
    renderHealthPanel();
    renderChargingPanel();
    renderOperatorPanel();
  }

  function renderTopbar() {
    const live = state.live;
    const robots = live.robots || [];
    const availCount = robots.filter((r) => r.available && !r.offline).length;
    const activeOrders = (live.orders || []).filter(
      (o) => o.state === "PENDING" || o.state === "IN_PROGRESS"
    ).length;
    const resNodes = Object.keys(live.reservations?.nodes || {}).length;
    const resEdges = Object.keys(live.reservations?.edges || {}).length;

    const heldCount = Object.keys(live.holds || {}).length;
    const verifyCount = (live.orders || []).filter((o) => o.state === "NEEDS_VERIFICATION").length;
    const offlineCount = robots.filter((r) => r.offline).length;
    const failedCount = (live.orders || []).filter((o) => o.state === "FAILED").length;
    const faultsTotal = heldCount + verifyCount + offlineCount + failedCount;

    $("kpi-fleet").textContent = `${availCount} / ${robots.length}`;
    $("kpi-orders").textContent = `${activeOrders} (${(live.orders || []).length} total)`;
    $("kpi-reservations").textContent = `${resNodes}N / ${resEdges}E`;
    $("kpi-faults").textContent = String(faultsTotal);
    $("kpi-faults-chip").classList.toggle("alert", faultsTotal > 0);

    const badge = $("operator-fault-badge");
    badge.textContent = String(faultsTotal);
    badge.hidden = faultsTotal === 0;

    // Sim bar
    const sim = live.sim || {};
    if (sim.enabled) {
      $("sim-controls").hidden = false;
      $("gateway-mode-pill").hidden = true;
      $("sim-clock").textContent = `t=${Number(sim.sim_time || 0).toFixed(1)}s`;
      $("sim-toggle-btn").textContent = sim.running ? "Pause" : "Resume";
      $("sim-speed-select").value = String(sim.speed || 1);
    } else {
      $("sim-controls").hidden = true;
      $("gateway-mode-pill").hidden = false;
    }

    // Update target robot dropdown while preserving selection
    const targetSel = $("robot-target-select");
    const prevTarget = targetSel.value;
    const existingValues = Array.from(targetSel.options).map((o) => o.value);
    const desiredValues = ["", ...robots.map((r) => r.robot_id)];
    if (JSON.stringify(existingValues) !== JSON.stringify(desiredValues)) {
      targetSel.innerHTML = `<option value="">Any eligible robot</option>` +
        robots.map((r) => `<option value="${escapeHtml(r.robot_id)}">${escapeHtml(r.robot_id)}</option>`).join("");
      if (desiredValues.includes(prevTarget)) targetSel.value = prevTarget;
    }
  }

  function batteryColor(level) {
    if (level < 0.3) return "#ef4444";
    if (level < 0.55) return "#f59e0b";
    return "#10b981";
  }

  function renderRobotCards() {
    const robots = state.live?.robots || [];
    $("robot-count-badge").textContent = `${robots.length} robot${robots.length === 1 ? "" : "s"}`;
    const grid = $("robot-grid");

    grid.innerHTML = robots
      .map((r, idx) => {
        const color = robotColor(r.robot_id, idx);
        const pct = Math.round((r.battery || 0) * 100);
        const batCol = batteryColor(r.battery || 0);

        let statusBadge = `<span class="badge badge-emerald">Available</span>`;
        if (r.lifecycle_state === "UNAVAILABLE") statusBadge = `<span class="badge badge-rose">UNAVAILABLE</span>`;
        else if (r.lifecycle_state === "RECOVERING") statusBadge = `<span class="badge badge-violet">RECOVERING</span>`;
        else if (r.lifecycle_state === "DEGRADED") statusBadge = `<span class="badge badge-amber">DEGRADED</span>`;
        else if (r.hold) statusBadge = `<span class="badge badge-rose">Held Fault</span>`;
        else if (r.paused) statusBadge = `<span class="badge badge-amber">Paused</span>`;
        else if (r.offline) statusBadge = `<span class="badge badge-amber">Offline</span>`;
        else if (r.charge_docked) statusBadge = `<span class="badge badge-amber">Charging Docked</span>`;
        else if (r.charging) statusBadge = `<span class="badge badge-amber">En Route Charger</span>`;
        else if (!r.available) statusBadge = `<span class="badge badge-cyan">Executing</span>`;

        const capsHtml = (r.capabilities || [])
          .map(
            (c) =>
              `<span class="cap-chip ${c.verified ? "verified" : "unverified"}" title="${escapeHtml(c.verification_ref || "unverified")}">${c.verified ? "✓" : "⚠"} ${escapeHtml(c.name)}</span>`
          )
          .join("");

        let routeHtml = "";
        if (r.route_nodes && r.route_nodes.length > 0) {
          const step = (r.route_index || 0) + 1;
          const total = r.route_nodes.length;
          const frac = total > 1 ? Math.round(((r.route_index || 0) / (total - 1)) * 100) : 100;
          const etaTxt =
            r.progress && r.progress.eta_seconds !== null
              ? `ETA ${r.progress.eta_seconds.toFixed(1)}s`
              : "ETA —";
          const delayTxt = r.progress?.delay_reason ? ` · Delay: ${escapeHtml(r.progress.delay_reason)}` : "";
          const staleBadge = r.progress?.stale ? ` <span class="badge badge-amber">STALE</span>` : "";
          routeHtml = `
            <div class="progress-box mono">
              <div style="display:flex;justify-content:space-between;gap:6px;">
                <span>Route: ${escapeHtml(r.route_nodes[0])} → ${escapeHtml(r.route_nodes[total - 1])} (${step}/${total})</span>
                <span>${etaTxt}${staleBadge}</span>
              </div>
              <div class="progress-bar-track"><div class="progress-bar-fill" style="width:${frac}%;background:${color};"></div></div>
              ${delayTxt ? `<div class="muted">${delayTxt}</div>` : ""}
            </div>
          `;
        }

        const nextNode =
          r.route_nodes && r.route_index !== null && r.route_index + 1 < r.route_nodes.length
            ? r.route_nodes[r.route_index + 1]
            : null;
        const atFinalNode =
          r.route_nodes && r.route_nodes.length > 0 && r.route_index >= r.route_nodes.length - 1;

        const instantActionsHtml = `
          <div class="instant-actions">
            <button type="button" class="btn btn-xs btn-warn" data-gw="pause" data-robot="${escapeHtml(r.robot_id)}" ${r.paused ? "disabled" : ""} title="VDA 5050 Instant Action: startPause">startPause</button>
            <button type="button" class="btn btn-xs btn-success" data-gw="resume" data-robot="${escapeHtml(r.robot_id)}" ${!r.paused ? "disabled" : ""} title="VDA 5050 Instant Action: stopPause">stopPause</button>
            ${r.active_order_id ? `<button type="button" class="btn btn-xs btn-danger" data-order-cancel="${escapeHtml(r.active_order_id)}" title="VDA 5050 Instant Action: cancelOrder">cancelOrder</button>` : ""}
          </div>
        `;

        const gatewayHtml = state.showGatewayControls
          ? `
            <div class="gateway-actions">
              ${nextNode ? `<button type="button" class="btn btn-xs btn-ghost" data-gw="advance" data-robot="${escapeHtml(r.robot_id)}" data-node="${escapeHtml(nextNode)}">Advance → ${escapeHtml(nextNode)}</button>` : ""}
              ${atFinalNode && r.active_order_id ? `<button type="button" class="btn btn-xs btn-success" data-gw="complete" data-robot="${escapeHtml(r.robot_id)}">Complete Route</button>` : ""}
              <button type="button" class="btn btn-xs ${r.offline ? "btn-success" : "btn-warn"}" data-gw="connectivity" data-robot="${escapeHtml(r.robot_id)}" data-online="${r.offline ? "true" : "false"}">${r.offline ? "Reconnect Online" : "Simulate Comms Loss"}</button>
              <button type="button" class="btn btn-xs btn-ghost" data-gw="telemetry" data-robot="${escapeHtml(r.robot_id)}" data-battery="0.18">Test Low Bat (18%)</button>
              <button type="button" class="btn btn-xs btn-ghost" data-gw="telemetry" data-robot="${escapeHtml(r.robot_id)}" data-battery="0.92">Test Charged (92%)</button>
              ${r.lifecycle_state === "UNAVAILABLE" || r.lifecycle_state === "RECOVERING"
                ? `<button type="button" class="btn btn-xs btn-success" data-gw="recover" data-robot="${escapeHtml(r.robot_id)}" data-node="${escapeHtml(r.at_node)}">Recover Robot</button>`
                : `<button type="button" class="btn btn-xs btn-danger" data-gw="fail" data-robot="${escapeHtml(r.robot_id)}">Simulate Failure</button>`}
            </div>
          `
          : "";

        return `
          <div class="robot-card ${r.hold ? "is-held" : ""} ${r.offline ? "is-offline" : ""}">
            <div class="robot-card-head">
              <div class="robot-id-wrap mono">
                <span class="robot-color-dot" style="background:${color};"></span>
                <span>${escapeHtml(r.robot_id)}</span>
              </div>
              ${statusBadge}
            </div>
            <div class="robot-meta-row mono">
              <span>Node: <strong>${escapeHtml(r.at_node)}</strong></span>
              <span>Order: <strong>${escapeHtml(r.active_order_id || "—")}</strong></span>
            </div>
            ${r.health_score !== null && r.health_score !== undefined ? `<div class="robot-meta-row mono"><span>Health: <strong>${Number(r.health_score).toFixed(1)}</strong> (${escapeHtml(r.health_status || "HEALTHY")}${r.health_simulated ? " sim" : ""})</span><span>${r.in_maintenance ? "MAINT" : ""}</span></div>` : ""}
            <div class="battery-wrap mono">
              <span style="font-size:11px;color:${batCol};font-weight:700;">${r.charge_docked ? "⚡" : ""}${pct}%</span>
              <div class="battery-track">
                <div class="battery-fill" style="width:${pct}%;background:${batCol};"></div>
              </div>
            </div>
            ${routeHtml}
            ${r.failure ? `<div class="order-detail-box err mono">LIFECYCLE ${escapeHtml(r.lifecycle_state || r.failure.recovery_status)}: ${escapeHtml(r.failure.reason_code)}${r.failure.interrupted_task_id ? ` · task ${escapeHtml(r.failure.interrupted_task_id)}` : ""}</div>` : ""}
            ${r.hold ? `<div class="order-detail-box err mono">HOLD: ${escapeHtml(r.hold.reason)} · nodes [${escapeHtml((r.hold.held_nodes || []).join(", "))}]</div>` : ""}
            <div class="cap-list">${capsHtml}</div>
            ${instantActionsHtml}
            ${gatewayHtml}
          </div>
        `;
      })
      .join("");
  }

  function stateBadge(orderState) {
    switch (orderState) {
      case "COMPLETED": return `<span class="badge badge-emerald">COMPLETED</span>`;
      case "IN_PROGRESS": return `<span class="badge badge-cyan">IN_PROGRESS</span>`;
      case "PENDING": return `<span class="badge badge-amber">PENDING</span>`;
      case "NEEDS_VERIFICATION": return `<span class="badge badge-violet">NEEDS_VERIFICATION</span>`;
      case "FAILED": return `<span class="badge badge-rose">FAILED</span>`;
      case "REJECTED": return `<span class="badge badge-rose">REJECTED</span>`;
      case "CANCELLED": return `<span class="badge badge-muted">CANCELLED</span>`;
      default: return `<span class="badge badge-muted">${escapeHtml(orderState)}</span>`;
    }
  }

  function renderQueueManagerBar(allOrders) {
    const bar = $("queue-manager-bar");
    if (!bar) return;
    const pending = allOrders
      .filter((o) => o.state === "PENDING")
      .sort((a, b) => (b.priority || 0) - (a.priority || 0));
    const active = allOrders.filter((o) => o.state === "IN_PROGRESS");
    const prios = pending.map((o) => o.priority ?? 0);
    const maxP = prios.length ? Math.max(...prios) : null;
    const head = pending
      .slice(0, 3)
      .map((o) => `${o.order_id}[P${o.priority ?? 0}]`)
      .join(", ");
    bar.innerHTML = `
      <div class="queue-pills">
        <span>Queue: <strong>${pending.length}</strong> pending</span>
        <span>· Running: <strong>${active.length}</strong></span>
        ${maxP !== null ? `<span>· Top prio: <strong>${maxP}</strong></span>` : ""}
        ${head ? `<span class="muted">Next: ${escapeHtml(head)}${pending.length > 3 ? "…" : ""}</span>` : ""}
      </div>
      <button type="button" class="btn btn-xs btn-secondary" id="queue-dispatch-btn">Flush Queue</button>
    `;
    const btn = $("queue-dispatch-btn");
    if (btn) btn.addEventListener("click", dispatchPending);
  }

  function renderOrders() {
    const rawOrders = state.live?.orders || [];
    renderQueueManagerBar(rawOrders);
    const orders = [...rawOrders].reverse();
    const filtered =
      state.orderFilter === "ALL"
        ? orders
        : orders.filter((o) => o.state === state.orderFilter);

    const listEl = $("order-list");
    if (filtered.length === 0) {
      listEl.innerHTML = `<div class="empty-state">No orders match filter <code>${escapeHtml(state.orderFilter)}</code>. Submit an order above or seed demo traffic.</div>`;
      return;
    }

    listEl.innerHTML = filtered
      .map((o) => {
        let extra = "";
        if (o.state === "PENDING") {
          const wait = o.wait_estimate;
          const waitTxt =
            wait && wait.estimate_seconds !== null
              ? `Lower-bound wait: ${wait.estimate_seconds}s`
              : "Lower-bound wait: unknown";
          const incomplete = [];
          if (wait?.unreported_robots?.length) incomplete.push(`unreported: ${wait.unreported_robots.join(",")}`);
          if (wait?.stale_robots?.length) incomplete.push(`stale: ${wait.stale_robots.join(",")}`);
          extra = `<div class="order-detail-box warn mono">${escapeHtml(o.queue_detail || "Queued for dispatch")} · ${escapeHtml(waitTxt)}${incomplete.length ? ` (${escapeHtml(incomplete.join("; "))})` : ""}</div>`;
        } else if (o.state === "REJECTED") {
          extra = `<div class="order-detail-box err mono">${escapeHtml(o.rejection_reason)}: ${escapeHtml(o.rejection_detail)}</div>`;
        } else if (o.state === "IN_PROGRESS" && o.progress) {
          const p = o.progress;
          const pct = Math.round((p.fraction || 0) * 100);
          extra = `<div class="order-detail-box mono">Progress ${p.route_index + 1}/${p.route_length} (${pct}%) at ${escapeHtml(p.node_id)}${p.eta_seconds !== null ? ` · ETA ${p.eta_seconds}s` : ""}${p.delay_reason ? ` · ${escapeHtml(p.delay_reason)}` : ""}</div>`;
        } else if (o.state === "NEEDS_VERIFICATION") {
          extra = `<div class="order-detail-box warn mono">Ambiguous pick/drop outcome — parked until an operator verifies completion or failure.</div>`;
        }

        let actions = "";
        if (o.state === "IN_PROGRESS") {
          actions = `
            <div class="order-actions">
              <button type="button" class="btn btn-xs btn-success" data-order-outcome="${escapeHtml(o.order_id)}" data-confirmed="true">Confirm Outcome ✓</button>
              <button type="button" class="btn btn-xs btn-warn" data-order-outcome="${escapeHtml(o.order_id)}" data-confirmed="null">Flag Ambiguous ?</button>
              <button type="button" class="btn btn-xs btn-danger" data-order-outcome="${escapeHtml(o.order_id)}" data-confirmed="false">Report Failed ✗</button>
              <button type="button" class="btn btn-xs btn-ghost" data-order-cancel="${escapeHtml(o.order_id)}">Cancel Order</button>
            </div>
          `;
        } else if (o.state === "PENDING") {
          actions = `
            <div class="order-actions">
              <button type="button" class="btn btn-xs btn-ghost" data-order-cancel="${escapeHtml(o.order_id)}">Cancel Order</button>
            </div>
          `;
        } else if (o.state === "NEEDS_VERIFICATION") {
          actions = `
            <div class="order-actions">
              <button type="button" class="btn btn-xs btn-success" data-order-verify="${escapeHtml(o.order_id)}" data-confirmed="true">Verify Success ✓</button>
              <button type="button" class="btn btn-xs btn-danger" data-order-verify="${escapeHtml(o.order_id)}" data-confirmed="false">Confirm Failure ✗</button>
            </div>
          `;
        }

        const historyItems = (o.history || [])
          .map((h) => `<li>${escapeHtml(h)}</li>`)
          .join("");

        return `
          <div class="order-card">
            <div class="order-card-head">
              <div class="order-route mono">
                <strong>${escapeHtml(o.order_id)}</strong>
                <span class="muted">${escapeHtml(o.pickup_node)} → ${escapeHtml(o.dropoff_node)}</span>
                ${o.priority ? `<span class="badge badge-muted">P${escapeHtml(o.priority)}</span>` : ""}
                ${o.comms_lost ? `<span class="badge badge-amber">COMMS LOST</span>` : ""}
              </div>
              ${stateBadge(o.state)}
            </div>
            <div class="order-meta mono">
              <span>task: ${escapeHtml(o.task_type)}</span>
              <span>robot: ${escapeHtml(o.robot_id || "—")}</span>
              <span>key: ${escapeHtml(o.idempotency_key)}</span>
              ${o.duration !== null ? `<span>duration: ${o.duration}s</span>` : ""}
            </div>
            ${extra}
            ${actions}
            ${historyItems ? `<details class="history-details"><summary>History (${o.history.length})</summary><ul class="history-list mono">${historyItems}</ul></details>` : ""}
          </div>
        `;
      })
      .join("");
  }

  // ---- KPI & Bottleneck Analytics Panel -----------------------------
  function renderAnalyticsPanel() {
    const analytics = state.live?.analytics;
    const kpiGrid = $("analytics-kpi-grid");
    const utilBox = $("chart-utilization");
    const cycleBox = $("chart-cycle-trend");
    const bnBox = $("chart-bottlenecks");
    if (!kpiGrid || !utilBox || !cycleBox || !bnBox) return;

    if (!analytics) {
      kpiGrid.innerHTML = `<div class="empty-state">Waiting for live telemetry…</div>`;
      return;
    }

    const ord = analytics.orders || {};
    const fleet = analytics.fleet || {};
    const winEl = $("analytics-window-label");
    if (winEl) winEl.textContent = `window ${Number(analytics.window_s || 0).toFixed(1)}s`;

    const idleCnt = Number(fleet.idle_robots ?? 0);
    const activeCnt = Number(fleet.executing_robots ?? fleet.active_robots ?? 0);
    const chargeCnt = Number(fleet.charging_robots ?? 0);
    const totalRobots = Number(fleet.total_robots || Object.keys(analytics.robots || {}).length || 0);
    const activePct = Number(fleet.active_pct ?? (totalRobots ? (activeCnt / totalRobots) * 100 : 0));
    const conflictNode = fleet.top_conflict_node || "—";

    kpiGrid.innerHTML = `
      <div class="kpi-tile">
        <span class="kpi-label">Avg Cycle Time</span>
        <span class="kpi-value mono">${Number(ord.avg_cycle_time_s || 0).toFixed(2)}s</span>
        <span class="kpi-sub">max ${Number(ord.max_cycle_time_s || 0).toFixed(1)}s · ${ord.completed || 0} done</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Orders / Hour</span>
        <span class="kpi-value mono">${Number(ord.completed_per_hour || 0).toFixed(1)}</span>
        <span class="kpi-sub">${ord.completed || 0} completed in window</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Avg Queue Wait</span>
        <span class="kpi-value mono">${Number(ord.avg_queue_wait_s || 0).toFixed(2)}s</span>
        <span class="kpi-sub">pending ${ord.pending || 0} (max ${Number(ord.max_active_queue_wait_s || 0).toFixed(1)}s)</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Fleet Utilization</span>
        <span class="kpi-value mono">${Number(fleet.utilization_pct || 0).toFixed(1)}%</span>
        <span class="kpi-sub">${ord.active || 0} active orders</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Active / Idle / Charge</span>
        <span class="kpi-value kpi-node mono">${activeCnt} / ${idleCnt} / ${chargeCnt}</span>
        <span class="kpi-sub">${activePct.toFixed(0)}% executing (${totalRobots} total)</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Charge Cycles</span>
        <span class="kpi-value mono">${fleet.total_charge_cycles || 0}</span>
        <span class="kpi-sub">across ${Object.keys(analytics.robots || {}).length} robots</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Contention Wait</span>
        <span class="kpi-value mono">${Number(fleet.total_wait_s || 0).toFixed(1)}s</span>
        <span class="kpi-sub">${fleet.total_contention_events || 0} block events</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Top Conflict Node</span>
        <span class="kpi-value kpi-node mono">${escapeHtml(conflictNode)}</span>
        <span class="kpi-sub">highest node contention</span>
      </div>
      <div class="kpi-tile">
        <span class="kpi-label">Deadlock Cycles</span>
        <span class="kpi-value mono">${fleet.wait_for_cycles || 0}</span>
        <span class="kpi-sub">${fleet.active_deadlocks || 0} active findings</span>
      </div>
    `;

    // Robot Utilization & Charge Cycles chart
    const robotEntries = Object.entries(analytics.robots || {});
    utilBox.innerHTML = robotEntries.length
      ? robotEntries
          .map(([rid, r]) => {
            const busyPct = Math.min(100, Math.max(0, Number(r.utilization_pct || 0)));
            const chargePct =
              analytics.window_s > 0
                ? Math.min(100 - busyPct, (Number(r.charging_s || 0) / analytics.window_s) * 100)
                : 0;
            return `
              <div class="bar-row mono">
                <span>${escapeHtml(rid)}</span>
                <div class="bar-track" title="Busy ${busyPct.toFixed(1)}% (${r.busy_s}s) · Charge ${r.charging_s}s · Cycles ${r.charge_cycles}">
                  <div class="bar-fill-busy" style="width:${busyPct.toFixed(1)}%"></div>
                  <div class="bar-fill-charge" style="width:${chargePct.toFixed(1)}%"></div>
                </div>
                <span>${busyPct.toFixed(0)}% · ⚡${r.charge_cycles}</span>
              </div>
            `;
          })
          .join("")
      : `<div class="empty-state">No robot metrics yet.</div>`;

    // Order Cycle Time & Queue Wait SVG column chart
    const samples = ord.cycle_time_samples || [];
    if (samples.length === 0) {
      cycleBox.innerHTML = `<div class="empty-state">Complete orders to chart cycle &amp; queue times.</div>`;
    } else {
      const w = 420;
      const h = 128;
      const padL = 28;
      const padB = 22;
      const plotW = w - padL - 10;
      const plotH = h - padB - 12;
      const maxVal = Math.max(
        1,
        ...samples.map((s) => (s.cycle_time_s || 0) + (s.queue_wait_s || 0))
      );
      const step = plotW / samples.length;
      const barW = Math.max(6, Math.min(26, step * 0.68));
      const avgY = 12 + plotH * (1 - Math.min(1, (ord.avg_cycle_time_s || 0) / maxVal));

      const bars = samples
        .map((s, idx) => {
          const ctH = (Number(s.cycle_time_s || 0) / maxVal) * plotH;
          const qwH = (Number(s.queue_wait_s || 0) / maxVal) * plotH;
          const x = padL + idx * step + (step - barW) / 2;
          const yCt = 12 + plotH - ctH;
          const yQw = yCt - qwH;
          const lbl = String(s.order_id).slice(-5);
          return `
            <g>
              <rect x="${x.toFixed(1)}" y="${yCt.toFixed(1)}" width="${barW.toFixed(1)}" height="${ctH.toFixed(1)}" rx="2" fill="#22d3ee">
                <title>${escapeHtml(s.order_id)} (${escapeHtml(s.robot_id || "")}): cycle ${s.cycle_time_s}s, wait ${s.queue_wait_s}s</title>
              </rect>
              ${qwH > 0.5 ? `<rect x="${x.toFixed(1)}" y="${yQw.toFixed(1)}" width="${barW.toFixed(1)}" height="${qwH.toFixed(1)}" rx="1" fill="#f59e0b" />` : ""}
              <text x="${(x + barW / 2).toFixed(1)}" y="${h - 6}" text-anchor="middle" font-size="8" fill="#94a3b8">${escapeHtml(lbl)}</text>
            </g>
          `;
        })
        .join("");

      cycleBox.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="cycle-svg mono" role="img" aria-label="Order cycle time trend">
          <line x1="${padL}" y1="12" x2="${padL}" y2="${12 + plotH}" stroke="#334155" stroke-width="1" />
          <line x1="${padL}" y1="${12 + plotH}" x2="${w - 8}" y2="${12 + plotH}" stroke="#334155" stroke-width="1" />
          <line x1="${padL}" y1="${avgY.toFixed(1)}" x2="${w - 8}" y2="${avgY.toFixed(1)}" stroke="#38bdf8" stroke-dasharray="4 3" stroke-width="1" />
          <text x="${padL - 3}" y="16" text-anchor="end" font-size="8" fill="#94a3b8">${maxVal.toFixed(0)}s</text>
          <text x="${padL - 3}" y="${12 + plotH}" text-anchor="end" font-size="8" fill="#94a3b8">0</text>
          ${bars}
        </svg>
      `;
    }

    // Bottleneck Lanes & Nodes
    const isNodes = state.bottleneckKind === "nodes";
    const rows = (isNodes ? analytics.bottlenecks?.nodes : analytics.bottlenecks?.edges) || [];
    const activeRows = rows.filter(
      (r) => (r.wait_time_s || 0) > 0 || (r.wait_events || 0) > 0 || (r.reserved_time_s || 0) > 0
    );
    const topRows = (activeRows.length ? activeRows : rows).slice(0, 8);
    const maxScore = Math.max(
      1e-3,
      ...topRows.map((r) => (r.wait_time_s || 0) + 0.15 * (r.reserved_time_s || 0))
    );
    $("traffic-panel") && renderTrafficPanel(state.live?.traffic);
    bnBox.innerHTML = topRows.length
      ? topRows
          .map((r) => {
            const id = isNodes ? r.node_id : r.edge_id;
            const score = (r.wait_time_s || 0) + 0.15 * (r.reserved_time_s || 0);
            const pct = Math.min(100, (score / maxScore) * 100);
            const clickAttr = isNodes ? `data-bn-node="${escapeHtml(r.node_id)}"` : "";
            return `
              <div class="bar-row mono ${isNodes ? "bar-row-click" : ""}" ${clickAttr} title="Waits: ${r.wait_events} (${r.wait_time_s}s) · Reserved: ${r.reserved_count}x (${r.reserved_time_s}s)">
                <span>${escapeHtml(id)}</span>
                <div class="bar-track">
                  <div class="bar-fill-hot" style="width:${pct.toFixed(1)}%"></div>
                </div>
                <span>${Number(r.wait_time_s || 0).toFixed(1)}s / ${Number(r.reserved_time_s || 0).toFixed(1)}s</span>
              </div>
            `;
          })
          .join("")
      : `<div class="empty-state">No reservation or contention data recorded yet.</div>`;
  }

  function renderOperatorPanel() {
    const live = state.live;
    if (!live) return;

    const holds = Object.entries(live.holds || {});
    const verifyOrders = (live.orders || []).filter((o) => o.state === "NEEDS_VERIFICATION");
    const offlineRobots = (live.robots || []).filter((r) => r.offline);
    const failedOrRejected = (live.orders || []).filter(
      (o) => o.state === "FAILED" || o.state === "REJECTED"
    );
    const allNodes = state.facilityMap?.nodes || [];

    $("operator-summary").innerHTML = `
      <div class="op-stat ${holds.length ? "has-issue" : ""}">
        <div class="op-stat-val mono">${holds.length}</div>
        <div class="op-stat-lbl">Held Robots</div>
      </div>
      <div class="op-stat ${verifyOrders.length ? "has-issue" : ""}">
        <div class="op-stat-val mono">${verifyOrders.length}</div>
        <div class="op-stat-lbl">Needs Verify</div>
      </div>
      <div class="op-stat ${offlineRobots.length ? "has-issue" : ""}">
        <div class="op-stat-val mono">${offlineRobots.length}</div>
        <div class="op-stat-lbl">Offline Robots</div>
      </div>
      <div class="op-stat ${failedOrRejected.length ? "has-issue" : ""}">
        <div class="op-stat-val mono">${failedOrRejected.length}</div>
        <div class="op-stat-lbl">Failed / Denied</div>
      </div>
    `;

    const faultHtml = [];

    // 1. Robot Holds
    for (const [rid, h] of holds) {
      const heldSet = new Set(h.held_nodes || []);
      const nodeOpts = allNodes
        .map((n) => {
          const inHeld = heldSet.has(n.id);
          return `<option value="${escapeHtml(n.id)}" ${inHeld && n.id === h.held_nodes[0] ? "selected" : ""}>${escapeHtml(n.id)}${inHeld ? " (held area)" : " (outside — force)"}</option>`;
        })
        .join("");
      faultHtml.push(`
        <div class="fault-card severe">
          <div class="order-card-head">
            <strong class="mono">ROBOT HOLD: ${escapeHtml(rid)}</strong>
            <span class="badge badge-rose">Corridor Locked</span>
          </div>
          <div class="order-meta mono">
            <span>Reason: ${escapeHtml(h.reason)}</span>
            <span>Order: ${escapeHtml(h.order_id || "charge")}</span>
            <span>Since t=${h.since}s</span>
          </div>
          <div class="order-detail-box err mono">
            Reserved nodes: [${escapeHtml((h.held_nodes || []).join(", "))}] · Reserved lanes: [${escapeHtml((h.held_edges || []).join(", "))}]
          </div>
          <form class="hold-clear-form" data-clear-hold="${escapeHtml(rid)}">
            <select name="node" class="select-sm mono" aria-label="Confirmed robot node">${nodeOpts}</select>
            <label class="toggle-inline">
              <input type="checkbox" name="force" />
              <span>Force outside held area</span>
            </label>
            <button type="submit" class="btn btn-xs btn-primary">Clear Hold &amp; Resume</button>
          </form>
        </div>
      `);
    }

    // 2. NEEDS_VERIFICATION orders
    for (const o of verifyOrders) {
      faultHtml.push(`
        <div class="fault-card warning">
          <div class="order-card-head">
            <strong class="mono">VERIFY ORDER: ${escapeHtml(o.order_id)}</strong>
            <span class="badge badge-violet">NEEDS_VERIFICATION</span>
          </div>
          <div class="order-meta mono">
            <span>${escapeHtml(o.pickup_node)} → ${escapeHtml(o.dropoff_node)}</span>
            <span>Robot: ${escapeHtml(o.robot_id || "—")}</span>
          </div>
          <div class="order-actions">
            <button type="button" class="btn btn-xs btn-success" data-order-verify="${escapeHtml(o.order_id)}" data-confirmed="true">Confirm Pick/Drop ✓</button>
            <button type="button" class="btn btn-xs btn-danger" data-order-verify="${escapeHtml(o.order_id)}" data-confirmed="false">Mark Failed ✗</button>
          </div>
        </div>
      `);
    }

    // 3. Offline Robots
    for (const r of offlineRobots) {
      faultHtml.push(`
        <div class="fault-card warning">
          <div class="order-card-head">
            <strong class="mono">COMMS LOST: ${escapeHtml(r.robot_id)}</strong>
            <span class="badge badge-amber">OFFLINE</span>
          </div>
          <div class="order-meta mono">
            <span>Last node: ${escapeHtml(r.at_node)}</span>
            <span>Active order: ${escapeHtml(r.active_order_id || "—")}</span>
          </div>
          <div class="order-actions">
            <button type="button" class="btn btn-xs btn-success" data-gw="connectivity" data-robot="${escapeHtml(r.robot_id)}" data-online="true">Mark Online / Reconcile</button>
          </div>
        </div>
      `);
    }

    // 4. Failed / Rejected Diagnostics (latest 8)
    for (const o of [...failedOrRejected].reverse().slice(0, 8)) {
      faultHtml.push(`
        <div class="fault-card">
          <div class="order-card-head">
            <strong class="mono">${escapeHtml(o.order_id)} (${escapeHtml(o.pickup_node)} → ${escapeHtml(o.dropoff_node)})</strong>
            ${stateBadge(o.state)}
          </div>
          <div class="order-detail-box err mono">
            ${escapeHtml(o.rejection_reason || "EXECUTION_FAILED")}${o.rejection_detail ? `: ${escapeHtml(o.rejection_detail)}` : ""}
          </div>
        </div>
      `);
    }

    $("fault-inspector-list").innerHTML = faultHtml.length
      ? faultHtml.join("")
      : `<div class="empty-state">No active robot holds, pending verifications, offline robots, or failed orders.</div>`;

    renderReassignmentPanel(live.reassignment);
    renderIntelligencePanel(state.intelligence, live.analytics);

    // Coordinator Events
    const q = ($("events-search-input").value || "").trim().toLowerCase();
    const events = [...(live.events || [])].reverse().filter((e) => !q || e.toLowerCase().includes(q));
    $("events-log").innerHTML = events.length
      ? events.slice(0, 120).map((e) => `<div class="event-line">${escapeHtml(e)}</div>`).join("")
      : `<div class="empty-state">No coordinator events recorded yet.</div>`;
  }

  function renderIntelligencePanel(intel, analytics) {
    const panel = $("intelligence-panel");
    const badge = $("intelligence-strategy-badge");
    if (!panel) return;
    if (!intel) {
      if (badge) badge.textContent = "strategy: —";
      panel.innerHTML = `<div class="empty-state">Fleet intelligence telemetry unavailable.</div>`;
      return;
    }
    const alloc = intel.allocator || {};
    const cong = intel.congestion || {};
    const routing = intel.routing || {};
    const ord = (analytics && analytics.orders) || {};
    const fleet = (analytics && analytics.fleet) || {};
    const charging = state.live?.charging || {};
    const totalEnergyWh = charging.summary?.total_energy_wh ?? charging.total_energy_wh ?? 0;

    if (badge) {
      badge.textContent = `strategy: ${alloc.strategy || "weighted_intelligent"}`;
    }

    const hotEdges = cong.hot_edges || [];
    const hotZones = (cong.zones || []).filter((z) => z.severity === "HIGH" || z.severity === "CRITICAL");
    const reroutes = routing.recent_reroutes || [];
    const parts = [];

    parts.push(`
      <div class="fault-card">
        <div class="order-meta mono">
          <span>Util: <strong>${Number(fleet.utilization_pct || 0).toFixed(1)}%</strong></span>
          <span>Avg Cycle: <strong>${Number(ord.avg_cycle_time_s || 0).toFixed(1)}s</strong></span>
          <span>Throughput: <strong>${Number(ord.completed_per_hour || 0).toFixed(1)}/hr</strong></span>
          <span>Energy: <strong>${Number(totalEnergyWh || 0).toFixed(1)} Wh</strong></span>
          <span>Reroutes: <strong>${routing.reroute_count ?? 0}</strong></span>
        </div>
      </div>
    `);

    if (hotZones.length || hotEdges.length) {
      const zoneText = hotZones.map((z) => `${z.zone} (${z.severity}, ${z.predicted_score})`).join(", ");
      const edgeText = hotEdges.slice(0, 5).map((e) => `${e.edge_id} (${e.penalty})`).join(", ");
      parts.push(`
        <div class="fault-card warning">
          <div class="order-card-head">
            <strong class="mono">Predicted Congested Paths</strong>
            <span class="badge badge-warn mono">${hotZones.length} zones · ${hotEdges.length} edges</span>
          </div>
          ${zoneText ? `<div class="order-detail-box mono">Zones: ${escapeHtml(zoneText)}</div>` : ""}
          ${edgeText ? `<div class="order-detail-box mono">Hot edges: ${escapeHtml(edgeText)}</div>` : ""}
        </div>
      `);
    } else {
      parts.push(`<div class="empty-state">No congested zones or hot edges predicted.</div>`);
    }

    if (reroutes.length) {
      const latest = reroutes[0];
      parts.push(`
        <div class="fault-card">
          <div class="order-meta mono">
            <span>Latest Reroute: <strong>${escapeHtml(latest.robot_id)}</strong> (${escapeHtml(latest.order_id)})</span>
            <span>Penalty: ${latest.old_penalty} → ${latest.new_penalty}</span>
          </div>
        </div>
      `);
    }

    panel.innerHTML = parts.join("");
  }

  function renderTrafficPanel(traffic) {
    const panel = $("traffic-panel");
    if (!panel) return;
    if (!traffic) {
      panel.innerHTML = `<div class="empty-state">Traffic telemetry unavailable.</div>`;
      return;
    }
    const parts = [];
    const alerts = traffic.deadlock_alerts || [];
    const zones = traffic.congested_zones || [];
    const waits = Object.entries(traffic.wait_durations || {});
    const starved = new Set((traffic.starved_robots || []).map((s) => s.robot_id));
    const res = traffic.reservations || {};
    const activeRes = res.active || [];
    const history = traffic.resolution_history || [];

    parts.push(`
      <div class="fault-card">
        <div class="order-meta mono">
          <span>Detected: <strong>${traffic.deadlocks_detected ?? 0}</strong></span>
          <span>Resolved: <strong>${traffic.deadlocks_resolved ?? 0}</strong></span>
          <span>Active Res: <strong>${res.active_count ?? 0}</strong></span>
          <span>Starved: <strong>${starved.size}</strong></span>
        </div>
      </div>
    `);

    if (zones.length > 0) {
      const zHtml = zones
        .slice(0, 5)
        .map((z) => `<span class="badge badge-amber">${escapeHtml(z.zone)} (${escapeHtml(z.score)})</span>`)
        .join(" ");
      parts.push(`<div class="fault-card"><div class="order-meta mono"><span>Congested: ${zHtml}</span></div></div>`);
    }

    for (const a of alerts) {
      parts.push(`
        <div class="fault-card severe">
          <div class="order-card-head">
            <strong class="mono">DEADLOCK: ${escapeHtml(a.kind)}</strong>
            <span class="badge badge-rose">${escapeHtml((a.robots || []).join(", "))}</span>
          </div>
          <div class="order-meta mono">
            <span>Resources: ${escapeHtml((a.resources || []).join(", ") || "—")}</span>
            <span>t=${a.detected_at}s</span>
          </div>
          <div class="order-detail-box err mono">${escapeHtml(a.detail || "")}</div>
        </div>
      `);
    }

    if (waits.length > 0) {
      const wHtml = waits
        .map(
          ([rid, sec]) =>
            `<span class="badge ${starved.has(rid) ? "badge-rose" : "badge-muted"}">${escapeHtml(rid)}: ${escapeHtml(sec)}s${starved.has(rid) ? " (STARVED)" : ""}</span>`
        )
        .join(" ");
      parts.push(`<div class="fault-card"><div class="order-meta mono"><span>Waiting: ${wHtml}</span></div></div>`);
    }

    if (activeRes.length > 0) {
      const rows = activeRes
        .slice(0, 8)
        .map(
          (r) => `
          <tr>
            <td>${escapeHtml(r.resource_id)}</td>
            <td>${escapeHtml(r.resource_kind)}</td>
            <td>${escapeHtml(r.robot_id)}</td>
            <td>${r.start_t}–${r.end_t}s</td>
          </tr>`
        )
        .join("");
      parts.push(`
        <div class="audit-table-wrap">
          <table class="audit-table mono">
            <thead><tr><th>Resource</th><th>Kind</th><th>Robot</th><th>Window</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `);
    }

    if (history.length > 0) {
      const rows = history
        .slice(0, 8)
        .map(
          (h) => `
          <tr>
            <td>${escapeHtml(h.kind)}</td>
            <td>${escapeHtml(h.victim_robot || "—")}</td>
            <td>${escapeHtml((h.alternative_route || []).join("→") || "—")}</td>
            <td>${escapeHtml(h.status)}</td>
          </tr>`
        )
        .join("");
      parts.push(`
        <div class="audit-table-wrap">
          <table class="audit-table mono">
            <thead><tr><th>Conflict</th><th>Yield</th><th>Alt Route</th><th>Status</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `);
    } else if (!alerts.length && !activeRes.length) {
      parts.push(`<div class="empty-state">No deadlocks or active time-window reservations.</div>`);
    }
    panel.innerHTML = parts.join("");
  }

  function renderReassignmentPanel(rea) {
    const panel = $("reassignment-panel");
    if (!panel) return;
    if (!rea) {
      panel.innerHTML = `<div class="empty-state">Reassignment telemetry unavailable.</div>`;
      return;
    }
    const parts = [];
    const sum = rea.summary || {};
    const failures = Object.entries(rea.failures || {});
    const active = rea.active_reassignments || [];
    const history = rea.history || [];

    parts.push(`
      <div class="fault-card">
        <div class="order-meta mono">
          <span>Unavailable: <strong>${sum.unavailable_robots ?? 0}</strong></span>
          <span>Recovering: <strong>${sum.recovering_robots ?? 0}</strong></span>
          <span>Waiting: <strong>${sum.waiting ?? 0}</strong></span>
          <span>Reassigned: <strong>${sum.succeeded ?? 0}/${sum.total_reassignments ?? 0}</strong></span>
        </div>
      </div>
    `);

    for (const [rid, f] of failures) {
      const node = (state.live?.robots || []).find((r) => r.robot_id === rid)?.at_node || "";
      parts.push(`
        <div class="fault-card severe">
          <div class="order-card-head">
            <strong class="mono">FAILURE: ${escapeHtml(rid)}</strong>
            <span class="badge ${f.recovery_status === "RECOVERING" ? "badge-violet" : "badge-rose"}">${escapeHtml(f.recovery_status)}</span>
          </div>
          <div class="order-meta mono">
            <span>Reason: ${escapeHtml(f.reason_code)}</span>
            <span>Task: ${escapeHtml(f.interrupted_task_id || "—")}</span>
            <span>t=${f.detected_at}s</span>
          </div>
          <div class="order-actions">
            <button type="button" class="btn btn-xs btn-success" data-gw="recover" data-robot="${escapeHtml(rid)}" data-node="${escapeHtml(node)}">Validate &amp; Recover</button>
          </div>
        </div>
      `);
    }

    for (const rec of active) {
      parts.push(`
        <div class="fault-card warning">
          <div class="order-card-head">
            <strong class="mono">TASK ${escapeHtml(rec.task_id)}</strong>
            <span class="badge badge-amber">${escapeHtml(rec.status)}</span>
          </div>
          <div class="order-meta mono">
            <span>From: ${escapeHtml(rec.from_robot)}</span>
            <span>To: ${escapeHtml(rec.to_robot || "pending")}</span>
            <span>Reason: ${escapeHtml(rec.reason_code)}</span>
            <span>P${rec.priority ?? 0}</span>
          </div>
        </div>
      `);
    }

    if (history.length > 0) {
      const rows = history
        .slice(0, 10)
        .map(
          (h) => `
          <tr>
            <td>${escapeHtml(h.task_id)}</td>
            <td>${escapeHtml(h.from_robot)} → ${escapeHtml(h.to_robot || "—")}</td>
            <td>${escapeHtml(h.reason_code)}</td>
            <td>${escapeHtml(h.status)}</td>
          </tr>`
        )
        .join("");
      parts.push(`
        <div class="audit-table-wrap">
          <table class="audit-table mono">
            <thead>
              <tr><th>Task</th><th>Transfer</th><th>Reason</th><th>Status</th></tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      `);
    } else if (!failures.length && !active.length) {
      parts.push(`<div class="empty-state">No failure reassignments recorded yet.</div>`);
    }
    panel.innerHTML = parts.join("");
  }

  function healthBadge(status) {
    switch (status) {
      case "CRITICAL": return `<span class="badge badge-rose">CRITICAL</span>`;
      case "DEGRADED": return `<span class="badge badge-amber">DEGRADED</span>`;
      case "WARNING": return `<span class="badge badge-amber">WARNING</span>`;
      default: return `<span class="badge badge-emerald">HEALTHY</span>`;
    }
  }

  function renderHealthPanel() {
    const kpiEl = $("health-kpi-grid");
    const listEl = $("health-robot-list");
    const chartEl = $("chart-health-trend");
    const anomEl = $("health-anomalies");
    const recEl = $("health-recommendations");
    const histEl = $("health-maintenance-history");
    if (!kpiEl || !listEl || !chartEl || !anomEl || !recEl || !histEl) return;

    const health = state.live?.health;
    if (!health) {
      kpiEl.innerHTML = "";
      listEl.innerHTML = `<div class="empty-state">Health telemetry unavailable.</div>`;
      return;
    }

    const disc = $("health-disclaimer");
    if (disc && health.disclaimer) disc.textContent = health.disclaimer;

    const sum = health.summary || {};
    kpiEl.innerHTML = `
      <div class="kpi-tile"><span class="kpi-tile-label">Avg Score</span><span class="kpi-tile-val mono">${sum.avg_health_score ?? "—"}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Healthy</span><span class="kpi-tile-val mono">${sum.healthy_count ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Warn / Degraded</span><span class="kpi-tile-val mono">${(sum.warning_count ?? 0) + (sum.degraded_count ?? 0)}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Critical</span><span class="kpi-tile-val mono">${sum.critical_count ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Anomalies</span><span class="kpi-tile-val mono">${sum.active_anomalies ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">In Maint</span><span class="kpi-tile-val mono">${sum.in_maintenance_count ?? 0}</span></div>
    `;
    const meta = $("health-summary-meta");
    if (meta) {
      meta.textContent = `score ${sum.avg_scoring_latency_us ?? 0}us · anom ${sum.avg_anomaly_latency_us ?? 0}us`;
    }

    const robots = health.robots || [];
    listEl.innerHTML = robots.length
      ? robots.map((r) => {
          const batt = r.latest_sample?.battery_pct ?? r.battery_pct_coord ?? "—";
          const simTag = r.simulated_data ? `<span class="badge badge-muted">SIM</span>` : "";
          const maintBtn = r.in_maintenance
            ? `<button type="button" class="btn btn-xs btn-success" data-maint-action="complete" data-robot="${escapeHtml(r.robot_id)}">Complete Maint</button>`
            : `<button type="button" class="btn btn-xs btn-secondary" data-maint-action="schedule" data-robot="${escapeHtml(r.robot_id)}">Schedule</button>
               <button type="button" class="btn btn-xs btn-warn" data-maint-action="start" data-robot="${escapeHtml(r.robot_id)}">Start Maint</button>`;
          return `
            <div class="fault-card ${r.status === "CRITICAL" ? "severe" : r.status === "DEGRADED" ? "warning" : ""}">
              <div class="order-card-head">
                <strong class="mono">${escapeHtml(r.robot_id)} · ${r.score !== null && r.score !== undefined ? Number(r.score).toFixed(1) : "—"}/100</strong>
                <span>${healthBadge(r.status)} ${simTag}</span>
              </div>
              <div class="order-meta mono">
                <span>Battery: ${escapeHtml(String(batt))}%</span>
                <span>State: ${escapeHtml(r.lifecycle_state || "AVAILABLE")}</span>
                <span>Avail: ${r.in_maintenance ? "MAINT" : r.available ? "YES" : "NO"}</span>
                <span>Conf: ${Math.round((r.confidence || 0) * 100)}%</span>
              </div>
              <div class="order-detail-box mono">${escapeHtml((r.reasons || []).join("; "))}</div>
              <div class="order-actions">${maintBtn}</div>
            </div>`;
        }).join("")
      : `<div class="empty-state">No robots tracked yet.</div>`;

    // SVG health score trend chart
    const seriesList = robots.filter((r) => (r.score_history || []).length > 0);
    if (!seriesList.length) {
      chartEl.innerHTML = `<div class="empty-state">Ingest health telemetry samples to view score trends.</div>`;
    } else {
      const w = 380, h = 130, padL = 28, padB = 18;
      const plotW = w - padL - 10, plotH = h - 12 - padB;
      const maxPts = Math.max(2, ...seriesList.map((r) => r.score_history.length));
      const lines = seriesList.map((r, idx) => {
        const col = robotColor(r.robot_id, idx);
        const pts = r.score_history.map((p, i) => {
          const x = padL + (i / Math.max(1, maxPts - 1)) * plotW;
          const y = 12 + plotH - (Math.max(0, Math.min(100, Number(p.score))) / 100) * plotH;
          return `${x.toFixed(1)},${y.toFixed(1)}`;
        }).join(" ");
        return `<polyline fill="none" stroke="${col}" stroke-width="2" points="${pts}"><title>${escapeHtml(r.robot_id)}</title></polyline>`;
      }).join("");
      chartEl.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" class="cycle-svg mono" role="img" aria-label="Robot health score trends">
          <line x1="${padL}" y1="12" x2="${padL}" y2="${12 + plotH}" stroke="#334155" stroke-width="1" />
          <line x1="${padL}" y1="${12 + plotH}" x2="${w - 10}" y2="${12 + plotH}" stroke="#334155" stroke-width="1" />
          <line x1="${padL}" y1="${(12 + plotH * 0.4).toFixed(1)}" x2="${w - 10}" y2="${(12 + plotH * 0.4).toFixed(1)}" stroke="#f59e0b" stroke-dasharray="4 3" stroke-width="1" />
          <text x="${padL - 3}" y="16" text-anchor="end" font-size="8" fill="#94a3b8">100</text>
          <text x="${padL - 3}" y="${12 + plotH}" text-anchor="end" font-size="8" fill="#94a3b8">0</text>
          ${lines}
        </svg>
      `;
    }

    const anomalies = health.anomalies || [];
    anomEl.innerHTML = anomalies.length
      ? anomalies.map((a) => `
          <div class="fault-card ${a.severity === "CRITICAL" ? "severe" : "warning"}">
            <div class="order-card-head">
              <strong class="mono">${escapeHtml(a.robot_id)} · ${escapeHtml(a.kind)}</strong>
              ${healthBadge(a.severity)}
            </div>
            <div class="order-detail-box err mono">${escapeHtml(a.evidence)}${a.simulated ? " [simulated]" : ""}</div>
          </div>`).join("")
      : `<div class="empty-state">No active health anomalies detected.</div>`;

    const recs = health.recommendations || [];
    recEl.innerHTML = recs.length
      ? recs.map((r) => `
          <div class="fault-card ${r.severity === "CRITICAL" ? "severe" : "warning"}">
            <div class="order-card-head">
              <strong class="mono">${escapeHtml(r.robot_id)}: ${escapeHtml(r.issue)}</strong>
              ${healthBadge(r.severity)}
            </div>
            <div class="order-meta mono">
              <span>Conf: ${Math.round((r.confidence || 0) * 100)}%</span>
              <span>t=${r.timestamp}s</span>
              ${r.simulated ? `<span>SIM</span>` : ""}
            </div>
            <div class="order-detail-box mono">${escapeHtml(r.evidence)} → ${escapeHtml(r.suggested_action)}</div>
          </div>`).join("")
      : `<div class="empty-state">No open maintenance recommendations.</div>`;

    const scheduled = health.scheduled || [];
    const history = health.history || [];
    const hRows = [
      ...scheduled.slice(0, 6).map((j) => `<tr><td>${escapeHtml(j.robot_id)}</td><td>${escapeHtml(j.task_type)}</td><td>${escapeHtml(j.status)}</td><td>${escapeHtml(j.job_id)}</td></tr>`),
      ...history.slice(0, 8).map((e) => `<tr><td>${escapeHtml(e.robot_id)}</td><td>${escapeHtml(e.kind)}</td><td>${escapeHtml(e.detail || "")}</td><td>${escapeHtml(e.event_id || "")}</td></tr>`),
    ];
    histEl.innerHTML = hRows.length
      ? `<div class="audit-table-wrap"><table class="audit-table mono"><thead><tr><th>Robot</th><th>Event / Job</th><th>Status / Detail</th><th>ID</th></tr></thead><tbody>${hRows.join("")}</tbody></table></div>`
      : `<div class="empty-state">No scheduled maintenance or history recorded yet.</div>`;
  }

  function chargeBadge(st) {
    switch (st) {
      case "CRITICAL_BATTERY": return `<span class="badge badge-rose">CRITICAL</span>`;
      case "LOW_BATTERY": return `<span class="badge badge-amber">LOW</span>`;
      case "CHARGING": return `<span class="badge badge-cyan">CHARGING</span>`;
      case "FULLY_CHARGED": return `<span class="badge badge-emerald">FULL</span>`;
      case "DISCHARGING": return `<span class="badge badge-muted">DISCHARGING</span>`;
      case "UNKNOWN": return `<span class="badge badge-amber">UNKNOWN</span>`;
      default: return `<span class="badge badge-emerald">IDLE</span>`;
    }
  }

  function renderChargingPanel() {
    const kpiEl = $("charging-kpi-grid");
    const alertsEl = $("charging-alerts");
    const robotsEl = $("charging-robots");
    const stationsEl = $("charging-stations");
    if (!kpiEl || !alertsEl || !robotsEl || !stationsEl) return;
    const ch = state.live?.charging;
    if (!ch) {
      kpiEl.innerHTML = "";
      stationsEl.innerHTML = `<div class="empty-state">Charging telemetry unavailable.</div>`;
      return;
    }
    const disc = $("charging-disclaimer");
    if (disc && ch.disclaimer) disc.textContent = ch.disclaimer;
    const sum = ch.summary || {};
    kpiEl.innerHTML = `
      <div class="kpi-tile"><span class="kpi-tile-label">Stations Free</span><span class="kpi-tile-val mono">${sum.available_stations ?? 0}/${sum.total_stations ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Occupied</span><span class="kpi-tile-val mono">${sum.occupied_stations ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Reserved</span><span class="kpi-tile-val mono">${sum.reserved_stations ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Queued</span><span class="kpi-tile-val mono">${sum.queued_robots ?? 0}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Low / Crit</span><span class="kpi-tile-val mono">${(sum.low_battery_count ?? 0)}/${(sum.critical_battery_count ?? 0)}</span></div>
      <div class="kpi-tile"><span class="kpi-tile-label">Faulted</span><span class="kpi-tile-val mono">${sum.faulted_stations ?? 0}</span></div>
    `;
    const alerts = ch.alerts || [];
    alertsEl.innerHTML = alerts.length
      ? alerts.map((a) => `
          <div class="fault-card ${a.severity === "CRITICAL" ? "severe" : "warning"}">
            <div class="order-card-head">
              <strong class="mono">${escapeHtml(a.robot_id)} · ${a.battery_pct ?? "—"}%</strong>
              ${chargeBadge(a.charge_state)}
            </div>
          </div>`).join("")
      : `<div class="empty-state">No low-battery or critical-battery alerts.</div>`;

    const robots = ch.robots || [];
    robotsEl.innerHTML = robots.length
      ? robots.map((r) => `
          <div class="fault-card ${r.charge_state === "CRITICAL_BATTERY" ? "severe" : r.charge_state === "LOW_BATTERY" ? "warning" : ""}">
            <div class="order-card-head">
              <strong class="mono">${escapeHtml(r.robot_id)} · ${r.battery_pct ?? "—"}%</strong>
              ${chargeBadge(r.charge_state)}
            </div>
            <div class="order-meta mono">
              <span>Node: ${escapeHtml(r.at_node || "—")}</span>
              <span>ETA full: ${r.eta_full_s !== null && r.eta_full_s !== undefined ? `${r.eta_full_s}s` : "—"}</span>
              ${r.soh_pct !== null && r.soh_pct !== undefined ? `<span>SoH: ${r.soh_pct}%</span>` : ""}
              ${r.stale ? `<span class="badge badge-amber">STALE</span>` : ""}
            </div>
          </div>`).join("")
      : `<div class="empty-state">No robots tracked.</div>`;

    const stations = ch.stations || [];
    stationsEl.innerHTML = stations.length
      ? stations.map((s) => {
          const badgeCls = s.status === "FAULTED" || s.status === "OFFLINE"
            ? "badge-rose" : s.status === "OCCUPIED" ? "badge-cyan" : s.status === "RESERVED" ? "badge-amber" : "badge-emerald";
          const qTxt = (s.queue || []).map((q) => `${q.robot_id}${q.critical ? "!" : ""}`).join(", ");
          const btn = s.status === "FAULTED" || s.status === "OFFLINE"
            ? `<button type="button" class="btn btn-xs btn-success" data-station-action="recover" data-station="${escapeHtml(s.station_id)}">Recover</button>`
            : `<button type="button" class="btn btn-xs btn-danger" data-station-action="fail" data-station="${escapeHtml(s.station_id)}">Simulate Fault</button>`;
          return `
            <div class="fault-card ${s.status === "FAULTED" ? "severe" : ""}">
              <div class="order-card-head">
                <strong class="mono">${escapeHtml(s.station_id)} (${escapeHtml(s.node_id)})</strong>
                <span class="badge ${badgeCls}">${escapeHtml(s.status)}</span>
              </div>
              <div class="order-meta mono">
                <span>Occupant: ${escapeHtml(s.occupied_by || s.reserved_by || "—")}</span>
                <span>Queue (${s.queue_length ?? 0}): ${escapeHtml(qTxt || "empty")}</span>
                <span>Sessions: ${s.sessions_completed ?? 0}</span>
              </div>
              <div class="order-actions">${btn}</div>
            </div>`;
        }).join("")
      : `<div class="empty-state">No charging stations registered.</div>`;

    const ea = ch.energy_analytics || {};
    const srcEl = $("energy-telemetry-source");
    if (srcEl) srcEl.textContent = ea.telemetry_source || "SIMULATED";
    const eaKpiEl = $("energy-analytics-kpis");
    if (eaKpiEl) {
      eaKpiEl.innerHTML = `
        <div class="kpi-tile"><span class="kpi-tile-label">Consumed</span><span class="kpi-tile-val mono">${ea.total_energy_consumed_wh ?? 0} Wh</span></div>
        <div class="kpi-tile"><span class="kpi-tile-label">Wh / Task</span><span class="kpi-tile-val mono">${ea.energy_per_completed_task_wh ?? 0} Wh</span></div>
        <div class="kpi-tile"><span class="kpi-tile-label">Avg SoC</span><span class="kpi-tile-val mono">${ea.avg_fleet_soc_pct ?? "—"}%</span></div>
        <div class="kpi-tile"><span class="kpi-tile-label">Bay Util</span><span class="kpi-tile-val mono">${ea.station_utilization_pct ?? 0}%</span></div>
        <div class="kpi-tile"><span class="kpi-tile-label">Queue Wait</span><span class="kpi-tile-val mono">${ea.avg_queue_wait_s ?? 0}s</span></div>
        <div class="kpi-tile"><span class="kpi-tile-label">Fleet Avail</span><span class="kpi-tile-val mono">${ea.fleet_availability_pct ?? 0}%</span></div>
      `;
    }
    const histEl = $("charging-history");
    if (histEl) {
      const evts = (ch.events || []).slice(-8).reverse();
      histEl.innerHTML = evts.length
        ? evts.map((ev) => `
            <div class="fault-card">
              <div class="order-card-head">
                <strong class="mono">${escapeHtml(ev.kind || "EVENT")}</strong>
                <span class="hint-text mono">t=${escapeHtml(String(ev.t ?? "0"))}s</span>
              </div>
              <div class="order-meta mono"><span>${escapeHtml(ev.detail || "")}</span></div>
            </div>`).join("")
        : `<div class="empty-state">No charging history events yet.</div>`;
    }
  }

  function renderAuditLog() {
    const notice = $("audit-rbac-notice");
    if (state.auditError) {
      notice.hidden = false;
      notice.innerHTML = `
        <span><strong>RBAC Restricted (403):</strong> ${escapeHtml(state.auditError)}</span>
        <button type="button" class="btn btn-xs btn-primary" id="switch-operator-btn">Switch Token</button>
      `;
      const sw = $("switch-operator-btn");
      if (sw) sw.addEventListener("click", openAuthModal);
      $("audit-tbody").innerHTML = "";
      return;
    }
    notice.hidden = true;

    const hidePolls = $("hide-audit-polls").checked;
    const rows = state.audit.filter((e) => !(hidePolls && e.path === "/api/v1/audit"));

    if (rows.length === 0) {
      $("audit-tbody").innerHTML = `<tr><td colspan="5" style="text-align:center;color:var(--text-dim);padding:14px;">No audit entries match current filters.</td></tr>`;
      return;
    }

    $("audit-tbody").innerHTML = rows
      .map((e) => {
        const st = Number(e.status);
        const cls = st >= 500 || st === 401 || st === 403 ? "badge-rose" : st >= 400 ? "badge-amber" : "badge-emerald";
        const ts = new Date(Number(e.ts) * 1000).toLocaleTimeString();
        const authTxt = e.credential ? `${e.auth} (${e.credential})` : e.auth;
        return `
          <tr>
            <td>${escapeHtml(ts)}</td>
            <td><span class="badge ${cls}">${st}</span></td>
            <td><strong>${escapeHtml(e.method)}</strong> ${escapeHtml(e.path)}</td>
            <td>${escapeHtml(authTxt)}</td>
            <td class="muted">${escapeHtml(e.request_id)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function populateNodeSelects() {
    if (!state.facilityMap) return;
    const nodes = [...state.facilityMap.nodes].sort((a, b) => a.id.localeCompare(b.id));
    const optionsHtml = nodes
      .map((n) => `<option value="${escapeHtml(n.id)}">${escapeHtml(n.id)} (${escapeHtml(n.node_type)})</option>`)
      .join("");
    const pickup = $("pickup-select");
    const dropoff = $("dropoff-select");
    const prevP = pickup.value;
    const prevD = dropoff.value;
    pickup.innerHTML = optionsHtml;
    dropoff.innerHTML = optionsHtml;
    if (nodes.some((n) => n.id === prevP)) pickup.value = prevP;
    else if (nodes.some((n) => n.id === "pick_1")) pickup.value = "pick_1";
    if (nodes.some((n) => n.id === prevD)) dropoff.value = prevD;
    else if (nodes.some((n) => n.id === "drop_1")) dropoff.value = "drop_1";
  }

  // ---- Actions ------------------------------------------------------
  function readOrderForm() {
    const caps = Array.from(document.querySelectorAll('input[name="cap"]:checked')).map((c) => c.value);
    const extra = ($("custom-caps-input").value || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const body = {
      task_type: $("task-type-input").value.trim(),
      pickup_node: $("pickup-select").value,
      dropoff_node: $("dropoff-select").value,
      required_capabilities: [...caps, ...extra],
      require_verified: $("require-verified-check").checked,
      priority: parseInt($("priority-input").value || "0", 10),
    };
    const oid = $("order-id-input").value.trim();
    if (oid) body.order_id = oid;
    const targetRobot = $("robot-target-select").value;
    if (targetRobot) body.robot_id = targetRobot;
    return {
      body,
      idempotencyKey: $("idempotency-input").value.trim(),
    };
  }

  // ---- Interactive Multi-Stop Graph Builder --------------------------
  function addStopNode(nodeId) {
    if (!nodeId) return;
    if (state.stopSequence[state.stopSequence.length - 1] === nodeId) return;
    state.stopSequence.push(nodeId);
    if (state.stopSequence.length === 1) {
      $("pickup-select").value = nodeId;
    } else {
      $("pickup-select").value = state.stopSequence[0];
      $("dropoff-select").value = nodeId;
    }
    renderStopBuilder();
    renderDynamicMapLayers();
  }

  function removeStopAt(index) {
    state.stopSequence.splice(index, 1);
    if (state.stopSequence.length >= 2) {
      $("pickup-select").value = state.stopSequence[0];
      $("dropoff-select").value = state.stopSequence[state.stopSequence.length - 1];
    }
    renderStopBuilder();
    renderDynamicMapLayers();
  }

  function clearStops() {
    state.stopSequence = [];
    renderStopBuilder();
    renderDynamicMapLayers();
  }

  function renderStopBuilder() {
    const listEl = $("stop-sequence-list");
    const badgeEl = $("stop-count-badge");
    if (!listEl || !badgeEl) return;
    const n = state.stopSequence.length;
    if (n === 0) {
      badgeEl.textContent = "single leg";
      listEl.innerHTML = `<span class="muted">Click <strong>Pick Stops on Map</strong> then select nodes on the facility graph to chain multi-stop legs.</span>`;
      return;
    }
    const legCount = Math.max(0, n - 1);
    badgeEl.textContent = n === 1 ? "1 stop (pick next)" : `${n} stops → ${legCount} leg${legCount === 1 ? "" : "s"}`;
    listEl.innerHTML = state.stopSequence
      .map(
        (nid, idx) =>
          `${idx > 0 ? `<span class="stop-arrow">→</span>` : ""}` +
          `<span class="stop-chip"><strong>#${idx + 1}</strong> ${escapeHtml(nid)}<button type="button" class="stop-chip-rm" data-stop-rm="${idx}" title="Remove stop">×</button></span>`
      )
      .join("");
  }

  async function submitOrder(andDispatch) {
    hideBanner("wms-feedback");
    const { body, idempotencyKey } = readOrderForm();
    const stops = state.stopSequence;

    // Multi-stop chain (>= 3 stops) OR graph-picked >= 2 stops
    if (stops.length >= 2) {
      const legs = [];
      for (let i = 0; i < stops.length - 1; i++) {
        legs.push([stops[i], stops[i + 1]]);
      }
      const createdIds = [];
      let allReplays = true;
      for (let i = 0; i < legs.length; i++) {
        const [fromNode, toNode] = legs[i];
        const legBody = {
          ...body,
          pickup_node: fromNode,
          dropoff_node: toNode,
        };
        if (body.order_id) {
          legBody.order_id = legs.length > 1 ? `${body.order_id}-leg${i + 1}` : body.order_id;
        }
        const legKey = legs.length > 1 ? `${idempotencyKey}:leg${i + 1}` : idempotencyKey;
        const res = await apiFetch("/orders", {
          method: "POST",
          headers: { "Idempotency-Key": legKey },
          body: legBody,
        });
        if (!res.ok) {
          const code = res.data?.error?.code || res.status;
          const detail = res.data?.error?.detail || "request failed";
          showBanner("wms-feedback", "err", `Leg ${i + 1} (${fromNode}→${toNode}) ${res.status} ${code}: ${detail}`);
          return;
        }
        if (!res.data.idempotent_replay) allReplays = false;
        createdIds.push(res.data.order.order_id);
      }

      if (!andDispatch) {
        showBanner(
          "wms-feedback",
          "ok",
          `Queued ${createdIds.length} leg(s): ${createdIds.join(", ")}`
        );
        if (!allReplays) {
          $("idempotency-input").value = newIdempotencyKey();
          $("order-id-input").value = "";
        }
        await pollOnce(true);
        return;
      }

      const disp = await apiFetch("/dispatch", { method: "POST", body: {} });
      if (!disp.ok) {
        showBanner(
          "wms-feedback",
          "warn",
          `Created ${createdIds.join(", ")}, but dispatch returned ${disp.status} ${disp.data?.error?.code || ""}: ${disp.data?.error?.detail || ""}`
        );
      } else {
        const started = (disp.data.started || []).length;
        showBanner(
          "wms-feedback",
          "ok",
          `Submitted ${createdIds.length}-leg chain (${stops.join(" → ")}): ${started} active, ${disp.data.pending} queued.`
        );
      }
      if (!allReplays) {
        $("idempotency-input").value = newIdempotencyKey();
        $("order-id-input").value = "";
        clearStops();
      }
      await pollOnce(true);
      return;
    }

    const res = await apiFetch("/orders", {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body,
    });
    if (!res.ok) {
      const code = res.data?.error?.code || res.status;
      const detail = res.data?.error?.detail || "request failed";
      showBanner("wms-feedback", "err", `${res.status} ${code}: ${detail}`);
      return;
    }

    const order = res.data.order;
    const replayLabel = res.data.idempotent_replay ? "Idempotent Replay (200)" : "Created (201)";
    if (!andDispatch) {
      showBanner("wms-feedback", "ok", `${replayLabel}: ${order.order_id} is ${order.state}`);
      await pollOnce(true);
      return;
    }

    const disp = await apiFetch("/dispatch", { method: "POST", body: {} });
    if (!disp.ok) {
      const code = disp.data?.error?.code || disp.status;
      const detail = disp.data?.error?.detail || "dispatch failed";
      showBanner("wms-feedback", "warn", `Order ${order.order_id} ${replayLabel}, but dispatch returned ${disp.status} ${code}: ${detail}`);
      await pollOnce(true);
      return;
    }

    const updated = (disp.data.orders || []).find((o) => o.order_id === order.order_id) || order;
    const kind = updated.state === "REJECTED" ? "err" : updated.state === "PENDING" ? "warn" : "ok";
    const extra =
      updated.state === "IN_PROGRESS"
        ? `dispatched to ${updated.robot_id}`
        : updated.rejection_reason
        ? `${updated.rejection_reason}: ${updated.rejection_detail}`
        : updated.queue_detail || updated.state;
    showBanner("wms-feedback", kind, `${replayLabel} → ${updated.order_id}: ${updated.state} (${extra})`);

    if (!res.data.idempotent_replay) {
      $("idempotency-input").value = newIdempotencyKey();
      $("order-id-input").value = "";
    }
    await pollOnce(true);
  }

  async function dispatchPending() {
    hideBanner("wms-feedback");
    const disp = await apiFetch("/dispatch", { method: "POST", body: {} });
    if (!disp.ok) {
      showBanner("wms-feedback", "err", `${disp.status} ${disp.data?.error?.code || ""}: ${disp.data?.error?.detail || "dispatch failed"}`);
      return;
    }
    const started = (disp.data.started || []).length;
    showBanner("wms-feedback", "ok", `Dispatch pass completed: ${started} order(s) started, ${disp.data.pending} pending.`);
    await pollOnce(true);
  }

  async function sendSimControl(body) {
    const res = await apiFetch("/sim/control", { method: "POST", body });
    if (!res.ok) {
      showBanner("wms-feedback", "err", `Sim control ${res.status}: ${res.data?.error?.detail || "error"}`);
      return;
    }
    await pollOnce(true);
  }

  // ---- Auth Modal ---------------------------------------------------
  function openAuthModal() {
    $("token-input").value = state.token;
    hideBanner("auth-feedback");
    renderPresets();
    $("auth-modal").hidden = false;
    $("token-input").focus();
  }

  function closeAuthModal() {
    $("auth-modal").hidden = true;
  }

  function renderPresets() {
    const wrap = $("preset-chips");
    wrap.innerHTML = state.presets
      .map(
        (p, idx) =>
          `<span class="preset-chip" data-preset-idx="${idx}"><span>${escapeHtml(p.label)}</span><button type="button" class="btn-icon" style="font-size:12px;" data-del-preset="${idx}" aria-label="Remove slot">×</button></span>`
      )
      .join("");
  }

  // ---- Polling Timer ------------------------------------------------
  function resetPollingTimer() {
    if (state.pollTimer) {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
    if (state.pollMs > 0) {
      state.pollTimer = setInterval(() => pollOnce(false), state.pollMs);
    }
  }

  // ---- Map Pan & Zoom -----------------------------------------------
  function wireMapPanZoom() {
    const vp = $("map-viewport");
    let dragging = false;
    let startClient = { x: 0, y: 0 };
    let startVB = null;

    vp.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      const factor = ev.deltaY > 0 ? 1.12 : 0.89;
      const rect = vp.getBoundingClientRect();
      const rx = (ev.clientX - rect.left) / rect.width;
      const ry = (ev.clientY - rect.top) / rect.height;
      const newW = Math.min(45, Math.max(4, state.viewBox.w * factor));
      const newH = Math.min(35, Math.max(3, state.viewBox.h * factor));
      state.viewBox.x += (state.viewBox.w - newW) * rx;
      state.viewBox.y += (state.viewBox.h - newH) * ry;
      state.viewBox.w = newW;
      state.viewBox.h = newH;
      applyViewBox();
    }, { passive: false });

    vp.addEventListener("mousedown", (ev) => {
      if (ev.target.closest(".svg-node-interactive") || ev.target.closest(".map-popover")) return;
      dragging = true;
      vp.classList.add("dragging");
      startClient = { x: ev.clientX, y: ev.clientY };
      startVB = { ...state.viewBox };
    });

    window.addEventListener("mousemove", (ev) => {
      if (!dragging || !startVB) return;
      const rect = vp.getBoundingClientRect();
      const dx = ((ev.clientX - startClient.x) / rect.width) * startVB.w;
      const dy = ((ev.clientY - startClient.y) / rect.height) * startVB.h;
      state.viewBox.x = startVB.x - dx;
      state.viewBox.y = startVB.y - dy;
      applyViewBox();
    });

    window.addEventListener("mouseup", () => {
      dragging = false;
      vp.classList.remove("dragging");
    });
  }

  // ---- Event Wiring -------------------------------------------------
  function init() {
    $("idempotency-input").value = newIdempotencyKey();

    // Tabs
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tab = btn.dataset.tab;
        state.activeTab = tab;
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
        if (tab === "operator") fetchAuditLog();
        if (tab === "analytics") renderAnalyticsPanel();
        if (tab === "health") renderHealthPanel();
        if (tab === "charging") renderChargingPanel();
        if (tab === "intelligence") fetchPredictiveIntelligence();
      });
    });

    // Bottleneck chart kind toggle & click-to-highlight node
    document.querySelectorAll("[data-bn-kind]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.bottleneckKind = btn.dataset.bnKind;
        document.querySelectorAll("[data-bn-kind]").forEach((b) => b.classList.toggle("active", b === btn));
        renderAnalyticsPanel();
      });
    });
    const bnContainer = $("chart-bottlenecks");
    if (bnContainer) {
      bnContainer.addEventListener("click", (ev) => {
        const row = ev.target.closest("[data-bn-node]");
        if (row) selectNode(row.dataset.bnNode);
      });
    }

    document.querySelectorAll(".subtab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const sub = btn.dataset.subtab;
        state.activeSubtab = sub;
        document.querySelectorAll(".subtab-btn").forEach((b) => b.classList.toggle("active", b === btn));
        document.querySelectorAll(".subtab-pane").forEach((p) => p.classList.toggle("active", p.id === `subtab-${sub}`));
        if (sub === "audit") fetchAuditLog();
      });
    });

    // WMS Form
    $("wms-order-form").addEventListener("submit", (ev) => {
      ev.preventDefault();
      submitOrder(true);
    });
    $("submit-only-btn").addEventListener("click", () => submitOrder(false));
    $("dispatch-all-btn").addEventListener("click", dispatchPending);
    $("regen-idem-btn").addEventListener("click", () => {
      $("idempotency-input").value = newIdempotencyKey();
    });
    $("swap-nodes-btn").addEventListener("click", () => {
      const p = $("pickup-select").value;
      $("pickup-select").value = $("dropoff-select").value;
      $("dropoff-select").value = p;
    });

    // Order state filter
    $("order-state-filters").addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-state]");
      if (!btn) return;
      state.orderFilter = btn.dataset.state;
      $("order-state-filters").querySelectorAll(".pill").forEach((p) => p.classList.toggle("active", p === btn));
      renderOrders();
    });

    // Delegated Order Outcome & Verification Actions
    document.addEventListener("click", async (ev) => {
      const outBtn = ev.target.closest("[data-order-outcome]");
      if (outBtn) {
        const oid = outBtn.dataset.orderOutcome;
        const raw = outBtn.dataset.confirmed;
        const confirmed = raw === "true" ? true : raw === "false" ? false : null;
        const res = await apiFetch(`/orders/${encodeURIComponent(oid)}/outcome`, {
          method: "POST",
          body: { confirmed },
        });
        const target = state.activeTab === "operator" ? "operator-feedback" : "wms-feedback";
        if (!res.ok) showBanner(target, "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        else showBanner(target, "ok", `Outcome updated for ${oid}: ${res.data.state}`);
        await pollOnce(true);
        return;
      }

      const verBtn = ev.target.closest("[data-order-verify]");
      if (verBtn) {
        const oid = verBtn.dataset.orderVerify;
        const confirmed = verBtn.dataset.confirmed === "true";
        const res = await apiFetch(`/orders/${encodeURIComponent(oid)}/verification`, {
          method: "POST",
          body: { confirmed },
        });
        const target = state.activeTab === "operator" ? "operator-feedback" : "wms-feedback";
        if (!res.ok) showBanner(target, "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        else showBanner(target, "ok", `Verification resolved for ${oid} → ${res.data.state}`);
        await pollOnce(true);
        return;
      }

      const cancelBtn = ev.target.closest("[data-order-cancel]");
      if (cancelBtn) {
        const oid = cancelBtn.dataset.orderCancel;
        const res = await apiFetch(`/orders/${encodeURIComponent(oid)}/cancel`, {
          method: "POST",
          body: {},
        });
        const target = state.activeTab === "operator" ? "operator-feedback" : "wms-feedback";
        if (!res.ok) showBanner(target, "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        else showBanner(target, "ok", `Order ${oid} cancelled.`);
        await pollOnce(true);
        return;
      }

      const gwBtn = ev.target.closest("[data-gw]");
      if (gwBtn) {
        const action = gwBtn.dataset.gw;
        const rid = gwBtn.dataset.robot;
        let res;
        if (action === "advance") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/position`, {
            method: "POST",
            body: { node: gwBtn.dataset.node },
          });
        } else if (action === "complete") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/completed`, {
            method: "POST",
            body: {},
          });
        } else if (action === "connectivity") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/connectivity`, {
            method: "POST",
            body: { online: gwBtn.dataset.online === "true" },
          });
        } else if (action === "pause") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/pause`, {
            method: "POST",
            body: {},
          });
        } else if (action === "resume") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/resume`, {
            method: "POST",
            body: {},
          });
        } else if (action === "telemetry") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/telemetry`, {
            method: "POST",
            body: { battery: parseFloat(gwBtn.dataset.battery) },
          });
        } else if (action === "fail") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/unavailable`, {
            method: "POST",
            body: { reason_code: "NAV_FAILURE", detail: "injected from control room" },
          });
        } else if (action === "recover") {
          res = await apiFetch(`/robots/${encodeURIComponent(rid)}/recover`, {
            method: "POST",
            body: {
              health_ok: true,
              comms_ok: true,
              position_confirmed: Boolean(gwBtn.dataset.node),
              node: gwBtn.dataset.node || undefined,
            },
          });
        }
        if (res && !res.ok) {
          const target = state.activeTab === "operator" ? "operator-feedback" : "wms-feedback";
          showBanner(target, "err", `Gateway callback ${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        }
        await pollOnce(true);
      }
    });

    const resolveDeadlocksBtn = $("resolve-deadlocks-btn");
    if (resolveDeadlocksBtn) {
      resolveDeadlocksBtn.addEventListener("click", async () => {
        const res = await apiFetch("/traffic/resolve", { method: "POST", body: {} });
        if (!res.ok) {
          showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        } else {
          showBanner("operator-feedback", "ok", `Traffic recovery: ${res.data.actions?.length ?? 0} action(s) taken.`);
        }
        await pollOnce(true);
      });
    }

    document.addEventListener("click", async (ev) => {
      const sBtn = ev.target.closest("[data-station-action]");
      if (sBtn) {
        const res = await apiFetch("/charging/stations", {
          method: "POST",
          body: { action: sBtn.dataset.stationAction, station_id: sBtn.dataset.station, reason: "operator control room" },
        });
        if (!res.ok) showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        await pollOnce(true);
        return;
      }
      const mBtn = ev.target.closest("[data-maint-action]");
      if (!mBtn) return;
      const action = mBtn.dataset.maintAction;
      const rid = mBtn.dataset.robot;
      const res = await apiFetch("/health/maintenance", {
        method: "POST",
        body: { robot_id: rid, action, task_type: "predictive_inspection", note: "triggered from Fleet Health tab" },
      });
      if (!res.ok) {
        showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
      }
      await pollOnce(true);
    });

    const chSchedBtn = $("charging-schedule-btn");
    if (chSchedBtn) {
      chSchedBtn.addEventListener("click", async () => {
        const res = await apiFetch("/charging/schedule", { method: "POST", body: {} });
        if (!res.ok) showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        await pollOnce(true);
      });
    }

    const reconcileBtn = $("reconcile-reassignments-btn");
    if (reconcileBtn) {
      reconcileBtn.addEventListener("click", async () => {
        const res = await apiFetch("/reassignment/reconcile", { method: "POST", body: {} });
        if (!res.ok) {
          showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
        } else {
          showBanner(
            "operator-feedback",
            "ok",
            `Reconciled: ${res.data.detections?.length ?? 0} detection(s), ${res.data.reassigned?.length ?? 0} reassignment(s).`
          );
        }
        await pollOnce(true);
      });
    }

    // Clear Hold form submit
    document.addEventListener("submit", async (ev) => {
      const form = ev.target.closest("[data-clear-hold]");
      if (!form) return;
      ev.preventDefault();
      const rid = form.dataset.clearHold;
      const node = form.elements.node.value;
      const force = form.elements.force.checked;
      const res = await apiFetch(`/robots/${encodeURIComponent(rid)}/hold/clear`, {
        method: "POST",
        body: { node, force },
      });
      if (!res.ok) {
        showBanner("operator-feedback", "err", `${res.status} ${res.data?.error?.code}: ${res.data?.error?.detail}`);
      } else {
        showBanner("operator-feedback", "ok", `Hold cleared for ${rid} at ${res.data.at_node}. Robot returned to service.`);
      }
      await pollOnce(true);
    });

    // Map Toggles, Multi-Stop Graph Builder & Popover
    const pickBtn = $("map-pick-mode-btn");
    if (pickBtn) {
      pickBtn.addEventListener("click", () => {
        state.pickMode = !state.pickMode;
        pickBtn.classList.toggle("active", state.pickMode);
        pickBtn.textContent = state.pickMode ? "Picking Stops (Done)" : "Pick Stops on Map";
      });
    }
    const heatmapToggle = $("show-heatmap-toggle");
    if (heatmapToggle) {
      heatmapToggle.addEventListener("change", (ev) => {
        state.showHeatmap = ev.target.checked;
        renderDynamicMapLayers();
      });
    }
    const clearStopsBtn = $("clear-stops-btn");
    if (clearStopsBtn) clearStopsBtn.addEventListener("click", clearStops);
    const seedStopsBtn = $("add-pair-stop-btn");
    if (seedStopsBtn) {
      seedStopsBtn.addEventListener("click", () => {
        addStopNode($("pickup-select").value);
        addStopNode($("dropoff-select").value);
      });
    }
    const stopListEl = $("stop-sequence-list");
    if (stopListEl) {
      stopListEl.addEventListener("click", (ev) => {
        const rm = ev.target.closest("[data-stop-rm]");
        if (rm) removeStopAt(parseInt(rm.dataset.stopRm, 10));
      });
    }
    $("show-labels-toggle").addEventListener("change", (ev) => {
      state.showLabels = ev.target.checked;
      renderDynamicMapLayers();
    });
    $("show-zones-toggle").addEventListener("change", (ev) => {
      state.showZones = ev.target.checked;
      renderFacilityStaticLayers();
    });
    $("show-gateway-controls").addEventListener("change", (ev) => {
      state.showGatewayControls = ev.target.checked;
      renderRobotCards();
    });
    $("reset-view-btn").addEventListener("click", () => {
      state.viewBox = { ...state.baseViewBox };
      applyViewBox();
    });
    $("popover-close-btn").addEventListener("click", () => {
      $("node-popover").hidden = true;
      state.selectedNodeId = null;
      renderDynamicMapLayers();
    });
    $("popover-set-pickup").addEventListener("click", () => {
      if (state.selectedNodeId) $("pickup-select").value = state.selectedNodeId;
    });
    $("popover-set-dropoff").addEventListener("click", () => {
      if (state.selectedNodeId) $("dropoff-select").value = state.selectedNodeId;
    });
    const popAddStop = $("popover-add-stop");
    if (popAddStop) {
      popAddStop.addEventListener("click", () => {
        if (state.selectedNodeId) addStopNode(state.selectedNodeId);
      });
    }

    // Sim Controls
    $("sim-toggle-btn").addEventListener("click", () => {
      const running = state.live?.sim?.running;
      sendSimControl({ action: running ? "pause" : "resume" });
    });
    $("sim-step-btn").addEventListener("click", () => sendSimControl({ action: "step", steps: 1 }));
    $("sim-speed-select").addEventListener("change", (ev) => {
      sendSimControl({ action: "set_speed", speed: parseFloat(ev.target.value) });
    });
    $("sim-seed-btn").addEventListener("click", () => sendSimControl({ action: "seed_demo" }));

    // Polling controls
    $("poll-interval-select").addEventListener("change", (ev) => {
      state.pollMs = parseInt(ev.target.value, 10);
      resetPollingTimer();
      pollOnce(false);
    });
    $("refresh-now-btn").addEventListener("click", () => pollOnce(true));

    // Audit & Events Filters
    $("audit-status-filter").addEventListener("change", fetchAuditLog);
    $("audit-method-filter").addEventListener("change", fetchAuditLog);
    $("hide-audit-polls").addEventListener("change", renderAuditLog);
    $("refresh-audit-btn").addEventListener("click", fetchAuditLog);
    $("events-search-input").addEventListener("input", renderOperatorPanel);

    // Enterprise SLA & Incident Operations Controls
    wireEnterpriseOps();
    wirePredictiveIntelligence();

    // Auth Modal
    $("open-auth-btn").addEventListener("click", openAuthModal);
    $("banner-auth-btn").addEventListener("click", openAuthModal);
    $("close-auth-btn").addEventListener("click", closeAuthModal);
    $("clear-token-btn").addEventListener("click", async () => {
      state.token = "";
      sessionStorage.removeItem(STORAGE_TOKEN_KEY);
      $("token-input").value = "";
      await refreshWhoami();
      closeAuthModal();
      await pollOnce(true);
    });
    $("auth-form").addEventListener("submit", async (ev) => {
      ev.preventDefault();
      state.token = $("token-input").value.trim();
      if (state.token) sessionStorage.setItem(STORAGE_TOKEN_KEY, state.token);
      else sessionStorage.removeItem(STORAGE_TOKEN_KEY);

      const ok = await refreshWhoami();
      if (!ok) {
        showBanner("auth-feedback", "err", "401 Unauthorized: token rejected by API.");
        return;
      }
      closeAuthModal();
      state.facilityMap = null;
      await pollOnce(true);
    });
    $("save-preset-btn").addEventListener("click", () => {
      const label = $("preset-slot-label").value.trim();
      const token = $("token-input").value.trim();
      if (!label || !token) {
        showBanner("auth-feedback", "warn", "Enter both a token and a slot label to save.");
        return;
      }
      state.presets = [...state.presets.filter((p) => p.label !== label), { label, token }];
      savePresets();
      $("preset-slot-label").value = "";
      renderPresets();
    });
    $("preset-chips").addEventListener("click", (ev) => {
      const del = ev.target.closest("[data-del-preset]");
      if (del) {
        const idx = parseInt(del.dataset.delPreset, 10);
        state.presets.splice(idx, 1);
        savePresets();
        renderPresets();
        return;
      }
      const chip = ev.target.closest("[data-preset-idx]");
      if (chip) {
        const idx = parseInt(chip.dataset.presetIdx, 10);
        const preset = state.presets[idx];
        if (preset) $("token-input").value = preset.token;
      }
    });

    wireMapPanZoom();
    startAnimationLoop();
    pollOnce(true);
    resetPollingTimer();
  }

  let opsRequestId = 0;

  async function fetchEnterpriseOps() {
    state.lastOpsFetchAt = Date.now();
    const q = new URLSearchParams();
    const sev = $("ops-severity-filter")?.value || "";
    const cat = $("ops-category-filter")?.value || "";
    const rid = ($("ops-robot-filter")?.value || "").trim();
    const oid = ($("ops-order-filter")?.value || "").trim();
    const zone = ($("ops-zone-filter")?.value || "").trim();
    const fromT = ($("ops-from-t")?.value || "").trim();
    const toT = ($("ops-to-t")?.value || "").trim();
    if (sev) q.set("severity", sev);
    if (cat) q.set("category", cat);
    if (rid) q.set("robot_id", rid);
    if (oid) q.set("order_id", oid);
    if (zone) q.set("zone", zone);
    if (fromT) q.set("from_t", fromT);
    if (toT) q.set("to_t", toT);
    const qs = q.toString() ? `?${q.toString()}` : "";
    const requestId = ++opsRequestId;
    const level = sev === "MEDIUM" ? "WARNING" : sev;
    const supported = !level || ["INFO", "WARNING", "HIGH", "CRITICAL"].includes(level);
    const fetchOps = (path) =>
      apiFetch(path, { signal: AbortSignal.timeout(5000) });
    const results = await Promise.allSettled([
      fetchOps(`/v2/ops/overview${qs}`),
      fetchOps(`/v2/ops/incidents${qs}`),
      fetchOps(`/v2/ops/sla${zone || oid || fromT || toT ? qs : ""}`),
      supported ? fetchOps(`/v2/ops/notifications${level ? `?severity=${level}` : ""}`) : null,
    ]);
    if (requestId !== opsRequestId) return;

    const failed = [];
    function readResult(result, label) {
      if (result.status === "fulfilled" && result.value?.ok) return result.value.data;
      failed.push(label);
      return null;
    }

    state.opsOverview = readResult(results[0], "overview");
    state.opsIncidents = readResult(results[1], "incidents")?.incidents || [];
    state.opsSla = readResult(results[2], "SLA");
    state.opsNotifications = supported
      ? readResult(results[3], "notifications")?.notifications || []
      : [];
    renderEnterpriseOps();

    if (!supported) {
      $("ops-notifications-list").textContent = "Notifications do not support this severity.";
    }
    if (failed.length) {
      showBanner("ops-feedback", "err", `Could not load: ${failed.join(", ")}. Try Refresh.`);
    } else {
      hideBanner("ops-feedback");
    }
  }

  function renderEnterpriseOps() {
    const kpiGrid = $("ops-kpi-grid");
    const tbody = $("ops-incidents-tbody");
    const slaList = $("ops-sla-list");
    const ntfList = $("ops-notifications-list");
    if (!kpiGrid || !tbody || !slaList || !ntfList) return;

    const ov = state.opsOverview;
    if (!ov) {
      kpiGrid.innerHTML = `<div class="op-stat"><div class="op-stat-label">Ops Status</div><div class="op-stat-value">—</div></div>`;
    } else {
      const fmtVal = (v, suffix = "") => (v === null || v === undefined ? "—" : `${v}${suffix}`);
      const cards = [
        ["SLA Compliance", fmtVal(ov.sla?.compliance_pct, "%")],
        ["Breaches", fmtVal(ov.sla?.counts?.BREACHED)],
        ["At Risk", fmtVal(ov.sla?.counts?.AT_RISK)],
        ["Active Incidents", fmtVal(ov.incidents?.active_count)],
        ["Fleet Availability", fmtVal(ov.fleet?.availability_pct, "%")],
        ["Downtime", fmtVal(ov.fleet?.total_downtime_s, "s")],
        ["Recovery Rate", fmtVal(ov.recovery?.success_rate_pct, "%")],
        ["Throughput/hr", fmtVal(ov.throughput?.completed_per_hour)],
        ["Avg Task Time", fmtVal(ov.throughput?.avg_task_execution_s, "s")],
      ];
      kpiGrid.innerHTML = cards
        .map(([lbl, val]) => `<div class="op-stat"><div class="op-stat-label">${escapeHtml(lbl)}</div><div class="op-stat-value mono">${escapeHtml(val)}</div></div>`)
        .join("");
    }

    if (!state.opsIncidents.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="hint-text">No matching incidents.</td></tr>`;
    } else {
      tbody.innerHTML = state.opsIncidents
        .slice(0, 40)
        .map((inc) => {
          const target = [inc.robot_id, inc.order_id, inc.zone].filter(Boolean).join(" / ") || "—";
          const actions = inc.status === "RESOLVED"
            ? `<span class="hint-text">closed</span>`
            : `<button type="button" class="btn btn-xs btn-ghost" data-inc-action="acknowledge" data-inc-id="${escapeHtml(inc.incident_id)}">Ack</button> ` +
              `<button type="button" class="btn btn-xs btn-ghost" data-inc-action="resolve" data-inc-id="${escapeHtml(inc.incident_id)}">Resolve</button> ` +
              `<button type="button" class="btn btn-xs btn-ghost" data-inc-action="escalate" data-inc-id="${escapeHtml(inc.incident_id)}">Esc</button>`;
          return `<tr><td>${escapeHtml(inc.incident_id)}</td><td>${escapeHtml(inc.category)}</td><td>${escapeHtml(inc.severity)}</td><td>${escapeHtml(inc.status)}</td><td>${escapeHtml(target)}</td><td>${escapeHtml(inc.description)}</td><td>${actions}</td></tr>`;
        })
        .join("");
    }

    const hotspots = (ov?.congestion_hotspots?.nodes || []).slice(0, 3);
    const risky = ((state.opsSla && state.opsSla.records) || []).filter((r) => r.state === "AT_RISK" || r.state === "BREACHED").slice(0, 5);
    const slaCards = risky.map((r) => `<div class="fault-card"><strong class="mono">${escapeHtml(r.order_id)}</strong> (${escapeHtml(r.priority)}) — ${escapeHtml(r.state)} · risk ${escapeHtml(r.risk_score)}</div>`);
    const hotCards = hotspots.map((h) => `<div class="fault-card">Bottleneck node <strong class="mono">${escapeHtml(h.id)}</strong>: ${escapeHtml(h.wait_events)} waits</div>`);
    slaList.innerHTML = [...slaCards, ...hotCards].join("") || `<div class="hint-text">No at-risk SLA tasks or congestion hotspots.</div>`;

    ntfList.innerHTML = state.opsNotifications
      .slice(0, 8)
      .map((n) => {
        const ackBtn = n.acknowledged
          ? `<span class="hint-text">acked</span>`
          : `<button type="button" class="btn btn-xs btn-ghost" data-ntf-ack="${escapeHtml(n.notification_id)}">Ack</button>`;
        return `<div class="fault-card">[${escapeHtml(n.severity)}] ${escapeHtml(n.title)} — ${escapeHtml(n.message)} ${ackBtn}</div>`;
      })
      .join("") || `<div class="hint-text">No notifications.</div>`;
  }

  function wireEnterpriseOps() {
    const ids = ["ops-severity-filter", "ops-category-filter", "ops-robot-filter", "ops-order-filter", "ops-zone-filter", "ops-from-t", "ops-to-t"];
    ids.forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener("change", fetchEnterpriseOps);
    });
    const refreshBtn = $("ops-refresh-btn");
    if (refreshBtn) refreshBtn.addEventListener("click", fetchEnterpriseOps);
    const evalBtn = $("ops-evaluate-btn");
    if (evalBtn) {
      evalBtn.addEventListener("click", async () => {
        const res = await apiFetch("/v2/ops/incidents/evaluate", { method: "POST", body: {} });
        if (res.ok) {
          showBanner("operator-feedback", "ok", `Detected ${res.data.detection.created.length} new incident(s), ${res.data.recovery.actions.length} recovery action(s).`);
          await fetchEnterpriseOps();
        } else {
          showBanner("operator-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
        }
      });
    }
    const panel = $("enterprise-ops-panel");
    if (panel) {
      panel.addEventListener("click", async (ev) => {
        const incBtn = ev.target.closest("[data-inc-action]");
        if (incBtn) {
          const iid = incBtn.dataset.incId;
          const action = incBtn.dataset.incAction;
          const res = await apiFetch(`/v2/ops/incidents/${encodeURIComponent(iid)}/action`, {
            method: "POST",
            body: { action },
          });
          if (res.ok) await fetchEnterpriseOps();
          else showBanner("operator-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
          return;
        }
        const ntfBtn = ev.target.closest("[data-ntf-ack]");
        if (ntfBtn) {
          const nid = ntfBtn.dataset.ntfAck;
          const res = await apiFetch(`/v2/ops/notifications/${encodeURIComponent(nid)}/ack`, {
            method: "POST",
            body: {},
          });
          if (res.ok) await fetchEnterpriseOps();
          else showBanner("operator-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
        }
      });
    }
  }

  function predQueryParams() {
    const params = new URLSearchParams();
    const wid = ($("pred-warehouse-filter")?.value || "").trim();
    const horizon = $("pred-horizon-filter")?.value || "daily";
    const category = $("pred-category-filter")?.value || "";
    const severity = $("pred-severity-filter")?.value || "";
    const robot = ($("pred-robot-filter")?.value || "").trim();
    const fromT = ($("pred-from-t")?.value || "").trim();
    const toT = ($("pred-to-t")?.value || "").trim();
    if (wid) params.set("warehouse_id", wid);
    if (horizon) params.set("horizon", horizon);
    if (category) params.set("category", category);
    if (severity) params.set("severity", severity);
    if (robot) params.set("robot_id", robot);
    if (fromT) params.set("from_t", fromT);
    if (toT) params.set("to_t", toT);
    return { params, wid, horizon };
  }

  async function fetchPredictiveIntelligence() {
    state.lastPredFetchAt = Date.now();
    const { params, horizon } = predQueryParams();
    const [ovRes, whRes] = await Promise.all([
      apiFetch(`/v2/predictive/overview?${params.toString()}`),
      apiFetch(`/v2/predictive/warehouses/compare?horizon=${encodeURIComponent(horizon)}`),
    ]);
    if (ovRes.ok) state.predOverview = ovRes.data;
    else showBanner("pred-feedback", "err", ovRes.data?.error?.detail || `HTTP ${ovRes.status}`);
    if (whRes.ok) state.predWarehouses = whRes.data;
    renderPredictiveIntelligence();
  }

  function renderForecastSvg(fc) {
    const pts = fc?.points || [];
    if (!pts.length) return `<div class="hint-text">No forecast points available.</div>`;
    const w = 420;
    const h = 120;
    const pad = 20;
    const maxVal = Math.max(1, ...pts.map((p) => Number(p.upper || p.predicted || 0)));
    const stepW = (w - pad * 2) / pts.length;
    const bars = pts
      .map((p, i) => {
        const x = pad + i * stepW + 2;
        const bw = Math.max(4, stepW - 4);
        const yPred = h - pad - ((Number(p.predicted || 0) / maxVal) * (h - pad * 2));
        const yUp = h - pad - ((Number(p.upper || 0) / maxVal) * (h - pad * 2));
        const yLo = h - pad - ((Number(p.lower || 0) / maxVal) * (h - pad * 2));
        const bh = Math.max(1, h - pad - yPred);
        return (
          `<rect x="${x.toFixed(1)}" y="${yUp.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1, yLo - yUp).toFixed(1)}" fill="#38bdf8" fill-opacity="0.22"></rect>` +
          `<rect x="${x.toFixed(1)}" y="${yPred.toFixed(1)}" width="${bw.toFixed(1)}" height="${bh.toFixed(1)}" fill="#38bdf8"></rect>`
        );
      })
      .join("");
    return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" role="img" aria-label="Task volume forecast">${bars}</svg>`;
  }

  function renderPredictiveIntelligence() {
    const ov = state.predOverview;
    if (!ov) return;
    const tv = ov.forecasts?.task_volume || {};
    const cap = ov.capacity || {};
    const peak = tv.summary?.peak_period;
    $("pred-kpi-grid").innerHTML = [
      ["Forecast Tasks", tv.summary?.total_expected ?? "—"],
      ["Peak Bucket", peak ? `${peak.predicted} (step ${peak.step})` : "—"],
      ["Robots Req / Avail", `${cap.required_robots_peak ?? "—"} / ${cap.available_robots ?? "—"}`],
      ["SLA At-Risk", ov.sla_at_risk_count ?? 0],
      ["Anomalies", (ov.anomalies || []).length],
      ["Open Recs", (ov.recommendations || []).length],
    ]
      .map(([k, v]) => `<div class="kpi-card"><div class="kpi-label">${escapeHtml(k)}</div><div class="kpi-value">${escapeHtml(v)}</div></div>`)
      .join("");

    $("pred-model-meta").textContent = `${tv.model || "—"} (${tv.model_version || "—"}) conf=${tv.confidence_score ?? "—"}`;
    $("pred-forecast-chart").innerHTML = renderForecastSvg(tv);
    const exp = tv.explainability || {};
    $("pred-explain-box").textContent = `${exp.why || ""} ${(exp.limitations || []).join(" ")}`.trim();

    const capFindings = (cap.findings || [])
      .map((f) => `<div class="fault-card">[${escapeHtml(f.severity)}] ${escapeHtml(f.message)}</div>`)
      .join("");
    $("pred-capacity-panel").innerHTML = capFindings || `<div class="hint-text">No capacity findings.</div>`;

    $("pred-bottlenecks-panel").innerHTML = (ov.bottlenecks || [])
      .map((b) => `<div class="fault-card">[${escapeHtml(b.severity)} ${escapeHtml(b.risk_score)}] ${escapeHtml(b.type)} (${escapeHtml(b.target)}) — ${escapeHtml(b.summary)} Action: ${escapeHtml(b.recommended_mitigation)}</div>`)
      .join("") || `<div class="hint-text">No predictive bottlenecks above threshold.</div>`;

    $("pred-anomalies-panel").innerHTML = (ov.anomalies || [])
      .map((a) => `<div class="fault-card">[${escapeHtml(a.severity)}] ${escapeHtml(a.metric)}: ${escapeHtml(a.explanation)}</div>`)
      .join("") || `<div class="hint-text">No anomalies recorded.</div>`;

    $("pred-recommendations-panel").innerHTML = (ov.recommendations || [])
      .map((r) => {
        const nextMap = {
          GENERATED: ["REVIEWED", "ACCEPTED", "REJECTED"],
          REVIEWED: ["ACCEPTED", "REJECTED"],
          ACCEPTED: ["APPLIED", "COMPLETED", "REJECTED"],
          APPLIED: ["COMPLETED"],
        };
        const btns = (nextMap[r.status] || [])
          .map((st) => `<button type="button" class="btn btn-xs btn-ghost" data-rec-id="${escapeHtml(r.recommendation_id)}" data-rec-status="${escapeHtml(st)}">${escapeHtml(st)}</button>`)
          .join(" ");
        return `<div class="fault-card"><div><strong>[${escapeHtml(r.priority)} | ${escapeHtml(r.status)}] ${escapeHtml(r.title)}</strong> (${escapeHtml(r.category)}, conf=${escapeHtml(r.confidence_score)})</div><div>${escapeHtml(r.explanation)}</div><div class="hint-text">Impact: ${escapeHtml(r.expected_impact)}</div><div>${btns}</div></div>`;
      })
      .join("") || `<div class="hint-text">No recommendations generated yet.</div>`;

    $("pred-evaluations-panel").innerHTML = (ov.evaluations || [])
      .map((e) => {
        const m = e.metrics || {};
        return `<div class="fault-card">${escapeHtml(e.metric)} [${escapeHtml(e.horizon)}] ${escapeHtml(e.model)} — MAE=${escapeHtml(m.mae ?? "n/a")} RMSE=${escapeHtml(m.rmse ?? "n/a")} sMAPE=${escapeHtml(m.smape_pct ?? "n/a")}% MAPE=${escapeHtml(m.mape_pct ?? "omitted")}</div>`;
      })
      .join("") || `<div class="hint-text">No evaluations recorded yet.</div>`;

    const wh = state.predWarehouses;
    if (wh && Array.isArray(wh.warehouses)) {
      const rows = wh.warehouses
        .map((w) => `<div class="fault-card"><strong>${escapeHtml(w.warehouse_id)}</strong>: tasks=${escapeHtml(w.forecast_tasks_total)} inv=${escapeHtml(w.forecast_inventory_demand)} req/avail=${escapeHtml(w.required_robots_peak)}/${escapeHtml(w.available_robots)} util=${escapeHtml(w.fleet_utilization_pct)}%</div>`)
        .join("");
      const notes = (wh.cross_warehouse_recommendations || []).map((n) => `<div class="hint-text">${escapeHtml(n)}</div>`).join("");
      $("pred-warehouses-panel").innerHTML = rows + notes;
    } else {
      $("pred-warehouses-panel").innerHTML = `<div class="hint-text">No multi-warehouse data available.</div>`;
    }
  }

  function wirePredictiveIntelligence() {
    ["pred-warehouse-filter", "pred-horizon-filter", "pred-category-filter", "pred-severity-filter", "pred-robot-filter", "pred-from-t", "pred-to-t"].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener("change", fetchPredictiveIntelligence);
    });
    const refreshBtn = $("pred-refresh-btn");
    if (refreshBtn) refreshBtn.addEventListener("click", fetchPredictiveIntelligence);
    const runFcBtn = $("pred-run-forecast-btn");
    if (runFcBtn) {
      runFcBtn.addEventListener("click", async () => {
        const { wid, horizon } = predQueryParams();
        const res = await apiFetch("/v2/predictive/forecasts/run", { method: "POST", body: { warehouse_id: wid || undefined, horizon } });
        if (res.ok) {
          showBanner("pred-feedback", "ok", `Generated ${res.data.count} forecast(s) (${horizon}).`);
          await fetchPredictiveIntelligence();
        } else showBanner("pred-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
      });
    }
    const anomBtn = $("pred-detect-anom-btn");
    if (anomBtn) {
      anomBtn.addEventListener("click", async () => {
        const { wid } = predQueryParams();
        const res = await apiFetch("/v2/predictive/anomalies/detect", { method: "POST", body: { warehouse_id: wid || undefined } });
        if (res.ok) {
          showBanner("pred-feedback", "ok", `Detected ${res.data.count} new anomaly alert(s).`);
          await fetchPredictiveIntelligence();
        } else showBanner("pred-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
      });
    }
    const genBtn = $("pred-gen-recs-btn");
    if (genBtn) {
      genBtn.addEventListener("click", async () => {
        const { wid, horizon } = predQueryParams();
        const res = await apiFetch("/v2/predictive/recommendations/generate", { method: "POST", body: { warehouse_id: wid || undefined, horizon } });
        if (res.ok) {
          showBanner("pred-feedback", "ok", `Generated ${res.data.count} recommendation(s).`);
          await fetchPredictiveIntelligence();
        } else showBanner("pred-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
      });
    }
    const recPanel = $("pred-recommendations-panel");
    if (recPanel) {
      recPanel.addEventListener("click", async (ev) => {
        const btn = ev.target.closest("[data-rec-id]");
        if (!btn) return;
        const { wid } = predQueryParams();
        const res = await apiFetch(`/v2/predictive/recommendations/${encodeURIComponent(btn.dataset.recId)}/transition`, {
          method: "POST",
          body: { warehouse_id: wid || undefined, status: btn.dataset.recStatus },
        });
        if (res.ok) await fetchPredictiveIntelligence();
        else showBanner("pred-feedback", "err", res.data?.error?.detail || `HTTP ${res.status}`);
      });
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
