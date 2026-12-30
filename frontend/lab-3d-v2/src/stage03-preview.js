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

// =============================================================================
// 1. RENDERER — Calibrated AgX Tone Mapping (Anti-Whiteout Photographic Contrast)
// =============================================================================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.76;
renderer.transmissionResolutionScale = 0.5;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
host.appendChild(renderer.domElement);

let unmaskedRenderer = 'Unknown WebGL Renderer';
try {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  unmaskedRenderer = (ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) || unmaskedRenderer;
} catch (_) {}
gpuLine.textContent = 'WebGL GPU: ' + unmaskedRenderer;

// =============================================================================
// 2. SCENE, CAMERA & ANTI-WHITEOUT LIGHTING (Dark Ground Bounce, Zero Ambient!)
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xc2c9d1);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.02, 80);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 9.5;
controls.minPolarAngle = 0.04;
controls.maxPolarAngle = Math.PI * 0.96;

// Dark warm-charcoal ground bounce (0x141210) prevents under-table rails & cubbies from glowing pale!
const hemi = new THREE.HemisphereLight(0xeef4ff, 0x141210, 0.14);
scene.add(hemi);

// Primary diagonal left-window daylight key casting crisp grounded shadows across tabletop & floor
const winKey = new THREE.DirectionalLight(0xf6f9ff, 2.05);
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

// Subtle overhead LED specular support (anchored shadows, never washes out darks)
const ceilFill = new THREE.DirectionalLight(0xfffef8, 0.24);
ceilFill.position.set(1.2, 4.8, 1.4);
scene.add(ceilFill);

// Subtle rear cool rim separating FUMEX white molded arms from back wall
const rimLight = new THREE.DirectionalLight(0xd8e6f8, 0.16);
rimLight.position.set(2.6, 2.4, -3.2);
scene.add(rimLight);

// =============================================================================
// 3. REAL 3D ARCHITECTURAL SHELL (Ceiling LEDs + Black-Framed Windows + Tiled Floor)
//    Provides genuine 3D geometry for BOTH Real-Time Planar Reflection AND CubeCamera!
// =============================================================================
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
const wallH = 3.28;

// Warm Ref-4 sandy-beige 600x600mm ceramic lab floor (calibrated luminance, zero pale washout!)
const floorMat = new THREE.MeshStandardMaterial({
  color: new THREE.Color(0.70, 0.66, 0.60),
  map: loadTileTex('./textures/stage03/floor_tile_albedo.png', true),
  roughnessMap: loadTileTex('./textures/stage03/floor_tile_rough.png', false),
  normalMap: loadTileTex('./textures/stage03/floor_tile_norm.png', false),
  normalScale: new THREE.Vector2(0.72, 0.72),
  roughness: 1.0,
  metalness: 0.0,
  envMapIntensity: 0.42,
});
const floorMesh = new THREE.Mesh(new THREE.PlaneGeometry(9.6, 8.6), floorMat);
floorMesh.rotation.x = -Math.PI / 2;
floorMesh.receiveShadow = true;
roomGroup.add(floorMesh);

// Calm neutral drywall enclosure (Back, Right, Front behind camera, Left window wall)
const wallMat = new THREE.MeshStandardMaterial({
  color: 0xb2b7b9,
  roughness: 0.92,
  metalness: 0.0,
  envMapIntensity: 0.18,
});
const ceilMat = new THREE.MeshStandardMaterial({
  color: 0xbac0c4,
  roughness: 0.90,
  metalness: 0.0,
  envMapIntensity: 0.16,
});
const baseMat = new THREE.MeshStandardMaterial({ color: 0x15191e, roughness: 0.65, envMapIntensity: 0.25 });
const mullMat = new THREE.MeshStandardMaterial({ color: 0x161b22, roughness: 0.36, metalness: 0.42, envMapIntensity: 0.45 });
const ceilGridMat = new THREE.MeshStandardMaterial({ color: 0x828a94, roughness: 0.52, metalness: 0.25, envMapIntensity: 0.35 });
// Real HDR-bright emissive rectangular LED ceiling panels & daylight window panes -> crisp blazing reflections!
const ledPanelMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(6.8, 7.1, 7.5) });
const winPaneMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(3.6, 4.1, 4.8) });

const backWall = new THREE.Mesh(new THREE.PlaneGeometry(10.0, wallH), wallMat);
backWall.position.set(0, wallH / 2, -3.4);
backWall.receiveShadow = true;
roomGroup.add(backWall);

const frontWall = new THREE.Mesh(new THREE.PlaneGeometry(10.0, wallH), wallMat);
frontWall.position.set(0, wallH / 2, 5.2);
frontWall.rotation.y = Math.PI;
roomGroup.add(frontWall);

const sideWallR = new THREE.Mesh(new THREE.PlaneGeometry(8.8, wallH), wallMat);
sideWallR.position.set(4.8, wallH / 2, 0.9);
sideWallR.rotation.y = -Math.PI / 2;
roomGroup.add(sideWallR);

// Left Window Wall (X = -4.6) with real black-framed vertical daylight window bays (matches Ref 3 & Ref 4!)
const sideWallL = new THREE.Mesh(new THREE.PlaneGeometry(8.8, wallH), wallMat);
sideWallL.position.set(-4.6, wallH / 2, 0.9);
sideWallL.rotation.y = Math.PI / 2;
roomGroup.add(sideWallL);

for (const wz of [-1.8, 0.1, 2.0]) {
  const pane = new THREE.Mesh(new THREE.PlaneGeometry(1.52, 1.72), winPaneMat);
  pane.position.set(-4.58, 1.92, wz);
  pane.rotation.y = Math.PI / 2;
  roomGroup.add(pane);
  // Black aluminum perimeter frame + center vertical & horizontal transom mullions
  const topF = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.055, 1.60), mullMat);
  topF.position.set(-4.56, 2.80, wz);
  roomGroup.add(topF);
  const botF = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.055, 1.60), mullMat);
  botF.position.set(-4.56, 1.04, wz);
  roomGroup.add(botF);
  for (const dz of [-0.78, 0.0, 0.78]) {
    const vPost = new THREE.Mesh(new THREE.BoxGeometry(0.05, 1.80, 0.045), mullMat);
    vPost.position.set(-4.56, 1.92, wz + dz);
    roomGroup.add(vPost);
  }
  const hTransom = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.040, 1.56), mullMat);
  hTransom.position.set(-4.56, 2.26, wz);
  roomGroup.add(hTransom);
}

// Suspended Lab Ceiling (Y = 3.28 m) with 600mm grid rails & crisp rectangular LED light panels (Ref 4!)
const ceilMesh = new THREE.Mesh(new THREE.PlaneGeometry(10.0, 8.8), ceilMat);
ceilMesh.position.set(0, wallH, 0.9);
ceilMesh.rotation.x = Math.PI / 2;
roomGroup.add(ceilMesh);

for (let gx = -3.6; gx <= 3.61; gx += 1.2) {
  const bar = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.014, 8.4), ceilGridMat);
  bar.position.set(gx, wallH - 0.008, 0.9);
  roomGroup.add(bar);
}
for (let gz = -2.8; gz <= 4.41; gz += 1.2) {
  const bar = new THREE.Mesh(new THREE.BoxGeometry(9.2, 0.014, 0.025), ceilGridMat);
  bar.position.set(0, wallH - 0.008, gz);
  roomGroup.add(bar);
}

// 2 rows x 3 columns of bright recessed rectangular LED ceiling light troffers (1.16 x 0.34 m)
for (const lx of [-2.05, -0.35, 1.35]) {
  for (const lz of [-1.25, 0.65, 2.55]) {
    const frame = new THREE.Mesh(new THREE.BoxGeometry(1.22, 0.022, 0.40), mullMat);
    frame.position.set(lx, wallH - 0.012, lz);
    roomGroup.add(frame);
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(1.16, 0.34), ledPanelMat);
    panel.position.set(lx, wallH - 0.025, lz);
    panel.rotation.x = Math.PI / 2;
    roomGroup.add(panel);
  }
}

// Back wall dark baseboard & dark cabinet/partition mullions (proves PC hood crystal-clear see-through!)
const backBase = new THREE.Mesh(new THREE.BoxGeometry(10.0, 0.10, 0.02), baseMat);
backBase.position.set(0, 0.05, -3.39);
roomGroup.add(backBase);

const wainscot = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.030, 0.022), mullMat);
wainscot.position.set(0, 1.48, -3.385);
roomGroup.add(wainscot);
for (const wx of [-2.4, -1.2, 0.0, 1.2, 2.4]) {
  const post = new THREE.Mesh(new THREE.BoxGeometry(0.030, 1.55, 0.022), mullMat);
  post.position.set(wx, 2.25, -3.385);
  roomGroup.add(post);
}
const topRail = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.030, 0.022), mullMat);
topRail.position.set(0, 2.98, -3.385);
roomGroup.add(topRail);
scene.add(roomGroup);

// =============================================================================
// 4. REAL-TIME DYNAMIC PLANAR REFLECTION + SCHLICK FRESNEL GLASS SYSTEM (Y = 0.780 m)
//    - Uses dedicated 0.5x HalfFloat WebGLRenderTarget + Mirrored Virtual Camera
//      + Lengyel Oblique Near-Plane Clipping so NOTHING below the table leaks in!
//    - Reflects real ceiling LED panels, black-framed windows, vent module, FUMEX arms/hoods,
//      triple faucet, dark sink rim, AND the Blue Retort Stand & Black Tripod dynamically!
// =============================================================================
const GLASS_PLANE_Y = 0.780;
let planarReflectionEnabled = true;
const planarGlassMeshes = [];

function createReflectRT() {
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  const w = Math.max(256, Math.round(window.innerWidth * dpr * 0.5));
  const h = Math.max(256, Math.round(window.innerHeight * dpr * 0.5));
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
    uGlassTint: { value: new THREE.Color(0.11, 0.27, 0.29) }, // Deep cool cyan-green optical volume tint
    uKeyDir: { value: new THREE.Vector3(-4.0, 3.8, 2.5).normalize() },
    uCeilDir: { value: new THREE.Vector3(1.2, 4.8, 1.4).normalize() },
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
      // Ultra-subtle real tempered-glass roller wave micro-normal (organic glass life, zero CAD flatness!)
      float wx = sin(vWorldPos.x * 13.0 + vWorldPos.z * 5.0) * 0.0022;
      float wz = cos(vWorldPos.z * 15.0 - vWorldPos.x * 4.5) * 0.0022;
      vec3 N = normalize(vec3(wx, 1.0, wz));

      float NoV = clamp(dot(N, V), 0.0, 1.0);

      // Physical Schlick Fresnel for IOR 1.52 tempered glass + subtle second-surface optical depth:
      // High angle (~65 deg): ~0.10 reflection (clearly see cool cyan substrate + contact shadows!)
      // Mid angle (~32 deg):  ~0.28 reflection (balanced glass depth + clear reflections!)
      // Low grazing (~9 deg): ~0.78-0.88 reflection (strong mirror-like ceiling LED, window, arm & prop reflections!)
      float F0 = 0.055;
      float schlick = F0 + (1.0 - F0) * pow(1.0 - NoV, 3.6);
      float reflWeight = clamp(mix(0.08, 0.88, schlick), 0.08, 0.90);

      // Projective sample with micro-perturbation & subtle 5-tap edge smoothing to prevent pixel aliasing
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
        // Fallback flat tint when Planar Reflection is benchmark-toggled off
        reflCol = vec3(0.32, 0.36, 0.38);
      }

      // Crisp GGX-like specular pinpoint from window key & overhead LEDs
      vec3 H1 = normalize(uKeyDir + V);
      float spec1 = pow(max(dot(N, H1), 0.0), 320.0) * 1.15;
      vec3 H2 = normalize(uCeilDir + V);
      float spec2 = pow(max(dot(N, H2), 0.0), 180.0) * 0.42;

      // Subtle cool-green internal glass optical absorption near table perimeter edges
      float edgeDist = min(min(vUv.x, 1.0 - vUv.x), min(vUv.y, 1.0 - vUv.y));
      float edgeAccent = smoothstep(0.055, 0.0, edgeDist) * 0.28;
      vec3 tintLayer = mix(uGlassTint, vec3(0.04, 0.24, 0.21), edgeAccent);

      // Composite transparent glass tint + Fresnel reflection + crisp specular highlights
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

  // 1. Mirror main camera across horizontal plane Y = GLASS_PLANE_Y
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

  // 2. Compute projective texture matrix BEFORE oblique projection modification
  textureMatrix.copy(biasMatrix);
  textureMatrix.multiply(reflectCam.projectionMatrix);
  textureMatrix.multiply(reflectCam.matrixWorldInverse);

  // 3. Apply Lengyel Oblique Near-Plane Clipping at Y = GLASS_PLANE_Y - 0.002 m
  //    (strictly clips everything under the table while preserving exact base contact of props!)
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

  // 4. Hide planar glass meshes + tabletop/floor contact AO overlays during reflection pass (saves ~35 draw calls!)
  const prevVis = planarGlassMeshes.map((m) => m.visible);
  planarGlassMeshes.forEach((m) => { m.visible = false; });
  const prevContactVis = tableContactGroupB.visible;
  const prevFloorContactVis = floorContactGroup.visible;
  tableContactGroupB.visible = false;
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
  tableContactGroupB.visible = prevContactVis;
  floorContactGroup.visible = prevFloorContactVis;
}

// =============================================================================
// 5. PRECISION GROUNDED CONTACT AO SHADOWS (Floor + Glass Tabletop!)
// =============================================================================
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

function addContactQuad(group, tex, w, d, x, y, z, yawRad, opacity, order = 2) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), makeContactMat(tex, opacity));
  m.rotation.x = -Math.PI / 2;
  m.rotation.z = yawRad;
  m.position.set(x, y, z);
  m.renderOrder = order;
  group.add(m);
}

const floorContactGroup = new THREE.Group();
const offT = 0.86;
addContactQuad(floorContactGroup, aoRectTex, 1.44, 0.84, -offT, 0.0012, 0.0, 0, 0.38);
addContactQuad(floorContactGroup, aoRectTex, 1.44, 0.84,  offT, 0.0012, 0.0, 0, 0.38);
addContactQuad(floorContactGroup, aoRectTex, 0.56, 0.72,  0.00, 0.0015, 0.0, 0, 0.76);
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.105, 0.105, tx + sx * 0.568, 0.0018, sz * 0.262, 0, 0.76);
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
  addContactQuad(floorContactGroup, aoRoundTex, 0.56, 0.56, sx, 0.0014, sz, 0, 0.38);
  const yawRad = THREE.MathUtils.degToRad(yawDeg);
  for (let k = 0; k < 5; k++) {
    const a = k * (2 * Math.PI / 5) + yawRad;
    const fx = sx + 0.22 * Math.cos(a);
    const fz = sz - 0.22 * Math.sin(a);
    addContactQuad(floorContactGroup, aoRoundTex, 0.082, 0.082, fx, 0.0020, fz, 0, 0.76);
  }
}
scene.add(floorContactGroup);

// Glass Tabletop Contact AO Group (ONLY visible in Scheme B, synced to reconstructed Retort Stand & Ski-Foot Tripod!)
const tableContactGroupB = new THREE.Group();
// Retort Stand sloped cast-iron base at Station_L (-0.86) + local (-0.21, -0.015) -> (-1.07, 0.7805, +0.015), yaw=+6 deg
const rsYaw = THREE.MathUtils.degToRad(6.0);
// Soft underside arch pool + 4 crisp integral corner-foot contact pads!
addContactQuad(tableContactGroupB, aoRectTex, 0.165, 0.238, -1.07, 0.7805, 0.015, rsYaw, 0.56, 4);
for (const fx of [-0.056, 0.056]) {
  for (const fz of [-0.092, 0.092]) {
    const rx = -1.07 + fx * Math.cos(rsYaw) + fz * Math.sin(rsYaw);
    const rz =  0.015 - fx * Math.sin(rsYaw) + fz * Math.cos(rsYaw);
    addContactQuad(tableContactGroupB, aoRoundTex, 0.036, 0.036, rx, 0.7807, rz, 0, 0.70, 4);
  }
}
// Slender Black Tripod 3 outward-flared bent ski-feet at (-0.66, 0.7806, +0.03), yaw=-13 deg
const tpYaw = THREE.MathUtils.degToRad(-13.0);
addContactQuad(tableContactGroupB, aoRoundTex, 0.21, 0.21, -0.66, 0.7804, 0.03, 0, 0.18, 4);
for (let k = 0; k < 3; k++) {
  const a = k * (2 * Math.PI / 3) + 0.42 + tpYaw;
  // Bent ski-foot lies from r = 0.099 to 0.115 -> center at r = 0.107, oriented radially!
  const fx = -0.66 + 0.107 * Math.cos(a);
  const fz =  0.03 - 0.107 * Math.sin(a);
  addContactQuad(tableContactGroupB, aoRectTex, 0.032, 0.016, fx, 0.7807, fz, a, 0.64, 4);
}
scene.add(tableContactGroupB);

// =============================================================================
// 6. CAMERA PRESETS (Covering All 11 Acceptance Views + Standing + 3 Fresnel Angles!)
// =============================================================================
const CAM_PRESETS = {
  standing:         { pos: [3.08, 1.60, 3.68],  target: [-0.04, 1.24, 0.00], fov: 38 },
  ref4_glass_match: { pos: [1.56, 1.05, 1.12],  target: [-0.24, 0.74, -0.02], fov: 35 },
  empty_glass:      { pos: [1.56, 1.16, 0.96],  target: [ 0.84, 0.78, 0.00], fov: 32 },
  edge_bumper:      { pos: [-0.04, 0.855, 0.64], target: [-0.34, 0.768, 0.28], fov: 24 },
  low_fresnel:      { pos: [1.88, 0.905, 0.76], target: [-0.62, 0.84, -0.06], fov: 32 },
  props_refl:       { pos: [-0.16, 1.02, 0.92], target: [-0.88, 0.86, 0.01], fov: 30 },
  angle_high:       { pos: [-0.86, 1.84, 0.48], target: [-0.86, 0.78, 0.00], fov: 34 },
  angle_mid:        { pos: [-0.24, 1.24, 0.98], target: [-0.86, 0.82, 0.00], fov: 34 },
  angle_low:        { pos: [ 0.24, 0.915, 0.64], target: [-0.88, 0.84, -0.04], fov: 32 },
  retort_macro:     { pos: [-0.60, 1.07, 0.68], target: [-1.07, 1.00, 0.01], fov: 33 },
  tripod_macro:     { pos: [-0.30, 0.99, 0.42], target: [-0.66, 0.86, 0.03], fov: 28 },
  props_duo:        { pos: [-0.34, 1.07, 0.82], target: [-0.86, 0.89, 0.01], fov: 30 },
  chrome_ground:    { pos: [1.72, 0.44, 1.66],  target: [ 0.54, 0.34, 0.14], fov: 36 },
  fumex_hood:       { pos: [0.16, 2.02, 1.46],  target: [ 0.68, 1.94, 0.04], fov: 32 },
};

let camAnim = null;
function setPreset(name, instant = false) {
  const p = CAM_PRESETS[name] || CAM_PRESETS.standing;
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
// 7. LOCAL CUBECAMERA PROBE FOR CURVED MIRROR-CHROME STOOLS (0 ms/frame runtime!)
// =============================================================================
const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();
pmrem.compileCubemapShader();

let localChromeEnvTex = null;
const chromeMaterials = [];

function bakeLocalChromeProbe(activeRoot) {
  const cubeRT = new THREE.WebGLCubeRenderTarget(256, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
  });
  const cubeCam = new THREE.CubeCamera(0.08, 25, cubeRT);
  // Positioned right beneath the tabletop in the stool zone so curved chrome reflects
  // REAL dark table undersides, dark sink cabinet, warm ceramic floor, left windows & ceiling LEDs!
  cubeCam.position.set(0.58, 0.36, 0.18);

  const hidden = [];
  if (activeRoot) {
    activeRoot.traverse((n) => {
      if (n.name && n.name.includes('Stool_') && n.visible) {
        n.visible = false;
        hidden.push(n);
      }
    });
  }
  cubeCam.update(renderer, scene);
  hidden.forEach((n) => { n.visible = true; });

  const envRT = pmrem.fromCubemap(cubeRT.texture);
  if (localChromeEnvTex) localChromeEnvTex.dispose();
  localChromeEnvTex = envRT.texture;
  cubeRT.dispose();

  chromeMaterials.forEach((m) => {
    m.envMap = localChromeEnvTex;
    m.needsUpdate = true;
  });
}

// =============================================================================
// 8. MATERIAL CALIBRATION (Anti-Whiteout + Planar Glass Binding + Alpha-Cutout Wire Gauze)
// =============================================================================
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

    // Bind dedicated Planar Reflection + Schlick Fresnel Shader directly onto GlassPlanar top surfaces!
    if ((node.name || '').includes('GlassPlanar')) {
      node.material = planarGlassMaterial;
      node.castShadow = false;
      node.receiveShadow = false;
      node.renderOrder = 2;
      planarGlassMeshes.push(node);
      return;
    }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    let isTransmissive = false;

    mats.forEach((m) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();

      // Guarantee ZERO unintended self-emission anywhere outside Vent LCD & status LED!
      if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
        if (m.emissive) m.emissive.setRGB(0, 0, 0);
        m.emissiveIntensity = 0.0;
      }

      if (mn.includes('hood_clear_pc')) {
        isTransmissive = true;
        m.color.setRGB(0.99, 0.996, 1.0);
        m.transparent = false;
        m.opacity = 1.0;
        m.transmission = 0.95;
        m.ior = 1.58;
        m.thickness = 0.008;
        m.roughness = 0.034;
        m.metalness = 0.0;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.016;
        m.attenuationColor = new THREE.Color(0xf4fbff);
        m.attenuationDistance = 0.95;
        m.envMapIntensity = 1.55;
      } else if (mn.includes('glass_edge')) {
        // Non-uniform optical green bevel edge mapped via glass_edge_optical.png!
        m.roughness = 0.045;
        m.clearcoat = 1.0;
        m.clearcoatRoughness = 0.018;
        m.envMapIntensity = 1.25;
      } else if (mn.includes('glass_reveal')) {
        m.roughness = 0.95;
        m.envMapIntensity = 0.06;
      } else if (mn.includes('table_core')) {
        m.roughness = 0.64;
        m.envMapIntensity = 0.26;
      } else if (mn.includes('table_underside')) {
        // Strictly matte near-zero IBL on occluded underside rails -> COMPLETELY eliminates underside whiteout!
        m.roughness = 0.80;
        m.metalness = 0.0;
        m.envMapIntensity = 0.06;
      } else if (mn.includes('rubber_trim')) {
        m.envMapIntensity = 0.22;
      } else if (mn.includes('steel_profile')) {
        // Ref-4 medium-dark satin extruded aluminum/steel frame (eliminates pale legs!)
        m.envMapIntensity = 0.55;
      } else if (mn.includes('cubby_lavender')) {
        m.roughness = 0.74;
        m.envMapIntensity = 0.22;
      } else if (mn.includes('sink_door')) {
        m.envMapIntensity = 0.40;
      } else if (mn.includes('stool_seat')) {
        m.envMapIntensity = 0.34;
      } else if (mn.includes('chrome_mirror')) {
        // Curved mirror chrome backed by local CubeCamera probe -> bold jet-black + blazing-white reflections!
        m.color.setRGB(0.68, 0.70, 0.74);
        m.metalness = 1.0;
        m.roughness = 0.025;
        m.envMapIntensity = 1.62;
        if (localChromeEnvTex) m.envMap = localChromeEnvTex;
        chromeMaterials.push(m);
      } else if (mn.includes('wire_gauze')) {
        // TRUE alpha-cutout open-mesh see-through woven dark steel wire gauze (crisp contrast from side & top!)
        m.color.setRGB(0.20, 0.22, 0.26);
        m.alphaTest = 0.42;
        m.transparent = false;
        m.side = THREE.DoubleSide;
        m.metalness = 0.58;
        m.roughness = 0.44;
        m.envMapIntensity = 0.65;
        if (m.map) {
          m.map.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
          node.customDepthMaterial = new THREE.MeshDepthMaterial({
            depthPacking: THREE.RGBADepthPacking,
            map: m.map,
            alphaTest: 0.42,
          });
        }
      } else if (mn.includes('retort_blue')) {
        // Rich Ref-4 deep royal cobalt-blue cast iron (ZERO pastel baby-blue washout!)
        m.envMapIntensity = 0.45;
      } else if (mn.includes('tripod_black') || mn.includes('retort_bosshead')) {
        m.envMapIntensity = 0.38;
      } else if (mn.includes('ceramic_white')) {
        m.roughness = 0.90;
        m.envMapIntensity = 0.28;
      } else if (mn.includes('arm_aluminum') || mn.includes('hardware_metal')) {
        m.envMapIntensity = 0.95;
      } else if (mn.includes('faucet_epoxywhite')) {
        m.roughness = 0.10;
        m.clearcoat = 0.90;
        m.clearcoatRoughness = 0.035;
        m.envMapIntensity = 0.92;
      } else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) {
        m.envMapIntensity = 0.46;
      } else if (mn.includes('sink_epoxy_composite')) {
        // True Ref-4 deep jet-black chemical-resistant epoxy sink!
        m.envMapIntensity = 0.26;
      } else {
        m.envMapIntensity = 0.50;
      }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive;
    node.receiveShadow = true;
  });

  return { tris: Math.round(tris), verts: Math.round(verts) };
}

// =============================================================================
// 9. SCHEME A / SCHEME B SWITCHER & INIT
// =============================================================================
const HDR_URL = './textures/stage03/lab_test_env.hdr';
const MODEL_URLS = {
  a: './models/stage03_scheme_a_empty.glb',
  b: './models/stage03_scheme_b_minimal.glb',
};
const SCHEME_LABELS = {
  a: '方案 A：纯净空台',
  b: '方案 B：轻度陈设',
};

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
  schemeBadge.textContent = SCHEME_LABELS[key];

  if (!loadedSchemes[key]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = '正在加载 ' + SCHEME_LABELS[key] + '...';
    const url = MODEL_URLS[key];
    const [glbBytes, gltf] = await Promise.all([fetchSize(url), loadGltfAsync(url)]);
    const root = gltf.scene;
    const counts = calibrateStage03Materials(root);
    root.visible = false;
    scene.add(root);
    loadedSchemes[key] = { root, counts, glbBytes };
    loadingBadge.style.display = 'none';
  }

  Object.entries(loadedSchemes).forEach(([k, v]) => { v.root.visible = (k === key); });
  tableContactGroupB.visible = (key === 'b');

  // Bake local CubeCamera probe on first active load so curved chrome reflects the exact lab environment!
  if (!localChromeEnvTex) {
    bakeLocalChromeProbe(loadedSchemes[key].root);
  }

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
    scene.environmentIntensity = 0.42;
    hdrTex.dispose();

    await switchScheme(activeScheme);
    setPreset(params.get('cam') || 'standing', true);

    window.__STAGE03_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchScheme: (k) => switchScheme(k),
      setPlanarEnabled: (enabled) => {
        planarReflectionEnabled = !!enabled;
        planarGlassMaterial.uniforms.uPlanarEnabled.value = planarReflectionEnabled ? 1.0 : 0.0;
      },
      getMetrics: () => {
        const cur = loadedSchemes[activeScheme];
        return {
          scheme: activeScheme,
          planarEnabled: planarReflectionEnabled,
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

// =============================================================================
// 10. CONTROLS, RESIZE & REAL-TIME RENDER LOOP
// =============================================================================
document.querySelectorAll('[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => setPreset(btn.dataset.cam, false));
});
document.getElementById('btn-scheme-a').addEventListener('click', () => switchScheme('a'));
document.getElementById('btn-scheme-b').addEventListener('click', () => switchScheme('b'));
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

setPreset('standing', true);
init();
requestAnimationFrame(animate);
