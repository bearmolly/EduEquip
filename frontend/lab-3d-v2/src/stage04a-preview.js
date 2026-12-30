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
const heroBadge = document.getElementById('hero-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

// Exact Zero-Error Classroom Slot (Col 2, Row 1 -> Blender (2.20, -2.28, 0) -> Three.js (2.20, 0, +2.28))
const HERO_POS = new THREE.Vector3(2.20, 0.0, 2.28);
const GLASS_PLANE_Y = 0.780;

// =============================================================================
// 1. RENDERER — Calibrated Filmic Dynamic Range (Rich Blacks, Crisp Highlights!)
// =============================================================================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.80;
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
// 2. SCENE, CAMERA & REAL CLASSROOM DIRECTIONAL LIGHTING (Ref 3 & Ref 4!)
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc5ccd4);

const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.02, 60);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 14.0;
controls.minPolarAngle = 0.05;
controls.maxPolarAngle = Math.PI * 0.94;

// Subtle cool daylight sky + deep warm-charcoal floor bounce (ZERO ambient washout!)
const hemi = new THREE.HemisphereLight(0xedf4ff, 0x181410, 0.16);
scene.add(hemi);

// Primary Left-Window Daylight Key angled diagonally across the classroom & Hero Island:
// Produces crisp front-vs-side lighting contrast on the sink cabinet, aluminum legs & under-table shadow!
const winKey = new THREE.DirectionalLight(0xf6f9ff, 2.25);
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

// Subtle overhead LED array vertical support (keeps shadows anchored, accents brushed bevels)
const ceilFill = new THREE.DirectionalLight(0xfffef6, 0.30);
ceilFill.position.set(1.8, 5.2, 2.8);
ceilFill.target.position.copy(HERO_POS);
scene.add(ceilFill);
scene.add(ceilFill.target);

// Gentle rear cool bounce separating FUMEX white arms & rear table silhouette
const backBounce = new THREE.DirectionalLight(0xd4e2f5, 0.16);
backBounce.position.set(4.6, 2.2, -2.5);
scene.add(backBounce);

// =============================================================================
// 3. APPROVED STAGE 3 REAL-TIME DYNAMIC PLANAR REFLECTION + SCHLICK FRESNEL
//    Preserved verbatim as approved glass tabletop baseline — now reflecting the REAL classroom!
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
      float spec1 = pow(max(dot(N, H1), 0.0), 320.0) * 1.15;
      vec3 H2 = normalize(uCeilDir + V);
      float spec2 = pow(max(dot(N, H2), 0.0), 180.0) * 0.42;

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

  _clipPlane.set(
    _planeNormView.x,
    _planeNormView.y,
    _planeNormView.z,
    -_planePosView.dot(_planeNormView)
  );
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
  const prevBelowVis = reflectionHideNodes.map((n) => n.visible);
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
  reflectionHideNodes.forEach((n, i) => { n.visible = prevBelowVis[i]; });
  tableContactGroup.visible = prevTVis;
  floorContactGroup.visible = prevFVis;
}

// =============================================================================
// 4. PRECISION GROUNDED CONTACT AO SHADOWS AT HERO_POS (Floor + Sink + Tabletop!)
// =============================================================================
const texLoader = new THREE.TextureLoader();
const aoRoundTex = texLoader.load('./textures/stage04a/contact_ao_round.png');
const aoRectTex = texLoader.load('./textures/stage04a/contact_ao_rect.png');
const aoUnderdeskTex = texLoader.load('./textures/stage04a/ao_underdesk.png');
aoUnderdeskTex.flipY = false;
aoUnderdeskTex.channel = 1; // Binds directly to GLB TEXCOORD_1 (UVMap_AO)!

function addContactQuad(group, tex, w, d, lx, ly, lz, yawRad, opacity, order = 2) {
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, d),
    new THREE.MeshBasicMaterial({
      map: tex,
      transparent: true,
      opacity,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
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
// Deep ambient pools under both student tables & heavy sink plinth contact AO!
addContactQuad(floorContactGroup, aoRectTex, 1.46, 0.86, -offT, 0.0014, 0.0, 0, 0.46);
addContactQuad(floorContactGroup, aoRectTex, 1.46, 0.86,  offT, 0.0014, 0.0, 0, 0.46);
addContactQuad(floorContactGroup, aoRectTex, 0.62, 0.78,  0.00, 0.0018, 0.0, 0, 0.84);
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.11, 0.11, tx + sx * 0.568, 0.0022, sz * 0.262, 0, 0.80);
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
  addContactQuad(floorContactGroup, aoRoundTex, 0.58, 0.58, sx, 0.0016, sz, 0, 0.42);
  const yawRad = THREE.MathUtils.degToRad(yawDeg);
  for (let k = 0; k < 5; k++) {
    const a = k * (2 * Math.PI / 5) + yawRad;
    addContactQuad(floorContactGroup, aoRoundTex, 0.085, 0.085, sx + 0.22 * Math.cos(a), 0.0024, sz - 0.22 * Math.sin(a), 0, 0.80);
  }
}
scene.add(floorContactGroup);

const tableContactGroup = new THREE.Group();
const rsYaw = THREE.MathUtils.degToRad(6.0);
addContactQuad(tableContactGroup, aoRectTex, 0.165, 0.238, -1.07, 0.7805, 0.015, rsYaw, 0.56, 4);
for (const fx of [-0.056, 0.056]) {
  for (const fz of [-0.092, 0.092]) {
    const rx = -1.07 + fx * Math.cos(rsYaw) + fz * Math.sin(rsYaw);
    const rz =  0.015 - fx * Math.sin(rsYaw) + fz * Math.cos(rsYaw);
    addContactQuad(tableContactGroup, aoRoundTex, 0.036, 0.036, rx, 0.7807, rz, 0, 0.70, 4);
  }
}
const tpYaw = THREE.MathUtils.degToRad(-13.0);
addContactQuad(tableContactGroup, aoRoundTex, 0.21, 0.21, -0.66, 0.7804, 0.03, 0, 0.18, 4);
for (let k = 0; k < 3; k++) {
  const a = k * (2 * Math.PI / 3) + 0.42 + tpYaw;
  addContactQuad(tableContactGroup, aoRectTex, 0.032, 0.016, -0.66 + 0.107 * Math.cos(a), 0.7807, 0.03 - 0.107 * Math.sin(a), a, 0.64, 4);
}
scene.add(tableContactGroup);

// =============================================================================
// 5. DUAL LOCAL CUBECAMERA PROBES (Left Table Under-Stools vs Right Table Under-Stools!)
//    Baked ONCE at startup (0 ms/frame runtime cost) inside the real classroom!
// =============================================================================
const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();
pmrem.compileCubemapShader();

let chromeEnvL = null;
let chromeEnvR = null;
const chromeMatsL = [];
const chromeMatsR = [];

function bakeDualChromeProbes(heroRoot) {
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

  if (chromeEnvL) chromeEnvL.dispose();
  if (chromeEnvR) chromeEnvR.dispose();

  // Left stool zone (Z_blender=0.32m -> Y=0.32m beneath Station_L) & Right stool zone (beneath Station_R)!
  chromeEnvL = bakeAt(new THREE.Vector3(HERO_POS.x - 0.86, 0.32, HERO_POS.z + 0.16));
  chromeEnvR = bakeAt(new THREE.Vector3(HERO_POS.x + 0.86, 0.32, HERO_POS.z + 0.24));

  stoolNodes.forEach((n) => { n.visible = true; });

  chromeMatsL.forEach((m) => { m.envMap = chromeEnvL; m.needsUpdate = true; });
  chromeMatsR.forEach((m) => { m.envMap = chromeEnvR; m.needsUpdate = true; });
}

// =============================================================================
// 6. CAMERA PRESETS (100% Inside Real 10.20m x 12.00m x 3.28m Classroom!)
// =============================================================================
const CAM_PRESETS = {
  // 05: 1.60 m natural human-eye perspective inside the full classroom (matches Ref 4 depth & spatial rhythm!)
  human_eye:      { pos: [4.58, 1.60, 4.78], target: [0.35, 1.06, -0.85], fov: 44 },
  // 06: Complete Hero Double Island in real classroom (standing height, full leveling feet to vent box!)
  hero_full:      { pos: [4.72, 1.56, 5.10], target: [2.05, 1.18, 2.15],  fov: 42 },
  // 01: Exact same-angle table leg & under-table frame comparison (Stage 3 old vs Stage 4A new!)
  legs_compare:   { pos: [4.22, 0.64, 3.58], target: [3.16, 0.44, 2.28],  fov: 32 },
  // 02a: Right chrome stools (Stool_03 & Stool_04, driven by probeR) — close-up verifying dark shadow + warm floor + bright highlights
  chrome_stool_r: { pos: [3.84, 0.46, 3.62], target: [2.94, 0.28, 2.52],  fov: 32 },
  // 02b: Left chrome stools (Stool_01 & Stool_02, driven by probeL) — multi-position verification!
  chrome_stool_l: { pos: [0.18, 0.46, 3.58], target: [1.34, 0.28, 2.46],  fov: 32 },
  // 03: Sink cabinet sheet-metal fold/seam/front-side contrast + plinth AO + dark under-table cross-beams!
  sink_underdesk: { pos: [3.44, 0.56, 3.54], target: [2.36, 0.46, 2.26],  fov: 32 },
  // 04: Glass + Metals (Chrome / Brushed Aluminum / Powder Steel / Stainless) + Plastics (PP / Rubber / Clear PC) in ONE frame!
  trio_gmp:       { pos: [3.26, 1.24, 3.92], target: [1.74, 1.06, 2.24],  fov: 40 },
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
// 7. MATERIAL CALIBRATION (5-Tier Metals + uv1 Cycles AO + Real Classroom Shell)
// =============================================================================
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

function calibrateRoomShell(roomRoot) {
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const mats = Array.isArray(node.material) ? node.material : [node.material];
    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      if (m.map) m.map.anisotropy = maxAniso;

      if (mn.includes('led_panel')) {
        m.color.setRGB(1.0, 1.0, 1.0);
        m.emissive.setRGB(1.0, 1.0, 1.0);
        m.emissiveIntensity = 7.2;
      } else if (mn.includes('windowdaylight')) {
        m.color.setRGB(0.92, 0.96, 1.0);
        m.emissive.setRGB(0.92, 0.96, 1.0);
        m.emissiveIntensity = 4.2;
      } else if (mn.includes('floortile')) {
        m.color.setRGB(0.76, 0.72, 0.65);
        m.envMapIntensity = 0.48;
      } else if (mn.includes('room_wall') || mn.includes('room_ceiling') || mn.includes('wainscot')) {
        m.envMapIntensity = 0.24;
      } else if (mn.includes('cabinetglass')) {
        m.transparent = true;
        m.opacity = 0.14;
        m.depthWrite = false;
        m.envMapIntensity = 0.95;
      } else if (mn.includes('ph_tableglass')) {
        m.roughness = 0.08;
        m.clearcoat = 0.92;
        m.envMapIntensity = 1.25;
      } else if (mn.includes('ph_sinkblack')) {
        m.envMapIntensity = 0.24;
      } else if (mn.includes('ph_stoolchrome')) {
        m.metalness = 1.0;
        m.roughness = 0.06;
        m.envMapIntensity = 1.15;
      } else {
        m.envMapIntensity = 0.42;
      }
      m.needsUpdate = true;
    });
    const isArch = nn.includes('ArchOpaque');
    const isPH = nn.includes('Placeholders');
    if (nn.includes('Room_Glass')) reflectionHideNodes.push(node);
    node.receiveShadow = isArch;
    node.castShadow = !isArch && !isPH && !nn.includes('LED') && !nn.includes('Daylight') && !nn.includes('Room_Glass');
  });
  return countGeometry(roomRoot);
}

function calibrateHeroStage04A(root) {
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

    const hasUv1 = Boolean(node.geometry && node.geometry.attributes && node.geometry.attributes.uv1);
    const isUnderdeskMesh = hasUv1 && (nn.includes('Station_') || nn.includes('Sink_'));
    const isLeftStool = nn.includes('Stool_01') || nn.includes('Stool_02');
    const isRightStool = nn.includes('Stool_03') || nn.includes('Stool_04');

    // Clone material if we attach per-zone envMap (Left vs Right stools) or per-mesh uv1 aoMap
    if (!Array.isArray(node.material) && node.material) {
      const mn0 = (node.material.name || '').toLowerCase();
      if (isUnderdeskMesh || (mn0.includes('chrome_polished') && (isLeftStool || isRightStool))) {
        node.material = node.material.clone();
      }
    }

    if (isLeftStool || isRightStool) {
      reflectionHideNodes.push(node);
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

      // Bind real Cycles-baked under-table AO (`ao_underdesk.png`) on uv1 (`TEXCOORD_1`) with calibrated silky smoothness!
      if (isUnderdeskMesh && !mn.includes('glass_') && !mn.includes('faucet_')) {
        m.aoMap = aoUnderdeskTex;
        if (mn.includes('underdesk') || mn.includes('cubby')) m.aoMapIntensity = 0.92;
        else if (mn.includes('sink_cabinet_door')) m.aoMapIntensity = 0.62;
        else if (mn.includes('alum_anodized_leg')) m.aoMapIntensity = 0.58;
        else m.aoMapIntensity = 0.74;
      }

      // --- 5 STRICTLY DIFFERENTIATED PHYSICAL METAL & COATING TIERS ---
      if (mn.includes('chrome_polished')) {
        // Tier 1: Mirror Chrome (bare metal, metalness=1.0, rough=0.04, #ccd2d8 reflectance -> dual CubeCamera!)
        m.color.setRGB(0.62, 0.65, 0.70);
        m.metalness = 1.0;
        m.roughness = 0.92; // Multiplied by chrome_polished_rough.png (0.035-0.055) -> exact 0.032-0.050!
        m.envMapIntensity = 1.45;
        if (isLeftStool) {
          if (chromeEnvL) m.envMap = chromeEnvL;
          chromeMatsL.push(m);
        } else if (isRightStool) {
          if (chromeEnvR) m.envMap = chromeEnvR;
          chromeMatsR.push(m);
        } else {
          if (chromeEnvR) m.envMap = chromeEnvR;
          chromeMatsR.push(m);
        }
      } else if (mn.includes('alum_anodized_leg')) {
        // Tier 2a: Bare Vertical Brushed Anodized Aluminum Extrusion Legs (metalness=0.88, rough=0.24-0.36)
        m.metalness = 0.88;
        m.roughness = 1.0; // Driven by alum_anodized_leg_rough.png (0.24-0.36)!
        m.envMapIntensity = 0.92;
      } else if (mn.includes('alum_groove_shadow')) {
        m.metalness = 0.68;
        m.roughness = 1.0;
        m.envMapIntensity = 0.42;
      } else if (mn.includes('arm_alum_tube')) {
        // Tier 2b: Brushed Anodized Aluminum FUMEX Tubes (metalness=0.90)
        m.metalness = 0.90;
        m.roughness = 1.0;
        m.envMapIntensity = 1.05;
      } else if (mn.includes('stainless_hardware')) {
        // Tier 3: Bare Machined Stainless Steel (metalness=0.97, warm #c6cacd, rough=0.16-0.26)
        m.metalness = 0.97;
        m.roughness = 1.0; // Driven by stainless_fine_rough.png (0.16-0.26)!
        m.envMapIntensity = 1.15;
      } else if (mn.includes('steel_powder_frame')) {
        // Tier 4a: Dielectric Powder-Coated Structural Steel Frame (metalness=0.10, rough=0.36-0.48, coat=0.16!)
        m.metalness = 0.10;
        m.roughness = 1.0; // Driven by powder_steel_rough.png (0.36-0.48)!
        m.clearcoat = 0.16;
        m.clearcoatRoughness = 0.26;
        m.envMapIntensity = 0.56;
      } else if (mn.includes('steel_powder_underdesk')) {
        // Tier 4b: Occluded Powder-Coated Under-Table Steel Cross-Beams (deep dark, zero whiteout!)
        m.metalness = 0.08;
        m.roughness = 1.0;
        m.clearcoat = 0.08;
        m.clearcoatRoughness = 0.36;
        m.envMapIntensity = 0.24;
      } else if (mn.includes('sink_cabinet_door')) {
        // Tier 5a: Dielectric Baked Enamel Sheet Metal Sink Cabinet (metalness=0.07, rough=0.26-0.35, coat=0.30!)
        m.metalness = 0.07;
        m.roughness = 1.0; // Driven by enamel_sheet_rough.png (0.26-0.35)!
        m.clearcoat = 0.30;
        m.clearcoatRoughness = 0.14;
        m.envMapIntensity = 0.52;
      } else if (mn.includes('vent_housing_powderwhite')) {
        // Tier 5b: Baked Enamel White Vent Housing (metalness=0.06, coat=0.32)
        m.metalness = 0.06;
        m.roughness = 1.0;
        m.clearcoat = 0.32;
        m.clearcoatRoughness = 0.14;
        m.envMapIntensity = 0.58;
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
        m.envMapIntensity = 1.55;
      } else if (mn.includes('glass_edge')) {
        m.roughness = 0.045;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.018;
        m.envMapIntensity = 1.30;
      } else if (mn.includes('glass_reveal')) {
        m.roughness = 0.95;
        m.envMapIntensity = 0.06;
      } else if (mn.includes('table_core')) {
        m.roughness = 0.64;
        m.envMapIntensity = 0.26;
      } else if (mn.includes('rubber_trim') || mn.includes('sink_epoxy_composite')) {
        m.envMapIntensity = 0.24;
      } else if (mn.includes('cubby_lavender') || mn.includes('stool_seat')) {
        m.envMapIntensity = 0.28;
      } else if (mn.includes('wire_gauze')) {
        m.color.setRGB(0.20, 0.22, 0.26);
        m.alphaTest = 0.42;
        m.transparent = false;
        m.side = THREE.DoubleSide;
        m.metalness = 0.58;
        m.roughness = 0.44;
        m.envMapIntensity = 0.65;
        if (m.map) {
          node.customDepthMaterial = new THREE.MeshDepthMaterial({
            depthPacking: THREE.RGBADepthPacking,
            map: m.map,
            alphaTest: 0.42,
          });
        }
      } else if (mn.includes('retort_base_blue')) {
        m.metalness = 0.10;
        m.clearcoat = 0.15;
        m.clearcoatRoughness = 0.28;
        m.envMapIntensity = 0.48;
      } else if (mn.includes('tripod_black') || mn.includes('stool_steel')) {
        m.metalness = 0.12;
        m.envMapIntensity = 0.36;
      } else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) {
        m.envMapIntensity = 0.48;
      } else {
        m.envMapIntensity = 0.52;
      }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive;
    node.receiveShadow = true;
  });

  return countGeometry(root);
}

// Legacy Stage 3 material calibration ONLY for same-angle before/after comparison (`01_legs_before_vs_after.png`)
function calibrateHeroStage03Legacy(root) {
  root.traverse((node) => {
    if (!node.isMesh) return;
    if ((node.name || '').includes('GlassPlanar')) {
      node.material = planarGlassMaterial;
      node.castShadow = false;
      node.receiveShadow = false;
      node.renderOrder = 2;
      planarGlassMeshes.push(node);
      return;
    }
    const mats = Array.isArray(node.material) ? node.material : [node.material];
    let isTrans = false;
    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      if (mn.includes('hood_clear_pc')) { isTrans = true; m.transmission = 0.95; m.envMapIntensity = 1.5; }
      else if (mn.includes('steel_profile')) { m.color.setRGB(0.64, 0.67, 0.70); m.metalness = 0.86; m.envMapIntensity = 1.25; }
      else if (mn.includes('chrome_mirror')) { m.metalness = 1.0; m.roughness = 0.045; m.envMapIntensity = 1.28; }
      else if (mn.includes('wire_gauze')) { m.alphaTest = 0.42; m.side = THREE.DoubleSide; }
      else { m.envMapIntensity = 0.92; }
      m.needsUpdate = true;
    });
    node.castShadow = !isTrans;
    node.receiveShadow = true;
  });
  return countGeometry(root);
}

// =============================================================================
// 8. ASYNC ASSET LOADING & HERO MODE SWITCHER (Stage 4A New vs Stage 3 Old!)
// =============================================================================
const HDR_URL = './textures/stage04a/room_env.hdr';
const ROOM_URL = './models/stage04a_room_shell.glb';
const HERO_URLS = {
  s4a: './models/stage04a_hero_island.glb',
  s3:  './models/stage03_scheme_b_minimal.glb',
};

let activeHero = (params.get('hero') || 's4a').toLowerCase() === 's3' ? 's3' : 's4a';
const loadedHeroes = {};
let roomCounts = { tris: 0, verts: 0 };
let roomBytes = 0;
let hdrBytes = 0;

async function fetchSize(url) {
  try {
    const r = await fetch(url, { method: 'HEAD' });
    return Number(r.headers.get('content-length') || 0);
  } catch (_) { return 0; }
}
const loadGltfAsync = (url) => new Promise((res, rej) => new GLTFLoader().load(url, res, undefined, rej));
const loadHdrAsync  = (url) => new Promise((res, rej) => new HDRLoader().load(url, res, undefined, rej));

async function switchHero(key) {
  if (!HERO_URLS[key]) key = 's4a';
  activeHero = key;
  document.getElementById('btn-hero-s4a').classList.toggle('active', key === 's4a');
  document.getElementById('btn-hero-s3').classList.toggle('active', key === 's3');
  heroBadge.textContent = key === 's4a' ? '阶段 4A 新版金属' : '阶段 3 旧版对照';

  if (!loadedHeroes[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = '正在加载 ' + (key === 's4a' ? '阶段 4A 新版金属岛台...' : '阶段 3 旧版对照岛台...');
    const url = HERO_URLS[key];
    const [bytes, gltf] = await Promise.all([fetchSize(url), loadGltfAsync(url)]);
    const root = gltf.scene;
    root.position.copy(HERO_POS);
    const counts = key === 's4a' ? calibrateHeroStage04A(root) : calibrateHeroStage03Legacy(root);
    root.visible = false;
    scene.add(root);
    loadedHeroes[key] = { root, counts, bytes };
    loadingBadge.style.display = 'none';
  }

  Object.entries(loadedHeroes).forEach(([k, v]) => { v.root.visible = (k === key); });
  renderer.shadowMap.needsUpdate = true;

  // Bake Left & Right local CubeCamera probes inside the REAL classroom when s4a loads!
  if (key === 's4a' && (!chromeEnvL || !chromeEnvR)) {
    bakeDualChromeProbes(loadedHeroes.s4a.root);
  }

  const cur = loadedHeroes[key];
  const totTris = cur.counts.tris + roomCounts.tris;
  const totVerts = cur.counts.verts + roomCounts.verts;
  const totBytes = cur.bytes + roomBytes;
  statTris.textContent = totTris.toLocaleString();
  statVerts.textContent = totVerts.toLocaleString();
  statSize.textContent = (totBytes / (1024 * 1024)).toFixed(2) + ' MB';
}

async function init() {
  try {
    const [hBytes, rBytes, hdrTex, roomGltf] = await Promise.all([
      fetchSize(HDR_URL),
      fetchSize(ROOM_URL),
      loadHdrAsync(HDR_URL),
      loadGltfAsync(ROOM_URL),
    ]);
    hdrBytes = hBytes;
    roomBytes = rBytes;

    hdrTex.mapping = THREE.EquirectangularReflectionMapping;
    const envRT = pmrem.fromEquirectangular(hdrTex);
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.44;
    hdrTex.dispose();

    const roomRoot = roomGltf.scene;
    roomCounts = calibrateRoomShell(roomRoot);
    scene.add(roomRoot);

    await switchHero(activeHero);
    setPreset(params.get('cam') || 'human_eye', true);

    window.__STAGE04A_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchHero: (k) => switchHero(k),
      setPlanarEnabled: (en) => {
        planarReflectionEnabled = !!en;
        planarGlassMaterial.uniforms.uPlanarEnabled.value = planarReflectionEnabled ? 1.0 : 0.0;
      },
      getMetrics: () => {
        const cur = loadedHeroes[activeHero];
        return {
          hero: activeHero,
          planarEnabled: planarReflectionEnabled,
          fps: Number(statFps.textContent) || 0,
          heroTris: cur?.counts?.tris || 0,
          roomTris: roomCounts.tris,
          totalTris: (cur?.counts?.tris || 0) + roomCounts.tris,
          totalVerts: (cur?.counts?.verts || 0) + roomCounts.verts,
          calls: renderer.info.render.calls,
          heroBytes: cur?.bytes || 0,
          roomBytes,
          totalGlbBytes: (cur?.bytes || 0) + roomBytes,
          hdrBytes,
          gpu: unmaskedRenderer,
        };
      },
    };
  } catch (err) {
    loadingBadge.textContent = 'Stage 4A 加载失败: ' + (err?.message || String(err));
    console.error('Stage04A init error:', err);
  }
}

// =============================================================================
// 9. CONTROLS, RESIZE & REAL-TIME RENDER LOOP
// =============================================================================
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-hero-s4a').addEventListener('click', () => switchHero('s4a'));
document.getElementById('btn-hero-s3').addEventListener('click', () => switchHero('s3'));
document.getElementById('btn-clean').addEventListener('click', () => document.body.classList.toggle('clean-ui'));
window.addEventListener('keydown', (e) => {
  if (e.key === 'h' || e.key === 'H') document.body.classList.toggle('clean-ui');
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  reflectRT.dispose();
  reflectRT = createReflectRT();
  planarGlassMaterial.uniforms.tReflect.value = reflectRT.texture;
  planarGlassMaterial.uniforms.uResolution.value.set(reflectRT.width, reflectRT.height);
});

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
  updatePlanarReflection();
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

setPreset('human_eye', true);
init();
requestAnimationFrame(animate);
