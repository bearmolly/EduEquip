/**
 * Walkable Grid, Collision Resolution & A* Pathfinding for EduEquip 3D ChemLab.
 * Three.js coordinate system: X in [-4.60, +4.60], Y = up, Z in [-6.40 (front board), +5.60 (back cabinets)].
 * Note: Blender (X, Y, Z) maps to Three.js (X, Z, -Y).
 */
import * as THREE from 'three';

// Room interior walkable bounds (with player radius clearance 0.36 m)
export const ROOM_BOUNDS = {
  minX: -4.18,
  maxX: 4.18,
  minZ: -5.85,
  maxZ: 4.62,
};

export const PLAYER_RADIUS = 0.36;
export const EYE_HEIGHT = 1.60;

// Solid furniture obstacle AABBs in Three.js (X, Z) with tucked stools included
export const OBSTACLES = [
  // 6 Student Lab Stations (2.50 m wide x 0.86 m deep + 0.24 m tucked stool rear clearance on +Z side!)
  // Blender Y = +2.20 -> Three Z = -2.20
  { id: 'station_01', minX: -3.38, maxX: -0.82, minZ: -2.65, maxZ: -1.52 },
  { id: 'station_02', minX:  0.82, maxX:  3.38, minZ: -2.65, maxZ: -1.52 },
  // Blender Y = +0.10 -> Three Z = -0.10
  { id: 'station_03', minX: -3.38, maxX: -0.82, minZ: -0.55, maxZ:  0.58 },
  { id: 'station_04', minX:  0.82, maxX:  3.38, minZ: -0.55, maxZ:  0.58 },
  // Blender Y = -2.00 -> Three Z = +2.00
  { id: 'station_05', minX: -3.38, maxX: -0.82, minZ:  1.55, maxZ:  2.68 },
  { id: 'station_06', minX:  0.82, maxX:  3.38, minZ:  1.55, maxZ:  2.68 },
  // Teacher Demo Desk: Blender (0, +4.65) -> Three (0, -4.65), 2.60 m x 0.85 m
  { id: 'desk_01',    minX: -1.35, maxX:  1.35, minZ: -5.12, maxZ: -4.18 },
  // 4 Back Wall Teaching Cabinets: Blender Y = -5.28 -> Three Z = +5.28
  { id: 'cabinets',   minX: -3.22, maxX:  3.22, minZ:  4.95, maxZ:  5.60 },
];

export function isPointWalkable(x, z, margin = PLAYER_RADIUS) {
  if (x < ROOM_BOUNDS.minX || x > ROOM_BOUNDS.maxX || z < ROOM_BOUNDS.minZ || z > ROOM_BOUNDS.maxZ) {
    return false;
  }
  for (const ob of OBSTACLES) {
    if (x > ob.minX - margin && x < ob.maxX + margin && z > ob.minZ - margin && z < ob.maxZ + margin) {
      return false;
    }
  }
  return true;
}

/**
 * Push a candidate (x, z) cleanly outside all obstacles & walls with sliding support.
 */
export function resolveCollision(x, z, margin = PLAYER_RADIUS) {
  let rx = Math.max(ROOM_BOUNDS.minX, Math.min(ROOM_BOUNDS.maxX, x));
  let rz = Math.max(ROOM_BOUNDS.minZ, Math.min(ROOM_BOUNDS.maxZ, z));

  for (let pass = 0; pass < 3; pass++) {
    for (const ob of OBSTACLES) {
      const minX = ob.minX - margin;
      const maxX = ob.maxX + margin;
      const minZ = ob.minZ - margin;
      const maxZ = ob.maxZ + margin;
      if (rx > minX && rx < maxX && rz > minZ && rz < maxZ) {
        const dl = Math.abs(rx - minX);
        const dr = Math.abs(maxX - rx);
        const dt = Math.abs(rz - minZ);
        const db = Math.abs(maxZ - rz);
        const m = Math.min(dl, dr, dt, db);
        if (m === dl) rx = minX;
        else if (m === dr) rx = maxX;
        else if (m === dt) rz = minZ;
        else rz = maxZ;
      }
    }
    rx = Math.max(ROOM_BOUNDS.minX, Math.min(ROOM_BOUNDS.maxX, rx));
    rz = Math.max(ROOM_BOUNDS.minZ, Math.min(ROOM_BOUNDS.maxZ, rz));
  }
  return { x: rx, z: rz };
}

function segmentClear(ax, az, bx, bz, margin = PLAYER_RADIUS + 0.04) {
  const dist = Math.hypot(bx - ax, bz - az);
  const steps = Math.max(2, Math.ceil(dist / 0.14));
  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    if (!isPointWalkable(ax + (bx - ax) * t, az + (bz - az) * t, margin)) {
      return false;
    }
  }
  return true;
}

/**
 * 2D Grid A* Pathfinding with line-of-sight string-pulling so camera smoothly walks
 * along corridors and NEVER cuts straight across tables or obstacles.
 */
export function findWalkPath(startX, startZ, goalX, goalZ) {
  const start = resolveCollision(startX, startZ, PLAYER_RADIUS + 0.02);
  const goal = resolveCollision(goalX, goalZ, PLAYER_RADIUS + 0.02);

  if (Math.hypot(goal.x - start.x, goal.z - start.z) < 0.08) {
    return [new THREE.Vector2(goal.x, goal.z)];
  }
  if (segmentClear(start.x, start.z, goal.x, goal.z)) {
    return [new THREE.Vector2(start.x, start.z), new THREE.Vector2(goal.x, goal.z)];
  }

  const step = 0.22;
  const cols = Math.ceil((ROOM_BOUNDS.maxX - ROOM_BOUNDS.minX) / step) + 1;
  const rows = Math.ceil((ROOM_BOUNDS.maxZ - ROOM_BOUNDS.minZ) / step) + 1;
  const toGrid = (x, z) => [
    Math.max(0, Math.min(cols - 1, Math.round((x - ROOM_BOUNDS.minX) / step))),
    Math.max(0, Math.min(rows - 1, Math.round((z - ROOM_BOUNDS.minZ) / step))),
  ];
  const toWorld = (c, r) => [ROOM_BOUNDS.minX + c * step, ROOM_BOUNDS.minZ + r * step];

  const [sc, sr] = toGrid(start.x, start.z);
  const [gc, gr] = toGrid(goal.x, goal.z);
  const key = (c, r) => r * cols + c;

  const walkable = new Uint8Array(cols * rows);
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const [wx, wz] = toWorld(c, r);
      walkable[key(c, r)] = isPointWalkable(wx, wz, PLAYER_RADIUS + 0.02) ? 1 : 0;
    }
  }
  walkable[key(sc, sr)] = 1;
  walkable[key(gc, gr)] = 1;

  const gScore = new Float32Array(cols * rows).fill(Infinity);
  const fScore = new Float32Array(cols * rows).fill(Infinity);
  const cameFrom = new Int32Array(cols * rows).fill(-1);
  const closed = new Uint8Array(cols * rows);

  const sKey = key(sc, sr);
  const gKey = key(gc, gr);
  gScore[sKey] = 0;
  fScore[sKey] = Math.hypot(gc - sc, gr - sr);
  const open = [sKey];

  const dirs = [
    [1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1],
    [1, 1, 1.414], [-1, 1, 1.414], [1, -1, 1.414], [-1, -1, 1.414],
  ];

  while (open.length > 0) {
    let bestIdx = 0;
    for (let i = 1; i < open.length; i++) {
      if (fScore[open[i]] < fScore[open[bestIdx]]) bestIdx = i;
    }
    const cur = open.splice(bestIdx, 1)[0];
    if (cur === gKey) break;
    if (closed[cur]) continue;
    closed[cur] = 1;

    const cc = cur % cols;
    const cr = (cur - cc) / cols;
    for (const [dc, dr, cost] of dirs) {
      const nc = cc + dc;
      const nr = cr + dr;
      if (nc < 0 || nc >= cols || nr < 0 || nr >= rows) continue;
      const nk = key(nc, nr);
      if (closed[nk] || !walkable[nk]) continue;
      // Avoid diagonal corner cutting through obstacles
      if (dc !== 0 && dr !== 0 && (!walkable[key(cc + dc, cr)] || !walkable[key(cc, cr + dr)])) continue;
      const tentative = gScore[cur] + cost;
      if (tentative < gScore[nk]) {
        cameFrom[nk] = cur;
        gScore[nk] = tentative;
        fScore[nk] = tentative + Math.hypot(gc - nc, gr - nr);
        if (!open.includes(nk)) open.push(nk);
      }
    }
  }

  if (cameFrom[gKey] === -1) {
    // Fallback via central aisle x=0
    return [
      new THREE.Vector2(start.x, start.z),
      new THREE.Vector2(0, start.z),
      new THREE.Vector2(0, goal.z),
      new THREE.Vector2(goal.x, goal.z),
    ];
  }

  const raw = [];
  let k = gKey;
  while (k !== -1) {
    const c = k % cols;
    const r = (k - c) / cols;
    const [wx, wz] = toWorld(c, r);
    raw.push(new THREE.Vector2(wx, wz));
    k = cameFrom[k];
  }
  raw.reverse();
  raw[0].set(start.x, start.z);
  raw[raw.length - 1].set(goal.x, goal.z);

  // String-pulling shortcut smoothing (preserves collision-free clearance)
  const smooth = [raw[0]];
  let i = 0;
  while (i < raw.length - 1) {
    let furthest = i + 1;
    for (let j = raw.length - 1; j > i + 1; j--) {
      if (segmentClear(raw[i].x, raw[i].y, raw[j].x, raw[j].y)) {
        furthest = j;
        break;
      }
    }
    smooth.push(raw[furthest]);
    i = furthest;
  }
  return smooth;
}
