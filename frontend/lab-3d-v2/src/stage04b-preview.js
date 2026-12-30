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
renderer.toneMappingExposure = 0.90;
renderer.transmissionResolutionScale = 0.35;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
renderer.shadowMap.needsUpdate = true;
host.appendChild(renderer.domElement);

let unmaskedRenderer = 'Unknown WebGL Renderer';
try {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  unmaskedRenderer = (ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) || unmaskedRenderer;
} catch (_) {}
gpuLine.textContent = 'WebGL GPU: ' + unmaskedRenderer;

// =============================================================================
// 2. SCENE, CAMERA & DUAL-MODE LIGHTING (Zero Double-Lighting in Stage 4B GI!)
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc5cdd6);

const camera = new THREE.PerspectiveCamera(46, window.innerWidth / window.innerHeight, 0.02, 65);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 15.0;
controls.minPolarAngle = 0.05;
controls.maxPolarAngle = Math.PI * 0.94;

// Lights dynamically rebalanced between Stage 4B (Cycles GI active -> minimal fill, ZERO double-lighting!)
// and Stage 4A (no GI lightmaps -> real-time directional key + bounce fill for honest comparison!)
const hemi = new THREE.HemisphereLight(0xf0f6ff, 0x181410, 0.03);
scene.add(hemi);

const winKey = new THREE.DirectionalLight(0xf6f9ff, 0.58);
winKey.position.set(-4.8, 3.05, 4.35);
winKey.target.position.copy(HERO_POS).add(new THREE.Vector3(0, 0.72, 0));
winKey.castShadow = true;
winKey.shadow.mapSize.set(1536, 1536);
winKey.shadow.camera.near = 0.8;
winKey.shadow.camera.far = 16.0;
const sd = 2.65;
winKey.shadow.camera.left = -sd;
winKey.shadow.camera.right = sd;
winKey.shadow.camera.top = sd;
winKey.shadow.camera.bottom = -sd;
winKey.shadow.bias = -0.00024;
winKey.shadow.normalBias = 0.009;
scene.add(winKey);
scene.add(winKey.target);

const ceilFill = new THREE.DirectionalLight(0xfff9ee, 0.14);
ceilFill.position.set(1.8, 5.2, 2.8);
ceilFill.target.position.copy(HERO_POS);
scene.add(ceilFill);
scene.add(ceilFill.target);

const backBounce = new THREE.DirectionalLight(0xd4e2f5, 0.06);
backBounce.position.set(4.6, 2.2, -2.5);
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
    uKeyDir: { value: new THREE.Vector3(-4.8 - 2.2, 3.05 - 0.78, 4.35 - 2.28).normalize() },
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
// 4. PRECISION TABLETOP CONTACT AO (Scheme B Props) + STAGE 4A FALLBACK FLOOR AO
// =============================================================================
const texLoader = new THREE.TextureLoader();
const aoRoundTex = texLoader.load('./textures/stage04b/contact_ao_round.png');
const aoRectTex = texLoader.load('./textures/stage04b/contact_ao_rect.png');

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

// In Stage 4B, Cycles lm_floor.png ALREADY has real multi-bounce contact shadows across the entire floor!
// Keep subtle micro-contact pads ONLY under feet/plinth in 4B (opacity 0.28), stronger in 4A fallback!
const floorContactGroup = new THREE.Group();
const offT = 0.86;
addContactQuad(floorContactGroup, aoRectTex, 0.58, 0.72, 0.00, 0.0016, 0.0, 0, 0.42);
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.095, 0.095, tx + sx * 0.568, 0.0020, sz * 0.262, 0, 0.45);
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
    addContactQuad(floorContactGroup, aoRoundTex, 0.075, 0.075, sx + 0.22 * Math.cos(a), 0.0022, sz - 0.22 * Math.sin(a), 0, 0.48);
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
// 5. DUAL LOCAL CUBECAMERA PROBES (Baked AFTER Cycles GI Lightmaps Are Active!)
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
// 6. CAMERA PRESETS (Locked CAM_Ref4_Match + Human Eye + Ref 3 Lighting + Hero)
// =============================================================================
const CAM_PRESETS = {
  // Exact Stage 1 CAM_Ref4_Match (26.5mm lens on 36mm sensor -> 51.55 deg vFOV at 1440x1024 aspect!)
  ref4_match:     { pos: [4.68, 1.56, 5.08],  target: [ 0.65, 0.84, -1.35], fov: 51.55 },
  // 1.60 m natural human-eye entrance perspective down the 1.50 m central main aisle!
  human_eye:      { pos: [0.22, 1.60, 4.45],  target: [-0.15, 1.30, -6.20], fov: 44.0 },
  // Ref 3 comparison angle: backlit left window wall, campus vista, ceiling LED reflections & floor dynamic range!
  ref3_lighting:  { pos: [3.65, 1.52, 4.25],  target: [-2.60, 1.52, -1.40], fov: 46.0 },
  // Teacher podium reverse view (1.60 m behind teacher desk looking back across all 4 rows)
  teacher_rev:    { pos: [0.00, 1.60, -5.20], target: [-0.20, 1.26,  4.80], fov: 46.0 },
  // Hero glass planar reflection & Scheme B props close-up
  glass_props:    { pos: [2.04, 1.04, 3.24],  target: [ 1.34, 0.86,  2.28], fov: 32.0 },
  // Hero sink cabinet, brushed aluminum legs, under-table GI shadow & chrome stools
  sink_underdesk: { pos: [3.54, 0.58, 3.60],  target: [ 2.40, 0.44,  2.28], fov: 34.0 },
  // Close-up of dual-probe mirror-chrome 5-star stools
  chrome_stool:   { pos: [3.84, 0.46, 3.62],  target: [ 2.94, 0.28,  2.52], fov: 32.0 },
};

let camAnim = null;
function setPreset(name, instant = false) {
  const p = CAM_PRESETS[name] || CAM_PRESETS.ref4_match;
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
// 7. LOADERS & STAGE 4B GI LIGHTMAP CALIBRATION (ZERO DOUBLE-LIGHTING!)
// =============================================================================
async function fetchSize(url) {
  try {
    const r = await fetch(url, { method: 'HEAD' });
    return Number(r.headers.get('content-length') || 0);
  } catch (_) { return 0; }
}
const loadGltfAsync = (url) => new Promise((res, rej) => new GLTFLoader().load(url, res, undefined, rej));
const loadHdrAsync  = (url) => new Promise((res, rej) => new HDRLoader().load(url, res, undefined, rej));
const loadTexAsync  = (url, isSrgb = true, channel = 1) => new Promise((res, rej) => {
  texLoader.load(url, (t) => {
    t.flipY = false;
    t.channel = channel;
    t.colorSpace = isSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    res(t);
  }, undefined, rej);
});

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

function calibrateStage04BRoom(roomRoot, lightmaps) {
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const hasUv1 = Boolean(node.geometry?.attributes?.uv1);

    // Pick matching Cycles GI lightmap atlas by mesh group name!
    let lmTex = null;
    let lmInt = 2.55; // Calibrated to Ref 3 & Ref 4 photographic dynamic range (zero overexposure!)
    if (nn.includes('Room_Floor_LM'))          { lmTex = lightmaps.floor;   lmInt = 2.68; }
    else if (nn.includes('Room_WallsCeil_LM')) { lmTex = lightmaps.walls;   lmInt = 2.42; }
    else if (nn.includes('Room_Context_LM'))   { lmTex = lightmaps.context; lmInt = 2.55; }

    if (lmTex && hasUv1 && !Array.isArray(node.material) && node.material) {
      node.material = node.material.clone();
    }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      if (m.map) m.map.anisotropy = maxAniso;

      if (mn.includes('led_panel')) {
        m.color.setRGB(1.0, 0.98, 0.94);
        m.emissive.setRGB(1.0, 0.975, 0.93);
        m.emissiveIntensity = 5.8;
      } else if (mn.includes('campusvista')) {
        // Readable sunlit outdoor campus sky, school facade & trees (Ref 3 window dynamic range!)
        m.emissiveIntensity = 1.65;
      } else if (mn.includes('windowclearglass')) {
        m.transparent = true;
        m.opacity = 0.08;
        m.depthWrite = false;
        m.envMapIntensity = 1.1;
      } else if (mn.includes('cabinetglass')) {
        m.transparent = true;
        m.opacity = 0.14;
        m.depthWrite = false;
        m.envMapIntensity = 0.9;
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
        } else if (mn.includes('ph_tableglass')) {
          m.roughness = 0.08;
          m.clearcoat = 0.92;
          m.envMapIntensity = 1.15;
        } else if (mn.includes('ph_stoolchrome')) {
          m.metalness = 1.0;
          m.roughness = 0.06;
          m.envMapIntensity = 1.10;
        } else if (mn.includes('ph_sinkblack')) {
          m.envMapIntensity = 0.18;
        } else {
          m.envMapIntensity = 0.25;
        }
      }
      m.needsUpdate = true;
    });

    if (nn.includes('Room_Glass') || nn.includes('Room_WinGlass')) reflectionHideNodes.push(node);
    node.receiveShadow = nn.includes('Room_Floor_LM');
    node.castShadow = false; // Room shadows are baked into Cycles GI Lightmaps!
  });
  return countGeometry(roomRoot);
}

function calibrateStage04BHero(root, lmHeroTex, aoHeroTex, matsL, matsR) {
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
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
      if (m.map) m.map.anisotropy = maxAniso;

      if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
        if (m.emissive) m.emissive.setRGB(0, 0, 0);
        m.emissiveIntensity = 0.0;
      }

      // Bind Cycles GI Lightmap + subtle detail AO onto Hero Static_LM meshes (uv1)!
      if (isStaticLM && !mn.includes('glass_') && !mn.includes('displaylcd') && !mn.includes('vent_led')) {
        m.lightMap = lmHeroTex;
        m.lightMapIntensity = mn.includes('underdesk') ? 2.05 : 2.55;
        m.aoMap = aoHeroTex;
        m.aoMapIntensity = mn.includes('underdesk') || mn.includes('cubby') ? 0.58 : 0.38;
      }

      if (mn.includes('chrome_polished')) {
        m.color.setRGB(0.64, 0.67, 0.72);
        m.metalness = 1.0;
        m.roughness = 0.92;
        m.envMapIntensity = 1.50;
        if (isLeftStool) matsL.push(m);
        else matsR.push(m);
      } else if (mn.includes('alum_anodized_leg')) {
        m.metalness = 0.85;
        m.roughness = 1.0;
        m.envMapIntensity = 0.92;
      } else if (mn.includes('alum_groove_shadow')) {
        m.metalness = 0.72;
        m.roughness = 1.0;
        m.envMapIntensity = 0.42;
      } else if (mn.includes('arm_alum_tube')) {
        m.metalness = 0.90;
        m.roughness = 1.0;
        m.envMapIntensity = 1.15;
      } else if (mn.includes('stainless_hardware')) {
        m.metalness = 0.97;
        m.roughness = 1.0;
        m.envMapIntensity = 1.20;
      } else if (mn.includes('steel_powder_frame')) {
        m.metalness = 0.10;
        m.roughness = 1.0;
        m.clearcoat = 0.16;
        m.clearcoatRoughness = 0.26;
        m.envMapIntensity = 0.34;
      } else if (mn.includes('steel_powder_underdesk')) {
        m.metalness = 0.08;
        m.roughness = 1.0;
        m.clearcoat = 0.08;
        m.envMapIntensity = 0.14;
      } else if (mn.includes('sink_cabinet_door')) {
        m.metalness = 0.07;
        m.roughness = 1.0;
        m.clearcoat = 0.30;
        m.clearcoatRoughness = 0.14;
        m.envMapIntensity = 0.34;
      } else if (mn.includes('vent_housing_powderwhite')) {
        m.metalness = 0.06;
        m.roughness = 1.0;
        m.clearcoat = 0.32;
        m.clearcoatRoughness = 0.14;
        m.envMapIntensity = 0.36;
      } else if (mn.includes('hood_clear_pc')) {
        isTransmissive = true;
        m.color.setRGB(0.99, 0.996, 1.0);
        m.transparent = false;
        m.transmission = 0.95;
        m.ior = 1.58;
        m.thickness = 0.008;
        m.roughness = 0.034;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.016;
        m.attenuationColor = new THREE.Color(0xf4fbff);
        m.attenuationDistance = 0.95;
        m.envMapIntensity = 1.65;
      } else if (mn.includes('glass_edge')) {
        m.roughness = 0.045;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.018;
        m.envMapIntensity = 1.35;
      } else if (mn.includes('wire_gauze')) {
        m.color.setRGB(0.20, 0.22, 0.26);
        m.alphaTest = 0.42;
        m.transparent = false;
        m.side = THREE.DoubleSide;
        m.metalness = 0.58;
        m.roughness = 0.44;
        m.envMapIntensity = 0.72;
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
// 8. MODE SWITCHER: STAGE 4B (CYCLES GI) VS STAGE 4A (PRE-BAKE COMPARISON!)
// =============================================================================
const modes = { s4b: null, s4a: null };
let activeMode = (params.get('mode') || 's4b').toLowerCase() === 's4a' ? 's4a' : 's4b';

function applyLightingForMode(modeKey) {
  if (modeKey === 's4b') {
    // Stage 4B: Cycles GI Lightmaps supply primary multi-bounce illumination -> ZERO double-lighting!
    hemi.intensity = 0.02;
    winKey.intensity = 0.72;
    ceilFill.intensity = 0.14;
    backBounce.intensity = 0.05;
    scene.environmentIntensity = 0.32;
    renderer.toneMappingExposure = 0.86;
    floorContactGroup.visible = true;
  } else {
    // Stage 4A comparison: exact Stage 4A real-time lighting (pre-GI bake!)
    hemi.intensity = 0.16;
    winKey.intensity = 2.25;
    ceilFill.intensity = 0.30;
    backBounce.intensity = 0.16;
    scene.environmentIntensity = 0.44;
    renderer.toneMappingExposure = 0.80;
    floorContactGroup.visible = true;
  }
}

async function loadStage4B() {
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
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  const [hdrTex, roomGltf, heroGltf, lmFloor, lmWalls, lmCtx, lmHero, aoHero] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexAsync(urls.lmFloor, true, 1),
    loadTexAsync(urls.lmWalls, true, 1),
    loadTexAsync(urls.lmCtx, true, 1),
    loadTexAsync(urls.lmHero, true, 1),
    loadTexAsync(urls.aoHero, false, 1),
  ]);

  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = roomGltf.scene;
  const heroRoot = heroGltf.scene;
  heroRoot.position.copy(HERO_POS);

  const roomCounts = calibrateStage04BRoom(roomRoot, { floor: lmFloor, walls: lmWalls, context: lmCtx });
  const matsL = [], matsR = [];
  const heroCounts = calibrateStage04BHero(heroRoot, lmHero, aoHero, matsL, matsR);

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);

  // Set GI environment & lights BEFORE baking dual local CubeCamera probes so chrome reflects real Cycles GI!
  scene.environment = envTex;
  applyLightingForMode('s4b');
  bakeDualChromeProbes(heroRoot, matsL, matsR);

  return {
    group, envTex,
    tris: roomCounts.tris + heroCounts.tris,
    verts: roomCounts.verts + heroCounts.verts,
    heroTris: heroCounts.tris,
    roomTris: roomCounts.tris,
    totalBytes,
    assetSizes: {
      roomGlb: sizes[1], heroGlb: sizes[2], hdr: sizes[0],
      lightmapsBytes: sizes[3] + sizes[4] + sizes[5] + sizes[6] + sizes[7],
    },
  };
}

async function loadStage4AComparison() {
  const urls = {
    hdr:  './textures/stage04a/room_env.hdr',
    room: './models/stage04a_room_shell.glb',
    hero: './models/stage04a_hero_island.glb',
    ao:   './textures/stage04a/ao_underdesk.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const [hdrTex, roomGltf, heroGltf, aoTex] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexAsync(urls.ao, false, 1),
  ]);
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = roomGltf.scene;
  const heroRoot = heroGltf.scene;
  heroRoot.position.copy(HERO_POS);

  // Lightweight Stage 4A calibration matching Stage 4A visual baseline
  roomRoot.traverse((n) => {
    if (!n.isMesh) return;
    const ms = Array.isArray(n.material) ? n.material : [n.material];
    ms.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      if (mn.includes('led_panel')) { m.emissive.setRGB(1, 1, 1); m.emissiveIntensity = 7.2; }
      else if (mn.includes('windowdaylight')) { m.emissive.setRGB(0.92, 0.96, 1); m.emissiveIntensity = 4.2; }
      else if (mn.includes('floortile')) { m.color.setRGB(0.76, 0.72, 0.65); m.envMapIntensity = 0.48; }
      else if (mn.includes('cabinetglass')) { m.transparent = true; m.opacity = 0.14; m.depthWrite = false; }
      else { m.envMapIntensity = 0.36; }
      m.needsUpdate = true;
    });
    n.receiveShadow = (n.name || '').includes('ArchOpaque');
  });

  const matsL = [], matsR = [];
  heroRoot.traverse((n) => {
    if (!n.isMesh) return;
    const nn = n.name || '';
    if (nn.includes('GlassPlanar')) { n.material = planarGlassMaterial; n.renderOrder = 2; planarGlassMeshes.push(n); return; }
    const hasUv1 = Boolean(n.geometry?.attributes?.uv1);
    const isLeftS = nn.includes('Stool_01') || nn.includes('Stool_02');
    const isRightS = nn.includes('Stool_03') || nn.includes('Stool_04');
    if (isLeftS || isRightS) reflectionHideNodes.push(n);
    const ms = Array.isArray(n.material) ? n.material : [n.material];
    ms.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      if (hasUv1 && (nn.includes('Station_') || nn.includes('Sink_')) && !mn.includes('glass_')) {
        m.aoMap = aoTex; m.aoMapIntensity = 0.72;
      }
      if (mn.includes('chrome_polished')) { m.color.setRGB(0.62, 0.65, 0.70); m.metalness = 1.0; m.roughness = 0.92; m.envMapIntensity = 1.45; (isLeftS ? matsL : matsR).push(m); }
      else if (mn.includes('hood_clear_pc')) { m.transmission = 0.95; m.envMapIntensity = 1.55; }
      else if (mn.includes('wire_gauze')) { m.alphaTest = 0.42; m.side = THREE.DoubleSide; }
      else { m.envMapIntensity = 0.52; }
      m.needsUpdate = true;
    });
    n.castShadow = !(nn.includes('_Glass'));
    n.receiveShadow = true;
  });

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);
  group.visible = false;

  const rc = countGeometry(roomRoot);
  const hc = countGeometry(heroRoot);
  return {
    group, envTex, heroRoot, matsL, matsR, probesBaked: false,
    tris: rc.tris + hc.tris, verts: rc.verts + hc.verts,
    heroTris: hc.tris, roomTris: rc.tris,
    totalBytes: sizes.reduce((a, b) => a + b, 0),
    assetSizes: { roomGlb: sizes[1], heroGlb: sizes[2], hdr: sizes[0], lightmapsBytes: sizes[3] },
  };
}

async function switchMode(key) {
  if (key !== 's4a' && key !== 's4b') key = 's4b';
  activeMode = key;
  document.getElementById('btn-mode-s4b').classList.toggle('active', key === 's4b');
  document.getElementById('btn-mode-s4a').classList.toggle('active', key === 's4a');
  modeBadge.textContent = key === 's4b' ? '阶段 4B Cycles GI' : '阶段 4A 烘焙前对照';

  if (!modes[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = key === 's4b' ? '正在加载阶段 4B Cycles GI Lightmap 实验室...' : '正在加载阶段 4A 烘焙前对照场景...';
    modes[key] = key === 's4b' ? await loadStage4B() : await loadStage4AComparison();
    loadingBadge.style.display = 'none';
  }

  Object.entries(modes).forEach(([k, v]) => { if (v) v.group.visible = (k === key); });
  const cur = modes[key];
  scene.environment = cur.envTex;
  applyLightingForMode(key);
  renderer.shadowMap.needsUpdate = true;

  if (key === 's4a' && !cur.probesBaked) {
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
    setPreset(params.get('cam') || 'ref4_match', true);

    window.__STAGE04B_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchMode: (k) => switchMode(k),
      setPlanarEnabled: (en) => {
        planarReflectionEnabled = !!en;
        planarGlassMaterial.uniforms.uPlanarEnabled.value = planarReflectionEnabled ? 1.0 : 0.0;
      },
      setExposure: (val) => { renderer.toneMappingExposure = Number(val) || 0.90; },
      getMetrics: () => {
        const cur = modes[activeMode];
        return {
          mode: activeMode,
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
    loadingBadge.textContent = 'Stage 4B 加载失败: ' + (err?.message || String(err));
    console.error('Stage04B init error:', err);
  }
}

// =============================================================================
// 9. CONTROLS, WASD WALK NUDGE, RESIZE & RENDER LOOP
// =============================================================================
const keys = {};
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-mode-s4b').addEventListener('click', () => switchMode('s4b'));
document.getElementById('btn-mode-s4a').addEventListener('click', () => switchMode('s4a'));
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

setPreset('ref4_match', true);
init();
requestAnimationFrame(animate);
