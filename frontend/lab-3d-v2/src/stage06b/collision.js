import * as THREE from 'three';

export const WALL_CLEARANCE = 0.50; // Minimum distance from all 4 walls & windows (m)
export const BODY_RADIUS = 0.30;    // Camera cylindrical volumetric collider radius (m)
export const MAX_SUBSTEP = 0.04;    // Sub-stepping max displacement per sweep step (m)
export const CELL_SIZE = 0.10;      // 2D A* walkable grid resolution (m)

/**
 * Builds the complete real-geometry volumetric collision system and 0.10 m 2D A*
 * walkable grid directly from the loaded stage06a room shell & instanced island meshes.
 */
export function createCollisionSystem({ roomRoot, islandLowerGeos, stoolGeos, manifest }) {
  const t0 = performance.now();
  roomRoot.updateMatrixWorld(true);

  // 1. Measure exact interior room bounds from Room_Floor_LM real world geometry
  const floorBox = new THREE.Box3();
  const cabBox = new THREE.Box3();
  const curtBox = new THREE.Box3();
  const podiumBox = new THREE.Box3();
  const vTmp = new THREE.Vector3();

  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    if (nn.includes('Room_Floor_LM')) {
      floorBox.expandByObject(node);
    } else if (nn.includes('Room_CabCarcass_LM')) {
      cabBox.expandByObject(node);
    } else if (nn.includes('Room_Curtains_LM')) {
      curtBox.expandByObject(node);
    } else if (nn.includes('Room_CabProps_LM') || nn.includes('Room_WallsCeil_LM')) {
      // Extract exact real Teacher Demo Podium vertices in front teaching zone
      const pos = node.geometry?.attributes?.position;
      if (pos) {
        for (let i = 0; i < pos.count; i++) {
          vTmp.fromBufferAttribute(pos, i).applyMatrix4(node.matrixWorld);
          if (vTmp.x >= -1.35 && vTmp.x <= 1.35 && vTmp.y >= 0.01 && vTmp.y <= 1.15 && vTmp.z >= -5.35 && vTmp.z <= -4.25) {
            podiumBox.expandByPoint(vTmp);
          }
        }
      }
    }
  });

  // Fallback safeguard only if mesh naming ever varied
  if (floorBox.isEmpty()) {
    floorBox.set(new THREE.Vector3(-5.1, 0, -6.6), new THREE.Vector3(5.1, 0, 5.4));
  }

  const floorBounds = {
    minX: Number(floorBox.min.x.toFixed(4)),
    maxX: Number(floorBox.max.x.toFixed(4)),
    minZ: Number(floorBox.min.z.toFixed(4)),
    maxZ: Number(floorBox.max.z.toFixed(4)),
  };

  // Safe interior walkable outer frame (>= 0.50 m from all 4 walls & windows!)
  const walkBounds = {
    minX: floorBounds.minX + WALL_CLEARANCE,
    maxX: floorBounds.maxX - WALL_CLEARANCE,
    minZ: floorBounds.minZ + WALL_CLEARANCE,
    maxZ: floorBounds.maxZ - WALL_CLEARANCE,
  };

  // 2. Collect real solid obstacle AABBs directly from loaded scene geometry
  const obstacles = [];

  // (a) Left 5-bay instrument cabinet carcass
  if (!cabBox.isEmpty()) {
    obstacles.push({
      id: 'cabinets_5bay',
      kind: 'cabinet',
      minX: Number(cabBox.min.x.toFixed(4)),
      maxX: Number(cabBox.max.x.toFixed(4)),
      minZ: Number(cabBox.min.z.toFixed(4)),
      maxZ: Number(cabBox.max.z.toFixed(4)),
    });
  }

  // (b) Left window curtains protrusion (keeps camera clear of fabric pleats too)
  if (!curtBox.isEmpty()) {
    obstacles.push({
      id: 'window_curtains',
      kind: 'curtain',
      minX: Number(curtBox.min.x.toFixed(4)),
      maxX: Number(curtBox.max.x.toFixed(4)),
      minZ: Number(curtBox.min.z.toFixed(4)),
      maxZ: Number(curtBox.max.z.toFixed(4)),
    });
  }

  // (c) Front Teacher Demo Podium (real geometry bounds)
  if (!podiumBox.isEmpty()) {
    obstacles.push({
      id: 'teacher_podium',
      kind: 'podium',
      minX: Number(podiumBox.min.x.toFixed(4)),
      maxX: Number(podiumBox.max.x.toFixed(4)),
      minZ: Number(podiumBox.min.z.toFixed(4)),
      maxZ: Number(podiumBox.max.z.toFixed(4)),
    });
  }

  // (d) All 8 Experimental Islands (16 student benches + 8 central sinks) from real Mod_IslandLower geometry
  const lowerLocal = new THREE.Box3();
  for (const g of islandLowerGeos) {
    g.computeBoundingBox();
    if (g.boundingBox) lowerLocal.union(g.boundingBox);
  }
  if (lowerLocal.isEmpty()) lowerLocal.set(new THREE.Vector3(-1.48, 0, -0.32), new THREE.Vector3(1.48, 0.78, 0.32));

  // (e) All 32 Lab Stools from real Mod_LabStool geometry
  const stoolLocal = new THREE.Box3();
  for (const g of stoolGeos) {
    g.computeBoundingBox();
    if (g.boundingBox) stoolLocal.union(g.boundingBox);
  }
  const stoolHalf = stoolLocal.isEmpty()
    ? 0.21
    : Math.max(Math.abs(stoolLocal.min.x), Math.abs(stoolLocal.max.x), Math.abs(stoolLocal.min.z), Math.abs(stoolLocal.max.z));

  for (const isl of manifest.islands) {
    obstacles.push({
      id: `island_${isl.index}`,
      kind: 'island',
      minX: Number((isl.tx + lowerLocal.min.x).toFixed(4)),
      maxX: Number((isl.tx + lowerLocal.max.x).toFixed(4)),
      minZ: Number((isl.tz + lowerLocal.min.z).toFixed(4)),
      maxZ: Number((isl.tz + lowerLocal.max.z).toFixed(4)),
    });
    for (let si = 0; si < isl.stools.length; si++) {
      const st = isl.stools[si];
      obstacles.push({
        id: `stool_${isl.index}_${si}`,
        kind: 'stool',
        minX: Number((st.tx - stoolHalf).toFixed(4)),
        maxX: Number((st.tx + stoolHalf).toFixed(4)),
        minZ: Number((st.tz - stoolHalf).toFixed(4)),
        maxZ: Number((st.tz + stoolHalf).toFixed(4)),
      });
    }
  }

  // 3. Exact Volumetric Cylinder (radius = BODY_RADIUS) vs AABB + Room Wall Checks
  function minWallDistance(x, z) {
    return Math.min(
      x - floorBounds.minX,
      floorBounds.maxX - x,
      z - floorBounds.minZ,
      floorBounds.maxZ - z
    );
  }

  function minObstacleDistance(x, z) {
    let minD = Infinity;
    for (let i = 0; i < obstacles.length; i++) {
      const b = obstacles[i];
      const cx = x < b.minX ? b.minX : (x > b.maxX ? b.maxX : x);
      const cz = z < b.minZ ? b.minZ : (z > b.maxZ ? b.maxZ : z);
      const dx = x - cx;
      const dz = z - cz;
      if (dx === 0 && dz === 0) {
        const pen = Math.min(x - b.minX, b.maxX - x, z - b.minZ, b.maxZ - z);
        if (-pen < minD) minD = -pen;
      } else {
        const d = Math.hypot(dx, dz);
        if (d < minD) minD = d;
      }
    }
    return minD;
  }

  function isPointValid(x, z, tol = 0.0) {
    if (x < walkBounds.minX - tol || x > walkBounds.maxX + tol || z < walkBounds.minZ - tol || z > walkBounds.maxZ + tol) {
      return false;
    }
    const r = Math.max(0.01, BODY_RADIUS - tol);
    const rSq = r * r;
    for (let i = 0; i < obstacles.length; i++) {
      const b = obstacles[i];
      const cx = x < b.minX ? b.minX : (x > b.maxX ? b.maxX : x);
      const cz = z < b.minZ ? b.minZ : (z > b.maxZ ? b.maxZ : z);
      const dx = x - cx;
      const dz = z - cz;
      if (dx * dx + dz * dz < rSq) return false;
    }
    return true;
  }

  function pushOutPoint(x, z) {
    let px = THREE.MathUtils.clamp(x, walkBounds.minX, walkBounds.maxX);
    let pz = THREE.MathUtils.clamp(z, walkBounds.minZ, walkBounds.maxZ);
    const r = BODY_RADIUS;
    const rSq = r * r;

    for (let iter = 0; iter < 6; iter++) {
      let moved = false;
      for (let i = 0; i < obstacles.length; i++) {
        const b = obstacles[i];
        const cx = px < b.minX ? b.minX : (px > b.maxX ? b.maxX : px);
        const cz = pz < b.minZ ? b.minZ : (pz > b.maxZ ? b.maxZ : pz);
        const dx = px - cx;
        const dz = pz - cz;
        const dSq = dx * dx + dz * dz;
        if (dSq === 0) {
          // Center fell inside AABB: push along minimum-penetration axis
          const dL = px - b.minX;
          const dR = b.maxX - px;
          const dF = pz - b.minZ;
          const dB = b.maxZ - pz;
          const m = Math.min(dL, dR, dF, dB);
          if (m === dL) px = b.minX - r;
          else if (m === dR) px = b.maxX + r;
          else if (m === dF) pz = b.minZ - r;
          else pz = b.maxZ + r;
          moved = true;
        } else if (dSq < rSq) {
          const d = Math.sqrt(dSq);
          const push = (r - d) + 0.0005;
          px += (dx / d) * push;
          pz += (dz / d) * push;
          moved = true;
        }
      }
      px = THREE.MathUtils.clamp(px, walkBounds.minX, walkBounds.maxX);
      pz = THREE.MathUtils.clamp(pz, walkBounds.minZ, walkBounds.maxZ);
      if (!moved) break;
    }
    return { x: px, z: pz };
  }

  /**
   * Sub-stepped swept collision move (MAX_SUBSTEP = 0.04 m) guaranteeing ZERO tunneling
   * even at extreme speed or low frame rate (e.g. dt = 0.25 s) + smooth tangent wall sliding!
   */
  function sweepMove(fromX, fromZ, toX, toZ) {
    const start = isPointValid(fromX, fromZ, 0.002) ? { x: fromX, z: fromZ } : pushOutPoint(fromX, fromZ);
    const totalDx = toX - start.x;
    const totalDz = toZ - start.z;
    const dist = Math.hypot(totalDx, totalDz);
    if (dist < 1e-6) return start;

    const steps = Math.max(1, Math.ceil(dist / MAX_SUBSTEP));
    const stepDx = totalDx / steps;
    const stepDz = totalDz / steps;

    let cx = start.x;
    let cz = start.z;
    for (let s = 0; s < steps; s++) {
      const next = pushOutPoint(cx + stepDx, cz + stepDz);
      // Anti-tunnel safeguard: if pushOut jumped unexpectedly far (> 2*BODY_RADIUS), freeze at last valid point
      if (Math.hypot(next.x - cx, next.z - cz) > BODY_RADIUS * 1.5 || !isPointValid(next.x, next.z, 0.005)) {
        break;
      }
      cx = next.x;
      cz = next.z;
    }
    return { x: cx, z: cz };
  }

  function isSegmentClear(ax, az, bx, bz, tol = 0.0) {
    const dist = Math.hypot(bx - ax, bz - az);
    const steps = Math.max(1, Math.ceil(dist / 0.04));
    for (let i = 0; i <= steps; i++) {
      const u = i / steps;
      if (!isPointValid(ax + (bx - ax) * u, az + (bz - az) * u, tol)) return false;
    }
    return true;
  }

  // 4. Lightweight 0.10 m 2D Walkable Grid & 8-Directional A* Detour Pathfinding
  const gridCols = Math.ceil((floorBounds.maxX - floorBounds.minX) / CELL_SIZE);
  const gridRows = Math.ceil((floorBounds.maxZ - floorBounds.minZ) / CELL_SIZE);
  const walkable = new Uint8Array(gridCols * gridRows);

  const cellToWorldX = (ix) => floorBounds.minX + (ix + 0.5) * CELL_SIZE;
  const cellToWorldZ = (iz) => floorBounds.minZ + (iz + 0.5) * CELL_SIZE;
  const worldToCellX = (wx) => THREE.MathUtils.clamp(Math.floor((wx - floorBounds.minX) / CELL_SIZE), 0, gridCols - 1);
  const worldToCellZ = (wz) => THREE.MathUtils.clamp(Math.floor((wz - floorBounds.minZ) / CELL_SIZE), 0, gridRows - 1);

  let walkableCount = 0;
  for (let iz = 0; iz < gridRows; iz++) {
    const wz = cellToWorldZ(iz);
    for (let ix = 0; ix < gridCols; ix++) {
      const wx = cellToWorldX(ix);
      if (isPointValid(wx, wz, -0.005)) {
        walkable[iz * gridCols + ix] = 1;
        walkableCount++;
      }
    }
  }

  function findNearestWalkableCell(wx, wz, preferX = null, preferZ = null) {
    const cx0 = worldToCellX(wx);
    const cz0 = worldToCellZ(wz);
    if (walkable[cz0 * gridCols + cx0]) return { ix: cx0, iz: cz0 };

    let best = null;
    let bestScore = Infinity;
    for (let rad = 1; rad <= 30; rad++) {
      for (let dz = -rad; dz <= rad; dz++) {
        for (let dx = -rad; dx <= rad; dx++) {
          if (Math.abs(dx) !== rad && Math.abs(dz) !== rad) continue;
          const ix = cx0 + dx;
          const iz = cz0 + dz;
          if (ix < 0 || ix >= gridCols || iz < 0 || iz >= gridRows) continue;
          if (!walkable[iz * gridCols + ix]) continue;
          const tx = cellToWorldX(ix);
          const tz = cellToWorldZ(iz);
          let score = Math.hypot(tx - wx, tz - wz);
          if (preferX !== null && preferZ !== null) {
            score += Math.hypot(tx - preferX, tz - preferZ) * 0.08;
          }
          if (score < bestScore) {
            bestScore = score;
            best = { ix, iz };
          }
        }
      }
      if (best) return best;
    }
    return { ix: worldToCellX(0), iz: worldToCellZ(4.2) };
  }

  function projectToWalkable(wx, wz, preferX = null, preferZ = null) {
    if (isPointValid(wx, wz, 0.0)) return { x: wx, z: wz };
    const cell = findNearestWalkableCell(wx, wz, preferX, preferZ);
    return { x: cellToWorldX(cell.ix), z: cellToWorldZ(cell.iz) };
  }

  const DIRS8 = [
    [1, 0, 1.0], [-1, 0, 1.0], [0, 1, 1.0], [0, -1, 1.0],
    [1, 1, 1.4142], [1, -1, 1.4142], [-1, 1, 1.4142], [-1, -1, 1.4142],
  ];

  function findSafePath(startX, startZ, goalX, goalZ) {
    const sPt = projectToWalkable(startX, startZ);
    const gPt = projectToWalkable(goalX, goalZ, sPt.x, sPt.z);

    // Fast path: direct line is 100% obstacle-free
    if (isSegmentClear(sPt.x, sPt.z, gPt.x, gPt.z, -0.002)) {
      return { path: [sPt, gPt], usedDetour: false, reachable: true };
    }

    const sc = findNearestWalkableCell(sPt.x, sPt.z);
    const gc = findNearestWalkableCell(gPt.x, gPt.z, sPt.x, sPt.z);
    const total = gridCols * gridRows;
    const gScore = new Float32Array(total).fill(1e9);
    const fScore = new Float32Array(total).fill(1e9);
    const cameFrom = new Int32Array(total).fill(-1);
    const closed = new Uint8Array(total);
    const inOpen = new Uint8Array(total);

    const startId = sc.iz * gridCols + sc.ix;
    const goalId = gc.iz * gridCols + gc.ix;
    gScore[startId] = 0;
    fScore[startId] = Math.hypot(gc.ix - sc.ix, gc.iz - sc.iz);

    // Lightweight binary min-heap for fast (<2ms) A*
    const heap = [startId];
    inOpen[startId] = 1;
    const heapPush = (id) => {
      heap.push(id);
      let i = heap.length - 1;
      while (i > 0) {
        const p = (i - 1) >> 1;
        if (fScore[heap[p]] <= fScore[heap[i]]) break;
        const t = heap[p]; heap[p] = heap[i]; heap[i] = t;
        i = p;
      }
    };
    const heapPop = () => {
      const top = heap[0];
      const last = heap.pop();
      if (heap.length > 0) {
        heap[0] = last;
        let i = 0;
        const n = heap.length;
        while (true) {
          let l = (i << 1) + 1, r = l + 1, sm = i;
          if (l < n && fScore[heap[l]] < fScore[heap[sm]]) sm = l;
          if (r < n && fScore[heap[r]] < fScore[heap[sm]]) sm = r;
          if (sm === i) break;
          const t = heap[i]; heap[i] = heap[sm]; heap[sm] = t;
          i = sm;
        }
      }
      return top;
    };

    let found = false;
    while (heap.length > 0) {
      const cur = heapPop();
      if (cur === goalId) { found = true; break; }
      if (closed[cur]) continue;
      closed[cur] = 1;

      const cx = cur % gridCols;
      const cz = (cur - cx) / gridCols;

      for (let d = 0; d < 8; d++) {
        const dx = DIRS8[d][0], dz = DIRS8[d][1], cost = DIRS8[d][2];
        const nx = cx + dx, nz = cz + dz;
        if (nx < 0 || nx >= gridCols || nz < 0 || nz >= gridRows) continue;
        const nid = nz * gridCols + nx;
        if (!walkable[nid] || closed[nid]) continue;
        // Strict anti-corner-cut for diagonal moves
        if (dx !== 0 && dz !== 0) {
          if (!walkable[cz * gridCols + nx] || !walkable[nz * gridCols + cx]) continue;
        }
        const ng = gScore[cur] + cost;
        if (ng < gScore[nid]) {
          cameFrom[nid] = cur;
          gScore[nid] = ng;
          fScore[nid] = ng + Math.hypot(gc.ix - nx, gc.iz - nz);
          heapPush(nid);
          inOpen[nid] = 1;
        }
      }
    }

    if (!found) {
      return { path: [sPt], usedDetour: false, reachable: false };
    }

    // Reconstruct raw grid polyline
    const raw = [];
    let cur = goalId;
    while (cur !== -1) {
      const cx = cur % gridCols;
      const cz = (cur - cx) / gridCols;
      raw.push({ x: cellToWorldX(cx), z: cellToWorldZ(cz) });
      cur = cameFrom[cur];
    }
    raw.reverse();
    raw[0] = sPt;
    raw[raw.length - 1] = gPt;

    // Safe string-pulling smoothing (ONLY skips intermediate points if swept segment is 100% clear!)
    const smooth = [raw[0]];
    let anchor = 0;
    while (anchor < raw.length - 1) {
      let far = raw.length - 1;
      while (far > anchor + 1) {
        if (isSegmentClear(raw[anchor].x, raw[anchor].z, raw[far].x, raw[far].z, -0.002)) break;
        far--;
      }
      smooth.push(raw[far]);
      anchor = far;
    }

    return { path: smooth, usedDetour: smooth.length > 2, reachable: true };
  }

  const buildMs = Number((performance.now() - t0).toFixed(2));

  return {
    WALL_CLEARANCE,
    BODY_RADIUS,
    floorBounds,
    walkBounds,
    obstacles,
    minWallDistance,
    minObstacleDistance,
    isPointValid,
    pushOutPoint,
    sweepMove,
    isSegmentClear,
    projectToWalkable,
    findSafePath,
    getDebugData: () => ({
      buildMs,
      floorBounds,
      walkBounds,
      wallClearance: WALL_CLEARANCE,
      bodyRadius: BODY_RADIUS,
      cellSize: CELL_SIZE,
      gridCols,
      gridRows,
      walkableCount,
      obstacleCount: obstacles.length,
      obstacles,
      walkableCells: Array.from(walkable),
    }),
  };
}
