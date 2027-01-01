import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { useTwinStore } from '../store';
import { STATUS_COLORS, type FacilityMap, type RobotSnapshot } from '../types';

interface ProjectedLabel {
  id: string;
  x: number;
  y: number;
  status: string;
  battery: number;
  selected: boolean;
  visible: boolean;
  carried: string;
}

// Map facility XY -> Three.js XZ (Y is up)
const to3D = (x: number, y: number, h = 0): [number, number, number] => [x, h, -y];

function createTextSprite(text: string, color = '#38bdf8', bg = 'rgba(5,8,13,0.78)'): THREE.Sprite {
  const canvas = document.createElement('canvas');
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(6, 8, 244, 48, 10);
  ctx.fill();
  ctx.strokeStyle = color;
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.font = 'bold 26px Inter, sans-serif';
  ctx.fillStyle = color;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 128, 33);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false });
  const sprite = new THREE.Sprite(mat);
  sprite.scale.set(2.4, 0.6, 1);
  return sprite;
}

function buildRobotMesh(robotId: string): THREE.Group {
  const g = new THREE.Group();
  g.userData = { robotId };

  // Undercarriage shadow pad
  const bodyMat = new THREE.MeshStandardMaterial({
    color: 0x16202e,
    metalness: 0.65,
    roughness: 0.35,
  });
  const chassis = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.24, 0.68), bodyMat);
  chassis.position.y = 0.2;
  chassis.castShadow = true;
  chassis.receiveShadow = true;
  g.add(chassis);

  // Top deck bevel
  const deckMat = new THREE.MeshStandardMaterial({
    color: 0x223247,
    metalness: 0.5,
    roughness: 0.4,
  });
  const deck = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.08, 0.58), deckMat);
  deck.position.y = 0.35;
  deck.castShadow = true;
  g.add(deck);

  // Status LED perimeter strip
  const ledMat = new THREE.MeshStandardMaterial({
    color: 0x00d8ff,
    emissive: 0x00d8ff,
    emissiveIntensity: 1.5,
    roughness: 0.2,
  });
  const led = new THREE.Mesh(new THREE.BoxGeometry(0.98, 0.045, 0.71), ledMat);
  led.position.y = 0.26;
  led.name = 'ledStrip';
  g.add(led);

  // Front direction visor
  const visor = new THREE.Mesh(
    new THREE.BoxGeometry(0.06, 0.08, 0.42),
    new THREE.MeshStandardMaterial({
      color: 0xe0f2fe,
      emissive: 0x38bdf8,
      emissiveIntensity: 1.8,
    })
  );
  visor.position.set(0.47, 0.29, 0);
  g.add(visor);

  // 4 Drive wheels
  const wheelGeo = new THREE.CylinderGeometry(0.11, 0.11, 0.09, 14);
  wheelGeo.rotateX(Math.PI / 2);
  const wheelMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.85, metalness: 0.1 });
  const wheelOffsets: [number, number][] = [
    [0.28, 0.36],
    [0.28, -0.36],
    [-0.28, 0.36],
    [-0.28, -0.36],
  ];
  for (const [wx, wz] of wheelOffsets) {
    const w = new THREE.Mesh(wheelGeo, wheelMat);
    w.position.set(wx, 0.11, wz);
    w.castShadow = true;
    g.add(w);
  }

  // LiDAR dome
  const lidar = new THREE.Mesh(
    new THREE.CylinderGeometry(0.09, 0.11, 0.11, 16),
    new THREE.MeshStandardMaterial({
      color: 0x0ea5e9,
      emissive: 0x0284c7,
      emissiveIntensity: 0.9,
      metalness: 0.8,
      roughness: 0.15,
    })
  );
  lidar.position.set(0.26, 0.44, 0);
  g.add(lidar);

  // Payload box (shown when transporting/delivering)
  const cargoMat = new THREE.MeshStandardMaterial({
    color: 0xd99b52,
    roughness: 0.72,
    metalness: 0.05,
  });
  const cargo = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.38, 0.46), cargoMat);
  cargo.position.set(-0.08, 0.58, 0);
  cargo.castShadow = true;
  cargo.visible = false;
  cargo.name = 'cargoBox';
  const tape = new THREE.Mesh(
    new THREE.BoxGeometry(0.55, 0.05, 0.12),
    new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.4 })
  );
  tape.position.set(0, 0.18, 0);
  cargo.add(tape);
  g.add(cargo);

  // Selection / LiDAR ring on floor
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.62, 0.72, 32),
    new THREE.MeshBasicMaterial({
      color: 0x00d8ff,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.22,
    })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.02;
  ring.name = 'selectRing';
  g.add(ring);

  return g;
}

function buildRackBay(x: number, z: number, width = 3.2, depth = 1.1): THREE.Group {
  const g = new THREE.Group();
  g.position.set(x, 0, z);

  const steelMat = new THREE.MeshStandardMaterial({ color: 0x263549, metalness: 0.72, roughness: 0.35 });
  const beamMat = new THREE.MeshStandardMaterial({ color: 0x0ea5e9, metalness: 0.45, roughness: 0.45 });
  const boxColors = [0xb47c44, 0x8d6338, 0x3b82f6, 0x475569, 0x0284c7, 0xd97706];
  const height = 2.8;

  // 4 uprights
  for (const sx of [-width / 2, width / 2]) {
    for (const sz of [-depth / 2, depth / 2]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.09, height, 0.09), steelMat);
      post.position.set(sx, height / 2, sz);
      post.castShadow = true;
      post.receiveShadow = true;
      g.add(post);
    }
  }

  // 3 shelves + pallets + boxes
  const levels = [0.22, 1.12, 2.02];
  levels.forEach((ly, li) => {
    const shelf = new THREE.Mesh(new THREE.BoxGeometry(width + 0.06, 0.07, depth + 0.06), beamMat);
    shelf.position.y = ly;
    shelf.castShadow = true;
    shelf.receiveShadow = true;
    g.add(shelf);

    // Pallet + inventory cartons
    for (let slot = 0; slot < 2; slot++) {
      const px = -width / 4 + slot * (width / 2);
      const pallet = new THREE.Mesh(
        new THREE.BoxGeometry(1.15, 0.08, 0.9),
        new THREE.MeshStandardMaterial({ color: 0x6b4c2f, roughness: 0.9 })
      );
      pallet.position.set(px, ly + 0.08, 0);
      g.add(pallet);

      const seed = Math.abs(Math.floor(x * 7 + z * 13 + li * 3 + slot * 5));
      if (seed % 5 !== 0) {
        const bh = 0.42 + (seed % 3) * 0.1;
        const box = new THREE.Mesh(
          new THREE.BoxGeometry(0.95, bh, 0.72),
          new THREE.MeshStandardMaterial({
            color: boxColors[seed % boxColors.length],
            roughness: 0.65,
            metalness: 0.1,
          })
        );
        box.position.set(px, ly + 0.12 + bh / 2, 0);
        box.castShadow = true;
        box.receiveShadow = true;
        g.add(box);
      }
    }
  });

  return g;
}

function buildFacilityGroup(facility: FacilityMap): THREE.Group {
  const root = new THREE.Group();

  // Floor dimensions derived from node bounds
  const xs = facility.nodes.map((n) => n.pose.x);
  const ys = facility.nodes.map((n) => n.pose.y);
  const minX = Math.min(...xs) - 3.5;
  const maxX = Math.max(...xs) + 3.5;
  const minY = Math.min(...ys) - 3.2;
  const maxY = Math.max(...ys) + 3.2;
  const w = maxX - minX;
  const d = maxY - minY;
  const cx = (minX + maxX) / 2;
  const cz = -(minY + maxY) / 2;

  // Main industrial concrete floor
  const floor = new THREE.Mesh(
    new THREE.PlaneGeometry(w, d),
    new THREE.MeshStandardMaterial({
      color: 0x0b121c,
      roughness: 0.88,
      metalness: 0.12,
    })
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(cx, 0, cz);
  floor.receiveShadow = true;
  root.add(floor);

  // Subtle architectural grid
  const grid = new THREE.GridHelper(Math.max(w, d) + 2, Math.round(Math.max(w, d) + 2), 0x16314c, 0x0f1f33);
  grid.position.set(cx, 0.006, cz);
  root.add(grid);

  // Perimeter low industrial walls (back/sides translucent dark glass aesthetic)
  const wallMat = new THREE.MeshStandardMaterial({
    color: 0x0e1726,
    roughness: 0.65,
    metalness: 0.45,
    transparent: true,
    opacity: 0.55,
  });
  const wallBack = new THREE.Mesh(new THREE.BoxGeometry(w, 3.2, 0.2), wallMat);
  wallBack.position.set(cx, 1.6, cz - d / 2);
  root.add(wallBack);
  const wallLeft = new THREE.Mesh(new THREE.BoxGeometry(0.2, 3.2, d), wallMat);
  wallLeft.position.set(cx - w / 2, 1.6, cz);
  root.add(wallLeft);
  const wallRight = new THREE.Mesh(new THREE.BoxGeometry(0.2, 3.2, d), wallMat);
  wallRight.position.set(cx + w / 2, 1.6, cz);
  root.add(wallRight);

  // Painted floor lane edges
  const nodeMap = new Map(facility.nodes.map((n) => [n.id, n]));
  const laneMat = new THREE.MeshBasicMaterial({ color: 0x1e3a5f });
  for (const edge of facility.edges) {
    const a = nodeMap.get(edge.start_node);
    const b = nodeMap.get(edge.end_node);
    if (!a || !b) continue;
    const dx = b.pose.x - a.pose.x;
    const dy = b.pose.y - a.pose.y;
    const len = Math.hypot(dx, dy);
    const lane = new THREE.Mesh(new THREE.PlaneGeometry(len, 0.62), laneMat);
    lane.rotation.x = -Math.PI / 2;
    lane.rotation.z = Math.atan2(dy, dx);
    lane.position.set((a.pose.x + b.pose.x) / 2, 0.012, -(a.pose.y + b.pose.y) / 2);
    root.add(lane);
  }

  // Zones
  for (const zone of facility.zones) {
    if (!zone.polygon || zone.polygon.length < 3) continue;
    const shape = new THREE.Shape();
    zone.polygon.forEach(([zx, zy], idx) => {
      if (idx === 0) shape.moveTo(zx, zy);
      else shape.lineTo(zx, zy);
    });
    shape.closePath();
    const geom = new THREE.ShapeGeometry(shape);
    geom.rotateX(-Math.PI / 2);
    const zColor =
      zone.zone_type === 'speed_limit'
        ? 0xf59e0b
        : zone.zone_type === 'keep_out'
          ? 0xef4444
          : 0x991b1b;
    const zMesh = new THREE.Mesh(
      geom,
      new THREE.MeshBasicMaterial({
        color: zColor,
        transparent: true,
        opacity: zone.active ? 0.14 : 0.04,
        side: THREE.DoubleSide,
      })
    );
    zMesh.position.y = 0.018;
    root.add(zMesh);
  }

  // Assets: Pickup stations, Delivery docks, Charging stations
  for (const asset of facility.assets) {
    const [ax, , az] = to3D(asset.pose.x, asset.pose.y);
    if (asset.asset_type === 'pick_station') {
      const pad = new THREE.Mesh(
        new THREE.BoxGeometry(1.7, 0.06, 1.5),
        new THREE.MeshStandardMaterial({
          color: 0x0c4a6e,
          emissive: 0x0284c7,
          emissiveIntensity: 0.45,
        })
      );
      pad.position.set(ax, 0.03, az);
      root.add(pad);
      const pillar = new THREE.Mesh(
        new THREE.BoxGeometry(0.18, 1.6, 0.18),
        new THREE.MeshStandardMaterial({ color: 0x00d8ff, emissive: 0x00d8ff, emissiveIntensity: 0.6 })
      );
      pillar.position.set(ax - 0.72, 0.8, az - 0.62);
      root.add(pillar);
      const label = createTextSprite(asset.parent_node.toUpperCase(), '#38bdf8');
      label.position.set(ax, 1.9, az);
      root.add(label);
    } else if (asset.asset_type === 'drop_station') {
      const pad = new THREE.Mesh(
        new THREE.BoxGeometry(1.8, 0.07, 1.6),
        new THREE.MeshStandardMaterial({
          color: 0x064e3b,
          emissive: 0x10b981,
          emissiveIntensity: 0.5,
        })
      );
      pad.position.set(ax, 0.035, az);
      root.add(pad);
      const arch = new THREE.Mesh(
        new THREE.BoxGeometry(0.22, 2.2, 1.7),
        new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.6, roughness: 0.35 })
      );
      arch.position.set(ax + 0.95, 1.1, az);
      root.add(arch);
      const label = createTextSprite(asset.parent_node.toUpperCase(), '#34d399');
      label.position.set(ax, 2.1, az);
      root.add(label);
    } else if (asset.asset_type === 'charging_station') {
      const pad = new THREE.Mesh(
        new THREE.CylinderGeometry(0.75, 0.82, 0.08, 24),
        new THREE.MeshStandardMaterial({
          color: 0x78350f,
          emissive: 0xf59e0b,
          emissiveIntensity: 0.65,
        })
      );
      pad.position.set(ax, 0.04, az);
      root.add(pad);
      const tower = new THREE.Mesh(
        new THREE.BoxGeometry(0.35, 1.35, 0.35),
        new THREE.MeshStandardMaterial({ color: 0x1e293b, metalness: 0.7, roughness: 0.3 })
      );
      tower.position.set(ax, 0.68, az + (az < 0 ? -0.9 : 0.9));
      tower.castShadow = true;
      root.add(tower);
      const bolt = new THREE.Mesh(
        new THREE.BoxGeometry(0.18, 0.35, 0.4),
        new THREE.MeshStandardMaterial({ color: 0xfbbf24, emissive: 0xf59e0b, emissiveIntensity: 1.4 })
      );
      bolt.position.set(ax, 1.0, az + (az < 0 ? -0.9 : 0.9));
      root.add(bolt);
      const label = createTextSprite('CHG', '#fbbf24');
      label.scale.set(1.5, 0.42, 1);
      label.position.set(ax, 1.75, az + (az < 0 ? -0.9 : 0.9));
      root.add(label);
    }
  }

  // Multi-tier steel storage racks tucked cleanly between horizontal aisles
  if (facility.name === 'warehouse-ai-2') {
    const rackRowsY = [4.0, 0.0, -4.0];
    const rackColsX = [-7.5, -2.5, 2.5, 7.5];
    for (const ry of rackRowsY) {
      for (const rx of rackColsX) {
        // Leave clear gap around staging keep-out pillar at (-2.5, 4.0)
        if (ry === 4.0 && rx === -2.5) continue;
        root.add(buildRackBay(rx, -ry, 3.0, 1.05));
      }
    }
    // Aisle signage
    const aisleSigns: [string, number, number][] = [
      ['AISLE A', -10, -7.2],
      ['AISLE B', -10, -3.2],
      ['AISLE C', -10, 0.8],
      ['AISLE D', -10, 4.8],
    ];
    for (const [label, x, z] of aisleSigns) {
      const s = createTextSprite(label, '#94a3b8', 'rgba(10,16,25,0.65)');
      s.scale.set(2.0, 0.48, 1);
      s.position.set(x, 0.45, z);
      root.add(s);
    }
  } else {
    // Generic rack rows for legacy warehouse_ref / warehouse_3robot_congestion
    for (const rx of [-2.5, 2.5]) {
      root.add(buildRackBay(rx, -1.5, 2.6, 0.85));
      root.add(buildRackBay(rx, 1.5, 2.6, 0.85));
    }
  }

  return root;
}

export function WarehouseScene3D() {
  const containerRef = useRef<HTMLDivElement>(null);
  const [labels, setLabels] = useState<ProjectedLabel[]>([]);
  const state = useTwinStore((s) => s.state);
  const selectedRobotId = useTwinStore((s) => s.selectedRobotId);
  const cameraMode = useTwinStore((s) => s.cameraMode);
  const showRoutes = useTwinStore((s) => s.showRoutes);
  const showLabels = useTwinStore((s) => s.showLabels);
  const showCollisions = useTwinStore((s) => s.showCollisions);
  const showHeatmap = useTwinStore((s) => s.showHeatmap);
  const resetCameraSignal = useTwinStore((s) => s.resetCameraSignal);
  const compareResult = useTwinStore((s) => s.compareResult);
  const replayMode = useTwinStore((s) => s.replayMode);
  const replayFrame = useTwinStore((s) => s.replayFrame);
  const selectRobot = useTwinStore((s) => s.selectRobot);

  useEffect(() => {
    if (!showLabels) setLabels([]);
  }, [showLabels]);

  const effectiveState =
    replayMode && replayFrame && state
      ? {
          ...state,
          robots: state.robots.map((r) => {
            const rf = replayFrame.robots.find((x) => x.robot_id === r.robot_id);
            return rf
              ? { ...r, pose: rf.pose, status: rf.status, at_node: rf.at_node, battery_pct: rf.battery_pct, carried_sku: rf.carried_sku, destination: rf.destination }
              : r;
          }),
        }
      : state;

  const refs = useRef<{
    scene: THREE.Scene;
    camera: THREE.PerspectiveCamera;
    renderer: THREE.WebGLRenderer;
    controls: OrbitControls;
    facilityGroup: THREE.Group | null;
    facilityName: string;
    robots: Map<string, { group: THREE.Group; target: THREE.Vector3; targetYaw: number; curYaw: number }>;
    routeGroup: THREE.Group;
    obstacleGroup: THREE.Group;
    heatGroup: THREE.Group;
    collisionGroup: THREE.Group;
    latestState: typeof state;
    latestFlags: { showRoutes: boolean; showLabels: boolean; showCollisions: boolean; showHeatmap: boolean; selectedRobotId: string | null; cameraMode: string };
  } | null>(null);

  // Sync latest refs without tearing down WebGL context
  useEffect(() => {
    if (refs.current) {
      refs.current.latestState = effectiveState;
      refs.current.latestFlags = { showRoutes, showLabels, showCollisions, showHeatmap, selectedRobotId, cameraMode };
    }
  }, [effectiveState, showRoutes, showLabels, showCollisions, showHeatmap, selectedRobotId, cameraMode]);

  // Handle camera mode presets & reset
  useEffect(() => {
    const r = refs.current;
    if (!r) return;
    if (cameraMode === 'top') {
      r.camera.position.set(0, 32, 0.01);
      r.controls.target.set(0, 0, 0);
      r.controls.update();
    } else if (cameraMode === 'perspective') {
      r.camera.position.set(0, 17.5, 22.5);
      r.controls.target.set(0, 0, 0);
      r.controls.update();
    }
  }, [cameraMode, resetCameraSignal]);

  // Initialize Three.js scene once
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x05080d);
    scene.fog = new THREE.FogExp2(0x05080d, 0.014);

    const camera = new THREE.PerspectiveCamera(46, container.clientWidth / Math.max(1, container.clientHeight), 0.2, 160);
    camera.position.set(0, 17.5, 22.5);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    container.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
    controls.maxPolarAngle = Math.PI / 2 - 0.05;
    controls.minDistance = 4;
    controls.maxDistance = 58;

    // Industrial 3-point + hemisphere lighting
    const hemi = new THREE.HemisphereLight(0x93c5fd, 0x0f172a, 0.9);
    scene.add(hemi);

    const dir = new THREE.DirectionalLight(0xf0f9ff, 1.4);
    dir.position.set(16, 26, 18);
    dir.castShadow = true;
    dir.shadow.mapSize.set(2048, 2048);
    dir.shadow.camera.left = -22;
    dir.shadow.camera.right = 22;
    dir.shadow.camera.top = 18;
    dir.shadow.camera.bottom = -18;
    dir.shadow.bias = -0.0005;
    scene.add(dir);

    const rim = new THREE.DirectionalLight(0x00d8ff, 0.45);
    rim.position.set(-18, 12, -16);
    scene.add(rim);

    const routeGroup = new THREE.Group();
    const obstacleGroup = new THREE.Group();
    const heatGroup = new THREE.Group();
    const collisionGroup = new THREE.Group();
    scene.add(heatGroup, routeGroup, obstacleGroup, collisionGroup);

    const ctxObj = {
      scene,
      camera,
      renderer,
      controls,
      facilityGroup: null as THREE.Group | null,
      facilityName: '',
      robots: new Map<string, { group: THREE.Group; target: THREE.Vector3; targetYaw: number; curYaw: number }>(),
      routeGroup,
      obstacleGroup,
      heatGroup,
      collisionGroup,
      latestState: useTwinStore.getState().state,
      latestFlags: {
        showRoutes: useTwinStore.getState().showRoutes,
        showLabels: useTwinStore.getState().showLabels,
        showCollisions: useTwinStore.getState().showCollisions,
        showHeatmap: useTwinStore.getState().showHeatmap,
        selectedRobotId: useTwinStore.getState().selectedRobotId,
        cameraMode: useTwinStore.getState().cameraMode,
      },
    };
    refs.current = ctxObj;

    // Click raycasting for robot selection
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    const onPointerDown = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const meshes: THREE.Object3D[] = [];
      ctxObj.robots.forEach((entry) => meshes.push(entry.group));
      const hits = raycaster.intersectObjects(meshes, true);
      if (hits.length > 0) {
        let obj: THREE.Object3D | null = hits[0].object;
        while (obj && !obj.userData?.robotId) obj = obj.parent;
        if (obj?.userData?.robotId) {
          selectRobot(obj.userData.robotId);
        }
      }
    };
    renderer.domElement.addEventListener('pointerdown', onPointerDown);

    // Resize observer
    const onResize = () => {
      if (!container) return;
      const w = container.clientWidth;
      const h = Math.max(1, container.clientHeight);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(container);

    let rafId = 0;
    let lastLabelPush = 0;
    const tempV = new THREE.Vector3();

    const animate = (now: number) => {
      rafId = requestAnimationFrame(animate);
      const s = ctxObj.latestState;
      const f = ctxObj.latestFlags;

      if (s) {
        // Smoothly interpolate every robot mesh toward its latest simulation pose
        for (const bot of s.robots) {
          const entry = ctxObj.robots.get(bot.robot_id);
          if (!entry) continue;
          const [tx, , tz] = to3D(bot.pose.x, bot.pose.y);
          entry.target.set(tx, 0, tz);
          entry.group.position.lerp(entry.target, 0.22);

          // Shortest-angle yaw interpolation
          let dy = bot.pose.theta - entry.curYaw;
          while (dy > Math.PI) dy -= Math.PI * 2;
          while (dy < -Math.PI) dy += Math.PI * 2;
          entry.curYaw += dy * 0.22;
          entry.group.rotation.y = entry.curYaw;

          // Update LED strip & selection ring colors
          const hex = STATUS_COLORS[bot.status] ?? '#00d8ff';
          const led = entry.group.getObjectByName('ledStrip') as THREE.Mesh | undefined;
          if (led) {
            const mat = led.material as THREE.MeshStandardMaterial;
            mat.color.set(hex);
            mat.emissive.set(hex);
          }
          const cargo = entry.group.getObjectByName('cargoBox');
          if (cargo) {
            cargo.visible = bot.status === 'TRANSPORTING' || bot.status === 'DELIVERING' || bot.load_kg > 0;
          }
          const ring = entry.group.getObjectByName('selectRing') as THREE.Mesh | undefined;
          if (ring) {
            const isSel = f.selectedRobotId === bot.robot_id;
            const rMat = ring.material as THREE.MeshBasicMaterial;
            rMat.color.set(isSel ? 0x00d8ff : hex);
            rMat.opacity = isSel ? 0.85 : bot.status === 'EMERGENCY_STOP' ? 0.75 : 0.2;
            const pulse = isSel ? 1.15 + Math.sin(now * 0.006) * 0.1 : 1.0;
            ring.scale.set(pulse, pulse, 1);
          }
        }

        // Follow camera mode
        if (f.cameraMode === 'follow' && f.selectedRobotId) {
          const entry = ctxObj.robots.get(f.selectedRobotId);
          if (entry) {
            const p = entry.group.position;
            controls.target.lerp(new THREE.Vector3(p.x, 0.5, p.z), 0.12);
          }
        }
      }

      controls.update();
      renderer.render(scene, camera);

      // Push projected HTML labels at ~15 Hz to keep React overhead negligible
      if (s && f.showLabels && now - lastLabelPush > 66) {
        lastLabelPush = now;
        const cw = container.clientWidth;
        const ch = container.clientHeight;
        const nextLabels: ProjectedLabel[] = [];
        for (const bot of s.robots) {
          const entry = ctxObj.robots.get(bot.robot_id);
          if (!entry) continue;
          tempV.set(entry.group.position.x, 1.15, entry.group.position.z);
          tempV.project(camera);
          const visible = tempV.z < 1 && tempV.x >= -1.05 && tempV.x <= 1.05 && tempV.y >= -1.05 && tempV.y <= 1.05;
          nextLabels.push({
            id: bot.robot_id,
            x: (tempV.x * 0.5 + 0.5) * cw,
            y: (-tempV.y * 0.5 + 0.5) * ch,
            status: bot.status,
            battery: Math.round(bot.battery_pct),
            selected: f.selectedRobotId === bot.robot_id,
            visible,
            carried: bot.carried_sku,
          });
        }
        setLabels(nextLabels);
      } else if (!f.showLabels) {
        // Cleared reactively via useEffect([showLabels])
      }
    };
    rafId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      controls.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === container) container.removeChild(renderer.domElement);
      refs.current = null;
    };
  }, [selectRobot]);

  // Rebuild facility geometry only if facility changes
  useEffect(() => {
    const r = refs.current;
    if (!r || !state?.facility) return;
    if (r.facilityName === state.facility.name && r.facilityGroup) return;
    if (r.facilityGroup) r.scene.remove(r.facilityGroup);
    const fg = buildFacilityGroup(state.facility);
    r.scene.add(fg);
    r.facilityGroup = fg;
    r.facilityName = state.facility.name;
  }, [state?.facility]);

  // Sync dynamic robot meshes, route lines, obstacles, heatmap, collision markers
  useEffect(() => {
    const r = refs.current;
    if (!r || !state) return;

    // 1. Add/remove robot meshes dynamically (supports 1..30 AMRs)
    const activeIds = new Set(state.robots.map((b) => b.robot_id));
    for (const [rid, entry] of r.robots) {
      if (!activeIds.has(rid)) {
        r.scene.remove(entry.group);
        r.robots.delete(rid);
      }
    }
    for (const bot of state.robots as RobotSnapshot[]) {
      if (!r.robots.has(bot.robot_id)) {
        const mesh = buildRobotMesh(bot.robot_id);
        const [tx, , tz] = to3D(bot.pose.x, bot.pose.y);
        mesh.position.set(tx, 0, tz);
        mesh.rotation.y = bot.pose.theta;
        r.scene.add(mesh);
        r.robots.set(bot.robot_id, {
          group: mesh,
          target: new THREE.Vector3(tx, 0, tz),
          targetYaw: bot.pose.theta,
          curYaw: bot.pose.theta,
        });
      }
    }

    // 2. Planned routes + actual trails
    r.routeGroup.clear();
    if (showRoutes) {
      for (const bot of state.robots) {
        const color = new THREE.Color(STATUS_COLORS[bot.status] ?? '#00d8ff');
        if (bot.planned_points.length >= 2) {
          const pts = bot.planned_points.map(([px, py]) => new THREE.Vector3(px, 0.08, -py));
          const geom = new THREE.BufferGeometry().setFromPoints(pts);
          const line = new THREE.Line(
            geom,
            new THREE.LineBasicMaterial({ color, transparent: true, opacity: selectedRobotId === bot.robot_id ? 1.0 : 0.65 })
          );
          r.routeGroup.add(line);
        }
        if (bot.actual_trail.length >= 2) {
          const pts = bot.actual_trail.map(([px, py]) => new THREE.Vector3(px, 0.04, -py));
          const geom = new THREE.BufferGeometry().setFromPoints(pts);
          const trail = new THREE.Line(
            geom,
            new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.25 })
          );
          r.routeGroup.add(trail);
        }
      }
    }

    // 3. Dynamic obstacles (orange/red hazard cones + barrier box)
    r.obstacleGroup.clear();
    for (const obs of state.obstacles) {
      if (!obs.active) continue;
      const g = new THREE.Group();
      const [ox, , oz] = to3D(obs.x, obs.y);
      g.position.set(ox, 0, oz);
      const barrier = new THREE.Mesh(
        new THREE.BoxGeometry(obs.radius * 1.1, 0.65, obs.radius * 0.7),
        new THREE.MeshStandardMaterial({
          color: 0xf97316,
          emissive: 0xea580c,
          emissiveIntensity: 0.45,
          roughness: 0.4,
        })
      );
      barrier.position.y = 0.32;
      barrier.castShadow = true;
      g.add(barrier);
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(obs.radius * 0.85, obs.radius, 28),
        new THREE.MeshBasicMaterial({ color: 0xef4444, side: THREE.DoubleSide, transparent: true, opacity: 0.55 })
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = 0.03;
      g.add(ring);
      const lbl = createTextSprite('OBSTACLE', '#fb923c');
      lbl.scale.set(1.7, 0.42, 1);
      lbl.position.y = 1.15;
      g.add(lbl);
      r.obstacleGroup.add(g);
    }

    // 4. Congestion heat overlay on heavily traversed edges
    r.heatGroup.clear();
    if (showHeatmap && state.analytics.edge_heat) {
      const nodeMap = new Map(state.facility.nodes.map((n) => [n.id, n]));
      const edgeMap = new Map(state.facility.edges.map((e) => [e.id, e]));
      const vals = Object.values(state.analytics.edge_heat);
      const maxVal = Math.max(1, ...vals);
      for (const [eid, cnt] of Object.entries(state.analytics.edge_heat)) {
        const edge = edgeMap.get(eid);
        if (!edge) continue;
        const a = nodeMap.get(edge.start_node);
        const b = nodeMap.get(edge.end_node);
        if (!a || !b) continue;
        const intensity = Math.min(1, cnt / maxVal);
        const dx = b.pose.x - a.pose.x;
        const dy = b.pose.y - a.pose.y;
        const len = Math.hypot(dx, dy);
        const heatColor = intensity > 0.65 ? 0xef4444 : intensity > 0.35 ? 0xf59e0b : 0x06b6d4;
        const strip = new THREE.Mesh(
          new THREE.PlaneGeometry(len, 0.72),
          new THREE.MeshBasicMaterial({ color: heatColor, transparent: true, opacity: 0.1 + intensity * 0.28 })
        );
        strip.rotation.x = -Math.PI / 2;
        strip.rotation.z = Math.atan2(dy, dx);
        strip.position.set((a.pose.x + b.pose.x) / 2, 0.02, -(a.pose.y + b.pose.y) / 2);
        r.heatGroup.add(strip);
      }
    }

    // 4b. Predicted congestion overlay on forecasted hot edges
    if (showHeatmap && state.intelligence?.congestion.hot_edges.length) {
      const nodeMap = new Map(state.facility.nodes.map((n) => [n.id, n]));
      const edgeMap = new Map(state.facility.edges.map((e) => [e.id, e]));
      for (const he of state.intelligence.congestion.hot_edges) {
        const edge = edgeMap.get(he.edge_id);
        if (!edge) continue;
        const a = nodeMap.get(edge.start_node);
        const b = nodeMap.get(edge.end_node);
        if (!a || !b) continue;
        const color = he.score >= 4.5 ? 0xef4444 : he.score >= 2.5 ? 0xf59e0b : 0x38bdf8;
        const dx = b.pose.x - a.pose.x;
        const dy = b.pose.y - a.pose.y;
        const strip = new THREE.Mesh(
          new THREE.PlaneGeometry(Math.hypot(dx, dy), 0.9),
          new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.14 })
        );
        strip.rotation.x = -Math.PI / 2;
        strip.rotation.z = Math.atan2(dy, dx);
        strip.position.set((a.pose.x + b.pose.x) / 2, 0.024, -(a.pose.y + b.pose.y) / 2);
        r.heatGroup.add(strip);
      }
    }

    // 4c. Inventory node fill heatmap & live packing-station indicators
    if (showHeatmap && state.inventory_heatmap && state.inventory_heatmap.length > 0) {
      const nodeMap = new Map(state.facility.nodes.map((n) => [n.id, n]));
      for (const cell of state.inventory_heatmap) {
        const node = nodeMap.get(cell.node_id);
        if (!node) continue;
        const color =
          cell.low_stock_skus.length > 0
            ? 0xef4444
            : cell.reserved_qty > 0
              ? 0xf59e0b
              : 0x0ea5e9;
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(0.9, 1.12, 24),
          new THREE.MeshBasicMaterial({
            color,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.25 + Math.min(0.45, cell.fill_pct / 200),
          })
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.set(node.pose.x, 0.025, -node.pose.y);
        r.heatGroup.add(ring);
      }
    }

    if (state.packing_stations && state.packing_stations.stations.length > 0) {
      const nodeMap = new Map(state.facility.nodes.map((n) => [n.id, n]));
      for (const st of state.packing_stations.stations) {
        const node = nodeMap.get(st.node_id);
        if (!node) continue;
        const color = !st.available ? 0xef4444 : st.queue_depth > 0 ? 0xf59e0b : st.active_count > 0 ? 0x06b6d4 : 0x10b981;
        const beacon = new THREE.Mesh(
          new THREE.CylinderGeometry(0.2, 0.24, 0.4 + Math.min(1.2, st.queue_depth * 0.25), 14),
          new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.9 })
        );
        beacon.position.set(node.pose.x + 1.05, 0.25, -node.pose.y);
        r.heatGroup.add(beacon);
      }
    }

    // 5. Collision / near-miss markers
    r.collisionGroup.clear();
    if (showCollisions) {
      for (const evt of state.events.collisions.slice(0, 8)) {
        const [cx, , cz] = to3D(evt.x, evt.y);
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(0.45, 0.7, 24),
          new THREE.MeshBasicMaterial({
            color: evt.severity === 'collision_alert' ? 0xef4444 : 0xfacc15,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.65,
          })
        );
        ring.rotation.x = -Math.PI / 2;
        ring.position.set(cx, 0.05, cz);
        r.collisionGroup.add(ring);
      }
    }

    // 6. Highlight compared algorithm routes (Dijkstra / A* / Congestion-Aware A*)
    if (compareResult) {
      const nodeMap = new Map(state.facility.nodes.map((n) => [n.id, n]));
      const palette: [keyof typeof compareResult.results, number, number][] = [
        ['dijkstra', 0x94a3b8, 0.14],
        ['astar', 0x00d8ff, 0.19],
        ['congestion_astar', 0x10b981, 0.24],
      ];
      for (const [alg, hex, h] of palette) {
        const res = compareResult.results[alg];
        if (!res?.found || res.node_ids.length < 2) continue;
        const pts = res.node_ids
          .map((nid) => nodeMap.get(nid))
          .filter((n): n is NonNullable<typeof n> => Boolean(n))
          .map((n) => new THREE.Vector3(n.pose.x, h, -n.pose.y));
        if (pts.length >= 2) {
          const line = new THREE.Line(
            new THREE.BufferGeometry().setFromPoints(pts),
            new THREE.LineBasicMaterial({ color: hex, transparent: true, opacity: 0.9 })
          );
          r.routeGroup.add(line);
        }
      }
    }

    // 7. Render custom scenario shelves added via Scenario Builder
    if (state.custom_shelves && state.custom_shelves.length > 0) {
      for (const sh of state.custom_shelves) {
        r.obstacleGroup.add(buildRackBay(sh.x, -sh.y, 1.8, 1.0));
      }
    }
  }, [state, showRoutes, showCollisions, showHeatmap, selectedRobotId, compareResult]);

  return (
    <div ref={containerRef} className="relative h-full w-full overflow-hidden bg-[#05080d]">
      {showLabels &&
        labels.map(
          (l) =>
            l.visible && (
              <div
                key={l.id}
                className="robot-label-chip absolute"
                style={{
                  left: `${l.x}px`,
                  top: `${l.y}px`,
                  borderColor: l.selected ? '#00d8ff' : STATUS_COLORS[l.status as keyof typeof STATUS_COLORS] ?? '#38bdf8',
                }}
              >
                <span className="font-semibold text-cyan-200">{l.id}</span>
                <span className="ml-1.5 text-[9px] text-slate-300">{l.battery}%</span>
                <div className="text-[8px] uppercase tracking-wider" style={{ color: STATUS_COLORS[l.status as keyof typeof STATUS_COLORS] ?? '#94a3b8' }}>
                  {l.status.replace('_', ' ')}
                </div>
              </div>
            )
        )}
    </div>
  );
}
