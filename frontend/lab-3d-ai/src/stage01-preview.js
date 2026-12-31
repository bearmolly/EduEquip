import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

// =============================================================================
// Coordinate mapping from Blender (Z-up) to Three.js glTF Y-up:
//   three.x =  blender.x
//   three.y =  blender.z
//   three.z = -blender.y
// Room interior: X in [-7.0, +7.0], Y in [0.0, 4.20], Z in [-10.5 (North/Screen), +10.5 (South/Entrance)]
// =============================================================================
const b2t = (bx, by, bz) => new THREE.Vector3(bx, bz, -by);

// Chemistry Lab 6B-R1 validated first-person navigation constants
const EYE_HEIGHT = 1.60;
const MIN_PITCH_RAD = THREE.MathUtils.degToRad(-55);
const MAX_PITCH_RAD = THREE.MathUtils.degToRad(35);
const UPWARD_MAX_PITCH_RAD = THREE.MathUtils.degToRad(68);
const MIN_FOV = 35;
const MAX_FOV = 60;
const DEFAULT_FOV = 46;
const LOOK_SENS_MOUSE = 0.0032;
const LOOK_SENS_TOUCH = 0.0044;
const MAX_SPEED = 2.10;
const ACCEL = 10.0;
const DECEL = 8.5;
const BODY_RADIUS = 0.30;
const WALL_CLEARANCE = 0.45;

// 8 locked acceptance camera presets matching Blender Cam_01..Cam_08 1:1
const PRESETS = {
  '01_top': {
    label: '01 正俯视去顶',
    mode: 'orbit',
    autoHideCeiling: true,
    pos: b2t(0.0, -0.05, 25.5),
    target: b2t(0.0, 0.0, 0.0),
    fov: 46,
  },
  '02_iso': {
    label: '02 45°斜俯视',
    mode: 'orbit',
    autoHideCeiling: true,
    pos: b2t(-12.5, -16.0, 15.8),
    target: b2t(0.0, 0.4, 0.6),
    fov: 44,
  },
  '03_entrance': {
    label: '03 入口望大屏',
    mode: 'fp',
    eyeHeight: EYE_HEIGHT,
    pos: b2t(0.0, -9.60, EYE_HEIGHT),
    target: b2t(0.0, 10.15, 1.85),
    fov: 48,
  },
  '04_podium': {
    label: '04 教师台回望',
    mode: 'fp',
    eyeHeight: EYE_HEIGHT,
    pos: b2t(0.0, 9.15, EYE_HEIGHT),
    target: b2t(0.0, -10.0, 1.25),
    fov: 48,
  },
  '05_student': {
    label: '05 学生坐姿(1.18m)',
    mode: 'fp',
    eyeHeight: 1.18,
    pos: b2t(-1.84, -1.01, 1.18),
    target: b2t(0.0, 10.15, 2.05),
    fov: 46,
  },
  '06_islands': {
    label: '06 岛台之间',
    mode: 'fp',
    eyeHeight: EYE_HEIGHT,
    pos: b2t(0.0, 2.82, EYE_HEIGHT),
    target: b2t(-3.10, 4.95, 1.15),
    fov: 46,
  },
  '07_sandboxes': {
    label: '07 沙盘与展示区',
    mode: 'fp',
    eyeHeight: EYE_HEIGHT,
    pos: b2t(-0.35, -0.80, EYE_HEIGHT),
    target: b2t(0.20, -6.40, 0.65),
    fov: 48,
  },
  '08_upward': {
    label: '08 仰视立柱灯环',
    mode: 'fp',
    eyeHeight: EYE_HEIGHT,
    allowHighPitch: true,
    pos: b2t(0.0, -3.20, EYE_HEIGHT),
    target: b2t(0.0, 4.50, 3.85),
    fov: 52,
  },
};

// =============================================================================
// Indoor Volumetric Collision (Room Walls + Cabinets + Islands + Sandboxes + Podiums)
// Coordinates in Three.js XZ plane (where Three.z = -Blender.y)
// =============================================================================
const ROOM_BOUNDS = {
  minX: -7.0 + 0.45 + WALL_CLEARANCE, // Inside left low glass cabinets
  maxX: +7.0 - 0.45 - WALL_CLEARANCE, // Inside right recessed tech wall
  minZ: -10.15 + WALL_CLEARANCE,      // Inside north teaching wall
  maxZ: +10.50 - WALL_CLEARANCE,      // Inside south entrance wall
};

function makeBoxObs(bxMin, bxMax, byMin, byMax) {
  return { minX: bxMin, maxX: bxMax, minZ: -byMax, maxZ: -byMin };
}

const OBSTACLE_BOXES = [
  // Teacher podium (X in [-1.40, +1.40], Y in [8.10, 8.95])
  makeBoxObs(-1.45, 1.45, 8.05, 9.00),
  // 4 Octagonal Islands (D=3.00m + pulled-out chairs -> conservative footprint)
  makeBoxObs(-4.95, -1.55, 3.65, 7.05),  // Front-L
  makeBoxObs(+1.55, +4.95, 3.65, 7.05),  // Front-R
  makeBoxObs(-4.95, -1.55, -1.30, 2.10), // Rear-L
  makeBoxObs(+1.55, +4.95, -1.30, 2.10), // Rear-R
  // Robotics Competition Sandbox (X in [-5.10, -1.50], Y in [-5.90, -2.90])
  makeBoxObs(-5.12, -1.48, -5.92, -2.88),
  // Autonomous Driving Sandbox (X in [+1.50, +5.10], Y in [-5.90, -2.90])
  makeBoxObs(+1.48, +5.12, -5.92, -2.88),
  // Dual Robotic Arm Bench (X in [-5.10, -1.90], Y in [-8.55, -7.55])
  makeBoxObs(-5.12, -1.88, -8.57, -7.53),
  // Dual Circular Robot Podiums (X in [+1.65, +5.05], Y in [-8.80, -7.30])
  makeBoxObs(+1.63, +3.17, -8.82, -7.28),
  makeBoxObs(+3.53, +5.07, -8.82, -7.28),
];

function isBlockedXZ(x, z) {
  if (x < ROOM_BOUNDS.minX || x > ROOM_BOUNDS.maxX || z < ROOM_BOUNDS.minZ || z > ROOM_BOUNDS.maxZ) {
    return true;
  }
  for (let i = 0; i < OBSTACLE_BOXES.length; i++) {
    const b = OBSTACLE_BOXES[i];
    const cx = x < b.minX ? b.minX : (x > b.maxX ? b.maxX : x);
    const cz = z < b.minZ ? b.minZ : (z > b.maxZ ? b.maxZ : z);
    const dx = x - cx;
    const dz = z - cz;
    if (dx * dx + dz * dz < BODY_RADIUS * BODY_RADIUS) return true;
  }
  return false;
}

function slideMoveXZ(curX, curZ, dx, dz) {
  const dist = Math.hypot(dx, dz);
  if (dist < 1e-6) return { x: curX, z: curZ };
  const steps = Math.max(1, Math.ceil(dist / 0.04));
  const sx = dx / steps;
  const sz = dz / steps;
  let x = curX, z = curZ;
  for (let i = 0; i < steps; i++) {
    if (!isBlockedXZ(x + sx, z + sz)) {
      x += sx; z += sz;
    } else if (!isBlockedXZ(x + sx, z)) {
      x += sx;
    } else if (!isBlockedXZ(x, z + sz)) {
      z += sz;
    } else {
      break;
    }
  }
  return { x, z };
}

function yawPitchFromLook(fromVec, toVec, maxPitch = MAX_PITCH_RAD) {
  const dx = toVec.x - fromVec.x;
  const dy = toVec.y - fromVec.y;
  const dz = toVec.z - fromVec.z;
  const horiz = Math.max(1e-5, Math.hypot(dx, dz));
  const yaw = Math.atan2(-dx, -dz);
  const pitch = THREE.MathUtils.clamp(Math.atan2(dy, horiz), MIN_PITCH_RAD, maxPitch);
  return { yaw, pitch };
}

// =============================================================================
// Scene & Renderer Setup
// =============================================================================
const host = document.getElementById('canvas-host');
const loadingBadge = document.getElementById('loading-badge');
const modeBadge = document.getElementById('mode-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statCalls = document.getElementById('stat-calls');
const statCol = document.getElementById('stat-col');
const statFov = document.getElementById('stat-fov');

if (new URLSearchParams(window.location.search).get('clean') === '1') {
  document.body.classList.add('clean-ui');
}

const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.06;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
host.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xd5dce5);

const camera = new THREE.PerspectiveCamera(DEFAULT_FOV, window.innerWidth / window.innerHeight, 0.08, 160);

// Uniform soft greybox lighting (Stage 1: clear volume distinction, no heavy baking)
const hemiLight = new THREE.HemisphereLight(0xf6f9ff, 0x9aa4b2, 1.15);
hemiLight.position.set(0, 12, 0);
scene.add(hemiLight);

const dirKey = new THREE.DirectionalLight(0xffffff, 0.95);
dirKey.position.set(-14, 16, 6);
dirKey.castShadow = true;
dirKey.shadow.mapSize.set(2048, 2048);
dirKey.shadow.camera.left = -14;
dirKey.shadow.camera.right = 14;
dirKey.shadow.camera.top = 14;
dirKey.shadow.camera.bottom = -14;
dirKey.shadow.bias = -0.0005;
scene.add(dirKey);

const dirFill = new THREE.DirectionalLight(0xeef4ff, 0.45);
dirFill.position.set(10, 8, -10);
scene.add(dirFill);

const upBounce = new THREE.DirectionalLight(0xf4f7fb, 0.35);
upBounce.position.set(0, -6, 0);
scene.add(upBounce);

// OrbitControls (only enabled in 01_top / 02_iso overview modes!)
const orbit = new OrbitControls(camera, renderer.domElement);
orbit.enableDamping = true;
orbit.dampingFactor = 0.08;
orbit.maxDistance = 50;
orbit.minDistance = 2.0;
orbit.enabled = false;

// =============================================================================
// Toggleable GLB Groups & State
// =============================================================================
let groupCeiling = null;
let groupHumans = null;
let groupCol060 = null;
let groupCol085 = null;

let userCeilingWanted = true;
let humansVisible = false; // HIDDEN BY DEFAULT!
let activeColVariant = 'D060';
let activeMode = 'fp';     // 'fp' | 'orbit'
let activeEyeHeight = EYE_HEIGHT;
let allowHighPitch = false;

// First-person state
let yaw = 0, pitch = 0;
let targetYaw = 0, targetPitch = 0;
let targetFov = DEFAULT_FOV;
const keys = new Set();
let velX = 0, velZ = 0;

function syncToggleGroups() {
  const isOverview = activeMode === 'orbit';
  if (groupCeiling) groupCeiling.visible = isOverview ? false : userCeilingWanted;
  if (groupHumans) groupHumans.visible = humansVisible;
  if (groupCol060) groupCol060.visible = activeColVariant === 'D060';
  if (groupCol085) groupCol085.visible = activeColVariant === 'D085';

  const btnCeil = document.getElementById('btn-ceiling');
  const ceilShown = groupCeiling ? groupCeiling.visible : userCeilingWanted;
  btnCeil.textContent = ceilShown ? '吊顶：显示 (C)' : '吊顶：隐藏 (C)';
  btnCeil.classList.toggle('toggle-on', ceilShown);

  const btnHum = document.getElementById('btn-humans');
  btnHum.textContent = humansVisible ? '1.70m 人体标尺：显示 (P)' : '1.70m 人体标尺：隐藏 (P)';
  btnHum.classList.toggle('toggle-on', humansVisible);

  document.getElementById('btn-col-060').classList.toggle('active', activeColVariant === 'D060');
  document.getElementById('btn-col-085').classList.toggle('active', activeColVariant === 'D085');
  statCol.textContent = activeColVariant === 'D060' ? 'Ø0.60m' : 'Ø0.85m';
}

function applyPreset(key) {
  const p = PRESETS[key];
  if (!p) return;
  activeMode = p.mode;
  velX = 0; velZ = 0;

  document.querySelectorAll('[data-cam]').forEach((b) => {
    b.classList.toggle('active', b.dataset.cam === key);
  });

  if (p.mode === 'orbit') {
    orbit.enabled = true;
    camera.fov = p.fov;
    targetFov = p.fov;
    camera.updateProjectionMatrix();
    camera.position.copy(p.pos);
    orbit.target.copy(p.target);
    orbit.update();
    modeBadge.textContent = '全局轨道俯视';
    modeBadge.classList.add('orbit');
  } else {
    orbit.enabled = false;
    activeEyeHeight = p.eyeHeight ?? EYE_HEIGHT;
    allowHighPitch = Boolean(p.allowHighPitch);
    camera.position.copy(p.pos);
    const maxP = allowHighPitch ? UPWARD_MAX_PITCH_RAD : MAX_PITCH_RAD;
    const yp = yawPitchFromLook(p.pos, p.target, maxP);
    yaw = targetYaw = yp.yaw;
    pitch = targetPitch = yp.pitch;
    camera.fov = targetFov = THREE.MathUtils.clamp(p.fov, MIN_FOV, MAX_FOV);
    camera.updateProjectionMatrix();
    camera.rotation.set(pitch, yaw, 0, 'YXZ');
    modeBadge.textContent = activeEyeHeight < 1.3 ? '第一人称坐姿 1.18m' : '第一人称漫游 1.60m';
    modeBadge.classList.remove('orbit');
  }
  statFov.textContent = `${Math.round(camera.fov)}°`;
  syncToggleGroups();
}

// =============================================================================
// 6B-R1 First-Person In-Place Look (Mouse Left-Drag / 1-Finger Touch) + Pure FOV Wheel
// =============================================================================
const dom = renderer.domElement;
const activeTouches = new Map();
let lookDragId = null;
let lastLookX = 0, lastLookY = 0;
let lastPinchDist = null;

dom.addEventListener('pointerdown', (e) => {
  if (activeMode !== 'fp') return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (activeTouches.size === 1) {
    lookDragId = e.pointerId;
    lastLookX = e.clientX;
    lastLookY = e.clientY;
    lastPinchDist = null;
  } else if (activeTouches.size === 2) {
    lookDragId = null;
    const pts = Array.from(activeTouches.values());
    lastPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
  }
});

dom.addEventListener('pointermove', (e) => {
  if (activeMode !== 'fp' || !activeTouches.has(e.pointerId)) return;
  activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });

  if (activeTouches.size === 2) {
    const pts = Array.from(activeTouches.values());
    const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    if (lastPinchDist !== null) {
      targetFov = THREE.MathUtils.clamp(targetFov + (lastPinchDist - dist) * 0.08, MIN_FOV, MAX_FOV);
    }
    lastPinchDist = dist;
    return;
  }

  if (e.pointerId !== lookDragId) return;
  const dx = e.clientX - lastLookX;
  const dy = e.clientY - lastLookY;
  lastLookX = e.clientX;
  lastLookY = e.clientY;
  if (Math.abs(dx) + Math.abs(dy) < 0.5) return;

  const sens = e.pointerType === 'touch' ? LOOK_SENS_TOUCH : LOOK_SENS_MOUSE;
  // Exact 6B-R1 intuitive drag: LEFT(dx<0)->yaw+, RIGHT(dx>0)->yaw-, UP(dy<0)->pitch+, DOWN(dy>0)->pitch-
  const maxP = allowHighPitch ? UPWARD_MAX_PITCH_RAD : MAX_PITCH_RAD;
  targetYaw -= dx * sens;
  targetPitch = THREE.MathUtils.clamp(targetPitch - dy * sens, MIN_PITCH_RAD, maxP);
});

function releasePointer(e) {
  activeTouches.delete(e.pointerId);
  if (e.pointerId === lookDragId) lookDragId = null;
  if (activeTouches.size < 2) lastPinchDist = null;
}
dom.addEventListener('pointerup', releasePointer);
dom.addEventListener('pointercancel', releasePointer);
dom.addEventListener('pointerleave', releasePointer);

dom.addEventListener('wheel', (e) => {
  if (activeMode !== 'fp') return;
  e.preventDefault();
  const step = Math.sign(e.deltaY) * Math.min(4.5, Math.max(1.8, Math.abs(e.deltaY) * 0.025));
  targetFov = THREE.MathUtils.clamp(targetFov + step, MIN_FOV, MAX_FOV);
}, { passive: false });

// Keyboard controls: WASD walking + C ceiling + P humans + D columns + H clean UI
window.addEventListener('keydown', (e) => {
  if (e.target && ['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
  const k = e.key.toLowerCase();
  if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
    keys.add(k);
    if (activeMode === 'fp' && activeEyeHeight < 1.5) {
      activeEyeHeight = EYE_HEIGHT;
      modeBadge.textContent = '第一人称漫游 1.60m';
    }
  } else if (k === 'h') {
    document.body.classList.toggle('clean-ui');
  } else if (k === 'c') {
    userCeilingWanted = !userCeilingWanted;
    if (groupCeiling && activeMode === 'orbit') groupCeiling.visible = userCeilingWanted;
    syncToggleGroups();
  } else if (k === 'p') {
    humansVisible = !humansVisible;
    syncToggleGroups();
  } else if (k === 'd') {
    activeColVariant = activeColVariant === 'D060' ? 'D085' : 'D060';
    syncToggleGroups();
  }
});

window.addEventListener('keyup', (e) => {
  keys.delete(e.key.toLowerCase());
});

// UI Buttons
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => applyPreset(btn.dataset.cam));
});
document.getElementById('btn-ceiling').addEventListener('click', () => {
  userCeilingWanted = !userCeilingWanted;
  if (activeMode === 'orbit' && groupCeiling) {
    groupCeiling.visible = userCeilingWanted;
    const btnCeil = document.getElementById('btn-ceiling');
    btnCeil.textContent = userCeilingWanted ? '吊顶：显示 (C)' : '吊顶：隐藏 (C)';
    btnCeil.classList.toggle('toggle-on', userCeilingWanted);
  } else {
    syncToggleGroups();
  }
});
document.getElementById('btn-humans').addEventListener('click', () => {
  humansVisible = !humansVisible;
  syncToggleGroups();
});
document.getElementById('btn-col-060').addEventListener('click', () => {
  activeColVariant = 'D060';
  syncToggleGroups();
});
document.getElementById('btn-col-085').addEventListener('click', () => {
  activeColVariant = 'D085';
  syncToggleGroups();
});
document.getElementById('btn-clean').addEventListener('click', () => {
  document.body.classList.toggle('clean-ui');
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// =============================================================================
// Load Stage 1 Blockout GLB
// =============================================================================
const loader = new GLTFLoader();
let totalSceneTris = 0;

loader.load(
  './models/ai_stage01_blockout.glb',
  (gltf) => {
    const model = gltf.scene;
    scene.add(model);

    model.traverse((obj) => {
      const n = obj.name || '';
      if (n === 'Ceiling_System_Root') groupCeiling = obj;
      if (n === 'Scale_Reference_Humans_Root') groupHumans = obj;
      if (n === 'Columns_D060_Root') groupCol060 = obj;
      if (n === 'Columns_D085_Root') groupCol085 = obj;

      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        if (obj.material && obj.material.transparent) {
          obj.castShadow = false;
          obj.material.depthWrite = false;
        }
        const geo = obj.geometry;
        if (geo) {
          totalSceneTris += geo.index ? geo.index.count / 3 : (geo.attributes.position ? geo.attributes.position.count / 3 : 0);
        }
      }
    });

    // Apply initial preset (03 Entrance 1.60m panorama, D060 active, Humans hidden)
    applyPreset('03_entrance');
    loadingBadge.style.display = 'none';

    // Expose inspection API for automated verification
    window.__AI_LAB_STAGE01__ = {
      applyPreset,
      setColumnVariant: (v) => { activeColVariant = v; syncToggleGroups(); },
      setHumansVisible: (v) => { humansVisible = Boolean(v); syncToggleGroups(); },
      setCeilingVisible: (v) => { userCeilingWanted = Boolean(v); syncToggleGroups(); },
      getStats: () => ({
        tris: renderer.info.render.triangles,
        calls: renderer.info.render.calls,
        totalSceneTris: Math.round(totalSceneTris),
        mode: activeMode,
        colVariant: activeColVariant,
        humansVisible,
        fov: Number(camera.fov.toFixed(1)),
        pos: camera.position.toArray().map((n) => Number(n.toFixed(3))),
      }),
    };
  },
  undefined,
  (err) => {
    console.error('Failed to load ai_stage01_blockout.glb:', err);
    loadingBadge.textContent = 'GLB 加载失败，请检查控制台日志';
  }
);

// =============================================================================
// Main Animation Loop
// =============================================================================
let lastTime = performance.now();
let fpsFrames = 0;
let fpsAccum = 0;

function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min(0.05, (now - lastTime) / 1000);
  lastTime = now;

  if (activeMode === 'orbit') {
    orbit.update();
  } else {
    // Smooth first-person rotation & FOV
    const damp = 1 - Math.exp(-16 * dt);
    yaw += (targetYaw - yaw) * damp;
    pitch += (targetPitch - pitch) * damp;
    const maxP = allowHighPitch ? UPWARD_MAX_PITCH_RAD : MAX_PITCH_RAD;
    pitch = THREE.MathUtils.clamp(pitch, MIN_PITCH_RAD, maxP);

    if (Math.abs(camera.fov - targetFov) > 0.02) {
      camera.fov += (targetFov - camera.fov) * damp;
      camera.updateProjectionMatrix();
      statFov.textContent = `${Math.round(camera.fov)}°`;
    }

    // Smooth WASD movement along camera yaw heading with indoor collision!
    let inFwd = 0, inStrafe = 0;
    if (keys.has('w') || keys.has('arrowup')) inFwd += 1;
    if (keys.has('s') || keys.has('arrowdown')) inFwd -= 1;
    if (keys.has('d') || keys.has('arrowright')) inStrafe += 1;
    if (keys.has('a') || keys.has('arrowleft')) inStrafe -= 1;

    const fwdX = -Math.sin(yaw), fwdZ = -Math.cos(yaw);
    const rightX = Math.cos(yaw), rightZ = -Math.sin(yaw);
    let wishX = fwdX * inFwd + rightX * inStrafe;
    let wishZ = fwdZ * inFwd + rightZ * inStrafe;
    const wLen = Math.hypot(wishX, wishZ);
    if (wLen > 1e-4) {
      wishX = (wishX / wLen) * MAX_SPEED;
      wishZ = (wishZ / wLen) * MAX_SPEED;
      const aStep = Math.min(1, ACCEL * dt);
      velX += (wishX - velX) * aStep;
      velZ += (wishZ - velZ) * aStep;
    } else {
      const dStep = Math.exp(-DECEL * dt);
      velX *= dStep;
      velZ *= dStep;
      if (Math.hypot(velX, velZ) < 0.01) { velX = 0; velZ = 0; }
    }

    if (velX !== 0 || velZ !== 0) {
      const next = slideMoveXZ(camera.position.x, camera.position.z, velX * dt, velZ * dt);
      camera.position.x = next.x;
      camera.position.z = next.z;
    }
    camera.position.y += (activeEyeHeight - camera.position.y) * Math.min(1, 10 * dt);
    camera.rotation.set(pitch, yaw, 0, 'YXZ');
  }

  renderer.render(scene, camera);

  fpsFrames += 1;
  fpsAccum += dt;
  if (fpsAccum >= 0.4) {
    const fps = Math.round(fpsFrames / fpsAccum);
    statFps.textContent = String(fps);
    statTris.textContent = renderer.info.render.triangles.toLocaleString();
    statCalls.textContent = String(renderer.info.render.calls);
    fpsFrames = 0;
    fpsAccum = 0;
  }
}

requestAnimationFrame(animate);
