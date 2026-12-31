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
const cntBadge = document.getElementById('cnt-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

const GLASS_PLANE_Y = 0.780;
const LOD_DIST_M = 3.85;     // < 3.85m: 100% full high-precision LOD0 (foreground/inspected islands); >= 3.85m: crisp LOD1!
const LAYER_COMMON = 0;      // Visible in BOTH Main & Planar Reflection (walls, ceiling, LEDs, vista, curtains, props)
const LAYER_MAIN_ONLY = 1;   // Main camera ONLY (floor, cab props/glass, dynamic LOD0/LOD1 islands & stools, contact AO, planar glass)
const LAYER_REFL_LOD1 = 2;   // Reflection camera ONLY (all 8 upper islands & 32 arms in lightweight LOD1!)

// =============================================================================
// 1. RENDERER (Locked ACESFilmic Photographic Baseline + Static Shadow Cache)
// =============================================================================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.0));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.00;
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
// 2. SCENE, CAMERA (Layers 0+1) & DECOUPLED WINDOW-LIGHT RIG
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xd2dce6);

const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.02, 70);
camera.layers.set(LAYER_COMMON);
camera.layers.enable(LAYER_MAIN_ONLY);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 15.5;
controls.minPolarAngle = 0.05;
controls.maxPolarAngle = Math.PI * 0.94;

const winKey = new THREE.DirectionalLight(0xfcfdff, 0.26);
winKey.position.set(-5.8, 3.60, 4.20);
winKey.target.position.set(0.0, 0.72, 0.0);
winKey.castShadow = true;
winKey.shadow.mapSize.set(1024, 1024);
winKey.shadow.camera.near = 0.8;
winKey.shadow.camera.far = 20.0;
const sd = 5.4;
winKey.shadow.camera.left = -sd;
winKey.shadow.camera.right = sd;
winKey.shadow.camera.top = sd;
winKey.shadow.camera.bottom = -sd;
winKey.shadow.bias = -0.00026;
winKey.shadow.normalBias = 0.012;
scene.add(winKey);
scene.add(winKey.target);

// =============================================================================
// 3. SINGLE SHARED REAL-TIME PLANAR REFLECTION FOR ALL 16 GLASS TABLETOPS!
//    Uses Layer 0 + Layer 2 (LOD1 Upper ONLY -> skips Floor, 32 Stools, Lowers & CabProps!)
// =============================================================================
let planarGlassInst = null;
let lastReflCalls = 0;

function createReflectRT() {
  const dpr = Math.min(window.devicePixelRatio || 1, 1.0);
  const w = Math.max(256, Math.round(window.innerWidth * dpr * 0.34));
  const h = Math.max(256, Math.round(window.innerHeight * dpr * 0.34));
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
reflectCam.layers.set(LAYER_COMMON);
reflectCam.layers.enable(LAYER_REFL_LOD1);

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
    uGlassTint: { value: new THREE.Color(0.10, 0.25, 0.27) },
    uKeyDir: { value: new THREE.Vector3(-5.8, 2.82, 4.20).normalize() },
    uCeilDir: { value: new THREE.Vector3(-0.15, 4.4, 0.35).normalize() },
    uResolution: { value: new THREE.Vector2(reflectRT.width, reflectRT.height) },
  },
  vertexShader: /* glsl */ `
    uniform mat4 uTextureMatrix;
    varying vec4 vReflectUv;
    varying vec3 vWorldPos;
    varying vec2 vUv;
    void main() {
      vUv = uv;
      vec4 localPos = vec4(position, 1.0);
      #ifdef USE_INSTANCING
        localPos = instanceMatrix * localPos;
      #endif
      vec4 wp = modelMatrix * localPos;
      vWorldPos = wp.xyz;
      vReflectUv = uTextureMatrix * wp;
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  fragmentShader: /* glsl */ `
    uniform sampler2D tReflect;
    uniform vec3 uGlassTint;
    uniform vec3 uKeyDir;
    uniform vec3 uCeilDir;
    uniform vec2 uResolution;
    varying vec4 vReflectUv;
    varying vec3 vWorldPos;
    varying vec2 vUv;

    void main() {
      vec3 V = normalize(cameraPosition - vWorldPos);
      float wx = sin(vWorldPos.x * 13.0 + vWorldPos.z * 5.0) * 0.0018;
      float wz = cos(vWorldPos.z * 15.0 - vWorldPos.x * 4.5) * 0.0018;
      vec3 N = normalize(vec3(wx, 1.0, wz));
      float NoV = clamp(dot(N, V), 0.0, 1.0);

      float F0 = 0.055;
      float schlick = F0 + (1.0 - F0) * pow(1.0 - NoV, 3.6);
      float reflWeight = clamp(mix(0.08, 0.88, schlick), 0.08, 0.90);

      vec2 baseUv = vReflectUv.xy / max(vReflectUv.w, 0.0001);
      vec2 uvPerturbed = clamp(baseUv + vec2(wx, wz) * 0.14, vec2(0.002), vec2(0.998));
      vec2 texel = 0.72 / uResolution;

      vec3 c0 = texture2D(tReflect, uvPerturbed).rgb;
      vec3 c1 = texture2D(tReflect, clamp(uvPerturbed + vec2( texel.x, 0.0), vec2(0.002), vec2(0.998))).rgb;
      vec3 c2 = texture2D(tReflect, clamp(uvPerturbed + vec2(-texel.x, 0.0), vec2(0.002), vec2(0.998))).rgb;
      vec3 c3 = texture2D(tReflect, clamp(uvPerturbed + vec2(0.0,  texel.y), vec2(0.002), vec2(0.998))).rgb;
      vec3 c4 = texture2D(tReflect, clamp(uvPerturbed + vec2(0.0, -texel.y), vec2(0.002), vec2(0.998))).rgb;
      vec3 reflCol = c0 * 0.44 + (c1 + c2 + c3 + c4) * 0.14;

      vec3 H1 = normalize(uKeyDir + V);
      float spec1 = pow(max(dot(N, H1), 0.0), 320.0) * 1.15;
      vec3 H2 = normalize(uCeilDir + V);
      float spec2 = pow(max(dot(N, H2), 0.0), 180.0) * 0.40;

      float edgeDist = min(min(vUv.x, 1.0 - vUv.x), min(vUv.y, 1.0 - vUv.y));
      float edgeAccent = smoothstep(0.055, 0.0, edgeDist) * 0.28;
      vec3 tintLayer = mix(uGlassTint, vec3(0.04, 0.24, 0.21), edgeAccent);

      float tintAlpha = clamp(0.15 + 0.18 * (1.0 - NoV) + edgeAccent * 0.32, 0.14, 0.46);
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
  if (!planarGlassInst || !planarGlassInst.visible) return;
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

  const prevRT = renderer.getRenderTarget();
  const prevShadowAuto = renderer.shadowMap.autoUpdate;
  renderer.shadowMap.autoUpdate = false;
  renderer.setRenderTarget(reflectRT);
  renderer.clear();
  renderer.render(scene, reflectCam);
  lastReflCalls = renderer.info.render.calls;
  renderer.setRenderTarget(prevRT);
  renderer.shadowMap.autoUpdate = prevShadowAuto;
}

// =============================================================================
// 4. OPTICAL SHADERS (0ms/frame! Crystal-Clear FUMEX PC Hood + Borosilicate + Cabinet Door!)
// =============================================================================
function createFumexPolycarbonateHoodMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: {
      tCube: { value: null },
      uHasCube: { value: 0.0 },
      uLedDir: { value: new THREE.Vector3(-0.18, 0.96, 0.22).normalize() },
      uWinDir: { value: new THREE.Vector3(-0.88, 0.36, 0.30).normalize() },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      void main() {
        vec4 localPos = vec4(position, 1.0);
        mat3 nMat = mat3(modelMatrix);
        #ifdef USE_INSTANCING
          localPos = instanceMatrix * localPos;
          nMat = mat3(modelMatrix) * mat3(instanceMatrix);
        #endif
        vec4 wp = modelMatrix * localPos;
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(nMat * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform samplerCube tCube;
      uniform float uHasCube;
      uniform vec3 uLedDir;
      uniform vec3 uWinDir;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vec3 N = normalize(vWorldNormal);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float NoV = clamp(abs(dot(N, V)), 0.0, 1.0);

        float fresnel = 0.038 + 0.962 * pow(1.0 - NoV, 3.2);
        float rimGlow = pow(1.0 - NoV, 2.4);

        vec3 R = reflect(-V, N);
        vec3 envRefl = uHasCube > 0.5 ? textureCube(tCube, R).rgb : vec3(0.85, 0.90, 0.94);

        vec3 H1 = normalize(uLedDir + V);
        vec3 H2 = normalize(uWinDir + V);
        float specLed = pow(max(dot(N, H1), 0.0), 190.0) * 2.80;
        float specWin = pow(max(dot(N, H2), 0.0), 110.0) * 1.45;
        float lipRing = smoothstep(0.32, 0.0, abs(N.y)) * (0.28 + rimGlow * 0.45);

        vec3 pcTint = vec3(0.95, 0.975, 0.99);
        vec3 reflHighlight = envRefl * 0.95 + vec3(1.0, 0.995, 0.98) * (specLed + specWin);

        float alpha = clamp(0.045 + fresnel * 0.48 + (specLed + specWin) * 0.42 + lipRing * 0.34, 0.045, 0.86);
        vec3 col = mix(pcTint, reflHighlight, clamp((fresnel * 0.72 + (specLed + specWin) * 0.45) / max(alpha, 0.01), 0.18, 0.96));
        col += vec3(0.92, 0.96, 0.99) * lipRing * 0.32;

        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
}

function createBorosilicateGlassMaterial(isCabinet = true) {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: {
      uWinDir: { value: new THREE.Vector3(-0.78, 0.46, 0.42).normalize() },
      uCeilDir: { value: new THREE.Vector3(0.18, 0.96, 0.16).normalize() },
      uFillDir: { value: new THREE.Vector3(0.84, 0.34, -0.40).normalize() },
      uIsCabinet: { value: isCabinet ? 1.0 : 0.0 },
    },
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      void main() {
        vec4 localPos = vec4(position, 1.0);
        mat3 nMat = mat3(modelMatrix);
        #ifdef USE_INSTANCING
          localPos = instanceMatrix * localPos;
          nMat = mat3(modelMatrix) * mat3(instanceMatrix);
        #endif
        vec4 wp = modelMatrix * localPos;
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(nMat * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uWinDir;
      uniform vec3 uCeilDir;
      uniform vec3 uFillDir;
      uniform float uIsCabinet;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vec3 N = normalize(vWorldNormal);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float NoV = clamp(abs(dot(N, V)), 0.0, 1.0);

        float rimEdge = pow(1.0 - NoV, 1.85);
        float outerDark = smoothstep(0.14, 0.80, rimEdge);

        vec3 H1 = normalize(uWinDir + V);
        vec3 H2 = normalize(uCeilDir + V);
        vec3 H3 = normalize(uFillDir + V);
        float spec1 = pow(max(dot(N, H1), 0.0), 140.0) * 2.50;
        float spec2 = pow(max(dot(N, H2), 0.0), 85.0) * 1.35;
        float spec3 = pow(max(dot(N, H3), 0.0), 55.0) * 0.60;

        float dBase = uIsCabinet > 0.5
          ? min(min(abs(vWorldPos.y - 0.756), abs(vWorldPos.y - 1.164)), abs(vWorldPos.y - 1.579))
          : abs(vWorldPos.y - 0.786);
        float baseRing = smoothstep(0.014, 0.0, dBase) * 0.58;

        vec3 darkRimCol = vec3(0.07, 0.11, 0.12);
        vec3 bodyCol = vec3(0.58, 0.69, 0.71);
        vec3 col = mix(bodyCol, darkRimCol, clamp(outerDark * 0.94 + baseRing * 0.50, 0.0, 0.95));
        col += vec3(0.98, 1.0, 1.0) * (spec1 + spec2 + spec3 + baseRing * 0.46);

        float alpha = clamp(0.13 + outerDark * 0.72 + (spec1 + spec2) * 0.58 + baseRing * 0.42, 0.13, 0.95);
        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
}

function createCabinetDoorGlassMaterial() {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: { tCube: { value: null }, uHasCube: { value: 0.0 } },
    vertexShader: /* glsl */ `
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;
      void main() {
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vWorldNormal = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: /* glsl */ `
      uniform samplerCube tCube;
      uniform float uHasCube;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vec3 N = normalize(vWorldNormal);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float NoV = clamp(abs(dot(N, V)), 0.0, 1.0);
        float fresnel = 0.055 + 0.945 * pow(1.0 - NoV, 3.4);
        vec3 R = reflect(-V, N);
        vec3 reflCol = uHasCube > 0.5 ? textureCube(tCube, R).rgb : vec3(0.45, 0.50, 0.52);
        float reflLum = dot(reflCol, vec3(0.2126, 0.7152, 0.0722));
        float reflStrength = clamp(fresnel * 1.15 + smoothstep(0.65, 2.2, reflLum) * (0.14 + fresnel * 0.65), 0.05, 0.68);
        vec3 tint = vec3(0.76, 0.87, 0.86);
        float baseAlpha = 0.045 + 0.06 * (1.0 - NoV);
        float outAlpha = clamp(baseAlpha + reflStrength * 0.88, 0.05, 0.72);
        vec3 outCol = mix(tint, reflCol * 1.12, clamp(reflStrength / max(outAlpha, 0.01), 0.25, 0.96));
        gl_FragColor = vec4(outCol, outAlpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
}

// =============================================================================
// 5. INSTANCED GROUNDED CONTACT SHADOWS (2 Draw Calls for ALL 8 Islands + 32 Stools!)
// =============================================================================
const texLoader = new THREE.TextureLoader();
const aoRoundTex = texLoader.load('./textures/stage04c/contact_ao_round.png');
const aoRectTex = texLoader.load('./textures/stage04c/contact_ao_rect.png');

const _dummy = new THREE.Object3D();
function buildInstancedContactAO(manifest) {
  const roundMatrices = [];
  const rectMatrices = [];

  let currentIslandIdx = 0;
  function pushQuad(list, w, d, wx, wy, wz, yawRad) {
    _dummy.position.set(wx, wy, wz);
    _dummy.rotation.set(-Math.PI / 2, 0, yawRad);
    _dummy.scale.set(w, d, 1);
    _dummy.updateMatrix();
    list.push({ mat: _dummy.matrix.clone(), islandIdx: currentIslandIdx });
  }

  const offT = manifest.off_t;
  for (const isl of manifest.islands) {
    currentIslandIdx = isl.index;
    const ix = isl.tx, iz = isl.tz;

    pushQuad(rectMatrices, 0.70, 0.84, ix, 0.0018, iz, 0);
    for (const tx of [-offT, offT]) {
      for (const sx of [-1, 1]) {
        for (const sz of [-1, 1]) {
          pushQuad(roundMatrices, 0.125, 0.125, ix + tx + sx * 0.568, 0.0020, iz + sz * 0.262, 0);
        }
      }
    }
    for (const st of isl.stools) {
      pushQuad(roundMatrices, 0.44, 0.44, st.tx, 0.0016, st.tz, 0);
      for (let k = 0; k < 5; k++) {
        const a = k * (2 * Math.PI / 5) + st.try_rad;
        pushQuad(roundMatrices, 0.095, 0.095, st.tx + 0.22 * Math.cos(a), 0.0024, st.tz - 0.22 * Math.sin(a), 0);
      }
    }
    for (const pr of isl.props) {
      if (pr.type === 'retort') {
        pushQuad(rectMatrices, 0.17, 0.24, pr.tx, 0.7806, pr.tz, pr.try_rad);
      } else if (pr.type === 'tripod') {
        pushQuad(roundMatrices, 0.20, 0.20, pr.tx, 0.7805, pr.tz, 0);
      } else if (pr.type === 'glass') {
        pushQuad(roundMatrices, 0.10, 0.10, pr.tx - 0.048, 0.7806, pr.tz - 0.012, 0);
        pushQuad(roundMatrices, 0.09, 0.09, pr.tx + 0.045, 0.7806, pr.tz + 0.016, 0);
      }
    }
  }

  const planeGeo = new THREE.PlaneGeometry(1, 1);
  const roundMat = new THREE.MeshBasicMaterial({
    map: aoRoundTex, transparent: true, opacity: 0.64, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  });
  const rectMat = new THREE.MeshBasicMaterial({
    map: aoRectTex, transparent: true, opacity: 0.60, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  });

  const roundInst = new THREE.InstancedMesh(planeGeo, roundMat, roundMatrices.length);
  const rectInst  = new THREE.InstancedMesh(planeGeo, rectMat,  rectMatrices.length);
  roundInst.layers.set(LAYER_MAIN_ONLY);
  rectInst.layers.set(LAYER_MAIN_ONLY);
  roundInst.renderOrder = 3;
  rectInst.renderOrder = 3;
  roundInst.frustumCulled = false;
  rectInst.frustumCulled = false;

  roundMatrices.forEach((e, i) => roundInst.setMatrixAt(i, e.mat));
  rectMatrices.forEach((e, i) => rectInst.setMatrixAt(i, e.mat));
  roundInst.instanceMatrix.needsUpdate = true;
  rectInst.instanceMatrix.needsUpdate = true;

  function setActiveIslands(n) {
    let rc = 0, qc = 0;
    for (let i = 0; i < roundMatrices.length; i++) if (roundMatrices[i].islandIdx < n) rc++;
    for (let i = 0; i < rectMatrices.length; i++)  if (rectMatrices[i].islandIdx < n)  qc++;
    roundInst.count = rc;
    rectInst.count = qc;
  }
  return { roundInst, rectInst, setActiveIslands };
}

// =============================================================================
// 6. MULTI-ZONE CUBECAMERA PROBES (0ms/frame!)
// =============================================================================
const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();
pmrem.compileCubemapShader();

function bakeCubeProbeRaw(worldPos, hideList = [], size = 256) {
  const prev = hideList.map((n) => n.visible);
  hideList.forEach((n) => { n.visible = false; });
  const rt = new THREE.WebGLCubeRenderTarget(size, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
    magFilter: THREE.LinearFilter,
  });
  const cam = new THREE.CubeCamera(0.06, 26, rt);
  cam.layers.set(LAYER_COMMON);
  cam.layers.enable(LAYER_MAIN_ONLY);
  cam.position.copy(worldPos);
  cam.update(renderer, scene);
  hideList.forEach((n, i) => { n.visible = prev[i]; });
  return rt;
}

// =============================================================================
// 7. STAGE 6A STANDARD ACCEPTANCE CAMERAS
// =============================================================================
const CAM_PRESETS = {
  human_eye:         { pos: [ 0.24, 1.60,  4.42], target: [-0.22, 1.28, -6.20], fov: 44.0 },
  ref4_match:        { pos: [ 4.68, 1.56,  5.08], target: [ 0.65, 0.84, -1.35], fov: 51.55 },
  podium_to_rear:    { pos: [ 0.05, 1.62, -5.25], target: [ 0.00, 1.18,  4.80], fov: 48.0 },
  window_side:       { pos: [-4.25, 1.58,  4.45], target: [ 1.35, 1.08, -2.50], fov: 48.0 },
  former_ph_closeup: { pos: [-0.36, 1.44,  2.36], target: [-2.26, 0.90,  0.68], fov: 40.0 },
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
    if (state.s6a) state.s6a.updateDynamicLOD(true);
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
// 8. LOADERS & FULL-LAB INSTANCED LOD0/LOD1 BUILDER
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

function setMaxAniso(m) {
  ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach((k) => {
    if (m[k]) { m[k].anisotropy = MAX_ANISO; m[k].needsUpdate = true; }
  });
}

function calibrateModuleMaterial(m, aoModTex, hoodShader, deskGlassShader, chromeMats, hasUv1 = false) {
  const mn = (m.name || '').toLowerCase();
  if (mn.includes('hood_clear_pc')) return hoodShader;
  if (mn.includes('labglasswareboro')) return deskGlassShader;

  const needsCoat = mn.includes('faucet_epoxywhite') || mn.includes('glass_edge');
  let out = m;
  if (!needsCoat && m.isMeshPhysicalMaterial) {
    out = new THREE.MeshStandardMaterial({
      name: m.name,
      color: m.color ? m.color.clone() : new THREE.Color(1, 1, 1),
      map: m.map || null,
      normalMap: m.normalMap || null,
      normalScale: m.normalScale ? m.normalScale.clone() : new THREE.Vector2(1, 1),
      roughnessMap: m.roughnessMap || null,
      metalnessMap: m.metalnessMap || null,
      emissive: m.emissive ? m.emissive.clone() : new THREE.Color(0, 0, 0),
      emissiveMap: m.emissiveMap || null,
      emissiveIntensity: m.emissiveIntensity ?? 0,
      metalness: m.metalness ?? 0,
      roughness: m.roughness ?? 0.5,
      side: m.side,
    });
  }

  setMaxAniso(out);
  // CRITICAL: Zero out glTF KHR_materials_transmission (e.g. M_Glass_Edge) so Three.js NEVER spawns a hidden 2nd/3rd transmission pass!
  if ('transmission' in out) out.transmission = 0.0;
  if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
    if (out.emissive) out.emissive.setRGB(0, 0, 0);
    out.emissiveIntensity = 0.0;
  }
  if (hasUv1 && aoModTex && !mn.includes('glass_') && !mn.includes('displaylcd') && !mn.includes('vent_led') && !mn.includes('chrome')) {
    out.aoMap = aoModTex;
    out.aoMapIntensity = mn.includes('underdesk') || mn.includes('cubby') ? 0.72 : 0.48;
  }
  if (mn.includes('chrome_polished')) {
    out.color.setRGB(0.68, 0.71, 0.76); out.metalness = 1.0; out.roughness = 0.90; out.envMapIntensity = 1.75;
    chromeMats.push(out);
  } else if (mn.includes('alum_anodized_leg')) { out.metalness = 0.85; out.roughness = 1.0; out.envMapIntensity = 1.08; }
  else if (mn.includes('arm_alum_tube')) { out.metalness = 0.90; out.roughness = 1.0; out.envMapIntensity = 1.25; }
  else if (mn.includes('stainless_hardware')) { out.metalness = 0.97; out.roughness = 1.0; out.envMapIntensity = 1.32; }
  else if (mn.includes('sink_cabinet_door')) { out.metalness = 0.10; out.roughness = 0.72; out.envMapIntensity = 0.32; }
  else if (mn.includes('vent_housing_powderwhite')) { out.metalness = 0.08; out.roughness = 0.72; out.envMapIntensity = 0.32; }
  else if (mn.includes('glass_edge')) { out.roughness = 0.040; out.clearcoat = 1.0; out.clearcoatRoughness = 0.016; out.envMapIntensity = 1.45; }
  else if (mn.includes('wire_gauze')) {
    out.color.setRGB(0.20, 0.22, 0.26); out.alphaTest = 0.42; out.transparent = false; out.side = THREE.DoubleSide; out.metalness = 0.58; out.roughness = 0.44; out.envMapIntensity = 0.72;
  } else if (mn.includes('retort_base_blue')) { out.metalness = 0.14; out.roughness = 0.42; out.envMapIntensity = 0.45; }
  else if (mn.includes('tripod_black') || mn.includes('stool_steel')) { out.metalness = 0.14; out.envMapIntensity = 0.36; }
  else if (mn.includes('faucet_epoxywhite')) { out.roughness = 0.09; out.clearcoat = 0.92; out.envMapIntensity = 1.15; }
  else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) { out.roughness = 0.36; out.envMapIntensity = 0.44; }
  else if (mn.includes('rubber_trim') || mn.includes('sink_epoxy_composite')) { out.envMapIntensity = 0.14; }
  else if (mn.includes('cubby_lavender') || mn.includes('stool_seat')) { out.envMapIntensity = 0.20; }
  else { out.envMapIntensity = 0.30; }
  out.needsUpdate = true;
  return out;
}

function calibrateRoomShell(roomRoot, lightmaps, cabBoroMat, cabDoorShader) {
  let tris = 0, verts = 0;
  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const g = node.geometry;
    tris += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
    verts += g.attributes.position ? g.attributes.position.count : 0;

    const hasUv1 = Boolean(g?.attributes?.uv1);
    let lmTex = null, lmInt = 2.15;
    if (nn.includes('Room_Floor_LM'))           { lmTex = lightmaps.floor;      lmInt = 2.15; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_WallsCeil_LM'))  { lmTex = lightmaps.walls;      lmInt = 2.10; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_Curtains_LM'))   { lmTex = lightmaps.curtains;   lmInt = 2.30; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_CabCarcass_LM')) { lmTex = lightmaps.cabCarcass; lmInt = 3.55; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_CabProps_LM'))   { lmTex = lightmaps.cabProps;   lmInt = 2.28; node.layers.set(LAYER_MAIN_ONLY); } // Saves 30 calls in reflection!

    if (nn.includes('Room_Cab_Glassware'))         { node.renderOrder = 1; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_Cab_DoorGlass'))    { node.renderOrder = 2; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_Cab_GlassEdge'))    { node.renderOrder = 3; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_Door_VisionGlass')) { node.renderOrder = 2; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_Seewo_AGGlass'))    { node.renderOrder = 2; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_WinGlass'))         { node.layers.set(LAYER_MAIN_ONLY); }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    mats.forEach((m, idx) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      setMaxAniso(m);
      if (mn.includes('led_panel')) {
        m.color.setRGB(1.0, 0.985, 0.95); m.emissive.setRGB(1.0, 0.98, 0.94); m.emissiveIntensity = 8.6;
      } else if (mn.includes('campusvista')) {
        m.color.setRGB(0.0, 0.0, 0.0); m.emissiveIntensity = 3.35;
      } else if (mn.includes('seewo_lessonscreen')) {
        m.emissiveIntensity = 0.65; m.roughness = 0.24; m.envMapIntensity = 0.14;
      } else if (mn.includes('seewo_ag_glass')) {
        m.transparent = true; m.opacity = 0.16; m.roughness = 0.038; m.clearcoat = 1.0; m.clearcoatRoughness = 0.022;
        m.depthWrite = false; m.envMapIntensity = 2.60;
      } else if (mn.includes('windowclearglass')) {
        m.transparent = true; m.opacity = 0.05; m.depthWrite = false; m.envMapIntensity = 1.15;
      } else if (mn.includes('r2_cabglassdoor')) {
        if (Array.isArray(node.material)) node.material[idx] = cabDoorShader;
        else node.material = cabDoorShader;
        return;
      } else if (mn.includes('r2_cabglassedgeslim')) {
        m.transparent = true; m.opacity = 0.70; m.roughness = 0.045; m.clearcoat = 1.0; m.depthWrite = false; m.envMapIntensity = 1.45;
      } else if (mn.includes('r2_labglasswareboro')) {
        if (Array.isArray(node.material)) node.material[idx] = cabBoroMat;
        else node.material = cabBoroMat;
        return;
      } else if (mn.includes('r2_glassgradmark')) {
        m.color.setRGB(0.96, 0.98, 1.0); m.emissive.setRGB(0.85, 0.88, 0.90); m.emissiveIntensity = 0.38; m.envMapIntensity = 0.04;
      } else if (mn.includes('r2_doorvisionglass')) {
        m.transparent = true; m.opacity = 0.20; m.roughness = 0.022; m.clearcoat = 1.0; m.clearcoatRoughness = 0.015;
        m.depthWrite = false; m.envMapIntensity = 2.80;
      } else if (mn.includes('r2_curtaindrape')) {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        m.roughness = 0.95; if (m.emissive) m.emissive.setRGB(0, 0, 0); m.emissiveIntensity = 0.0; m.envMapIntensity = 0.0;
      } else if (mn.includes('r2_corridorwall') || mn.includes('r2_corridorfloor') || mn.includes('r2_corridordado')) {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        m.emissiveIntensity = mn.includes('wall') ? 0.34 : (mn.includes('dado') ? 0.20 : 0.14); m.envMapIntensity = 0.02;
      } else {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        if (mn.includes('floortile')) {
          m.color.setRGB(0.84, 0.78, 0.69); m.clearcoat = 0.24; m.clearcoatRoughness = 0.22; m.envMapIntensity = 0.14;
        } else if (mn.includes('room_wall') || mn.includes('room_ceiling') || mn.includes('wainscot')) {
          m.envMapIntensity = 0.01;
        } else if (mn.includes('cab_carcasslight') || mn.includes('cab_lowerdoor') || mn.includes('podium_cabinetlight')) {
          m.roughness = 0.38; m.envMapIntensity = 0.02;
        } else if (mn.includes('r2_doorcasing') || mn.includes('r2_doorleaf')) { m.envMapIntensity = 0.07; }
        else if (mn.includes('r2_doorhardwareblack')) { m.metalness = 0.24; m.envMapIntensity = 0.48; }
        else if (mn.includes('r2_bluebinsatinpp')) { m.envMapIntensity = 0.10; }
        else if (mn.includes('cab_alum') || mn.includes('blackboard_alum') || mn.includes('led_alumframe')) { m.metalness = 0.86; m.envMapIntensity = 1.05; }
        else if (mn.includes('seewo_darkbezel')) { m.metalness = 0.78; m.envMapIntensity = 0.88; }
        else if (mn.includes('podium_phenolic')) { m.metalness = 0.04; m.envMapIntensity = 0.34; }
        else if (mn.includes('cab_binlabel5s') || mn.includes('cab_labmanual') || mn.includes('safetyposter') || mn.includes('doorplaque')) { m.envMapIntensity = 0.015; }
        else if (mn.includes('stainless_hardware')) { m.metalness = 0.96; m.envMapIntensity = 1.25; }
        else { m.envMapIntensity = 0.05; }
      }
      m.needsUpdate = true;
    });
    node.receiveShadow = nn.includes('Room_Floor_LM');
    node.castShadow = false;

    // Bind standalone product architecture reservation metadata on Room Shell nodes
    if (nn.includes('Room_Seewo_AGGlass')) {
      node.userData = { productId: 'prod_seewo_interactive_panel', sellable: true, category: 'interactive_display' };
    } else if (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_Cab_DoorGlass') || nn.includes('Room_Cab_GlassEdge')) {
      node.userData = { productId: 'prod_lab_instrument_cabinet', sellable: true, category: 'lab_storage_cabinet' };
    } else if (nn.includes('Room_CabProps_LM')) {
      node.userData = {
        productId: null, sellable: false, category: 'room_architecture',
        compositeSellableIds: ['prod_lab_instrument_cabinet', 'prod_seewo_interactive_panel', 'prod_teacher_demo_podium'],
      };
    } else if (nn.includes('Room_Cab_Glassware')) {
      node.userData = { productId: null, sellable: false, category: 'tabletop_teaching_props' };
    } else if (nn.includes('Room_WallsCeil_LM')) {
      node.userData = {
        productId: null, sellable: false, category: 'room_architecture',
        compositeSellableIds: ['prod_seewo_interactive_panel', 'prod_teacher_demo_podium'],
      };
    } else {
      node.userData = { productId: null, sellable: false, category: 'room_architecture' };
    }
  });
  return { tris: Math.round(tris), verts: Math.round(verts) };
}

// =============================================================================
// 9. ASSEMBLE FULL 8-ISLAND INSTANCED LAB (Dynamic LOD0/LOD1 + 2/4/8 Toggle!)
// =============================================================================
let activeIslands = Number(params.get('islands') || 8);
if (![2, 4, 8].includes(activeIslands)) activeIslands = 8;

const state = { s6a: null };

function makeDaylightTint(wx, wz) {
  const t = THREE.MathUtils.clamp(1.04 - (wx + 2.26) * 0.028 - (wz + 2.28) * 0.008, 0.88, 1.07);
  return new THREE.Color(t, t, Math.min(1.08, t * (wx < 0 ? 1.015 : 0.995)));
}

async function loadStage6A() {
  const hasS6Floor = Boolean(await fetchSize('./textures/stage06a/lm_floor.png'));
  const hasS6Walls = Boolean(await fetchSize('./textures/stage06a/lm_walls_ceiling.png'));
  const hasS6Hdr   = Boolean(await fetchSize('./textures/stage06a/room_gi_env.hdr'));

  const urls = {
    hdr:       hasS6Hdr   ? './textures/stage06a/room_gi_env.hdr'        : './textures/stage05/room_gi_env.hdr',
    shell:     './models/stage06a_room_shell.glb',
    mods:      './models/stage06a_island_modules.glb',
    manifest:  './textures/stage06a/layout_manifest.json',
    products:  './data/stage06a-products.json',
    aoMod:     './textures/stage06a/ao_island_module.png',
    lmFloor:   hasS6Floor ? './textures/stage06a/lm_floor.png'           : './textures/stage05/lm_floor.png',
    lmWalls:   hasS6Walls ? './textures/stage06a/lm_walls_ceiling.png'   : './textures/stage05/lm_walls_ceiling.png',
    lmCurt:    './textures/stage05/lm_curtains.png',
    lmCarc:    './textures/stage05/lm_cab_carcass.png',
    lmProps:   './textures/stage05/lm_cab_props.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  const [hdrTex, shellGltf, modsGltf, manifest, productRegistry, aoMod, lmFloor, lmWalls, lmCurt, lmCarc, lmProps] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.shell),
    loadGltfAsync(urls.mods),
    fetch(urls.manifest).then((r) => r.json()),
    fetch(urls.products).then((r) => r.json()),
    loadTexOptional(urls.aoMod,   false, 1),
    loadTexOptional(urls.lmFloor, true,  1),
    loadTexOptional(urls.lmWalls, true,  1),
    loadTexOptional(urls.lmCurt,  true,  1),
    loadTexOptional(urls.lmCarc,  true,  1),
    loadTexOptional(urls.lmProps, true,  1),
  ]);

  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = shellGltf.scene;
  const cabBoroMat = createBorosilicateGlassMaterial(true);
  const cabDoorShader = createCabinetDoorGlassMaterial();
  const hoodShader = createFumexPolycarbonateHoodMaterial();
  const deskGlassShader = createBorosilicateGlassMaterial(false);

  const shellCounts = calibrateRoomShell(roomRoot, {
    floor: lmFloor, walls: lmWalls, curtains: lmCurt, cabCarcass: lmCarc, cabProps: lmProps,
  }, cabBoroMat, cabDoorShader);
  group.add(roomRoot);

  // Sort module templates into LOD0 & LOD1 buckets (exact longest-prefix match!)
  const bucketKeys = [
    'IslandUpper_LOD1', 'IslandLower_LOD1', 'LabStool_LOD1',
    'Arm_V0_LOD1', 'Arm_V1_LOD1', 'Arm_V2_LOD1', 'Arm_V3_LOD1',
    'IslandUpper', 'IslandLower', 'GlassPlanar', 'LabStool',
    'Arm_V0', 'Arm_V1', 'Arm_V2', 'Arm_V3',
    'Prop_Retort', 'Prop_Tripod', 'Prop_GlassSet',
  ];
  const modBuckets = Object.fromEntries(bucketKeys.map((k) => [k, []]));
  modsGltf.scene.traverse((n) => {
    if (!n.isMesh) return;
    const nm = n.name || '';
    for (const key of bucketKeys) {
      if (nm.startsWith('Mod_' + key + '__')) {
        modBuckets[key].push(n);
        break;
      }
    }
  });

  const chromeMats = [];
  const stoolInstMeshes = [];
  const pickableTargets = [];
  const lodPairs = [];      // { lod0, lod1, entries, useColor, tri0, vert0, tri1, vert1 }
  const staticRecords = []; // { mesh, entries, triPerInst, vertPerInst }

  roomRoot.traverse((n) => { if (n.isMesh) pickableTargets.push(n); });

  function buildModuleUserData(moduleKey, srcName) {
    if (moduleKey === 'GlassPlanar' || moduleKey === 'IslandLower' || moduleKey === 'IslandUpper') {
      return {
        productId: 'prod_student_lab_bench', sellable: true, category: 'student_lab_bench',
        moduleKey, srcName, instanceIslandIndices: [],
      };
    }
    if (moduleKey === 'LabStool') {
      return { productId: null, sellable: false, category: 'lab_stool', moduleKey, srcName, instanceIslandIndices: [] };
    }
    if (moduleKey.startsWith('Arm_')) {
      return { productId: null, sellable: false, category: 'fumex_exhaust_arm', moduleKey, srcName, instanceIslandIndices: [] };
    }
    return { productId: null, sellable: false, category: 'tabletop_teaching_props', moduleKey, srcName, instanceIslandIndices: [] };
  }

  function makeInst(srcMesh, maxCount, { layer, castShadow = false, useColor = true, isGlassPlanar = false, renderOrder = 0, moduleKey = '' }) {
    const hasUv1 = Boolean(srcMesh.geometry?.attributes?.uv1);
    const mat = isGlassPlanar
      ? planarGlassMaterial
      : calibrateModuleMaterial(srcMesh.material.clone(), aoMod, hoodShader, deskGlassShader, chromeMats, hasUv1);
    const im = new THREE.InstancedMesh(srcMesh.geometry, mat, Math.max(1, maxCount));
    im.name = srcMesh.name || moduleKey;
    im.layers.set(layer);
    im.castShadow = castShadow && !mat.transparent;
    im.receiveShadow = false;
    im.renderOrder = renderOrder;
    im.frustumCulled = false;
    im.userData = buildModuleUserData(moduleKey, srcMesh.name || '');
    group.add(im);
    if (layer !== LAYER_REFL_LOD1) pickableTargets.push(im);
    const g = srcMesh.geometry;
    const tri = Math.round(g.index ? g.index.count / 3 : g.attributes.position.count / 3);
    const vert = g.attributes.position ? g.attributes.position.count : 0;
    return { im, tri, vert, isShader: Boolean(mat.isShaderMaterial) };
  }

  function pairLodGroup(key0, key1, entries, { isUpperRefl = false, castShadow = false, isStool = false } = {}) {
    const list0 = modBuckets[key0];
    const list1 = modBuckets[key1];
    list0.forEach((m0, idx) => {
      const matTag = m0.name.split('__')[1] || '';
      const m1 = list1.find((x) => (x.name.split('__')[1] || '') === matTag) || list1[idx] || m0;
      const isHood = matTag.toLowerCase().includes('hood_clear_pc');
      const r0 = makeInst(m0, entries.length, {
        layer: LAYER_MAIN_ONLY, castShadow: castShadow && !isHood, useColor: !isHood, renderOrder: isHood ? 4 : 0, moduleKey: key0,
      });
      const r1 = makeInst(m1, entries.length, {
        layer: LAYER_MAIN_ONLY, castShadow: false, useColor: !isHood, renderOrder: isHood ? 4 : 0, moduleKey: key0,
      });
      if (isStool) { stoolInstMeshes.push(r0.im, r1.im); }
      lodPairs.push({
        lod0: r0.im, lod1: r1.im, entries,
        useColor: !isHood && !r0.isShader,
        tri0: r0.tri, vert0: r0.vert, tri1: r1.tri, vert1: r1.vert,
      });

      // Dedicated ultra-light LOD1 Reflection Batch (Layer 2 -> Reflection Camera ONLY!)
      if (isUpperRefl) {
        const rr = makeInst(m1, entries.length, {
          layer: LAYER_REFL_LOD1, castShadow: false, useColor: !isHood, renderOrder: isHood ? 4 : 0, moduleKey: key0,
        });
        entries.forEach((e, i) => {
          rr.im.setMatrixAt(i, e.mat);
          if (!isHood && !rr.isShader) rr.im.setColorAt(i, e.color);
        });
        rr.im.instanceMatrix.needsUpdate = true;
        if (rr.im.instanceColor) rr.im.instanceColor.needsUpdate = true;
        staticRecords.push({ mesh: rr.im, entries, triPerInst: 0, vertPerInst: 0 }); // Refl-only, don't double-count scene tris!
      }
    });
  }

  // Build entry tables (with world center for fast distance-based LOD0/LOD1 switching!)
  const islandEntries = manifest.islands.map((isl) => {
    _dummy.position.set(isl.tx, isl.ty, isl.tz);
    _dummy.rotation.set(0, 0, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
    return { islandIdx: isl.index, pos: new THREE.Vector3(isl.tx, 1.0, isl.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(isl.tx, isl.tz) };
  });
  pairLodGroup('IslandUpper', 'IslandUpper_LOD1', islandEntries, { isUpperRefl: true, castShadow: true });
  pairLodGroup('IslandLower', 'IslandLower_LOD1', islandEntries, { isUpperRefl: false, castShadow: true });

  if (modBuckets.GlassPlanar[0]) {
    const gp = makeInst(modBuckets.GlassPlanar[0], islandEntries.length, {
      layer: LAYER_MAIN_ONLY, castShadow: false, useColor: false, isGlassPlanar: true, renderOrder: 2, moduleKey: 'GlassPlanar',
    });
    islandEntries.forEach((e, i) => {
      gp.im.setMatrixAt(i, e.mat);
      gp.im.userData.instanceIslandIndices[i] = e.islandIdx;
    });
    gp.im.instanceMatrix.needsUpdate = true;
    planarGlassInst = gp.im;
    staticRecords.push({ mesh: gp.im, entries: islandEntries, triPerInst: gp.tri, vertPerInst: gp.vert });
  }

  // 32 Mirror-Chrome 5-Star Lab Stools (LOD0 near, LOD1 far; 0% in planar reflection!)
  const stoolEntries = [];
  for (const isl of manifest.islands) {
    for (const st of isl.stools) {
      _dummy.position.set(st.tx, st.ty, st.tz);
      _dummy.rotation.set(0, st.try_rad, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
      stoolEntries.push({ islandIdx: isl.index, pos: new THREE.Vector3(st.tx, 0.4, st.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(st.tx, st.tz) });
    }
  }
  pairLodGroup('LabStool', 'LabStool_LOD1', stoolEntries, { isUpperRefl: false, castShadow: true, isStool: true });

  // 32 FUMEX Arms + Crystal-Clear Hoods (4 kinematic variants: LOD0 near, LOD1 far & in planar reflection!)
  const armVariantEntries = [[], [], [], []];
  for (const isl of manifest.islands) {
    for (const ar of isl.arms) {
      _dummy.position.set(ar.tx, ar.ty, ar.tz);
      _dummy.rotation.set(0, ar.try_rad, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
      armVariantEntries[ar.variant % 4].push({ islandIdx: isl.index, pos: new THREE.Vector3(ar.tx, 1.8, ar.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(ar.tx, ar.tz) });
    }
  }
  for (let vi = 0; vi < 4; vi++) {
    pairLodGroup(`Arm_V${vi}`, `Arm_V${vi}_LOD1`, armVariantEntries[vi], { isUpperRefl: true, castShadow: false });
  }

  // Scattered Scheme B Tabletop Props (Common layer -> visible in BOTH Main & Planar Reflection!)
  const propBuckets = { retort: [], tripod: [], glass: [] };
  for (const isl of manifest.islands) {
    for (const pr of isl.props) {
      _dummy.position.set(pr.tx, pr.ty, pr.tz);
      _dummy.rotation.set(0, pr.try_rad, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
      propBuckets[pr.type].push({ islandIdx: isl.index, pos: new THREE.Vector3(pr.tx, 0.9, pr.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(pr.tx, pr.tz) });
    }
  }
  for (const [bkey, plist, isGl] of [
    ['Prop_Retort', propBuckets.retort, false],
    ['Prop_Tripod', propBuckets.tripod, false],
    ['Prop_GlassSet', propBuckets.glass, true],
  ]) {
    modBuckets[bkey].forEach((m) => {
      const r = makeInst(m, plist.length, {
        layer: LAYER_COMMON, castShadow: !isGl, useColor: !isGl, renderOrder: isGl ? 3 : 0, moduleKey: bkey,
      });
      plist.forEach((e, i) => {
        r.im.setMatrixAt(i, e.mat);
        r.im.userData.instanceIslandIndices[i] = e.islandIdx;
        if (!isGl && !r.isShader) r.im.setColorAt(i, e.color);
      });
      r.im.instanceMatrix.needsUpdate = true;
      if (r.im.instanceColor) r.im.instanceColor.needsUpdate = true;
      staticRecords.push({ mesh: r.im, entries: plist, triPerInst: r.tri, vertPerInst: r.vert });
    });
  }

  // Grounded Contact AO Quads (2 Draw Calls for ALL 160 casters + 64 feet + 8 plinths + 14 props!)
  const contactAO = buildInstancedContactAO(manifest);
  group.add(contactAO.roundInst);
  group.add(contactAO.rectInst);

  scene.add(group);
  scene.environment = envTex;
  scene.environmentIntensity = 0.44;

  // Dynamic Distance LOD Partitioner (0.04ms CPU!)
  let lastLodCamPos = new THREE.Vector3(999, 999, 999);
  let lastCounts = { tris: shellCounts.tris, verts: shellCounts.verts };

  function updateDynamicLOD(force = false) {
    if (!force && camera.position.distanceToSquared(lastLodCamPos) < 0.04) return;
    lastLodCamPos.copy(camera.position);

    let dynTris = 0, dynVerts = 0;
    const thrSq = LOD_DIST_M * LOD_DIST_M;
    for (const p of lodPairs) {
      let c0 = 0, c1 = 0;
      const idx0 = p.lod0.userData.instanceIslandIndices;
      const idx1 = p.lod1.userData.instanceIslandIndices;
      idx0.length = 0;
      idx1.length = 0;
      for (let i = 0; i < p.entries.length; i++) {
        const e = p.entries[i];
        if (e.islandIdx >= activeIslands) continue;
        if (e.pos.distanceToSquared(camera.position) < thrSq) {
          p.lod0.setMatrixAt(c0, e.mat);
          if (p.useColor) p.lod0.setColorAt(c0, e.color);
          idx0[c0] = e.islandIdx;
          c0++;
        } else {
          p.lod1.setMatrixAt(c1, e.mat);
          if (p.useColor) p.lod1.setColorAt(c1, e.color);
          idx1[c1] = e.islandIdx;
          c1++;
        }
      }
      p.lod0.count = c0; p.lod0.visible = c0 > 0;
      p.lod1.count = c1; p.lod1.visible = c1 > 0;
      if (c0 > 0) { p.lod0.instanceMatrix.needsUpdate = true; if (p.lod0.instanceColor) p.lod0.instanceColor.needsUpdate = true; }
      if (c1 > 0) { p.lod1.instanceMatrix.needsUpdate = true; if (p.lod1.instanceColor) p.lod1.instanceColor.needsUpdate = true; }
      dynTris += c0 * p.tri0 + c1 * p.tri1;
      dynVerts += c0 * p.vert0 + c1 * p.vert1;
    }
    for (const rec of staticRecords) {
      let c = 0;
      for (let i = 0; i < rec.entries.length; i++) if (rec.entries[i].islandIdx < activeIslands) c++;
      rec.mesh.count = c;
      rec.mesh.visible = c > 0;
      dynTris += c * rec.triPerInst;
      dynVerts += c * rec.vertPerInst;
    }
    lastCounts = { tris: shellCounts.tris + dynTris, verts: shellCounts.verts + dynVerts };
    statTris.textContent = lastCounts.tris.toLocaleString();
    statVerts.textContent = lastCounts.verts.toLocaleString();
  }

  function applyIslandCount(n) {
    activeIslands = n;
    contactAO.setActiveIslands(n);
    updateDynamicLOD(true);
    renderer.shadowMap.needsUpdate = true;
    cntBadge.textContent = `${n} 组岛台 · ${n * 4} 凳 · ${n * 4} 臂`;
    statSize.textContent = (totalBytes / (1024 * 1024)).toFixed(2) + ' MB';
    document.querySelectorAll('[data-islands]').forEach((b) => {
      b.classList.toggle('active', Number(b.dataset.islands) === n);
    });
  }

  applyIslandCount(activeIslands);

  // Bake 0ms/frame Multi-Zone Local Probes AFTER full 8-island GI scene is populated!
  const rtHood = bakeCubeProbeRaw(new THREE.Vector3(0.0, 1.55, 0.0), [planarGlassInst], 256);
  hoodShader.uniforms.tCube.value = rtHood.texture;
  hoodShader.uniforms.uHasCube.value = 1.0;

  const cabHide = [];
  roomRoot.traverse((n) => {
    if (n.name && (n.name.includes('Room_Cab_DoorGlass') || n.name.includes('Room_Cab_GlassEdge'))) cabHide.push(n);
  });
  const rtCab = bakeCubeProbeRaw(new THREE.Vector3(-4.25, 1.48, 1.15), cabHide, 256);
  cabDoorShader.uniforms.tCube.value = rtCab.texture;
  cabDoorShader.uniforms.uHasCube.value = 1.0;

  const rtChrome = bakeCubeProbeRaw(new THREE.Vector3(1.10, 0.34, 0.85), stoolInstMeshes, 256);
  const envChrome = pmrem.fromCubemap(rtChrome.texture).texture;
  rtChrome.dispose();
  chromeMats.forEach((m) => { m.envMap = envChrome; m.needsUpdate = true; });

  // =========================================================================
  // STANDALONE SELLABLE PRODUCTS PICKER RESERVATION (`window.__labProductPicker`)
  // Zero per-frame cost (on-demand Raycaster only; NO sales UI / modals!)
  // =========================================================================
  const productById = Object.fromEntries(productRegistry.sellableProducts.map((p) => [p.productId, p]));
  const CAB_BAY_Z = [4.42, 3.568, 2.716, 1.864, 1.012];
  const raycaster = new THREE.Raycaster();
  raycaster.layers.set(LAYER_COMMON);
  raycaster.layers.enable(LAYER_MAIN_ONLY);

  function makeSellableResult(productId, instanceId, hit) {
    const meta = productById[productId];
    return {
      sellable: true,
      productId,
      instanceId,
      category: meta.category,
      nameZh: meta.nameZh,
      standaloneGlb: meta.standaloneGlb,
      hitPoint: [Number(hit.point.x.toFixed(4)), Number(hit.point.y.toFixed(4)), Number(hit.point.z.toFixed(4))],
      meshName: hit.object.name || '',
      instanceIndex: hit.instanceId ?? null,
    };
  }

  function makeNonSellableResult(category, hit) {
    return {
      sellable: false,
      productId: null,
      instanceId: null,
      category,
      nameZh: null,
      standaloneGlb: null,
      hitPoint: [Number(hit.point.x.toFixed(4)), Number(hit.point.y.toFixed(4)), Number(hit.point.z.toFixed(4))],
      meshName: hit.object.name || '',
      instanceIndex: hit.instanceId ?? null,
    };
  }

  function resolveHit(hit) {
    if (!hit || !hit.object) return null;
    const obj = hit.object;
    const ud = obj.userData || {};
    const nn = obj.name || '';
    const p = hit.point;

    // 1. Instanced island/stool/arm/prop modules
    if (ud.moduleKey) {
      if (ud.moduleKey === 'GlassPlanar' || ud.moduleKey === 'IslandLower' || ud.moduleKey === 'IslandUpper') {
        const islandIdx = (hit.instanceId !== undefined && ud.instanceIslandIndices)
          ? ud.instanceIslandIndices[hit.instanceId]
          : -1;
        const isl = manifest.islands[islandIdx];
        if (isl) {
          const localX = p.x - isl.tx;
          if (p.y <= 0.82 && Math.abs(localX) > 0.255) {
            const side = localX < 0 ? 'L' : 'R';
            return makeSellableResult('prod_student_lab_bench', `bench_I${islandIdx}_${side}`, hit);
          }
          if (p.y > 1.45) return makeNonSellableResult('overhead_vent_box', hit);
          return makeNonSellableResult('island_sink_and_faucet', hit);
        }
      }
      return makeNonSellableResult(ud.category || 'non_sellable_module', hit);
    }

    // 2. Room Shell nodes: Seewo (strictly independent of blackboards!), 5-bay Cabinets, Teacher Podium
    if (nn.includes('Room_Seewo_AGGlass')) {
      return makeSellableResult('prod_seewo_interactive_panel', 'seewo_front_center', hit);
    }
    if (nn.includes('Room_Cab_Glassware')) {
      return makeNonSellableResult('tabletop_teaching_props', hit);
    }
    if (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_CabProps_LM') || nn.includes('Room_Cab_DoorGlass') || nn.includes('Room_Cab_GlassEdge')) {
      if (p.x <= -4.52 && p.y >= 0.0 && p.y <= 2.10) {
        let bestIdx = -1, bestDist = 0.426;
        for (let bi = 0; bi < CAB_BAY_Z.length; bi++) {
          const d = Math.abs(p.z - CAB_BAY_Z[bi]);
          if (d < bestDist) { bestDist = d; bestIdx = bi; }
        }
        if (bestIdx >= 0) return makeSellableResult('prod_lab_instrument_cabinet', `cabinet_bay_${bestIdx + 1}`, hit);
      }
    }
    if (nn.includes('Room_WallsCeil_LM') || nn.includes('Room_CabProps_LM')) {
      // Strictly distinguish Seewo center display (|X| <= 1.00) from left/right sliding blackboards (|X| > 1.00)!
      if (p.z <= -6.40 && p.z >= -6.66 && p.y >= 1.13 && p.y <= 2.34) {
        if (Math.abs(p.x) <= 1.00) {
          return makeSellableResult('prod_seewo_interactive_panel', 'seewo_front_center', hit);
        }
        if (Math.abs(p.x) <= 2.35) {
          return makeNonSellableResult('sliding_blackboard', hit);
        }
      }
      // Left/right blackboard frame & rails outside vertical Seewo band
      if (p.z <= -6.38 && p.z >= -6.68 && Math.abs(p.x) > 1.00 && Math.abs(p.x) <= 2.35 && p.y >= 1.00 && p.y <= 2.48) {
        return makeNonSellableResult('sliding_blackboard', hit);
      }
      // Teacher Demo Podium (complete 360-deg podium + integrated sink/faucet/console)
      if (p.x >= -1.32 && p.x <= 1.32 && p.y >= 0.0 && p.y <= 1.38 && p.z >= -5.32 && p.z <= -4.30) {
        return makeSellableResult('prod_teacher_demo_podium', 'teacher_podium_front', hit);
      }
    }
    return makeNonSellableResult(ud.category || 'room_architecture', hit);
  }

  function pickAtNdc(ndcX, ndcY) {
    scene.updateMatrixWorld(true);
    raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), camera);
    const hits = raycaster.intersectObjects(pickableTargets, false);
    if (!hits.length) return null;
    return resolveHit(hits[0]);
  }

  function pickWorldRay(originArr, dirArr) {
    scene.updateMatrixWorld(true);
    const orig = new THREE.Vector3(...originArr);
    const dir = new THREE.Vector3(...dirArr).normalize();
    raycaster.set(orig, dir);
    const hits = raycaster.intersectObjects(pickableTargets, false);
    if (!hits.length) return null;
    return resolveHit(hits[0]);
  }

  function listSellableInstances() {
    const out = [
      {
        productId: 'prod_seewo_interactive_panel', instanceId: 'seewo_front_center', sellable: true,
        nameZh: productById.prod_seewo_interactive_panel.nameZh,
        standaloneGlb: productById.prod_seewo_interactive_panel.standaloneGlb,
        worldCenter: [0.0, 1.75, -6.51],
      },
      {
        productId: 'prod_teacher_demo_podium', instanceId: 'teacher_podium_front', sellable: true,
        nameZh: productById.prod_teacher_demo_podium.nameZh,
        standaloneGlb: productById.prod_teacher_demo_podium.standaloneGlb,
        worldCenter: [0.0, 0.55, -4.79],
      },
    ];
    CAB_BAY_Z.forEach((bz, bi) => {
      out.push({
        productId: 'prod_lab_instrument_cabinet', instanceId: `cabinet_bay_${bi + 1}`, sellable: true,
        nameZh: productById.prod_lab_instrument_cabinet.nameZh,
        standaloneGlb: productById.prod_lab_instrument_cabinet.standaloneGlb,
        worldCenter: [-4.86, 1.04, bz],
      });
    });
    const offT = manifest.off_t;
    for (let i = 0; i < Math.min(activeIslands, manifest.islands.length); i++) {
      const isl = manifest.islands[i];
      for (const [side, dx] of [['L', -offT], ['R', offT]]) {
        out.push({
          productId: 'prod_student_lab_bench', instanceId: `bench_I${isl.index}_${side}`, sellable: true,
          nameZh: productById.prod_student_lab_bench.nameZh,
          standaloneGlb: productById.prod_student_lab_bench.standaloneGlb,
          worldCenter: [Number((isl.tx + dx).toFixed(3)), 0.78, Number(isl.tz.toFixed(3))],
        });
      }
    }
    return out;
  }

  window.__labProductPicker = {
    getRegistry: () => productRegistry,
    listSellableInstances,
    resolveHit,
    pickAtNdc,
    pickWorldRay,
  };

  return {
    group, envTex, hasS6GI: hasS6Floor && hasS6Walls,
    totalBytes, applyIslandCount, updateDynamicLOD,
    getCounts: () => lastCounts,
  };
}

async function init() {
  try {
    state.s6a = await loadStage6A();
    loadingBadge.style.display = 'none';
    modeBadge.textContent = state.s6a.hasS6GI ? '阶段 6A 全8组 + OIDN GI' : '阶段 6A 实例化性能测试';
    setPreset(params.get('cam') || 'human_eye', true);

    window.__STAGE06A_READY__ = {
      setPreset: (k) => setPreset(k, true),
      setIslands: (n) => state.s6a.applyIslandCount(n),
      setCleanUi: (on) => document.body.classList.toggle('clean-ui', Boolean(on)),
      getStats: () => {
        const c = state.s6a.getCounts();
        return {
          islands: activeIslands,
          hasS6GI: state.s6a.hasS6GI,
          fps: lastFps,
          drawCalls: lastMainCalls,
          reflCalls: lastReflCalls,
          tris: c.tris,
          verts: c.verts,
          totalBytes: state.s6a.totalBytes,
          gpu: unmaskedRenderer,
        };
      },
    };
  } catch (err) {
    console.error('[Stage06A] Init failed:', err);
    loadingBadge.textContent = '加载失败: ' + err.message;
  }
}

// =============================================================================
// 10. UI CONTROLS, WASD & RENDER LOOP
// =============================================================================
document.getElementById('btn-mode-s6a').addEventListener('click', () => { window.location.href = './stage06a-preview.html'; });
document.getElementById('btn-mode-s5').addEventListener('click', () => { window.location.href = './stage05-preview.html'; });
document.querySelectorAll('[data-islands]').forEach((b) => {
  b.addEventListener('click', () => state.s6a?.applyIslandCount(Number(b.dataset.islands)));
});
document.querySelectorAll('[data-cam]').forEach((b) => {
  b.addEventListener('click', () => setPreset(b.dataset.cam, false));
});
document.getElementById('btn-clean').addEventListener('click', () => { document.body.classList.toggle('clean-ui'); });

const keys = new Set();
window.addEventListener('keydown', (e) => {
  const k = e.key.toLowerCase();
  if (k === 'h') { document.body.classList.toggle('clean-ui'); return; }
  keys.add(k);
});
window.addEventListener('keyup', (e) => keys.delete(e.key.toLowerCase()));

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  reflectRT.dispose();
  reflectRT = createReflectRT();
  planarGlassMaterial.uniforms.tReflect.value = reflectRT.texture;
  planarGlassMaterial.uniforms.uResolution.value.set(reflectRT.width, reflectRT.height);
});

const clock = new THREE.Clock();
let frames = 0, lastFpsTime = performance.now(), lastFps = 0, lastMainCalls = 0;

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  if (camAnim) {
    camAnim.t += dt / camAnim.dur;
    const s = Math.min(1, camAnim.t);
    const e = s < 0.5 ? 2 * s * s : 1 - Math.pow(-2 * s + 2, 2) / 2;
    camera.position.lerpVectors(camAnim.p0, camAnim.p1, e);
    controls.target.lerpVectors(camAnim.t0, camAnim.t1, e);
    camera.fov = THREE.MathUtils.lerp(camAnim.f0, camAnim.f1, e);
    camera.updateProjectionMatrix();
    if (s >= 1) camAnim = null;
  }

  if (keys.size > 0) {
    const fwd = new THREE.Vector3();
    camera.getWorldDirection(fwd); fwd.y = 0; fwd.normalize();
    const right = new THREE.Vector3().crossVectors(fwd, camera.up).normalize();
    const spd = (keys.has('shift') ? 3.2 : 1.55) * dt;
    const delta = new THREE.Vector3();
    if (keys.has('w')) delta.addScaledVector(fwd, spd);
    if (keys.has('s')) delta.addScaledVector(fwd, -spd);
    if (keys.has('d')) delta.addScaledVector(right, spd);
    if (keys.has('a')) delta.addScaledVector(right, -spd);
    if (keys.has('e')) delta.y += spd;
    if (keys.has('q')) delta.y -= spd;
    if (delta.lengthSq() > 0) { camera.position.add(delta); controls.target.add(delta); }
  }

  controls.update();
  if (state.s6a) state.s6a.updateDynamicLOD(false);

  updatePlanarReflection();
  renderer.render(scene, camera);
  lastMainCalls = renderer.info.render.calls;

  frames++;
  const now = performance.now();
  const elapsed = (now - lastFpsTime) * 0.001;
  if (elapsed >= 0.45) {
    lastFps = Math.round(frames / elapsed);
    statFps.textContent = String(lastFps);
    statFps.className = 'stat-val ' + (lastFps >= 45 ? 'good' : '');
    statCalls.textContent = String(lastMainCalls);
    frames = 0; lastFpsTime = now;
  }
}

setPreset('human_eye', true);
init();
requestAnimationFrame(animate);
