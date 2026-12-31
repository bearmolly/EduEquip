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
const modeBadge = document.getElementById('mode-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

// Exact Zero-Error Classroom Hero Slot (Col 2, Row 1 -> Three.js (2.20, 0, +2.28))
const HERO_POS = new THREE.Vector3(2.20, 0.0, 2.28);
const GLASS_PLANE_Y = 0.780;

// =============================================================================
// 1. RENDERER — Photographic Dynamic Range (ACESFilmic, Static Shadow Caching!)
// =============================================================================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.88;
renderer.transmissionResolutionScale = 0.35;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;
host.appendChild(renderer.domElement);

const MAX_ANISO = Math.min(16, renderer.capabilities.getMaxAnisotropy());

let unmaskedRenderer = 'Unknown WebGL Renderer';
try {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  unmaskedRenderer = (ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) || unmaskedRenderer;
} catch (_) {}
gpuLine.textContent = 'WebGL GPU: ' + unmaskedRenderer;

// =============================================================================
// 2. SCENE, CAMERA & DIRECTIONAL WINDOW-LIGHT RIG (Zero Double-Lighting in GI!)
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc2ccd6);

const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.02, 70);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 15.5;
controls.minPolarAngle = 0.05;
controls.maxPolarAngle = Math.PI * 0.94;

const hemi = new THREE.HemisphereLight(0xf0f6ff, 0x181410, 0.02);
scene.add(hemi);

// Directional sunlit window key (aligned with left windows -> strong natural left-to-right falloff!)
const winKey = new THREE.DirectionalLight(0xf6f9ff, 0.78);
winKey.position.set(-5.2, 3.20, 4.10);
winKey.target.position.copy(HERO_POS).add(new THREE.Vector3(0, 0.72, 0));
winKey.castShadow = true;
winKey.shadow.mapSize.set(1536, 1536);
winKey.shadow.camera.near = 0.8;
winKey.shadow.camera.far = 18.0;
const sd = 2.85;
winKey.shadow.camera.left = -sd;
winKey.shadow.camera.right = sd;
winKey.shadow.camera.top = sd;
winKey.shadow.camera.bottom = -sd;
winKey.shadow.bias = -0.00024;
winKey.shadow.normalBias = 0.009;
scene.add(winKey);
scene.add(winKey.target);

const ceilFill = new THREE.DirectionalLight(0xfff8ec, 0.12);
ceilFill.position.set(1.6, 5.4, 2.2);
ceilFill.target.position.copy(HERO_POS);
scene.add(ceilFill);
scene.add(ceilFill.target);

const backBounce = new THREE.DirectionalLight(0xd4e2f5, 0.05);
backBounce.position.set(4.8, 2.2, -2.5);
scene.add(backBounce);

// =============================================================================
// 3. APPROVED STAGE 3 REAL-TIME PLANAR REFLECTION + SCHLICK FRESNEL GLASS
// =============================================================================
let planarReflectionEnabled = true;
const planarGlassMeshes = [];
const reflectionHideNodes = [];

function createReflectRT() {
  const dpr = Math.min(window.devicePixelRatio || 1, 1.25);
  const w = Math.max(256, Math.round(window.innerWidth * dpr * 0.42));
  const h = Math.max(256, Math.round(window.innerHeight * dpr * 0.42));
  return new THREE.WebGLRenderTarget(w, h, {
    type: THREE.HalfFloatType,
    minFilter: THREE.LinearFilter,
    magFilter: THREE.LinearFilter,
    depthBuffer: true,
    stencilBuffer: false,
  });
}

let reflectRT = createReflectRT();
const reflectCam = new THREE.PerspectiveCamera();
const textureMatrix = new THREE.Matrix4();
const biasMatrix = new THREE.Matrix4().set(
  0.5, 0.0, 0.0, 0.5,
  0.0, 0.5, 0.0, 0.5,
  0.0, 0.0, 0.5, 0.5,
  0.0, 0.0, 0.0, 1.0
);
const _fwd = new THREE.Vector3();
const _up = new THREE.Vector3();
const _lookTarget = new THREE.Vector3();
const _planePosView = new THREE.Vector3();
const _planeNormView = new THREE.Vector3();
const _normalMat = new THREE.Matrix3();
const _clipPlane = new THREE.Vector4();
const _q = new THREE.Vector4();

const planarGlassMaterial = new THREE.ShaderMaterial({
  transparent: true,
  depthWrite: false,
  side: THREE.FrontSide,
  uniforms: {
    tReflect: { value: reflectRT.texture },
    uTextureMatrix: { value: textureMatrix },
    uPlanarEnabled: { value: 1.0 },
    uGlassTint: { value: new THREE.Color(0.11, 0.27, 0.29) },
    uKeyDir: { value: new THREE.Vector3(-5.2 - 2.2, 3.20 - 0.78, 4.10 - 2.28).normalize() },
    uCeilDir: { value: new THREE.Vector3(-0.2, 4.4, 0.5).normalize() },
    uResolution: { value: new THREE.Vector2(reflectRT.width, reflectRT.height) },
  },
  vertexShader: /* glsl */ `
    uniform mat4 uTextureMatrix;
    varying vec4 vReflectUv;
    varying vec3 vWorldPos;
    varying vec2 vUv;
    void main() {
      vUv = uv;
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldPos = wp.xyz;
      vReflectUv = uTextureMatrix * wp;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tReflect;
    uniform float uPlanarEnabled;
    uniform vec3 uGlassTint;
    uniform vec3 uKeyDir;
    uniform vec3 uCeilDir;
    uniform vec2 uResolution;
    varying vec4 vReflectUv;
    varying vec3 vWorldPos;
    varying vec2 vUv;

    void main() {
      vec3 V = normalize(cameraPosition - vWorldPos);
      float wx = sin(vWorldPos.x * 13.0 + vWorldPos.z * 5.0) * 0.0022;
      float wz = cos(vWorldPos.z * 15.0 - vWorldPos.x * 4.5) * 0.0022;
      vec3 N = normalize(vec3(wx, 1.0, wz));
      float NoV = clamp(dot(N, V), 0.0, 1.0);

      float F0 = 0.055;
      float schlick = F0 + (1.0 - F0) * pow(1.0 - NoV, 3.6);
      float reflWeight = clamp(mix(0.08, 0.88, schlick), 0.08, 0.90);

      vec2 baseUv = vReflectUv.xy / max(vReflectUv.w, 0.0001);
      vec2 uvPerturbed = clamp(baseUv + vec2(wx, wz) * 0.14, vec2(0.002), vec2(0.998));
      vec2 texel = 0.75 / uResolution;

      vec3 reflCol = vec3(0.0);
      if (uPlanarEnabled > 0.5) {
        vec3 c0 = texture2D(tReflect, uvPerturbed).rgb;
        vec3 c1 = texture2D(tReflect, clamp(uvPerturbed + vec2( texel.x, 0.0), vec2(0.002), vec2(0.998))).rgb;
        vec3 c2 = texture2D(tReflect, clamp(uvPerturbed + vec2(-texel.x, 0.0), vec2(0.002), vec2(0.998))).rgb;
        vec3 c3 = texture2D(tReflect, clamp(uvPerturbed + vec2(0.0,  texel.y), vec2(0.002), vec2(0.998))).rgb;
        vec3 c4 = texture2D(tReflect, clamp(uvPerturbed + vec2(0.0, -texel.y), vec2(0.002), vec2(0.998))).rgb;
        reflCol = c0 * 0.44 + (c1 + c2 + c3 + c4) * 0.14;
      } else {
        reflCol = vec3(0.32, 0.36, 0.38);
      }

      vec3 H1 = normalize(uKeyDir + V);
      float spec1 = pow(max(dot(N, H1), 0.0), 320.0) * 1.10;
      vec3 H2 = normalize(uCeilDir + V);
      float spec2 = pow(max(dot(N, H2), 0.0), 180.0) * 0.40;

      float edgeDist = min(min(vUv.x, 1.0 - vUv.x), min(vUv.y, 1.0 - vUv.y));
      float edgeAccent = smoothstep(0.055, 0.0, edgeDist) * 0.28;
      vec3 tintLayer = mix(uGlassTint, vec3(0.04, 0.24, 0.21), edgeAccent);

      float tintAlpha = clamp(0.16 + 0.18 * (1.0 - NoV) + edgeAccent * 0.32, 0.15, 0.46);
      float outAlpha = clamp(tintAlpha + reflWeight * 0.86, 0.20, 0.94);

      vec3 glassColor = mix(tintLayer, reflCol, clamp(reflWeight / max(outAlpha, 0.01), 0.18, 0.94));
      glassColor += vec3(0.96, 0.99, 1.0) * (spec1 + spec2);

      gl_FragColor = vec4(glassColor, outAlpha);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }
  `,
});

function updatePlanarReflection() {
  if (!planarReflectionEnabled || planarGlassMeshes.length === 0) return;
  if (camera.position.y <= GLASS_PLANE_Y + 0.008) return;

  reflectCam.position.set(camera.position.x, 2.0 * GLASS_PLANE_Y - camera.position.y, camera.position.z);
  _fwd.set(0, 0, -1).applyQuaternion(camera.quaternion);
  _fwd.y = -_fwd.y;
  _up.set(0, 1, 0).applyQuaternion(camera.quaternion);
  _up.y = -_up.y;
  reflectCam.up.copy(_up);
  _lookTarget.copy(reflectCam.position).add(_fwd);
  reflectCam.lookAt(_lookTarget);

  reflectCam.fov = camera.fov;
  reflectCam.aspect = camera.aspect;
  reflectCam.near = camera.near;
  reflectCam.far = camera.far;
  reflectCam.updateProjectionMatrix();
  reflectCam.updateMatrixWorld();

  textureMatrix.copy(biasMatrix);
  textureMatrix.multiply(reflectCam.projectionMatrix);
  textureMatrix.multiply(reflectCam.matrixWorldInverse);

  _planePosView.set(0, GLASS_PLANE_Y - 0.002, 0).applyMatrix4(reflectCam.matrixWorldInverse);
  _normalMat.getNormalMatrix(reflectCam.matrixWorldInverse);
  _planeNormView.set(0, 1, 0).applyMatrix3(_normalMat).normalize();

  _clipPlane.set(_planeNormView.x, _planeNormView.y, _planeNormView.z, -_planePosView.dot(_planeNormView));
  const proj = reflectCam.projectionMatrix.elements;
  _q.x = (Math.sign(_clipPlane.x) + proj[8]) / proj[0];
  _q.y = (Math.sign(_clipPlane.y) + proj[9]) / proj[5];
  _q.z = -1.0;
  _q.w = (1.0 + proj[10]) / proj[14];
  _clipPlane.multiplyScalar(2.0 / _clipPlane.dot(_q));
  proj[2] = _clipPlane.x;
  proj[6] = _clipPlane.y;
  proj[10] = _clipPlane.z + 1.0;
  proj[14] = _clipPlane.w;

  const prevVis = planarGlassMeshes.map((m) => m.visible);
  planarGlassMeshes.forEach((m) => { m.visible = false; });
  const prevHide = reflectionHideNodes.map((n) => n.visible);
  reflectionHideNodes.forEach((n) => { n.visible = false; });
  const prevTVis = tableContactGroup.visible;
  const prevFVis = floorContactGroup.visible;
  tableContactGroup.visible = false;
  floorContactGroup.visible = false;

  const prevRT = renderer.getRenderTarget();
  const prevShadowAuto = renderer.shadowMap.autoUpdate;
  renderer.shadowMap.autoUpdate = false;
  renderer.setRenderTarget(reflectRT);
  renderer.clear();
  renderer.render(scene, reflectCam);
  renderer.setRenderTarget(prevRT);
  renderer.shadowMap.autoUpdate = prevShadowAuto;

  planarGlassMeshes.forEach((m, i) => { m.visible = prevVis[i]; });
  reflectionHideNodes.forEach((n, i) => { n.visible = prevHide[i]; });
  tableContactGroup.visible = prevTVis;
  floorContactGroup.visible = prevFVis;
}

// =============================================================================
// 4. PRECISION TABLETOP & FLOOR CONTACT AO (Hero Scheme B Props & Feet)
// =============================================================================
const texLoader = new THREE.TextureLoader();
const aoRoundTex = texLoader.load('./textures/stage04c/contact_ao_round.png');
const aoRectTex = texLoader.load('./textures/stage04c/contact_ao_rect.png');

function addContactQuad(group, tex, w, d, lx, ly, lz, yawRad, opacity, order = 2) {
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, d),
    new THREE.MeshBasicMaterial({
      map: tex, transparent: true, opacity, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
    })
  );
  m.rotation.x = -Math.PI / 2;
  m.rotation.z = yawRad;
  m.position.set(HERO_POS.x + lx, ly, HERO_POS.z + lz);
  m.renderOrder = order;
  group.add(m);
}

const floorContactGroup = new THREE.Group();
const offT = 0.86;
addContactQuad(floorContactGroup, aoRectTex, 0.58, 0.72, 0.00, 0.0016, 0.0, 0, 0.40);
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.095, 0.095, tx + sx * 0.568, 0.0020, sz * 0.262, 0, 0.42);
    }
  }
}
const stoolSpecs = [
  [-offT - 0.30,  0.14,  16.0],
  [-offT + 0.28,  0.22, -12.0],
  [ offT - 0.29,  0.18,  22.0],
  [ offT + 0.30,  0.44, -26.0],
];
for (const [sx, sz, yawDeg] of stoolSpecs) {
  const yawRad = THREE.MathUtils.degToRad(yawDeg);
  for (let k = 0; k < 5; k++) {
    const a = k * (2 * Math.PI / 5) + yawRad;
    addContactQuad(floorContactGroup, aoRoundTex, 0.075, 0.075, sx + 0.22 * Math.cos(a), 0.0022, sz - 0.22 * Math.sin(a), 0, 0.45);
  }
}
scene.add(floorContactGroup);

const tableContactGroup = new THREE.Group();
const rsYaw = THREE.MathUtils.degToRad(6.0);
addContactQuad(tableContactGroup, aoRectTex, 0.165, 0.238, -1.07, 0.7805, 0.015, rsYaw, 0.54, 4);
for (const fx of [-0.056, 0.056]) {
  for (const fz of [-0.092, 0.092]) {
    const rx = -1.07 + fx * Math.cos(rsYaw) + fz * Math.sin(rsYaw);
    const rz =  0.015 - fx * Math.sin(rsYaw) + fz * Math.cos(rsYaw);
    addContactQuad(tableContactGroup, aoRoundTex, 0.036, 0.036, rx, 0.7807, rz, 0, 0.68, 4);
  }
}
const tpYaw = THREE.MathUtils.degToRad(-13.0);
addContactQuad(tableContactGroup, aoRoundTex, 0.21, 0.21, -0.66, 0.7804, 0.03, 0, 0.18, 4);
for (let k = 0; k < 3; k++) {
  const a = k * (2 * Math.PI / 3) + 0.42 + tpYaw;
  addContactQuad(tableContactGroup, aoRectTex, 0.032, 0.016, -0.66 + 0.107 * Math.cos(a), 0.7807, 0.03 - 0.107 * Math.sin(a), a, 0.62, 4);
}
scene.add(tableContactGroup);

// =============================================================================
// 5. DUAL LOCAL CUBECAMERA PROBES (Refreshed AFTER Cycles GI Lightmaps Load!)
// =============================================================================
const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();
pmrem.compileCubemapShader();

function bakeDualChromeProbes(heroRoot, matsL, matsR) {
  const stoolNodes = [];
  if (heroRoot) {
    heroRoot.traverse((n) => {
      if (n.name && n.name.includes('Stool_') && n.visible) {
        n.visible = false;
        stoolNodes.push(n);
      }
    });
  }
  function bakeAt(worldPos) {
    const rt = new THREE.WebGLCubeRenderTarget(256, {
      type: THREE.HalfFloatType,
      generateMipmaps: true,
      minFilter: THREE.LinearMipmapLinearFilter,
    });
    const cam = new THREE.CubeCamera(0.06, 22, rt);
    cam.position.copy(worldPos);
    cam.update(renderer, scene);
    const pm = pmrem.fromCubemap(rt.texture);
    rt.dispose();
    return pm.texture;
  }
  const envL = bakeAt(new THREE.Vector3(HERO_POS.x - 0.86, 0.32, HERO_POS.z + 0.16));
  const envR = bakeAt(new THREE.Vector3(HERO_POS.x + 0.86, 0.32, HERO_POS.z + 0.24));
  stoolNodes.forEach((n) => { n.visible = true; });
  matsL.forEach((m) => { m.envMap = envL; m.needsUpdate = true; });
  matsR.forEach((m) => { m.envMap = envR; m.needsUpdate = true; });
  return { envL, envR };
}

// =============================================================================
// 6. STAGE 4C 5+ REQUIRED REVIEW CAMERA PRESETS (Three.js Z = -Blender Y!)
//    Note: Left Cabinets = X:-5.10..-4.66, Z:+0.57..+4.85 (Bays 1..5!)
//          Teacher Demo Desk = (0, 0..0.86, -4.79)
//          Front Teaching Wall = (0, 1.05..2.43, -6.60)
//          Left Front Window = X:-5.10, Z:-5.50..-0.56
// =============================================================================
const CAM_PRESETS = {
  // 1. 05_classroom_human_eye_clean: 1.60 m natural human-eye full classroom view down central aisle!
  human_eye:       { pos: [ 0.24, 1.60,  4.42], target: [-0.22, 1.28, -6.20], fov: 44.0 },
  // 2. 01_cabinet_closeup_clean: Left 5-bay cabinets oblique close-up showing aluminum frame, glass doors, tracks, labeled blue bins & neat items!
  cabinet_closeup: { pos: [-3.54, 1.32,  4.34], target: [-4.86, 1.16,  2.20], fov: 41.0 },
  // 3. 02_podium_closeup_clean: Teacher demo desk close-up showing seamless black phenolic top, OPEN mini sink & smooth gooseneck faucet, AV box, doors/drawers/pulls/plinth!
  podium_closeup:  { pos: [-1.40, 1.44, -3.14], target: [-0.14, 0.62, -4.79], fov: 38.0 },
  // 4. 03_teaching_wall_front_clean: Slightly oblique front teaching wall showing staggered dual-track green blackboard depth, Seewo display w/ AG glass reflection + demo desk!
  teaching_wall:   { pos: [ 0.72, 1.50, -2.14], target: [-0.04, 1.44, -6.52], fov: 46.0 },
  // 5. 04_window_side_view_clean: Window side view showing black frames/sill/curtain valance & 3D pleats, crisp DSLR campus vista, backlit wall & light falloff!
  window_side:     { pos: [ 2.35, 1.56,  0.48], target: [-5.10, 1.62, -2.95], fov: 46.0 },
  // 6. Locked Ref 4 comparison camera (exact Stage 1 CAM_Ref4_Match!)
  ref4_match:      { pos: [ 4.68, 1.56,  5.08], target: [ 0.65, 0.84, -1.35], fov: 51.55 },
};

let camAnim = null;
function setPreset(name, instant = false) {
  const p = CAM_PRESETS[name] || CAM_PRESETS.human_eye;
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

// =============================================================================
// 7. LOADERS & STAGE 4C CALIBRATION (5 UV2 GI ATLASES + MAX ANISOTROPY!)
// =============================================================================
async function fetchSize(url) {
  try {
    const r = await fetch(url, { method: 'HEAD' });
    return r.ok ? Number(r.headers.get('content-length') || 0) : 0;
  } catch (_) { return 0; }
}
const loadGltfAsync = (url) => new Promise((res, rej) => new GLTFLoader().load(url, res, undefined, rej));
const loadHdrAsync  = (url) => new Promise((res, rej) => new HDRLoader().load(url, res, undefined, rej));
const loadTexOptional = async (url, isSrgb = true, channel = 1) => {
  const sz = await fetchSize(url);
  if (!sz) return null;
  return new Promise((res, rej) => {
    texLoader.load(url, (t) => {
      t.flipY = false;
      t.channel = channel;
      t.colorSpace = isSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = MAX_ANISO;
      res(t);
    }, undefined, rej);
  });
};

function countGeometry(root) {
  let tris = 0, verts = 0;
  root.traverse((n) => {
    if (!n.isMesh || !n.geometry) return;
    const g = n.geometry;
    tris += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
    verts += g.attributes.position ? g.attributes.position.count : 0;
  });
  return { tris: Math.round(tris), verts: Math.round(verts) };
}

function setMaxAnisoOnMaterial(m) {
  ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach((k) => {
    if (m[k]) {
      m[k].anisotropy = MAX_ANISO;
      m[k].needsUpdate = true;
    }
  });
}

function calibrateStage04CRoom(roomRoot, lightmaps) {
  const hasGI = Boolean(lightmaps.floor && lightmaps.walls && lightmaps.cabFront);
  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const hasUv1 = Boolean(node.geometry?.attributes?.uv1);

    let lmTex = null;
    let lmInt = 2.50;
    if (nn.includes('Room_Floor_LM'))               { lmTex = lightmaps.floor;    lmInt = 2.68; }
    else if (nn.includes('Room_WallsCeil_LM'))      { lmTex = lightmaps.walls;    lmInt = 2.18; }
    else if (nn.includes('Room_CabinetsFront_LM'))  { lmTex = lightmaps.cabFront; lmInt = 2.58; }
    else if (nn.includes('Room_Context_LM'))        { lmTex = lightmaps.context;  lmInt = 2.52; }

    if (lmTex && hasUv1 && !Array.isArray(node.material) && node.material) {
      node.material = node.material.clone();
    }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      setMaxAnisoOnMaterial(m);

      if (mn.includes('led_panel')) {
        m.color.setRGB(1.0, 0.98, 0.94);
        m.emissive.setRGB(1.0, 0.975, 0.935);
        m.emissiveIntensity = 5.4;
      } else if (mn.includes('campusvista')) {
        // Photographic sunlit DSLR school campus courtyard — crisp color & clear sunlit brightness vs backlit window wall!
        m.color.setRGB(0.0, 0.0, 0.0);
        m.emissiveIntensity = 1.62;
      } else if (mn.includes('seewo_lessonscreen')) {
        // Restrained natural classroom LCD screen (never neon/blown-out!)
        m.emissiveIntensity = 0.72;
        m.roughness = 0.24;
        m.envMapIntensity = 0.18;
      } else if (mn.includes('seewo_ag_glass')) {
        // Anti-glare tempered glass catching realistic soft ceiling LED & window reflections!
        m.transparent = true;
        m.opacity = 0.18;
        m.roughness = 0.042;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.025;
        m.depthWrite = false;
        m.envMapIntensity = 2.65;
      } else if (mn.includes('windowclearglass')) {
        m.transparent = true;
        m.opacity = 0.06;
        m.depthWrite = false;
        m.envMapIntensity = 1.15;
      } else if (mn.includes('cab_glasspane')) {
        // 5 mm clear tempered cabinet doors: natural transparency + crisp studio reflection!
        m.transparent = true;
        m.opacity = 0.16;
        m.roughness = 0.032;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.018;
        m.depthWrite = false;
        m.envMapIntensity = 1.38;
      } else if (mn.includes('cab_glassedgegreen')) {
        // Subtle optical cyan-green polished edge thickness along 5mm glass doors!
        m.transparent = true;
        m.opacity = 0.78;
        m.roughness = 0.06;
        m.clearcoat = 1.0;
        m.depthWrite = false;
        m.envMapIntensity = 1.25;
      } else if (mn.includes('cab_emptybottleglass')) {
        m.transparent = true;
        m.opacity = 0.30;
        m.roughness = 0.04;
        m.clearcoat = 1.0;
        m.depthWrite = false;
        m.envMapIntensity = 1.35;
      } else if (mn.includes('cabinetglass')) {
        m.transparent = true;
        m.opacity = 0.14;
        m.depthWrite = false;
        m.envMapIntensity = 0.90;
      } else {
        if (lmTex && hasUv1) {
          m.lightMap = lmTex;
          m.lightMapIntensity = lmInt;
        }
        if (mn.includes('floortile')) {
          m.color.setRGB(0.84, 0.80, 0.74);
          m.envMapIntensity = 0.36;
        } else if (mn.includes('room_wall') || mn.includes('room_ceiling') || mn.includes('wainscot')) {
          m.envMapIntensity = 0.12;
        } else if (mn.includes('cab_alum') || mn.includes('blackboard_alum') || mn.includes('led_alumframe')) {
          m.metalness = 0.86;
          m.envMapIntensity = 0.95;
        } else if (mn.includes('seewo_darkbezel')) {
          m.metalness = 0.78;
          m.envMapIntensity = 0.85;
        } else if (mn.includes('podium_phenolic')) {
          m.metalness = 0.04;
          m.clearcoat = 0.20;
          m.clearcoatRoughness = 0.22;
          m.envMapIntensity = 0.42;
        } else if (mn.includes('cab_binlabel5s') || mn.includes('cab_labmanual') || mn.includes('safetyposter')) {
          m.envMapIntensity = 0.14;
        } else if (mn.includes('ph_tableglass')) {
          m.roughness = 0.08; m.clearcoat = 0.92; m.envMapIntensity = 1.15;
        } else if (mn.includes('ph_stoolchrome') || mn.includes('chrome_polished')) {
          m.metalness = 1.0; m.roughness = 0.05; m.envMapIntensity = 1.25;
        } else if (mn.includes('stainless_hardware')) {
          m.metalness = 0.96; m.envMapIntensity = 1.15;
        } else if (mn.includes('room_curtain')) {
          m.roughness = 0.90; m.envMapIntensity = 0.08;
        } else {
          m.envMapIntensity = 0.24;
        }
      }
      m.needsUpdate = true;
    });

    if (nn.includes('Room_FixtureGlass') || nn.includes('Room_WinGlass')) reflectionHideNodes.push(node);
    node.receiveShadow = nn.includes('Room_Floor_LM') || (!hasGI && nn.includes('Room_CabinetsFront_LM'));
    node.castShadow = !hasGI && nn.includes('Room_CabinetsFront_LM');
  });
  return { ...countGeometry(roomRoot), hasGI };
}

function calibrateHero(root, lmHeroTex, aoHeroTex, matsL, matsR) {
  const meshes = [];
  root.traverse((n) => { if (n.isMesh) meshes.push(n); });

  meshes.forEach((node) => {
    const nn = node.name || '';
    if (nn.includes('GlassPlanar')) {
      node.material = planarGlassMaterial;
      node.castShadow = false;
      node.receiveShadow = false;
      node.renderOrder = 2;
      planarGlassMeshes.push(node);
      return;
    }

    const hasUv1 = Boolean(node.geometry?.attributes?.uv1);
    const isStaticLM = hasUv1 && nn.includes('_Static_LM');
    const isLeftStool = nn.includes('Stool_01') || nn.includes('Stool_02');
    const isRightStool = nn.includes('Stool_03') || nn.includes('Stool_04');

    if (isLeftStool || isRightStool) reflectionHideNodes.push(node);

    if (!Array.isArray(node.material) && node.material) {
      const mn0 = (node.material.name || '').toLowerCase();
      if (isStaticLM || (mn0.includes('chrome_polished') && (isLeftStool || isRightStool))) {
        node.material = node.material.clone();
      }
    }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    let isTransmissive = false;

    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      setMaxAnisoOnMaterial(m);

      if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
        if (m.emissive) m.emissive.setRGB(0, 0, 0);
        m.emissiveIntensity = 0.0;
      }

      if (isStaticLM && lmHeroTex && !mn.includes('glass_') && !mn.includes('displaylcd') && !mn.includes('vent_led')) {
        m.lightMap = lmHeroTex;
        m.lightMapIntensity = mn.includes('underdesk') ? 2.05 : 2.55;
        if (aoHeroTex) {
          m.aoMap = aoHeroTex;
          m.aoMapIntensity = mn.includes('underdesk') || mn.includes('cubby') ? 0.56 : 0.36;
        }
      }

      if (mn.includes('chrome_polished')) {
        m.color.setRGB(0.64, 0.67, 0.72);
        m.metalness = 1.0;
        m.roughness = 0.92;
        m.envMapIntensity = 1.50;
        if (isLeftStool) matsL.push(m);
        else matsR.push(m);
      } else if (mn.includes('alum_anodized_leg')) {
        m.metalness = 0.85; m.roughness = 1.0; m.envMapIntensity = 0.92;
      } else if (mn.includes('alum_groove_shadow')) {
        m.metalness = 0.72; m.roughness = 1.0; m.envMapIntensity = 0.42;
      } else if (mn.includes('arm_alum_tube')) {
        m.metalness = 0.90; m.roughness = 1.0; m.envMapIntensity = 1.15;
      } else if (mn.includes('stainless_hardware')) {
        m.metalness = 0.97; m.roughness = 1.0; m.envMapIntensity = 1.20;
      } else if (mn.includes('steel_powder_frame')) {
        m.metalness = 0.10; m.roughness = 1.0; m.clearcoat = 0.16; m.clearcoatRoughness = 0.26; m.envMapIntensity = 0.34;
      } else if (mn.includes('steel_powder_underdesk')) {
        m.metalness = 0.08; m.roughness = 1.0; m.clearcoat = 0.08; m.envMapIntensity = 0.14;
      } else if (mn.includes('sink_cabinet_door')) {
        m.metalness = 0.07; m.roughness = 1.0; m.clearcoat = 0.30; m.clearcoatRoughness = 0.14; m.envMapIntensity = 0.34;
      } else if (mn.includes('vent_housing_powderwhite')) {
        m.metalness = 0.06; m.roughness = 1.0; m.clearcoat = 0.32; m.clearcoatRoughness = 0.14; m.envMapIntensity = 0.36;
      } else if (mn.includes('hood_clear_pc')) {
        isTransmissive = true;
        m.color.setRGB(0.99, 0.996, 1.0);
        m.transparent = false; m.transmission = 0.95; m.ior = 1.58; m.thickness = 0.008;
        m.roughness = 0.034; m.clearcoat = 1.0; m.clearcoatRoughness = 0.016;
        m.attenuationColor = new THREE.Color(0xf4fbff); m.attenuationDistance = 0.95;
        m.envMapIntensity = 1.65;
      } else if (mn.includes('glass_edge')) {
        m.roughness = 0.045; m.clearcoat = 1.0; m.clearcoatRoughness = 0.018; m.envMapIntensity = 1.35;
      } else if (mn.includes('wire_gauze')) {
        m.color.setRGB(0.20, 0.22, 0.26); m.alphaTest = 0.42; m.transparent = false;
        m.side = THREE.DoubleSide; m.metalness = 0.58; m.roughness = 0.44; m.envMapIntensity = 0.72;
        if (m.map) {
          node.customDepthMaterial = new THREE.MeshDepthMaterial({
            depthPacking: THREE.RGBADepthPacking, map: m.map, alphaTest: 0.42,
          });
        }
      } else if (mn.includes('retort_base_blue')) {
        m.metalness = 0.10; m.clearcoat = 0.15; m.envMapIntensity = 0.58;
      } else if (mn.includes('tripod_black') || mn.includes('stool_steel')) {
        m.metalness = 0.12; m.envMapIntensity = 0.40;
      } else if (mn.includes('faucet_epoxywhite')) {
        m.roughness = 0.10; m.clearcoat = 0.90; m.envMapIntensity = 1.05;
      } else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) {
        m.envMapIntensity = 0.75;
      } else if (mn.includes('rubber_trim') || mn.includes('sink_epoxy_composite')) {
        m.envMapIntensity = 0.20;
      } else if (mn.includes('cubby_lavender') || mn.includes('stool_seat')) {
        m.envMapIntensity = 0.26;
      } else {
        m.envMapIntensity = 0.42;
      }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive;
    node.receiveShadow = true;
  });
  return countGeometry(root);
}

// =============================================================================
// 8. MODE SWITCHER: STAGE 4C (REFINED FIXTURES + 5-ATLAS GI) VS STAGE 4B
// =============================================================================
const modes = { s4c: null, s4b: null };
let activeMode = (params.get('mode') || 's4c').toLowerCase() === 's4b' ? 's4b' : 's4c';

function applyLightingForMode(modeKey, hasGI = true) {
  if (hasGI) {
    hemi.intensity = 0.02;
    winKey.intensity = modeKey === 's4c' ? 0.80 : 0.72;
    ceilFill.intensity = modeKey === 's4c' ? 0.10 : 0.14;
    backBounce.intensity = modeKey === 's4c' ? 0.01 : 0.05;
    scene.environmentIntensity = 0.34;
    renderer.toneMappingExposure = modeKey === 's4c' ? 0.88 : 0.86;
  } else {
    // Round 1 pre-bake fast preview fallback (bright clean directional window light!)
    hemi.intensity = 0.34;
    winKey.intensity = 2.05;
    ceilFill.intensity = 0.48;
    backBounce.intensity = 0.22;
    scene.environmentIntensity = 0.48;
    renderer.toneMappingExposure = 0.84;
  }
  floorContactGroup.visible = true;
}

async function loadStage4C() {
  const hdrUrl = (await fetchSize('./textures/stage04c/room_gi_env.hdr'))
    ? './textures/stage04c/room_gi_env.hdr'
    : './textures/stage04b/room_gi_env.hdr';
  const urls = {
    hdr:       hdrUrl,
    room:      './models/stage04c_room_fixtures.glb',
    hero:      './models/stage04c_hero_island.glb',
    lmFloor:   './textures/stage04c/lm_floor.png',
    lmWalls:   './textures/stage04c/lm_walls_ceiling.png',
    lmCabFr:   './textures/stage04c/lm_cabinets_front.png',
    lmCtx:     './textures/stage04c/lm_room_context.png',
    lmHero:    './textures/stage04c/lm_hero_static.png',
    aoHero:    './textures/stage04c/ao_hero_detail.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  const [hdrTex, roomGltf, heroGltf, lmFloor, lmWalls, lmCabFr, lmCtx, lmHero, aoHero] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexOptional(urls.lmFloor, true, 1),
    loadTexOptional(urls.lmWalls, true, 1),
    loadTexOptional(urls.lmCabFr, true, 1),
    loadTexOptional(urls.lmCtx,   true, 1),
    loadTexOptional(urls.lmHero,  true, 1),
    loadTexOptional(urls.aoHero,  false, 1),
  ]);

  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = roomGltf.scene;
  const heroRoot = heroGltf.scene;
  heroRoot.position.copy(HERO_POS);

  const roomInfo = calibrateStage04CRoom(roomRoot, {
    floor: lmFloor, walls: lmWalls, cabFront: lmCabFr, context: lmCtx,
  });
  const matsL = [], matsR = [];
  const heroCounts = calibrateHero(heroRoot, lmHero, aoHero, matsL, matsR);

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);

  scene.environment = envTex;
  applyLightingForMode('s4c', roomInfo.hasGI);
  bakeDualChromeProbes(heroRoot, matsL, matsR);

  return {
    group, envTex, hasGI: roomInfo.hasGI,
    tris: roomInfo.tris + heroCounts.tris,
    verts: roomInfo.verts + heroCounts.verts,
    heroTris: heroCounts.tris,
    roomTris: roomInfo.tris,
    totalBytes,
    assetSizes: {
      hdr: sizes[0], roomGlb: sizes[1], heroGlb: sizes[2],
      lightmapsBytes: sizes[3] + sizes[4] + sizes[5] + sizes[6] + sizes[7] + sizes[8],
    },
  };
}

async function loadStage4BComparison() {
  const urls = {
    hdr:     './textures/stage04b/room_gi_env.hdr',
    room:    './models/stage04b_room_shell.glb',
    hero:    './models/stage04b_hero_island.glb',
    lmFloor: './textures/stage04b/lm_floor.png',
    lmWalls: './textures/stage04b/lm_walls_ceiling.png',
    lmCtx:   './textures/stage04b/lm_room_context.png',
    lmHero:  './textures/stage04b/lm_hero_static.png',
    aoHero:  './textures/stage04b/ao_hero_detail.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const [hdrTex, roomGltf, heroGltf, lmFloor, lmWalls, lmCtx, lmHero, aoHero] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexOptional(urls.lmFloor, true, 1),
    loadTexOptional(urls.lmWalls, true, 1),
    loadTexOptional(urls.lmCtx,   true, 1),
    loadTexOptional(urls.lmHero,  true, 1),
    loadTexOptional(urls.aoHero,  false, 1),
  ]);
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = roomGltf.scene;
  const heroRoot = heroGltf.scene;
  heroRoot.position.copy(HERO_POS);

  const roomInfo = calibrateStage04CRoom(roomRoot, {
    floor: lmFloor, walls: lmWalls, cabFront: null, context: lmCtx,
  });
  const matsL = [], matsR = [];
  const heroCounts = calibrateHero(heroRoot, lmHero, aoHero, matsL, matsR);

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);
  group.visible = false;

  return {
    group, envTex, heroRoot, matsL, matsR, probesBaked: false, hasGI: true,
    tris: roomInfo.tris + heroCounts.tris,
    verts: roomInfo.verts + heroCounts.verts,
    heroTris: heroCounts.tris,
    roomTris: roomInfo.tris,
    totalBytes: sizes.reduce((a, b) => a + b, 0),
    assetSizes: {
      hdr: sizes[0], roomGlb: sizes[1], heroGlb: sizes[2],
      lightmapsBytes: sizes[3] + sizes[4] + sizes[5] + sizes[6] + sizes[7],
    },
  };
}

async function switchMode(key) {
  if (key !== 's4b' && key !== 's4c') key = 's4c';
  activeMode = key;
  document.getElementById('btn-mode-s4c').classList.toggle('active', key === 's4c');
  document.getElementById('btn-mode-s4b').classList.toggle('active', key === 's4b');

  if (!modes[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = key === 's4c'
      ? '正在加载阶段 4C 精细固定设施、真实校园实景与 Cycles GI...'
      : '正在加载阶段 4B 归档对照场景...';
    modes[key] = key === 's4c' ? await loadStage4C() : await loadStage4BComparison();
    loadingBadge.style.display = 'none';
  }

  Object.entries(modes).forEach(([k, v]) => { if (v) v.group.visible = (k === key); });
  const cur = modes[key];
  modeBadge.textContent = key === 's4c'
    ? (cur.hasGI ? '阶段 4C 精细设施 + GI' : '阶段 4C Round 1 预览')
    : '阶段 4B 归档对照';

  scene.environment = cur.envTex;
  applyLightingForMode(key, cur.hasGI);
  renderer.shadowMap.needsUpdate = true;

  if (key === 's4b' && !cur.probesBaked) {
    bakeDualChromeProbes(cur.heroRoot, cur.matsL, cur.matsR);
    cur.probesBaked = true;
  }

  statTris.textContent = cur.tris.toLocaleString();
  statVerts.textContent = cur.verts.toLocaleString();
  statSize.textContent = (cur.totalBytes / (1024 * 1024)).toFixed(2) + ' MB';
}

async function init() {
  try {
    await switchMode(activeMode);
    setPreset(params.get('cam') || 'human_eye', true);

    window.__STAGE04C_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchMode: (k) => switchMode(k),
      setPlanarEnabled: (en) => {
        planarReflectionEnabled = !!en;
        planarGlassMaterial.uniforms.uPlanarEnabled.value = planarReflectionEnabled ? 1.0 : 0.0;
      },
      setExposure: (val) => { renderer.toneMappingExposure = Number(val) || 0.88; },
      getMetrics: () => {
        const cur = modes[activeMode];
        return {
          mode: activeMode,
          hasGI: Boolean(cur?.hasGI),
          planarEnabled: planarReflectionEnabled,
          fps: Number(statFps.textContent) || 0,
          heroTris: cur?.heroTris || 0,
          roomTris: cur?.roomTris || 0,
          totalTris: cur?.tris || 0,
          totalVerts: cur?.verts || 0,
          calls: renderer.info.render.calls,
          totalBytes: cur?.totalBytes || 0,
          assetSizes: cur?.assetSizes || {},
          gpu: unmaskedRenderer,
        };
      },
    };
  } catch (err) {
    loadingBadge.textContent = 'Stage 4C 加载失败: ' + (err?.message || String(err));
    console.error('Stage04C init error:', err);
  }
}

// =============================================================================
// 9. CONTROLS, WASD WALK NUDGE, RESIZE & RENDER LOOP
// =============================================================================
const keys = {};
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-mode-s4c').addEventListener('click', () => switchMode('s4c'));
document.getElementById('btn-mode-s4b').addEventListener('click', () => switchMode('s4b'));
document.getElementById('btn-clean').addEventListener('click', () => document.body.classList.toggle('clean-ui'));
window.addEventListener('keydown', (e) => {
  const k = e.key.toLowerCase();
  if (k === 'h') document.body.classList.toggle('clean-ui');
  keys[k] = true;
});
window.addEventListener('keyup', (e) => { keys[e.key.toLowerCase()] = false; });
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  reflectRT.dispose();
  reflectRT = createReflectRT();
  planarGlassMaterial.uniforms.tReflect.value = reflectRT.texture;
  planarGlassMaterial.uniforms.uResolution.value.set(reflectRT.width, reflectRT.height);
});

const _moveF = new THREE.Vector3();
const _moveR = new THREE.Vector3();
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
  } else {
    const spd = 1.6 * dt;
    camera.getWorldDirection(_moveF);
    _moveF.y = 0;
    if (_moveF.lengthSq() > 1e-4) _moveF.normalize();
    _moveR.crossVectors(_moveF, camera.up).normalize();
    if (keys.w) { camera.position.addScaledVector(_moveF,  spd); controls.target.addScaledVector(_moveF,  spd); }
    if (keys.s) { camera.position.addScaledVector(_moveF, -spd); controls.target.addScaledVector(_moveF, -spd); }
    if (keys.d) { camera.position.addScaledVector(_moveR,  spd); controls.target.addScaledVector(_moveR,  spd); }
    if (keys.a) { camera.position.addScaledVector(_moveR, -spd); controls.target.addScaledVector(_moveR, -spd); }
  }

  controls.update();
  updatePlanarReflection();
  renderer.render(scene, camera);

  fpsFrames++;
  fpsAccum += dt;
  if (fpsAccum >= 0.45) {
    const fps = Math.round(fpsFrames / fpsAccum);
    statFps.textContent = String(fps);
    statFps.className = 'stat-val ' + (fps >= 30 ? 'good' : '');
    statCalls.textContent = String(renderer.info.render.calls);
    fpsFrames = 0;
    fpsAccum = 0;
  }
}

setPreset('human_eye', true);
init();
requestAnimationFrame(animate);
