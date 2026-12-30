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
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

// 1. Renderer with AgX Tone Mapping (calibrated to avoid high-key washout & boost Intel UHD 630 FPS!)
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = 0.58;
renderer.transmissionResolutionScale = 0.5;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
host.appendChild(renderer.domElement);

// Query real WebGL renderer hardware string
let unmaskedRenderer = 'Unknown WebGL Renderer';
try {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  if (ext) {
    unmaskedRenderer = gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) || unmaskedRenderer;
  } else {
    unmaskedRenderer = gl.getParameter(gl.RENDERER) || unmaskedRenderer;
  }
} catch (_) {}
gpuLine.textContent = 'WebGL GPU: ' + unmaskedRenderer;

// 2. Scene & Camera
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc8d0da);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.02, 80);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.22;
controls.maxDistance = 9.5;
controls.minPolarAngle = 0.04;
controls.maxPolarAngle = Math.PI * 0.96;

// 3. Calibrated Physical Studio Lighting (Matches Cycles Window-Left + Ceiling LED HDRI without blowout!)
const hemi = new THREE.HemisphereLight(0xf2f6ff, 0x9b9286, 0.16);
scene.add(hemi);

const winKey = new THREE.DirectionalLight(0xf4f8ff, 0.95);
winKey.position.set(-4.2, 3.6, 2.2);
winKey.castShadow = true;
winKey.shadow.mapSize.set(1024, 1024);
winKey.shadow.camera.near = 0.5;
winKey.shadow.camera.far = 15;
const sd = 2.6;
winKey.shadow.camera.left = -sd;
winKey.shadow.camera.right = sd;
winKey.shadow.camera.top = sd;
winKey.shadow.camera.bottom = -sd;
winKey.shadow.bias = -0.0004;
winKey.shadow.normalBias = 0.015;
scene.add(winKey);

const ceilFill = new THREE.DirectionalLight(0xfffef8, 0.44);
ceilFill.position.set(1.6, 4.8, 1.8);
scene.add(ceilFill);

const rimLight = new THREE.DirectionalLight(0xeef4ff, 0.26);
rimLight.position.set(2.4, 2.2, -3.4);
scene.add(rimLight);

// 4. Newly-Built School Lab 600mm Ceramic Tiled Floor + Clean Neutral Wrap Walls (FrontSide so underside view stays open!)
const texLoader = new THREE.TextureLoader();
function loadTileTex(url, isColor) {
  const t = texLoader.load(url);
  t.wrapS = THREE.RepeatWrapping;
  t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(7, 6); // 8.4m x 7.2m / 1.2m (2x600mm tiles per texture) = exact 600mm tiles!
  t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  if (isColor) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const roomGroup = new THREE.Group();
const floorMat = new THREE.MeshStandardMaterial({
  map: loadTileTex('./textures/stage03/floor_tile_albedo.png', true),
  roughnessMap: loadTileTex('./textures/stage03/floor_tile_rough.png', false),
  normalMap: loadTileTex('./textures/stage03/floor_tile_norm.png', false),
  normalScale: new THREE.Vector2(0.55, 0.55),
  roughness: 1.0,
  metalness: 0.0,
  envMapIntensity: 0.95,
  side: THREE.FrontSide,
});
const floorMesh = new THREE.Mesh(new THREE.PlaneGeometry(8.4, 7.2), floorMat);
floorMesh.rotation.x = -Math.PI / 2;
floorMesh.receiveShadow = true;
roomGroup.add(floorMesh);

// Subtle clean laboratory back & side walls with realistic dark aluminum lab cabinet mullion hint behind island
// (proves crystal-clear polycarbonate optical see-through without cartoonish placeholders!)
const wallMat = new THREE.MeshStandardMaterial({
  color: 0xd6dad9,
  roughness: 0.88,
  metalness: 0.0,
  envMapIntensity: 0.35,
});
const baseMat = new THREE.MeshStandardMaterial({ color: 0x262c34, roughness: 0.65 });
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

// Subtle dark-framed lab window / wainscoting rail on back wall for crisp see-through proof through PC dome hood
const mullMat = new THREE.MeshStandardMaterial({ color: 0x3b4450, roughness: 0.45, metalness: 0.3 });
const wainscot = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.032, 0.022), mullMat);
wainscot.position.set(0, 1.48, -3.385);
roomGroup.add(wainscot);
for (const wx of [-1.2, 0.0, 1.2, 2.4]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.032, 1.55, 0.022), mullMat);
  post.position.set(wx, 2.25, -3.385);
  roomGroup.add(post);
}
const topRail = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.032, 0.022), mullMat);
topRail.position.set(0, 2.98, -3.385);
roomGroup.add(topRail);

scene.add(roomGroup);

// 5. Camera Presets (glTF Y-up: Blender (X, Y, Z) -> Three.js (X, Z, -Y))
const CAM_PRESETS = {
  full:        { pos: [2.88, 1.56, 3.62],  target: [0.00, 1.32, 0.00],  fov: 38 },
  glass_top:   { pos: [1.98, 1.08, 1.18],  target: [0.96, 0.77, 0.00],  fov: 32 },
  pc_hood:     { pos: [0.10, 1.90, 1.16],  target: [0.80, 1.78, 0.06],  fov: 32 },
  chrome_sink: { pos: [0.86, 1.06, 1.54],  target: [0.20, 0.56, 0.02],  fov: 36 },
  apparatus:   { pos: [-0.56, 1.04, 0.80], target: [-0.66, 0.86, -0.04], fov: 28 },
  vent:        { pos: [-1.45, 2.38, 2.28], target: [-0.05, 2.66, 0.08], fov: 34 },
  stool_low:   { pos: [1.72, 0.22, 1.24],  target: [1.05, 0.30, 0.32],  fov: 36 },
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
    t: 0, dur: 0.45,
    p0: camera.position.clone(), p1: new THREE.Vector3(...p.pos),
    t0: controls.target.clone(), t1: new THREE.Vector3(...p.target),
    f0: camera.fov, f1: p.fov,
  };
}

// 6. Three.js <-> Blender Physical Material Calibration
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
    let isDecal = false;

    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();

      if (mn.includes('hood_clear_pc')) {
        // Crystal-clear polycarbonate dome hood: ZERO milky white fog, real optical refraction + crisp LED reflections!
        isTransmissive = true;
        m.color.setRGB(0.99, 0.996, 1.0);
        m.transparent = false; // Essential for Three.js physical transmission pass!
        m.opacity = 1.0;
        m.transmission = 0.95;
        m.ior = 1.58;
        m.thickness = 0.008;
        m.roughness = 0.042;
        m.metalness = 0.0;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.025;
        m.attenuationColor = new THREE.Color(0xf4fbff);
        m.attenuationDistance = 0.90;
        m.envMapIntensity = 1.55;
        m.depthWrite = true;
      } else if (mn.includes('glass_top')) {
        // 12mm tempered blue-green glass slab: reflects ceiling LEDs & windows AND transmits substrate core board!
        isTransmissive = true;
        m.color.setRGB(0.88, 0.97, 0.96);
        m.transparent = false;
        m.opacity = 1.0;
        m.transmission = 0.72;
        m.ior = 1.52;
        m.thickness = 0.014;
        m.roughness = 0.032;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.022;
        m.attenuationColor = new THREE.Color(0xcdeae5);
        m.attenuationDistance = 0.14;
        m.envMapIntensity = 1.60;
      } else if (mn.includes('glass_edge')) {
        m.color.setRGB(0.14, 0.44, 0.38);
        m.roughness = 0.08;
        m.clearcoat = 0.95;
        m.clearcoatRoughness = 0.04;
        m.envMapIntensity = 1.35;
      } else if (mn.includes('glass_labware')) {
        // Borosilicate glassware: crystal-clear refractive glass showing concave meniscus liquids inside!
        isTransmissive = true;
        m.color.setRGB(0.97, 0.996, 1.0);
        m.transparent = false;
        m.opacity = 1.0;
        m.transmission = 0.95;
        m.ior = 1.47;
        m.thickness = 0.004;
        m.roughness = 0.030;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.02;
        m.attenuationColor = new THREE.Color(0xf6ffff);
        m.attenuationDistance = 0.60;
        m.envMapIntensity = 1.50;
      } else if (mn.includes('liquid_')) {
        // Opaque-pass glossy liquid so Three.js physical transmission pass renders & refracts meniscus cleanly!
        m.transparent = false;
        m.transmission = 0.0;
        m.opacity = 1.0;
        m.roughness = 0.05;
        m.metalness = 0.04;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.02;
        m.envMapIntensity = 1.35;
      } else if (mn.includes('decal_beakerscale')) {
        isDecal = true;
        m.transparent = true;
        m.depthWrite = false;
        m.polygonOffset = true;
        m.polygonOffsetFactor = -2;
        m.polygonOffsetUnits = -2;
        m.roughness = 0.35;
        m.side = THREE.FrontSide;
      } else if (mn.includes('chrome_mirror')) {
        m.metalness = 1.0;
        m.envMapIntensity = 1.55;
      } else if (mn.includes('arm_aluminum') || mn.includes('steel_profile') || mn.includes('hardware_metal')) {
        m.envMapIntensity = 1.25;
      } else if (mn.includes('faucet_epoxywhite')) {
        m.roughness = 0.11;
        m.clearcoat = 0.92;
        m.clearcoatRoughness = 0.035;
        m.envMapIntensity = 1.30;
      } else if (mn.includes('sink_epoxy_composite')) {
        m.envMapIntensity = 0.90;
      } else {
        m.envMapIntensity = 1.0;
      }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive && !isDecal;
    node.receiveShadow = !isDecal;
    if (isDecal) {
      node.renderOrder = 12;
    }
  });

  return { tris: Math.round(tris), verts: Math.round(verts) };
}

// 7. Load Real Window/LED HDRI + Stage 3 PBR GLB (plus on-demand Stage 2 GLB for instant A/B compare!)
const HDR_URL = './textures/stage03/lab_test_env.hdr';
const GLB_S3_URL = './models/stage03_hero_island_pbr.glb';
const GLB_S2_URL = './models/stage02_hero_island.glb';

const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();

let activeModelKey = params.get('model') === 'stage2' ? 'stage2' : 'stage3';
const loadedModels = {};
let totalLoadedBytes = 0;

async function fetchSize(url) {
  try {
    const r = await fetch(url, { method: 'HEAD' });
    return Number(r.headers.get('content-length') || 0);
  } catch (_) { return 0; }
}

function loadGltfAsync(url) {
  return new Promise((resolve, reject) => {
    new GLTFLoader().load(url, resolve, undefined, reject);
  });
}

function loadHdrAsync(url) {
  return new Promise((resolve, reject) => {
    new HDRLoader().load(url, resolve, undefined, reject);
  });
}

async function switchModel(key) {
  activeModelKey = key;
  document.getElementById('btn-stage3').classList.toggle('active', key === 'stage3');
  document.getElementById('btn-stage2').classList.toggle('active', key === 'stage2');

  if (!loadedModels[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = key === 'stage3' ? '正在加载阶段 3 PBR 模型...' : '正在加载阶段 2 对比模型...';
    const url = key === 'stage3' ? GLB_S3_URL : GLB_S2_URL;
    const gltf = await loadGltfAsync(url);
    const root = gltf.scene;
    let counts;
    if (key === 'stage3') {
      counts = calibrateStage03Materials(root);
    } else {
      // Stage 2 baseline display (matching Stage 2 auxiliary material look for honest A/B compare!)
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
            isClear = true;
            m.transparent = true;
            m.opacity = 0.30;
            m.depthWrite = false;
          } else if (mn.includes('glass_top')) {
            m.transparent = true;
            m.opacity = 0.88;
          }
        });
        n.castShadow = !isClear;
        n.receiveShadow = true;
      });
      counts = { tris: Math.round(tris), verts: Math.round(verts) };
    }
    root.visible = false;
    scene.add(root);
    loadedModels[key] = { root, counts };
    loadingBadge.style.display = 'none';
  }

  Object.entries(loadedModels).forEach(([k, v]) => {
    v.root.visible = (k === key);
  });
  const cur = loadedModels[key];
  statTris.textContent = cur.counts.tris.toLocaleString();
  statVerts.textContent = cur.counts.verts.toLocaleString();
}

async function init() {
  try {
    const [hdrBytes, glbBytes, floorBytes] = await Promise.all([
      fetchSize(HDR_URL),
      fetchSize(GLB_S3_URL),
      Promise.all([
        fetchSize('./textures/stage03/floor_tile_albedo.png'),
        fetchSize('./textures/stage03/floor_tile_rough.png'),
        fetchSize('./textures/stage03/floor_tile_norm.png'),
      ]).then((a) => a.reduce((s, v) => s + v, 0)),
    ]);
    totalLoadedBytes = hdrBytes + glbBytes + floorBytes;
    statSize.textContent = (totalLoadedBytes / (1024 * 1024)).toFixed(2) + ' MB';

    // Load real Cycles-baked Window/LED indoor HDRI!
    const hdrTex = await loadHdrAsync(HDR_URL);
    hdrTex.mapping = THREE.EquirectangularReflectionMapping;
    const envRT = pmrem.fromEquirectangular(hdrTex);
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.64;
    hdrTex.dispose();

    await switchModel(activeModelKey);
    const initCam = params.get('cam') || 'full';
    setPreset(initCam, true);

    window.__STAGE03_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchModel: (k) => switchModel(k),
      getMetrics: () => ({
        fps: Number(statFps.textContent) || 0,
        tris: loadedModels[activeModelKey]?.counts?.tris || 0,
        verts: loadedModels[activeModelKey]?.counts?.verts || 0,
        calls: renderer.info.render.calls,
        totalLoadedBytes,
        hdrBytes,
        glbBytes,
        gpu: unmaskedRenderer,
        model: activeModelKey,
      }),
    };
  } catch (err) {
    loadingBadge.textContent = 'Stage 3 加载失败: ' + (err?.message || String(err));
    console.error('Stage03 init error:', err);
  }
}

// 8. UI & Keyboard Wiring
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-stage3').addEventListener('click', () => switchModel('stage3'));
document.getElementById('btn-stage2').addEventListener('click', () => switchModel('stage2'));
document.getElementById('btn-clean').addEventListener('click', () => document.body.classList.toggle('clean-ui'));
window.addEventListener('keydown', (e) => {
  if (e.key === 'h' || e.key === 'H') document.body.classList.toggle('clean-ui');
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// 9. Render Loop & Telemetry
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
