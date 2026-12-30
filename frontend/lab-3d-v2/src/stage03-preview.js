import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

const params = new URLSearchParams(window.location.search);
if (params.get('clean') === '1') {
  document.body.classList.add('clean-ui');
}

const host = document.getElementById('canvas-host');
const loadingBadge = document.getElementById('loading-badge');
const schemeBadge = document.getElementById('scheme-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

// 1. Renderer — Photographic AgX Contrast (Eliminates Washed-Out Grey Fog!)
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.62;
renderer.transmissionResolutionScale = 0.5;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
host.appendChild(renderer.domElement);

// Real WebGL Hardware GPU Detection
let unmaskedRenderer = 'Unknown WebGL Renderer';
try {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  unmaskedRenderer = (ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) || unmaskedRenderer;
} catch (_) {}
gpuLine.textContent = 'WebGL GPU: ' + unmaskedRenderer;

// 2. Scene & Camera
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc5ccd5);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.02, 80);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.22;
controls.maxDistance = 9.5;
controls.minPolarAngle = 0.04;
controls.maxPolarAngle = Math.PI * 0.96;

// 3. Photographic Directional Key-to-Fill Lighting Ratio (Identical Across Scheme A & Scheme B!)
const hemi = new THREE.HemisphereLight(0xeef4ff, 0x70675c, 0.14);
scene.add(hemi);

// Primary diagonal left-window daylight key casting tight crisp shadows across glass tabletop & warm ceramic tiles!
const winKey = new THREE.DirectionalLight(0xf6f9ff, 1.72);
winKey.position.set(-4.0, 3.8, 2.5);
winKey.castShadow = true;
winKey.shadow.mapSize.set(2048, 2048);
winKey.shadow.camera.near = 0.5;
winKey.shadow.camera.far = 13.5;
const sd = 2.15;
winKey.shadow.camera.left = -sd;
winKey.shadow.camera.right = sd;
winKey.shadow.camera.top = sd;
winKey.shadow.camera.bottom = -sd;
winKey.shadow.bias = -0.00022;
winKey.shadow.normalBias = 0.008;
scene.add(winKey);

// Subtle overhead ceiling specular support (keeps shadows anchored, never flattens contrast)
const ceilFill = new THREE.DirectionalLight(0xfffef8, 0.34);
ceilFill.position.set(1.2, 4.8, 1.4);
scene.add(ceilFill);

// Subtle cool rim separating white FUMEX molded arms from back wall
const rimLight = new THREE.DirectionalLight(0xdce8f8, 0.22);
rimLight.position.set(2.6, 2.4, -3.2);
scene.add(rimLight);

// 4. Warm Sandy-Beige 600mm Ceramic Lab Floor (Ref 4) + Clean Modern Lab Walls
const texLoader = new THREE.TextureLoader();
function loadTileTex(url, isColor) {
  const t = texLoader.load(url);
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(7, 6);
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  if (isColor) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const roomGroup = new THREE.Group();
const floorMat = new THREE.MeshStandardMaterial({
  color: new THREE.Color(0.84, 0.81, 0.76), // Warm Ref-4 sandy-beige ceramic luminance (eliminates pale floor washout!)
  map: loadTileTex('./textures/stage03/floor_tile_albedo.png', true),
  roughnessMap: loadTileTex('./textures/stage03/floor_tile_rough.png', false),
  normalMap: loadTileTex('./textures/stage03/floor_tile_norm.png', false),
  normalScale: new THREE.Vector2(0.65, 0.65),
  roughness: 1.0,
  metalness: 0.0,
  envMapIntensity: 0.80,
  side: THREE.FrontSide,
});
const floorMesh = new THREE.Mesh(new THREE.PlaneGeometry(8.4, 7.2), floorMat);
floorMesh.rotation.x = -Math.PI / 2;
floorMesh.receiveShadow = true;
roomGroup.add(floorMesh);

// Clean warm-neutral architectural walls with subtle shading gradient & real dark aluminum cabinet mullions behind island
const wallMat = new THREE.MeshStandardMaterial({
  color: 0xd0d4d3,
  roughness: 0.90,
  metalness: 0.0,
  envMapIntensity: 0.28,
});
const baseMat = new THREE.MeshStandardMaterial({ color: 0x22272e, roughness: 0.65 });
const mullMat = new THREE.MeshStandardMaterial({ color: 0x2d3540, roughness: 0.42, metalness: 0.35 });
const wallH = 3.28;

const backWall = new THREE.Mesh(new THREE.PlaneGeometry(10.0, wallH), wallMat);
backWall.position.set(0, wallH / 2, -3.4);
backWall.receiveShadow = true;
roomGroup.add(backWall);

const sideWallR = new THREE.Mesh(new THREE.PlaneGeometry(8.0, wallH), wallMat);
sideWallR.position.set(4.8, wallH / 2, 0.0);
sideWallR.rotation.y = -Math.PI / 2;
roomGroup.add(sideWallR);

const backBase = new THREE.Mesh(new THREE.BoxGeometry(10.0, 0.10, 0.02), baseMat);
backBase.position.set(0, 0.05, -3.39);
roomGroup.add(backBase);

// Architectural glass-cabinet / partition mullion reference lines behind island (proves crystal-clear PC hood see-through!)
const wainscot = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.030, 0.022), mullMat);
wainscot.position.set(0, 1.48, -3.385);
roomGroup.add(wainscot);
for (const wx of [-1.2, 0.0, 1.2, 2.4]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.030, 1.55, 0.022), mullMat);
  post.position.set(wx, 2.25, -3.385);
  roomGroup.add(post);
}
const topRail = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.030, 0.022), mullMat);
topRail.position.set(0, 2.98, -3.385);
roomGroup.add(topRail);
scene.add(roomGroup);

// 5. PRECISION GROUNDED CONTACT AO SHADOW SYSTEM (ZERO Floating on Floor & Glass Tabletop!)
const aoRoundTex = texLoader.load('./textures/stage03/contact_ao_round.png');
const aoRectTex = texLoader.load('./textures/stage03/contact_ao_rect.png');

function makeContactMat(tex, opacity) {
  return new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    opacity,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -2,
    polygonOffsetUnits: -2,
  });
}

function addContactQuad(group, tex, w, d, x, y, z, yawRad, opacity) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), makeContactMat(tex, opacity));
  m.rotation.x = -Math.PI / 2;
  m.rotation.z = yawRad;
  m.position.set(x, y, z);
  m.renderOrder = 2;
  group.add(m);
}

// 5a. Floor Contact AO Group (shared identically by Scheme A & Scheme B!)
const floorContactGroup = new THREE.Group();
const offT = 0.86;
// Broad subtle ambient floor shadows under both student tables + sink cabinet plinth
addContactQuad(floorContactGroup, aoRectTex, 1.42, 0.82, -offT, 0.0012, 0.0, 0, 0.34);
addContactQuad(floorContactGroup, aoRectTex, 1.42, 0.82,  offT, 0.0012, 0.0, 0, 0.34);
addContactQuad(floorContactGroup, aoRectTex, 0.56, 0.72,  0.00, 0.0015, 0.0, 0, 0.74);
// 8 crisp circular contact AO pads right under all 8 table leveling feet!
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.105, 0.105, tx + sx * 0.568, 0.0018, sz * 0.262, 0, 0.72);
    }
  }
}
// 4 stools: 20 crisp individual rubber-foot contact AO pads + 4 soft hub ambient shadow pools!
const stoolSpecs = [
  [-offT - 0.30,  0.14,  16.0],
  [-offT + 0.28,  0.22, -12.0],
  [ offT - 0.29,  0.18,  22.0],
  [ offT + 0.30,  0.44, -26.0],
];
for (const [sx, sz, yawDeg] of stoolSpecs) {
  addContactQuad(floorContactGroup, aoRoundTex, 0.56, 0.56, sx, 0.0014, sz, 0, 0.34);
  const yawRad = THREE.MathUtils.degToRad(yawDeg);
  for (let k = 0; k < 5; k++) {
    const a = k * (2 * Math.PI / 5) + yawRad;
    const fx = sx + 0.22 * Math.cos(a);
    const fz = sz - 0.22 * Math.sin(a);
    addContactQuad(floorContactGroup, aoRoundTex, 0.082, 0.082, fx, 0.0020, fz, 0, 0.74);
  }
}
scene.add(floorContactGroup);

// 5b. Glass Tabletop Contact AO Group (visible ONLY in Scheme B under Blue Retort Stand & Black Tripod!)
const tableContactGroupB = new THREE.Group();
// Blue Retort Stand base at Station_L (-0.86) + local (-0.20, -0.02) -> Three.js (-1.06, 0.7806, +0.02), yaw=+5 deg
addContactQuad(tableContactGroupB, aoRectTex, 0.190, 0.265, -1.06, 0.7808, 0.02, THREE.MathUtils.degToRad(5.0), 0.64);
// Black Tripod 3 rubber feet at Station_L (-0.86) + local (+0.20, -0.03) -> Three.js (-0.66, 0.7808, +0.03), yaw=-11 deg
const tpYaw = THREE.MathUtils.degToRad(-11.0);
addContactQuad(tableContactGroupB, aoRoundTex, 0.22, 0.22, -0.66, 0.7805, 0.03, 0, 0.20);
for (let k = 0; k < 3; k++) {
  const a = k * (2 * Math.PI / 3) + 0.38 + tpYaw;
  const fx = -0.66 + 0.098 * Math.cos(a);
  const fz =  0.03 - 0.098 * Math.sin(a);
  addContactQuad(tableContactGroupB, aoRoundTex, 0.044, 0.044, fx, 0.7809, fz, 0, 0.66);
}
scene.add(tableContactGroupB);

// 6. Camera Presets (100% Identical Framing Across Scheme A & Scheme B!)
const CAM_PRESETS = {
  full:          { pos: [2.98, 1.54, 3.84],  target: [0.00, 1.36, 0.00],  fov: 38 },
  ref4_angle:    { pos: [2.35, 1.48, 2.75],  target: [-0.20, 0.88, 0.00], fov: 36 },
  glass_contact: { pos: [-0.15, 1.12, 1.12], target: [-0.84, 0.80, 0.02], fov: 30 },
  chrome_ground: { pos: [1.78, 0.44, 1.74],  target: [0.56, 0.32, 0.14],  fov: 36 },
  fumex_hood:    { pos: [0.16, 2.02, 1.46],  target: [0.68, 1.94, 0.04],  fov: 32 },
  vent:          { pos: [-1.45, 2.38, 2.28], target: [-0.05, 2.66, 0.08], fov: 34 },
};

let camAnim = null;
function setPreset(name, instant = false) {
  const p = CAM_PRESETS[name] || CAM_PRESETS.full;
  document.querySelectorAll('[data-cam]').forEach((b) => {
    b.classList.toggle('active', b.dataset.cam === name);
  });
  if (instant) {
    camera.fov = p.fov;
    camera.updateProjectionMatrix();
    camera.position.set(...p.pos);
    controls.target.set(...p.target);
    controls.update();
    camAnim = null;
    return;
  }
  camAnim = {
    t: 0, dur: 0.42,
    p0: camera.position.clone(), p1: new THREE.Vector3(...p.pos),
    t0: controls.target.clone(), t1: new THREE.Vector3(...p.target),
    f0: camera.fov, f1: p.fov,
  };
}

// 7. High-Contrast Physical Material Calibration (Matches Ref 4 & Ref 2 Directly!)
function calibrateStage03Materials(root) {
  const meshes = [];
  root.traverse((n) => { if (n.isMesh) meshes.push(n); });
  let tris = 0;
  let verts = 0;

  meshes.forEach((node) => {
    const geo = node.geometry;
    if (geo) {
      tris += geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3;
      verts += geo.attributes.position ? geo.attributes.position.count : 0;
    }
    const mats = Array.isArray(node.material) ? node.material : [node.material];
    let isTransmissive = false;

    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();

      if (mn.includes('hood_clear_pc')) {
        isTransmissive = true;
        m.color.setRGB(0.99, 0.996, 1.0);
        m.transparent = false;
        m.opacity = 1.0;
        m.transmission = 0.95;
        m.ior = 1.58;
        m.thickness = 0.008;
        m.roughness = 0.036;
        m.metalness = 0.0;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.018;
        m.attenuationColor = new THREE.Color(0xf4fbff);
        m.attenuationDistance = 0.95;
        m.envMapIntensity = 1.65;
      } else if (mn.includes('glass_top')) {
        // Ref 4 signature: cool cyan-grey tempered glass with RAZOR-SHARP rectangular ceiling LED reflections!
        isTransmissive = true;
        m.color.setRGB(0.78, 0.92, 0.90);
        m.transparent = false;
        m.opacity = 1.0;
        m.transmission = 0.66;
        m.ior = 1.52;
        m.thickness = 0.014;
        m.roughness = 0.018;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.015;
        m.attenuationColor = new THREE.Color(0xa2d6ce);
        m.attenuationDistance = 0.12;
        m.envMapIntensity = 1.95;
      } else if (mn.includes('glass_edge')) {
        // Deep vivid emerald-teal 12mm cut glass bevel edge!
        m.color.setRGB(0.045, 0.30, 0.25);
        m.roughness = 0.05;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.025;
        m.envMapIntensity = 1.45;
      } else if (mn.includes('chrome_mirror')) {
        // Real electroplated stainless/chrome reflectance (~0.66-0.72) -> deep dark reflection contrast + blazing LED highlights (Ref 4!)
        m.color.setRGB(0.66, 0.68, 0.72);
        m.metalness = 1.0;
        m.roughness = 0.045;
        m.envMapIntensity = 1.28;
      } else if (mn.includes('arm_aluminum') || mn.includes('steel_profile') || mn.includes('hardware_metal')) {
        m.envMapIntensity = 1.25;
      } else if (mn.includes('faucet_epoxywhite')) {
        m.roughness = 0.10;
        m.clearcoat = 0.95;
        m.clearcoatRoughness = 0.03;
        m.envMapIntensity = 1.35;
      } else if (mn.includes('arm_joint_white_pp')) {
        m.envMapIntensity = 0.85;
      } else if (mn.includes('sink_epoxy_composite')) {
        m.envMapIntensity = 0.95;
      } else {
        m.envMapIntensity = 0.92;
      }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive;
    node.receiveShadow = true;
  });

  return { tris: Math.round(tris), verts: Math.round(verts) };
}

// 8. Identical-Parameter Scheme A / Scheme B / Stage 2 Switcher
const HDR_URL = './textures/stage03/lab_test_env.hdr';
const MODEL_URLS = {
  a:      './models/stage03_scheme_a_empty.glb',
  b:      './models/stage03_scheme_b_minimal.glb',
  stage2: './models/stage02_hero_island.glb',
};
const SCHEME_LABELS = {
  a:      '方案 A：纯净空台',
  b:      '方案 B：轻度陈设',
  stage2: '阶段 2 基准对比',
};

const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();

const initSchemeParam = (params.get('scheme') || 'b').toLowerCase();
let activeScheme = MODEL_URLS[initSchemeParam] ? initSchemeParam : 'b';
const loadedSchemes = {};
let hdrBytes = 0;

async function fetchSize(url) {
  try {
    const r = await fetch(url, { method: 'HEAD' });
    return Number(r.headers.get('content-length') || 0);
  } catch (_) { return 0; }
}
const loadGltfAsync = (url) => new Promise((res, rej) => new GLTFLoader().load(url, res, undefined, rej));
const loadHdrAsync  = (url) => new Promise((res, rej) => new HDRLoader().load(url, res, undefined, rej));

async function switchScheme(key) {
  if (!MODEL_URLS[key]) key = 'b';
  activeScheme = key;
  document.getElementById('btn-scheme-a').classList.toggle('active', key === 'a');
  document.getElementById('btn-scheme-b').classList.toggle('active', key === 'b');
  document.getElementById('btn-stage2').classList.toggle('active', key === 'stage2');
  schemeBadge.textContent = SCHEME_LABELS[key];

  if (!loadedSchemes[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = '正在加载 ' + SCHEME_LABELS[key] + '...';
    const url = MODEL_URLS[key];
    const [glbBytes, gltf] = await Promise.all([fetchSize(url), loadGltfAsync(url)]);
    const root = gltf.scene;
    let counts;
    if (key === 'stage2') {
      let tris = 0, verts = 0;
      root.traverse((n) => {
        if (!n.isMesh) return;
        const g = n.geometry;
        if (g) {
          tris += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
          verts += g.attributes.position ? g.attributes.position.count : 0;
        }
        const ms = Array.isArray(n.material) ? n.material : [n.material];
        let isClear = false;
        ms.forEach((m) => {
          if (!m) return;
          const mn = (m.name || '').toLowerCase();
          if (mn.includes('hood_clear') || mn.includes('glass_labware')) {
            isClear = true; m.transparent = true; m.opacity = 0.30; m.depthWrite = false;
          } else if (mn.includes('glass_top')) {
            m.transparent = true; m.opacity = 0.88;
          }
        });
        n.castShadow = !isClear;
        n.receiveShadow = true;
      });
      counts = { tris: Math.round(tris), verts: Math.round(verts) };
    } else {
      counts = calibrateStage03Materials(root);
    }
    root.visible = false;
    scene.add(root);
    loadedSchemes[key] = { root, counts, glbBytes };
    loadingBadge.style.display = 'none';
  }

  Object.entries(loadedSchemes).forEach(([k, v]) => { v.root.visible = (k === key); });
  // Tabletop contact AO applies ONLY to Scheme B's Retort Stand & Tripod!
  tableContactGroupB.visible = (key === 'b');

  const cur = loadedSchemes[key];
  statTris.textContent = cur.counts.tris.toLocaleString();
  statVerts.textContent = cur.counts.verts.toLocaleString();
  statSize.textContent = (cur.glbBytes / (1024 * 1024)).toFixed(2) + ' MB';
}

async function init() {
  try {
    hdrBytes = await fetchSize(HDR_URL);
    const hdrTex = await loadHdrAsync(HDR_URL);
    hdrTex.mapping = THREE.EquirectangularReflectionMapping;
    const envRT = pmrem.fromEquirectangular(hdrTex);
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.90;
    hdrTex.dispose();

    await switchScheme(activeScheme);
    setPreset(params.get('cam') || 'full', true);

    window.__STAGE03_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchScheme: (k) => switchScheme(k),
      getMetrics: () => {
        const cur = loadedSchemes[activeScheme];
        return {
          scheme: activeScheme,
          fps: Number(statFps.textContent) || 0,
          tris: cur?.counts?.tris || 0,
          verts: cur?.counts?.verts || 0,
          calls: renderer.info.render.calls,
          glbBytes: cur?.glbBytes || 0,
          hdrBytes,
          gpu: unmaskedRenderer,
        };
      },
    };
  } catch (err) {
    loadingBadge.textContent = 'Stage 3 加载失败: ' + (err?.message || String(err));
    console.error('Stage03 init error:', err);
  }
}

// 9. Controls & Hotkeys
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-scheme-a').addEventListener('click', () => switchScheme('a'));
document.getElementById('btn-scheme-b').addEventListener('click', () => switchScheme('b'));
document.getElementById('btn-stage2').addEventListener('click', () => switchScheme('stage2'));
document.getElementById('btn-clean').addEventListener('click', () => document.body.classList.toggle('clean-ui'));
window.addEventListener('keydown', (e) => {
  if (e.key === 'h' || e.key === 'H') document.body.classList.toggle('clean-ui');
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// 10. Render Loop & Live Telemetry
let lastT = performance.now();
let fpsFrames = 0;
let fpsAccum = 0;

function animate(now) {
  requestAnimationFrame(animate);
  const dt = Math.min((now - lastT) / 1000, 0.1);
  lastT = now;

  if (camAnim) {
    camAnim.t += dt;
    const u = Math.min(camAnim.t / camAnim.dur, 1);
    const e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
    camera.position.lerpVectors(camAnim.p0, camAnim.p1, e);
    controls.target.lerpVectors(camAnim.t0, camAnim.t1, e);
    camera.fov = camAnim.f0 + (camAnim.f1 - camAnim.f0) * e;
    camera.updateProjectionMatrix();
    if (u >= 1) camAnim = null;
  }

  controls.update();
  renderer.render(scene, camera);

  fpsFrames++;
  fpsAccum += dt;
  if (fpsAccum >= 0.45) {
    const fps = Math.round(fpsFrames / fpsAccum);
    statFps.textContent = String(fps);
    statFps.className = 'stat-val ' + (fps >= 45 ? 'good' : '');
    statCalls.textContent = String(renderer.info.render.calls);
    fpsFrames = 0;
    fpsAccum = 0;
  }
}

setPreset('full', true);
init();
requestAnimationFrame(animate);
