import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const params = new URLSearchParams(window.location.search);
if (params.get('clean') === '1') {
  document.body.classList.add('clean-ui');
}

const host = document.getElementById('canvas-host');
const loadingBadge = document.getElementById('loading-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const statMats = document.getElementById('stat-mats');

// 1. Renderer & Color Management
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.94;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
host.appendChild(renderer.domElement);

// 2. Scene & Studio RoomEnvironment (crisp neutral studio tone so white industrial bevels & clear dome pop!)
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xcfd7e2);
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.78;

// 3. Camera & Unrestricted 360-degree OrbitControls (allows looking UP from underneath tables/stools!)
const camera = new THREE.PerspectiveCamera(40, window.innerWidth / window.innerHeight, 0.02, 80);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.25;
controls.maxDistance = 9.5;
controls.minPolarAngle = 0.04;
controls.maxPolarAngle = Math.PI * 0.96; // Allow upward inspection beneath stools & tabletop!

// 4. Balanced Studio Lighting
const hemi = new THREE.HemisphereLight(0xf6f9ff, 0xc9c4bc, 0.65);
scene.add(hemi);

const keyLight = new THREE.DirectionalLight(0xfffaf2, 1.55);
keyLight.position.set(3.2, 4.8, 3.6);
keyLight.castShadow = true;
keyLight.shadow.mapSize.set(2048, 2048);
keyLight.shadow.camera.near = 0.5;
keyLight.shadow.camera.far = 14;
const d = 2.6;
keyLight.shadow.camera.left = -d;
keyLight.shadow.camera.right = d;
keyLight.shadow.camera.top = d;
keyLight.shadow.camera.bottom = -d;
keyLight.shadow.bias = -0.0004;
keyLight.shadow.normalBias = 0.015;
scene.add(keyLight);

const fillLight = new THREE.DirectionalLight(0xeef5ff, 0.55);
fillLight.position.set(-3.8, 2.2, 1.8);
scene.add(fillLight);

const underBounce = new THREE.DirectionalLight(0xf5efe6, 0.35);
underBounce.position.set(0.0, -2.5, 1.4);
scene.add(underBounce);

// 5. Reference 600mm Floor Tile Plane (FrontSide only so upward underside views are NEVER blocked!)
const floorGroup = new THREE.Group();
const floorGeo = new THREE.PlaneGeometry(7.2, 6.0);
const floorMat = new THREE.MeshStandardMaterial({
  color: 0xd9d4cb,
  roughness: 0.72,
  metalness: 0.0,
  side: THREE.FrontSide,
});
const floorMesh = new THREE.Mesh(floorGeo, floorMat);
floorMesh.rotation.x = -Math.PI / 2;
floorMesh.receiveShadow = true;
floorGroup.add(floorMesh);

const gridHelper = new THREE.GridHelper(7.2, 12, 0x9aa2ab, 0xb8bec6);
gridHelper.position.y = 0.001;
floorGroup.add(gridHelper);
scene.add(floorGroup);

// 6. Camera Presets (note glTF Y-up: Blender (X, Y, Z) -> Three.js (X, Z, -Y))
const CAM_PRESETS = {
  full:  { pos: [2.95, 1.56, 3.68],  target: [0.00, 1.32, 0.00],  fov: 40 },
  arm:   { pos: [0.16, 1.90, 1.24],  target: [0.80, 1.76, 0.08],  fov: 32 },
  stool: { pos: [1.72, 0.22, 1.24],  target: [1.05, 0.30, 0.32],  fov: 36 },
  sink:  { pos: [0.64, 1.36, 1.02],  target: [0.00, 0.80, 0.02],  fov: 34 },
  table: { pos: [2.18, 0.78, 1.28],  target: [1.05, 0.52, 0.10],  fov: 34 },
  vent:  { pos: [-1.72, 1.72, 2.58], target: [-0.15, 1.66, 0.00], fov: 38 },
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
    t: 0,
    dur: 0.45,
    p0: camera.position.clone(),
    p1: new THREE.Vector3(...p.pos),
    t0: controls.target.clone(),
    t1: new THREE.Vector3(...p.target),
    f0: camera.fov,
    f1: p.fov,
  };
}

// 7. Wireframe Overlay Management
let wireframeOn = false;
const wireOverlays = [];
function toggleWireframe(forceState) {
  wireframeOn = typeof forceState === 'boolean' ? forceState : !wireframeOn;
  wireOverlays.forEach((o) => { o.visible = wireframeOn; });
  document.getElementById('btn-wire').classList.toggle('active', wireframeOn);
}

// 8. Load Local GLB Asset + Inspect Materials / Transparency Sorting
const GLB_URL = './models/stage02_hero_island.glb';
let heroModel = null;
let loadedTris = 0;

async function loadHeroIsland() {
  try {
    const headResp = await fetch(GLB_URL, { method: 'HEAD' });
    const sizeBytes = Number(headResp.headers.get('content-length') || 0);
    if (sizeBytes > 0) {
      statSize.textContent = (sizeBytes / (1024 * 1024)).toFixed(2) + ' MB';
    }
  } catch (_) {}

  const loader = new GLTFLoader();
  loader.load(
    GLB_URL,
    (gltf) => {
      heroModel = gltf.scene;
      const matSet = new Set();
      let triCount = 0;
      const wireMat = new THREE.MeshBasicMaterial({
        color: 0x0b3b5c,
        wireframe: true,
        transparent: true,
        opacity: 0.34,
        depthTest: true,
      });

      const meshes = [];
      heroModel.traverse((node) => {
        if (node.isMesh) meshes.push(node);
      });

      meshes.forEach((node) => {
        const geo = node.geometry;
        if (geo) {
          triCount += geo.index ? geo.index.count / 3 : geo.attributes.position.count / 3;
        }
        const mats = Array.isArray(node.material) ? node.material : [node.material];
        let isClearGlass = false;
        mats.forEach((m) => {
          if (!m) return;
          matSet.add(m.name || m.uuid);
          const mn = (m.name || '').toLowerCase();
          if (mn.includes('hood_clear') || mn.includes('glass_labware')) {
            isClearGlass = true;
            m.transparent = true;
            m.opacity = mn.includes('hood_clear') ? 0.30 : 0.34;
            m.roughness = 0.06;
            m.metalness = 0.0;
            m.depthWrite = false;
            m.side = THREE.FrontSide;
            m.envMapIntensity = 1.65;
          } else if (mn.includes('glass_top')) {
            m.transparent = true;
            m.opacity = 0.88;
            m.roughness = 0.06;
            m.envMapIntensity = 1.45;
          } else if (mn.includes('liquid_')) {
            m.transparent = true;
            m.opacity = 0.66;
            m.depthWrite = false;
          } else if (mn.includes('chrome')) {
            m.roughness = 0.08;
            m.metalness = 0.96;
            m.envMapIntensity = 1.45;
          }
        });
        node.castShadow = !isClearGlass;
        node.receiveShadow = true;
        if (isClearGlass) {
          node.renderOrder = 6;
        }

        // Lightweight toggleable wireframe overlay child (added outside traverse!)
        const wm = new THREE.Mesh(geo, wireMat);
        wm.visible = wireframeOn;
        wm.raycast = () => {};
        node.add(wm);
        wireOverlays.push(wm);
      });

      scene.add(heroModel);
      loadedTris = Math.round(triCount);
      statTris.textContent = loadedTris.toLocaleString();
      statMats.textContent = String(matSet.size);
      loadingBadge.style.display = 'none';

      const initCam = params.get('cam') || 'full';
      setPreset(initCam, true);
      if (params.get('wire') === '1') toggleWireframe(true);

      window.__STAGE02_READY__ = {
        tris: loadedTris,
        materials: matSet.size,
        setPreset: (k) => setPreset(k, true),
        setWire: (v) => toggleWireframe(Boolean(v)),
        setFloor: (v) => { floorGroup.visible = Boolean(v); },
        getMetrics: () => ({
          fps: Number(statFps.textContent) || 0,
          tris: loadedTris,
          calls: renderer.info.render.calls,
          materials: matSet.size,
        }),
      };
    },
    undefined,
    (err) => {
      loadingBadge.textContent = 'GLB 加载失败: ' + (err?.message || String(err));
      console.error('Stage02 GLB load error:', err);
    }
  );
}

// 9. UI Controls & Hotkeys
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-wire').addEventListener('click', () => toggleWireframe());
document.getElementById('btn-floor').addEventListener('click', (e) => {
  floorGroup.visible = !floorGroup.visible;
  e.currentTarget.classList.toggle('active', !floorGroup.visible);
});
document.getElementById('btn-clean').addEventListener('click', () => {
  document.body.classList.toggle('clean-ui');
});
window.addEventListener('keydown', (e) => {
  if (e.key === 'h' || e.key === 'H') document.body.classList.toggle('clean-ui');
  if (e.key === 'w' || e.key === 'W') toggleWireframe();
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// 10. Render Loop + Real-Time FPS / Draw Call Telemetry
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
loadHeroIsland();
requestAnimationFrame(animate);
