import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

const params = new URLSearchParams(window.location.search);
if (params.get('clean') === '1') {
  document.body.classList.add('clean-ui');
}

const diagMode = (params.get('diag') || 'normal').toLowerCase();
const host = document.getElementById('canvas-host');
const loadingBadge = document.getElementById('loading-badge');
const modeBadge = document.getElementById('mode-badge');
const tmBadge = document.getElementById('tm-badge');
const statFps = document.getElementById('stat-fps');
const statTris = document.getElementById('stat-tris');
const statVerts = document.getElementById('stat-verts');
const statCalls = document.getElementById('stat-calls');
const statSize = document.getElementById('stat-size');
const gpuLine = document.getElementById('gpu-line');

const HERO_POS = new THREE.Vector3(2.20, 0.0, 2.28);
const GLASS_PLANE_Y = 0.780;

// =============================================================================
// 1. RENDERER (Native Three.js r188 AgX / ACESFilmic Toggle + Static Shadow Cache)
// =============================================================================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
let activeTM = (params.get('tm') || 'aces').toLowerCase() === 'agx' ? 'agx' : 'aces';
renderer.toneMapping = activeTM === 'agx' ? THREE.AgXToneMapping : THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.00;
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
// 2. SCENE, CAMERA & DECOUPLED DIRECTIONAL WINDOW-LIGHT RIG
// =============================================================================
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xd2dce6);

const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.02, 70);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.07;
controls.minDistance = 0.16;
controls.maxDistance = 15.5;
controls.minPolarAngle = 0.05;
controls.maxPolarAngle = Math.PI * 0.94;

const hemi = new THREE.HemisphereLight(0xf2f7ff, 0x1a1612, 0.0);
scene.add(hemi);

const winKey = new THREE.DirectionalLight(0xfcfdff, 0.28);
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

const ceilFill = new THREE.DirectionalLight(0xfff8ec, 0.0);
ceilFill.position.set(1.6, 5.4, 2.2);
ceilFill.target.position.copy(HERO_POS);
scene.add(ceilFill);
scene.add(ceilFill.target);

const backBounce = new THREE.DirectionalLight(0xd4e2f5, 0.0);
backBounce.position.set(4.8, 2.2, -2.5);
scene.add(backBounce);

// =============================================================================
// 3. APPROVED REAL-TIME PLANAR REFLECTION + SCHLICK FRESNEL 12MM GLASS
// =============================================================================
let planarReflectionEnabled = true;
const planarGlassMeshes = [];
const reflectionHideNodes = [];
const customToneMappedMaterials = [];

function createReflectRT() {
  const dpr = Math.min(window.devicePixelRatio || 1, 1.25);
  const w = Math.max(320, Math.round(window.innerWidth * dpr * 0.56));
  const h = Math.max(320, Math.round(window.innerHeight * dpr * 0.56));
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
    uGlassTint: { value: new THREE.Color(0.10, 0.25, 0.27) },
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
      float wx = sin(vWorldPos.x * 13.0 + vWorldPos.z * 5.0) * 0.0020;
      float wz = cos(vWorldPos.z * 15.0 - vWorldPos.x * 4.5) * 0.0020;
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
      float spec1 = pow(max(dot(N, H1), 0.0), 340.0) * 1.15;
      vec3 H2 = normalize(uCeilDir + V);
      float spec2 = pow(max(dot(N, H2), 0.0), 180.0) * 0.42;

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
customToneMappedMaterials.push(planarGlassMaterial);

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
// 4. PHOTOGRAPHIC OPTICAL SHADERS (0ms/frame! Borosilicate Glassware + Cabinet Door Fresnel + BG Glass!)
// =============================================================================
function createBorosilicateGlassMaterial() {
  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: {
      uWinDir: { value: new THREE.Vector3(0.45, 0.48, -0.75).normalize() },
      uCeilDir: { value: new THREE.Vector3(0.35, 0.92, 0.16).normalize() },
      uFillDir: { value: new THREE.Vector3(0.86, 0.34, 0.38).normalize() },
    },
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
      uniform vec3 uWinDir;
      uniform vec3 uCeilDir;
      uniform vec3 uFillDir;
      varying vec3 vWorldPos;
      varying vec3 vWorldNormal;

      void main() {
        vec3 N = normalize(vWorldNormal);
        vec3 V = normalize(cameraPosition - vWorldPos);
        float NoV = clamp(abs(dot(N, V)), 0.0, 1.0);

        // Authentic dark-teal refractive silhouette edge of laboratory borosilicate glassware (Ref 04!)
        float rimEdge = pow(1.0 - NoV, 1.85);
        float outerDark = smoothstep(0.14, 0.80, rimEdge);

        // Crisp vertical window + ceiling LED specular streaks along cylindrical/conical walls!
        vec3 H1 = normalize(uWinDir + V);
        vec3 H2 = normalize(uCeilDir + V);
        vec3 H3 = normalize(uFillDir + V);
        float spec1 = pow(max(dot(N, H1), 0.0), 140.0) * 2.60;
        float spec2 = pow(max(dot(N, H2), 0.0), 85.0) * 1.40;
        float spec3 = pow(max(dot(N, H3), 0.0), 55.0) * 0.65;

        // Thick glass base refraction ring near exact cabinet shelf top planes (Y=0.752, 1.159, 1.574)
        float dBase = min(min(abs(vWorldPos.y - 0.756), abs(vWorldPos.y - 1.164)), abs(vWorldPos.y - 1.579));
        float baseRing = smoothstep(0.014, 0.0, dBase) * 0.58;

        // Crisp etched horizontal micro-graduations on upper glass walls
        float localY = fract((vWorldPos.y - 1.159) * 44.0);
        float tick = smoothstep(0.11, 0.0, abs(localY - 0.5)) * smoothstep(0.45, 0.85, NoV) * 0.16;

        vec3 darkRimCol = vec3(0.07, 0.11, 0.12);
        vec3 bodyCol = vec3(0.58, 0.69, 0.71);
        vec3 col = mix(bodyCol, darkRimCol, clamp(outerDark * 0.94 + baseRing * 0.50, 0.0, 0.95));
        col += vec3(0.98, 1.0, 1.0) * (spec1 + spec2 + spec3 + baseRing * 0.48 + tick);

        float alpha = clamp(0.13 + outerDark * 0.72 + (spec1 + spec2) * 0.58 + baseRing * 0.42 + tick, 0.13, 0.95);
        gl_FragColor = vec4(col, alpha);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  customToneMappedMaterials.push(mat);
  return mat;
}

function createCabinetDoorGlassMaterial() {
  // Real-time Schlick Fresnel architectural glass door sampling a SHARP 256px CubeCamera cubemap (0ms/frame!)
  // Clear straight-on (Ref 04), catching crisp room ceiling LEDs & window reflections at oblique angles!
  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.FrontSide,
    uniforms: {
      tCube: { value: null },
      uHasCube: { value: 0.0 },
    },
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

        // Architectural 5mm float glass Schlick Fresnel (low straight-on ~6%, strong crisp oblique ~34-55%!)
        float F0 = 0.055;
        float fresnel = F0 + (1.0 - F0) * pow(1.0 - NoV, 3.4);

        vec3 R = reflect(-V, N);
        vec3 reflCol = vec3(0.45, 0.50, 0.52);
        if (uHasCube > 0.5) {
          // Sample sharp linear cubemap directly so overhead ceiling LED panels & left window stay crisp (Ref 04!)
          reflCol = textureCube(tCube, R).rgb;
        }
        float reflLum = dot(reflCol, vec3(0.2126, 0.7152, 0.0722));
        // Boost bright LED/window reflection peaks subtly while keeping dark room reflections crystal transparent!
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
  customToneMappedMaterials.push(mat);
  return mat;
}

function createPlaceholderGlassMaterial() {
  // Cohesive Ref 4 tempered teal-green glass shader for the 7 lightweight background placeholder tabletops:
  // Deep cool-green glass base with SHARP localized ceiling LED & window reflections (0 extra triangles!)
  const mat = new THREE.ShaderMaterial({
    transparent: false,
    side: THREE.FrontSide,
    uniforms: {
      tCube: { value: null },
      uHasCube: { value: 0.0 },
    },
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
        float NoV = clamp(dot(N, V), 0.0, 1.0);

        float F0 = 0.06;
        float fresnel = F0 + (1.0 - F0) * pow(1.0 - NoV, 3.6);
        vec3 R = reflect(-V, N);
        vec3 reflCol = vec3(0.30, 0.36, 0.38);
        if (uHasCube > 0.5) {
          reflCol = textureCube(tCube, R).rgb;
        }
        // Subtle distance/position daylight falloff across room (brighter near left windows X=-5, softer toward right X=+5)
        float winGrad = clamp(1.06 - (vWorldPos.x + 5.1) / 17.0, 0.62, 1.14);
        vec3 baseGlass = vec3(0.24, 0.40, 0.405) * winGrad;

        // Real tempered glass reflection: luminous pale-teal glass catching crisp ceiling LED & window reflections (Ref 4!)
        float reflW = clamp(0.14 + fresnel * 0.72, 0.14, 0.72);
        vec3 col = mix(baseGlass, reflCol * 0.96, reflW);
        // Preserve bright localized LED / window reflection hotspots (Ref 4!)
        vec3 hotspots = max(reflCol - vec3(1.05), vec3(0.0)) * (0.34 + fresnel * 0.58);
        col += hotspots;

        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  });
  customToneMappedMaterials.push(mat);
  return mat;
}

// =============================================================================
// 5. PRECISION TABLETOP & FLOOR CONTACT AO (Deepened Grounded Contact Pools!)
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
addContactQuad(floorContactGroup, aoRectTex, 0.66, 0.80, 0.00, 0.0016, 0.0, 0, 0.56);
for (const tx of [-offT, offT]) {
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      addContactQuad(floorContactGroup, aoRoundTex, 0.11, 0.11, tx + sx * 0.568, 0.0020, sz * 0.262, 0, 0.58);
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
    addContactQuad(floorContactGroup, aoRoundTex, 0.086, 0.086, sx + 0.22 * Math.cos(a), 0.0022, sz - 0.22 * Math.sin(a), 0, 0.62);
  }
}
scene.add(floorContactGroup);

const tableContactGroup = new THREE.Group();
const rsYaw = THREE.MathUtils.degToRad(6.0);
addContactQuad(tableContactGroup, aoRectTex, 0.165, 0.238, -1.07, 0.7805, 0.015, rsYaw, 0.58, 4);
for (const fx of [-0.056, 0.056]) {
  for (const fz of [-0.092, 0.092]) {
    const rx = -1.07 + fx * Math.cos(rsYaw) + fz * Math.sin(rsYaw);
    const rz =  0.015 - fx * Math.sin(rsYaw) + fz * Math.cos(rsYaw);
    addContactQuad(tableContactGroup, aoRoundTex, 0.036, 0.036, rx, 0.7807, rz, 0, 0.72, 4);
  }
}
const tpYaw = THREE.MathUtils.degToRad(-13.0);
addContactQuad(tableContactGroup, aoRoundTex, 0.21, 0.21, -0.66, 0.7804, 0.03, 0, 0.22, 4);
for (let k = 0; k < 3; k++) {
  const a = k * (2 * Math.PI / 3) + 0.42 + tpYaw;
  addContactQuad(tableContactGroup, aoRectTex, 0.032, 0.016, -0.66 + 0.107 * Math.cos(a), 0.7807, 0.03 - 0.107 * Math.sin(a), a, 0.66, 4);
}
scene.add(tableContactGroup);

// =============================================================================
// 6. LOCAL CUBECAMERA PROBES (0ms/frame: Dual Chrome PMREM + Sharp Cabinet/Room Cubemaps!)
// =============================================================================
const pmrem = new THREE.PMREMGenerator(renderer);
pmrem.compileEquirectangularShader();
pmrem.compileCubemapShader();

function bakeCubeProbeRaw(worldPos, hideNodes = [], size = 256) {
  const prev = hideNodes.map((n) => n.visible);
  hideNodes.forEach((n) => { n.visible = false; });
  const rt = new THREE.WebGLCubeRenderTarget(size, {
    type: THREE.HalfFloatType,
    generateMipmaps: true,
    minFilter: THREE.LinearMipmapLinearFilter,
    magFilter: THREE.LinearFilter,
  });
  const cam = new THREE.CubeCamera(0.06, 24, rt);
  cam.position.copy(worldPos);
  cam.update(renderer, scene);
  hideNodes.forEach((n, i) => { n.visible = prev[i]; });
  return rt;
}

function bakeLocalProbes(heroRoot, roomRoot, matsL, matsR, cabDoorShader, phGlassShader) {
  const stoolNodes = [];
  if (heroRoot) {
    heroRoot.traverse((n) => {
      if (n.name && n.name.includes('Stool_') && n.visible) stoolNodes.push(n);
    });
  }
  const rtL = bakeCubeProbeRaw(new THREE.Vector3(HERO_POS.x - 0.86, 0.32, HERO_POS.z + 0.16), stoolNodes, 256);
  const envL = pmrem.fromCubemap(rtL.texture).texture;
  rtL.dispose();

  const rtR = bakeCubeProbeRaw(new THREE.Vector3(HERO_POS.x + 0.86, 0.32, HERO_POS.z + 0.24), stoolNodes, 256);
  const envR = pmrem.fromCubemap(rtR.texture).texture;
  rtR.dispose();

  matsL.forEach((m) => { m.envMap = envL; m.needsUpdate = true; });
  matsR.forEach((m) => { m.envMap = envR; m.needsUpdate = true; });

  // Sharp CubeCamera probe right in front of Bays 4 & 5 so sliding glass doors reflect REAL ceiling LEDs & window!
  if (cabDoorShader) {
    const cabHide = [];
    if (roomRoot) {
      roomRoot.traverse((n) => {
        if (n.name && (n.name.includes('Room_Cab_DoorGlass') || n.name.includes('Room_Cab_GlassEdge'))) cabHide.push(n);
      });
    }
    const rtCab = bakeCubeProbeRaw(new THREE.Vector3(-4.25, 1.48, 1.15), cabHide, 256);
    cabDoorShader.uniforms.tCube.value = rtCab.texture;
    cabDoorShader.uniforms.uHasCube.value = 1.0;
  }

  // Sharp mid-room CubeCamera probe for the 7 lightweight placeholder glass tabletops (Ref 4 LED reflections!)
  if (phGlassShader) {
    const rtMid = bakeCubeProbeRaw(new THREE.Vector3(-0.35, 1.15, -0.35), [], 256);
    phGlassShader.uniforms.tCube.value = rtMid.texture;
    phGlassShader.uniforms.uHasCube.value = 1.0;
  }
}

// =============================================================================
// 7. STANDARD STAGE 5 ACCEPTANCE CAMERAS
// =============================================================================
const CAM_PRESETS = {
  human_eye:       { pos: [ 0.24, 1.60,  4.42], target: [-0.22, 1.28, -6.20], fov: 44.0 },
  ref4_match:      { pos: [ 4.68, 1.56,  5.08], target: [ 0.65, 0.84, -1.35], fov: 51.55 },
  hero_island:     { pos: [ 4.38, 1.42,  4.28], target: [ 2.02, 0.90,  2.22], fov: 39.0 },
  curtain_closeup: { pos: [-1.70, 1.52, -2.45], target: [-5.06, 1.58, -1.68], fov: 42.0 },
  cabinet_closeup: { pos: [-3.15, 1.38,  2.85], target: [-4.90, 1.32,  1.05], fov: 42.0 },
  ref3_lighting:   { pos: [ 3.65, 1.52,  4.25], target: [-2.60, 1.52, -1.40], fov: 46.0 },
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
// 8. LOADERS & PHOTOGRAPHIC MATERIAL CALIBRATION (ZERO DOUBLE-DIFFUSE WASHOUT!)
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

function setMaxAniso(m) {
  ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'].forEach((k) => {
    if (m[k]) { m[k].anisotropy = MAX_ANISO; m[k].needsUpdate = true; }
  });
}

function calibrateRoom(roomRoot, lightmaps, isStage5, boroMat, cabDoorShader, phGlassShader) {
  const hasGI = Boolean(lightmaps.floor && lightmaps.walls && lightmaps.cabCarcass);

  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const hasUv1 = Boolean(node.geometry?.attributes?.uv1);

    let lmTex = null;
    // Physically calibrated Lightmap multipliers preserving full high-dynamic Cycles shadow pools & falloff!
    let lmInt = isStage5 ? 2.15 : 2.50;
    if (nn.includes('Room_Floor_LM'))           { lmTex = lightmaps.floor;      lmInt = isStage5 ? 2.12 : 2.68; }
    else if (nn.includes('Room_WallsCeil_LM'))  { lmTex = lightmaps.walls;      lmInt = isStage5 ? 2.10 : 2.18; }
    else if (nn.includes('Room_Curtains_LM'))   { lmTex = lightmaps.curtains;   lmInt = 2.30; }
    else if (nn.includes('Room_CabCarcass_LM')) { lmTex = lightmaps.cabCarcass; lmInt = isStage5 ? 3.55 : 2.60; }
    else if (nn.includes('Room_CabProps_LM'))   { lmTex = lightmaps.cabProps;   lmInt = isStage5 ? 2.28 : 2.52; }
    else if (nn.includes('Room_Context_LM'))    { lmTex = lightmaps.context;    lmInt = isStage5 ? 2.12 : 2.52; }

    if (nn.includes('Room_Cab_Glassware'))         node.renderOrder = 1;
    else if (nn.includes('Room_Cab_DoorGlass'))    node.renderOrder = 2;
    else if (nn.includes('Room_Cab_GlassEdge'))    node.renderOrder = 3;
    else if (nn.includes('Room_Door_VisionGlass')) node.renderOrder = 2;
    else if (nn.includes('Room_Seewo_AGGlass'))    node.renderOrder = 2;

    if (lmTex && hasUv1 && !Array.isArray(node.material) && node.material) {
      node.material = node.material.clone();
    }

    const mats = Array.isArray(node.material) ? node.material : [node.material];
    mats.forEach((m, idx) => {
      if (!m) return;
      const mn = (m.name || '').toLowerCase();
      setMaxAniso(m);

      if (isStage5 && diagMode === 'lm_only' && lmTex && hasUv1) {
        const dbg = new THREE.MeshBasicMaterial({ map: lmTex });
        if (Array.isArray(node.material)) node.material[idx] = dbg;
        else node.material = dbg;
        return;
      }

      if (mn.includes('led_panel')) {
        m.color.setRGB(1.0, 0.985, 0.95); m.emissive.setRGB(1.0, 0.98, 0.94);
        m.emissiveIntensity = isStage5 ? 8.6 : 5.4;
      } else if (mn.includes('campusvista')) {
        m.color.setRGB(0.0, 0.0, 0.0);
        // Sunlit outdoor sky/campus reads photographically luminous beside backlit window mullions (Ref 3 & 4!)
        m.emissiveIntensity = isStage5 ? 3.35 : 1.62;
      } else if (mn.includes('seewo_lessonscreen')) {
        m.emissiveIntensity = isStage5 ? 0.65 : 0.72; m.roughness = 0.24; m.envMapIntensity = 0.14;
      } else if (mn.includes('seewo_ag_glass')) {
        m.transparent = true; m.opacity = 0.16; m.roughness = 0.038; m.clearcoat = 1.0; m.clearcoatRoughness = 0.022;
        m.depthWrite = false; m.envMapIntensity = 2.60;
      } else if (mn.includes('windowclearglass')) {
        m.transparent = true; m.opacity = 0.05; m.depthWrite = false; m.envMapIntensity = 1.15;
      } else if (mn.includes('r2_cabglassdoor')) {
        if (isStage5 && cabDoorShader) {
          if (Array.isArray(node.material)) node.material[idx] = cabDoorShader;
          else node.material = cabDoorShader;
          return;
        } else {
          m.transparent = true; m.opacity = 0.15; m.roughness = 0.020; m.clearcoat = 1.0; m.clearcoatRoughness = 0.012;
          m.side = THREE.FrontSide; m.depthWrite = false; m.envMapIntensity = 2.55;
        }
      } else if (mn.includes('r2_cabglassedgeslim')) {
        m.transparent = true; m.opacity = 0.70; m.roughness = 0.045; m.clearcoat = 1.0; m.depthWrite = false; m.envMapIntensity = 1.45;
      } else if (mn.includes('r2_labglasswareboro')) {
        if (isStage5 && boroMat) {
          if (Array.isArray(node.material)) node.material[idx] = boroMat;
          else node.material = boroMat;
          return;
        } else {
          m.color.setRGB(0.84, 0.93, 0.95);
          m.transparent = true; m.opacity = 0.36; m.roughness = 0.018; m.metalness = 0.06;
          m.clearcoat = 1.0; m.clearcoatRoughness = 0.010;
          m.side = THREE.FrontSide; m.depthWrite = false; m.envMapIntensity = 3.10;
        }
      } else if (mn.includes('r2_glassgradmark')) {
        m.color.setRGB(0.96, 0.98, 1.0);
        if (isStage5) { m.emissive.setRGB(0.85, 0.88, 0.90); m.emissiveIntensity = 0.38; }
        m.roughness = 0.45; m.envMapIntensity = 0.04;
      } else if (mn.includes('r2_doorvisionglass')) {
        m.transparent = true; m.opacity = 0.20; m.roughness = 0.022; m.clearcoat = 1.0; m.clearcoatRoughness = 0.015;
        m.depthWrite = false; m.envMapIntensity = 2.80;
      } else if (mn.includes('r2_curtaindrape')) {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        if (isStage5) {
          // 100% physically driven by Cycles backlit transmission + 76mm fold self-shadow lightmap (`lm_curtains.png`)!
          m.roughness = 0.95;
          if (m.emissive) m.emissive.setRGB(0, 0, 0);
          m.emissiveIntensity = 0.0;
          m.envMapIntensity = 0.0;
        } else {
          m.roughness = 0.90; m.emissiveIntensity = 0.24; m.envMapIntensity = 0.05;
        }
      } else if (mn.includes('r2_corridorwall') || mn.includes('r2_corridorfloor') || mn.includes('r2_corridordado')) {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        m.emissiveIntensity = mn.includes('wall') ? 0.34 : (mn.includes('dado') ? 0.20 : 0.14);
        m.envMapIntensity = isStage5 ? 0.02 : 0.12;
      } else if (mn.includes('ph_tableglass')) {
        if (isStage5 && phGlassShader) {
          if (Array.isArray(node.material)) node.material[idx] = phGlassShader;
          else node.material = phGlassShader;
          return;
        } else {
          m.roughness = 0.08; m.clearcoat = 0.92; m.envMapIntensity = 1.15;
        }
      } else {
        if (lmTex && hasUv1) {
          m.lightMap = lmTex;
          m.lightMapIntensity = lmInt;
        }
        const noEnv = isStage5 && diagMode === 'no_env';
        if (mn.includes('floortile')) {
          // Warm cream-beige lab ceramic tile (Ref 4!) with subtle glossy sheen & zero diffuse IBL washout!
          m.color.setRGB(isStage5 ? 0.84 : 0.84, isStage5 ? 0.78 : 0.80, isStage5 ? 0.69 : 0.74);
          if (isStage5) { m.clearcoat = 0.28; m.clearcoatRoughness = 0.20; }
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.14 : 0.36);
        } else if (mn.includes('room_wall') || mn.includes('room_ceiling') || mn.includes('wainscot')) {
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.01 : 0.12);
        } else if (mn.includes('cab_carcasslight') || mn.includes('cab_lowerdoor') || mn.includes('podium_cabinetlight')) {
          if (isStage5) { m.roughness = 0.38; m.clearcoat = 0.10; m.clearcoatRoughness = 0.34; }
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.02 : 0.24);
        } else if (mn.includes('r2_doorcasing') || mn.includes('r2_doorleaf')) {
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.07 : 0.24);
        } else if (mn.includes('r2_doorhardwareblack')) {
          m.metalness = 0.24; m.envMapIntensity = noEnv ? 0.0 : 0.48;
        } else if (mn.includes('r2_bluebinsatinpp')) {
          m.clearcoat = 0.18; m.clearcoatRoughness = 0.30; m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.10 : 0.22);
        } else if (mn.includes('cab_alum') || mn.includes('blackboard_alum') || mn.includes('led_alumframe')) {
          m.metalness = 0.86; m.envMapIntensity = noEnv ? 0.0 : 1.05;
        } else if (mn.includes('seewo_darkbezel')) {
          m.metalness = 0.78; m.envMapIntensity = noEnv ? 0.0 : 0.88;
        } else if (mn.includes('podium_phenolic')) {
          m.metalness = 0.04; m.clearcoat = 0.24; m.clearcoatRoughness = 0.20; m.envMapIntensity = noEnv ? 0.0 : 0.38;
        } else if (mn.includes('cab_binlabel5s') || mn.includes('cab_labmanual') || mn.includes('safetyposter') || mn.includes('doorplaque')) {
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.015 : 0.14);
        } else if (mn.includes('ph_stoolchrome') || mn.includes('chrome_polished')) {
          m.metalness = 1.0; m.roughness = 0.045; m.envMapIntensity = noEnv ? 0.0 : 1.50;
        } else if (mn.includes('stainless_hardware')) {
          m.metalness = 0.96; m.envMapIntensity = noEnv ? 0.0 : 1.25;
        } else if (mn.includes('ph_ventwhite') || mn.includes('ph_sinkdoor') || mn.includes('ph_alumframe')) {
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.06 : 0.24);
        } else {
          m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.05 : 0.24);
        }
      }
      m.needsUpdate = true;
    });

    if (nn.includes('Glass') || nn.includes('Glassware')) reflectionHideNodes.push(node);
    node.receiveShadow = nn.includes('Room_Floor_LM') || (!hasGI && (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_WallsCeil_LM')));
    node.castShadow = !hasGI && (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_CabProps_LM'));
  });
  return { ...countGeometry(roomRoot), hasGI };
}

function calibrateHero(root, lmHeroTex, aoHeroTex, isStage5, matsL, matsR) {
  const meshes = [];
  root.traverse((n) => { if (n.isMesh) meshes.push(n); });
  const noEnv = isStage5 && diagMode === 'no_env';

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
      setMaxAniso(m);
      if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
        if (m.emissive) m.emissive.setRGB(0, 0, 0);
        m.emissiveIntensity = 0.0;
      }
      if (isStaticLM && lmHeroTex && !mn.includes('glass_') && !mn.includes('displaylcd') && !mn.includes('vent_led')) {
        m.lightMap = lmHeroTex;
        m.lightMapIntensity = isStage5 ? (mn.includes('underdesk') ? 1.50 : 2.05) : (mn.includes('underdesk') ? 2.05 : 2.55);
        if (aoHeroTex) {
          m.aoMap = aoHeroTex;
          m.aoMapIntensity = mn.includes('underdesk') || mn.includes('cubby') ? 0.68 : 0.44;
        }
      }
      if (mn.includes('chrome_polished')) {
        m.color.setRGB(0.68, 0.71, 0.76); m.metalness = 1.0; m.roughness = 0.90; m.envMapIntensity = noEnv ? 0.0 : 1.75;
        (isLeftStool ? matsL : matsR).push(m);
      } else if (mn.includes('alum_anodized_leg')) { m.metalness = 0.85; m.roughness = 1.0; m.envMapIntensity = noEnv ? 0.0 : 1.08; }
      else if (mn.includes('alum_groove_shadow')) { m.metalness = 0.72; m.roughness = 1.0; m.envMapIntensity = noEnv ? 0.0 : 0.42; }
      else if (mn.includes('arm_alum_tube')) { m.metalness = 0.90; m.roughness = 1.0; m.envMapIntensity = noEnv ? 0.0 : 1.25; }
      else if (mn.includes('stainless_hardware')) { m.metalness = 0.97; m.roughness = 1.0; m.envMapIntensity = noEnv ? 0.0 : 1.32; }
      else if (mn.includes('steel_powder_frame')) { m.metalness = 0.10; m.roughness = 1.0; m.clearcoat = 0.18; m.clearcoatRoughness = 0.24; m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.16 : 0.34); }
      else if (mn.includes('steel_powder_underdesk')) { m.metalness = 0.08; m.roughness = 1.0; m.clearcoat = 0.08; m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.03 : 0.14); }
      else if (mn.includes('sink_cabinet_door')) { m.metalness = 0.07; m.roughness = 1.0; m.clearcoat = 0.34; m.clearcoatRoughness = 0.14; m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.20 : 0.34); }
      else if (mn.includes('vent_housing_powderwhite')) { m.metalness = 0.06; m.roughness = 1.0; m.clearcoat = 0.32; m.clearcoatRoughness = 0.14; m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.16 : 0.36); }
      else if (mn.includes('hood_clear_pc')) {
        isTransmissive = true; m.color.setRGB(0.99, 0.996, 1.0); m.transparent = false; m.transmission = 0.95; m.ior = 1.58; m.thickness = 0.008;
        m.roughness = 0.032; m.clearcoat = 1.0; m.clearcoatRoughness = 0.014; m.attenuationColor = new THREE.Color(0xf4fbff); m.attenuationDistance = 0.95; m.envMapIntensity = noEnv ? 0.0 : 1.85;
      } else if (mn.includes('glass_edge')) { m.roughness = 0.040; m.clearcoat = 1.0; m.clearcoatRoughness = 0.016; m.envMapIntensity = noEnv ? 0.0 : 1.45; }
      else if (mn.includes('wire_gauze')) {
        m.color.setRGB(0.20, 0.22, 0.26); m.alphaTest = 0.42; m.transparent = false; m.side = THREE.DoubleSide; m.metalness = 0.58; m.roughness = 0.44; m.envMapIntensity = noEnv ? 0.0 : 0.72;
        if (m.map) node.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: m.map, alphaTest: 0.42 });
      } else if (mn.includes('retort_base_blue')) { m.metalness = 0.10; m.clearcoat = 0.18; m.envMapIntensity = noEnv ? 0.0 : 0.45; }
      else if (mn.includes('tripod_black') || mn.includes('stool_steel')) { m.metalness = 0.14; m.envMapIntensity = noEnv ? 0.0 : 0.36; }
      else if (mn.includes('faucet_epoxywhite')) { m.roughness = 0.09; m.clearcoat = 0.92; m.envMapIntensity = noEnv ? 0.0 : 1.15; }
      else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) { m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.34 : 0.75); }
      else if (mn.includes('rubber_trim') || mn.includes('sink_epoxy_composite')) { m.envMapIntensity = noEnv ? 0.0 : 0.12; }
      else if (mn.includes('cubby_lavender') || mn.includes('stool_seat')) { m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.10 : 0.26); }
      else { m.envMapIntensity = noEnv ? 0.0 : (isStage5 ? 0.20 : 0.42); }
      m.needsUpdate = true;
    });

    node.castShadow = !isTransmissive;
    node.receiveShadow = true;
  });
  return countGeometry(root);
}

// =============================================================================
// 9. MODE & TONE-MAPPING SWITCHER (STAGE 5 vs STAGE 4C-R2, AgX vs ACESFilmic)
// =============================================================================
const modes = { s5: null, r2: null };
let activeMode = (params.get('mode') || 's5').toLowerCase() === '4cr2' ? 'r2' : 's5';

function applyToneMapping(tmKey) {
  activeTM = tmKey === 'aces' ? 'aces' : 'agx';
  renderer.toneMapping = activeTM === 'agx' ? THREE.AgXToneMapping : THREE.ACESFilmicToneMapping;
  if (activeMode === 's5') {
    renderer.toneMappingExposure = activeTM === 'agx' ? 1.15 : 1.00;
  } else {
    renderer.toneMappingExposure = activeTM === 'agx' ? 0.96 : 0.88;
  }
  tmBadge.textContent = activeTM === 'agx' ? 'AgX' : 'ACESFilmic';
  document.getElementById('btn-tm-agx').classList.toggle('active', activeTM === 'agx');
  document.getElementById('btn-tm-aces').classList.toggle('active', activeTM === 'aces');
  customToneMappedMaterials.forEach((m) => { m.needsUpdate = true; });
}

function applyLightingForMode(isStage5) {
  if (isStage5) {
    if (diagMode === 'no_rt_lights' || diagMode === 'lm_only') {
      hemi.intensity = 0.0; winKey.intensity = 0.0; ceilFill.intensity = 0.0; backBounce.intensity = 0.0;
    } else {
      hemi.intensity = 0.0; winKey.intensity = 0.26; ceilFill.intensity = 0.0; backBounce.intensity = 0.0;
    }
    scene.environmentIntensity = (diagMode === 'no_env') ? 0.0 : 0.44;
  } else {
    hemi.intensity = 0.02; winKey.intensity = 0.80; ceilFill.intensity = 0.10; backBounce.intensity = 0.01;
    scene.environmentIntensity = 0.34;
  }
  applyToneMapping(activeTM);
  floorContactGroup.visible = true;
}

async function loadStage5() {
  const urls = {
    hdr:       './textures/stage05/room_gi_env.hdr',
    room:      './models/stage05_room_fixtures.glb',
    hero:      './models/stage04c_hero_island.glb',
    lmFloor:   './textures/stage05/lm_floor.png',
    lmWalls:   './textures/stage05/lm_walls_ceiling.png',
    lmCurt:    './textures/stage05/lm_curtains.png',
    lmCarc:    './textures/stage05/lm_cab_carcass.png',
    lmProps:   './textures/stage05/lm_cab_props.png',
    lmCtx:     './textures/stage05/lm_room_context.png',
    lmHero:    './textures/stage04c/lm_hero_static.png',
    aoHero:    './textures/stage04c/ao_hero_detail.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  const [hdrTex, roomGltf, heroGltf, lmFloor, lmWalls, lmCurt, lmCarc, lmProps, lmCtx, lmHero, aoHero] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexOptional(urls.lmFloor, true, 1),
    loadTexOptional(urls.lmWalls, true, 1),
    loadTexOptional(urls.lmCurt,  true, 1),
    loadTexOptional(urls.lmCarc,  true, 1),
    loadTexOptional(urls.lmProps, true, 1),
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

  const boroMat = createBorosilicateGlassMaterial();
  const cabDoorShader = createCabinetDoorGlassMaterial();
  const phGlassShader = createPlaceholderGlassMaterial();

  const roomInfo = calibrateRoom(roomRoot, {
    floor: lmFloor, walls: lmWalls, curtains: lmCurt, cabCarcass: lmCarc, cabProps: lmProps, context: lmCtx,
  }, true, boroMat, cabDoorShader, phGlassShader);
  const matsL = [], matsR = [];
  const heroCounts = calibrateHero(heroRoot, lmHero, aoHero, true, matsL, matsR);

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);

  scene.environment = envTex;
  applyLightingForMode(true);
  bakeLocalProbes(heroRoot, roomRoot, matsL, matsR, cabDoorShader, phGlassShader);

  return {
    group, envTex, heroRoot, roomRoot, matsL, matsR, cabDoorShader, phGlassShader,
    hasS5Assets: true,
    hasGI: roomInfo.hasGI, probesBaked: true,
    tris: roomInfo.tris + heroCounts.tris,
    verts: roomInfo.verts + heroCounts.verts,
    heroTris: heroCounts.tris,
    roomTris: roomInfo.tris,
    totalBytes,
  };
}

async function loadStage4CR2() {
  const urls = {
    hdr:     './textures/stage04c_r2/room_gi_env.hdr',
    room:    './models/stage04c_r2_room_fixtures.glb',
    hero:    './models/stage04c_hero_island.glb',
    lmFloor: './textures/stage04c_r2/lm_floor.png',
    lmWalls: './textures/stage04c_r2/lm_walls_ceiling.png',
    lmCarc:  './textures/stage04c_r2/lm_cab_carcass.png',
    lmProps: './textures/stage04c_r2/lm_cab_props.png',
    lmCtx:   './textures/stage04c/lm_room_context.png',
    lmHero:  './textures/stage04c/lm_hero_static.png',
    aoHero:  './textures/stage04c/ao_hero_detail.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  const [hdrTex, roomGltf, heroGltf, lmFloor, lmWalls, lmCarc, lmProps, lmCtx, lmHero, aoHero] = await Promise.all([
    loadHdrAsync(urls.hdr),
    loadGltfAsync(urls.room),
    loadGltfAsync(urls.hero),
    loadTexOptional(urls.lmFloor, true, 1),
    loadTexOptional(urls.lmWalls, true, 1),
    loadTexOptional(urls.lmCarc,  true, 1),
    loadTexOptional(urls.lmProps, true, 1),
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

  const roomInfo = calibrateRoom(roomRoot, {
    floor: lmFloor, walls: lmWalls, cabCarcass: lmCarc, cabProps: lmProps, context: lmCtx,
  }, false, null, null, null);
  const matsL = [], matsR = [];
  const heroCounts = calibrateHero(heroRoot, lmHero, aoHero, false, matsL, matsR);

  group.add(roomRoot);
  group.add(heroRoot);
  scene.add(group);

  return {
    group, envTex, heroRoot, roomRoot, matsL, matsR, cabDoorShader: null, phGlassShader: null,
    hasS5Assets: false,
    hasGI: roomInfo.hasGI, probesBaked: false,
    tris: roomInfo.tris + heroCounts.tris,
    verts: roomInfo.verts + heroCounts.verts,
    heroTris: heroCounts.tris,
    roomTris: roomInfo.tris,
    totalBytes,
  };
}

function rebuildPlanarGlassList(activeGroup) {
  planarGlassMeshes.length = 0;
  activeGroup.traverse((n) => {
    if (n.isMesh && n.name && n.name.includes('GlassPlanar')) planarGlassMeshes.push(n);
  });
}

async function switchMode(modeKey) {
  activeMode = modeKey === 'r2' ? 'r2' : 's5';
  if (!modes[activeMode]) {
    loadingBadge.style.display = 'block';
    loadingBadge.textContent = activeMode === 's5' ? '正在加载阶段 5 摄影级写实场景...' : '正在加载阶段 4C-R2 对照基线...';
    modes[activeMode] = activeMode === 's5' ? await loadStage5() : await loadStage4CR2();
    loadingBadge.style.display = 'none';
  }
  Object.entries(modes).forEach(([k, m]) => { if (m) m.group.visible = (k === activeMode); });

  const cur = modes[activeMode];
  scene.environment = cur.envTex;
  applyLightingForMode(activeMode === 's5');
  rebuildPlanarGlassList(cur.group);
  renderer.shadowMap.needsUpdate = true;

  if (!cur.probesBaked) {
    bakeLocalProbes(cur.heroRoot, cur.roomRoot, cur.matsL, cur.matsR, cur.cabDoorShader, cur.phGlassShader);
    cur.probesBaked = true;
  }

  modeBadge.textContent = activeMode === 's5' ? '阶段 5 摄影级校准' : '阶段 4C-R2 基线对照';
  document.getElementById('btn-mode-s5').classList.toggle('active', activeMode === 's5');
  document.getElementById('btn-mode-r2').classList.toggle('active', activeMode === 'r2');
  statTris.textContent = cur.tris.toLocaleString();
  statVerts.textContent = cur.verts.toLocaleString();
  statSize.textContent = (cur.totalBytes / (1024 * 1024)).toFixed(2) + ' MB';
}

async function init() {
  try {
    await switchMode(activeMode);
    loadingBadge.style.display = 'none';
    setPreset(params.get('cam') || 'human_eye', true);

    window.__STAGE05_READY__ = {
      setPreset: (k) => setPreset(k, true),
      switchMode: (k) => switchMode(k),
      setToneMapping: (k) => applyToneMapping(k),
      setCleanUi: (on) => document.body.classList.toggle('clean-ui', Boolean(on)),
      getStats: () => ({
        mode: activeMode,
        toneMapping: activeTM,
        diagMode,
        fps: lastFps,
        drawCalls: renderer.info.render.calls,
        tris: modes[activeMode]?.tris || 0,
        verts: modes[activeMode]?.verts || 0,
        totalBytes: modes[activeMode]?.totalBytes || 0,
        hasS5Assets: modes[activeMode]?.hasS5Assets || false,
        gpu: unmaskedRenderer,
      }),
    };
  } catch (err) {
    console.error('[Stage05] Init failed:', err);
    loadingBadge.textContent = '加载失败: ' + err.message;
  }
}

// =============================================================================
// 10. UI CONTROLS, WASD & RENDER LOOP
// =============================================================================
document.getElementById('btn-mode-s5').addEventListener('click', () => switchMode('s5'));
document.getElementById('btn-mode-r2').addEventListener('click', () => switchMode('r2'));
document.getElementById('btn-tm-agx').addEventListener('click', () => applyToneMapping('agx'));
document.getElementById('btn-tm-aces').addEventListener('click', () => applyToneMapping('aces'));
document.querySelectorAll('[data-cam]').forEach((b) => {
  b.addEventListener('click', () => setPreset(b.dataset.cam, false));
});
document.getElementById('btn-clean').addEventListener('click', () => {
  document.body.classList.toggle('clean-ui');
});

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
let frames = 0, fpsTimer = 0, lastFps = 0;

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
  updatePlanarReflection();
  renderer.render(scene, camera);

  frames++;
  fpsTimer += dt;
  if (fpsTimer >= 0.45) {
    lastFps = Math.round(frames / fpsTimer);
    statFps.textContent = String(lastFps);
    statFps.className = 'stat-val ' + (lastFps >= 40 ? 'good' : '');
    statCalls.textContent = String(renderer.info.render.calls);
    frames = 0; fpsTimer = 0;
  }
}

setPreset('human_eye', true);
init();
requestAnimationFrame(animate);
