import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

export const GLASS_PLANE_Y = 0.780;
export const LOD_DIST_M = 3.85;
export const LAYER_COMMON = 0;
export const LAYER_MAIN_ONLY = 1;
export const LAYER_REFL_LOD1 = 2;

export async function createLabSceneEngine(hostEl, onProgress = () => {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.0));
  renderer.setSize(hostEl.clientWidth || window.innerWidth, hostEl.clientHeight || window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.00;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  hostEl.appendChild(renderer.domElement);

  const MAX_ANISO = Math.min(16, renderer.capabilities.getMaxAnisotropy());
  let unmaskedRenderer = 'Unknown WebGL Renderer';
  try {
    const gl = renderer.getContext();
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    unmaskedRenderer = (ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER)) || unmaskedRenderer;
  } catch (_) {}

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xd2dce6);

  const w0 = hostEl.clientWidth || window.innerWidth;
  const h0 = hostEl.clientHeight || window.innerHeight;
  // First-person YXZ camera with calibrated near plane (0.08m << 0.30m collider & 0.50m wall clearance)
  const camera = new THREE.PerspectiveCamera(44, w0 / h0, 0.08, 70);
  camera.rotation.order = 'YXZ';
  camera.layers.set(LAYER_COMMON);
  camera.layers.enable(LAYER_MAIN_ONLY);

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

  // Single Shared Real-Time Planar Reflection for all 16 glass tabletops (Y = 0.780 m)
  let planarGlassInst = null;
  let lastReflCalls = 0;

  function createReflectRT() {
    const dpr = Math.min(window.devicePixelRatio || 1, 1.0);
    const rw = Math.max(256, Math.round((hostEl.clientWidth || window.innerWidth) * dpr * 0.34));
    const rh = Math.max(256, Math.round((hostEl.clientHeight || window.innerHeight) * dpr * 0.34));
    return new THREE.WebGLRenderTarget(rw, rh, {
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

  function createFumexPolycarbonateHoodMaterial() {
    return new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.FrontSide,
      uniforms: {
        tCube: { value: null }, uHasCube: { value: 0.0 },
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
      transparent: true, depthWrite: false, side: THREE.FrontSide,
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
      transparent: true, depthWrite: false, side: THREE.FrontSide,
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

  const texLoader = new THREE.TextureLoader();
  const aoRoundTex = texLoader.load('./textures/stage04c/contact_ao_round.png');
  const aoRectTex = texLoader.load('./textures/stage04c/contact_ao_rect.png');
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  pmrem.compileCubemapShader();

  const _dummy = new THREE.Object3D();
  function buildInstancedContactAO(manifest) {
    const roundMatrices = [];
    const rectMatrices = [];
    function pushQuad(list, w, d, wx, wy, wz, yawRad) {
      _dummy.position.set(wx, wy, wz);
      _dummy.rotation.set(-Math.PI / 2, 0, yawRad);
      _dummy.scale.set(w, d, 1);
      _dummy.updateMatrix();
      list.push(_dummy.matrix.clone());
    }
    const offT = manifest.off_t;
    for (const isl of manifest.islands) {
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
        if (pr.type === 'retort') pushQuad(rectMatrices, 0.17, 0.24, pr.tx, 0.7806, pr.tz, pr.try_rad);
        else if (pr.type === 'tripod') pushQuad(roundMatrices, 0.20, 0.20, pr.tx, 0.7805, pr.tz, 0);
        else if (pr.type === 'glass') {
          pushQuad(roundMatrices, 0.10, 0.10, pr.tx - 0.048, 0.7806, pr.tz - 0.012, 0);
          pushQuad(roundMatrices, 0.09, 0.09, pr.tx + 0.045, 0.7806, pr.tz + 0.016, 0);
        }
      }
    }
    const planeGeo = new THREE.PlaneGeometry(1, 1);
    const roundMat = new THREE.MeshBasicMaterial({ map: aoRoundTex, transparent: true, opacity: 0.64, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    const rectMat = new THREE.MeshBasicMaterial({ map: aoRectTex, transparent: true, opacity: 0.60, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    const roundInst = new THREE.InstancedMesh(planeGeo, roundMat, roundMatrices.length);
    const rectInst = new THREE.InstancedMesh(planeGeo, rectMat, rectMatrices.length);
    roundInst.layers.set(LAYER_MAIN_ONLY);
    rectInst.layers.set(LAYER_MAIN_ONLY);
    roundInst.renderOrder = 3; rectInst.renderOrder = 3;
    roundInst.frustumCulled = false; rectInst.frustumCulled = false;
    roundMatrices.forEach((m, i) => roundInst.setMatrixAt(i, m));
    rectMatrices.forEach((m, i) => rectInst.setMatrixAt(i, m));
    roundInst.instanceMatrix.needsUpdate = true;
    rectInst.instanceMatrix.needsUpdate = true;
    return { roundInst, rectInst };
  }

  function bakeCubeProbeRaw(worldPos, hideList = [], size = 256) {
    const prev = hideList.map((n) => n.visible);
    hideList.forEach((n) => { n.visible = false; });
    const rt = new THREE.WebGLCubeRenderTarget(size, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter });
    const cam = new THREE.CubeCamera(0.06, 26, rt);
    cam.layers.set(LAYER_COMMON); cam.layers.enable(LAYER_MAIN_ONLY);
    cam.position.copy(worldPos);
    cam.update(renderer, scene);
    hideList.forEach((n, i) => { n.visible = prev[i]; });
    return rt;
  }

  async function fetchSize(url) {
    try { const r = await fetch(url, { method: 'HEAD' }); return r.ok ? Number(r.headers.get('content-length') || 0) : 0; }
    catch (_) { return 0; }
  }
  const loadGltfAsync = (url) => new Promise((res, rej) => new GLTFLoader().load(url, res, undefined, rej));
  const loadHdrAsync = (url) => new Promise((res, rej) => new HDRLoader().load(url, res, undefined, rej));
  const loadTexAsync = (url, isSrgb = true, channel = 1) => new Promise((res, rej) => {
    texLoader.load(url, (t) => {
      t.flipY = false; t.channel = channel;
      t.colorSpace = isSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      t.anisotropy = MAX_ANISO;
      res(t);
    }, undefined, rej);
  });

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
        name: m.name, color: m.color ? m.color.clone() : new THREE.Color(1, 1, 1),
        map: m.map || null, normalMap: m.normalMap || null,
        normalScale: m.normalScale ? m.normalScale.clone() : new THREE.Vector2(1, 1),
        roughnessMap: m.roughnessMap || null, metalnessMap: m.metalnessMap || null,
        emissive: m.emissive ? m.emissive.clone() : new THREE.Color(0, 0, 0),
        emissiveMap: m.emissiveMap || null, emissiveIntensity: m.emissiveIntensity ?? 0,
        metalness: m.metalness ?? 0, roughness: m.roughness ?? 0.5, side: m.side,
      });
    }
    setMaxAniso(out);
    if ('transmission' in out) out.transmission = 0.0;
    if (!mn.includes('displaylcd') && !mn.includes('vent_led')) {
      if (out.emissive) out.emissive.setRGB(0, 0, 0);
      out.emissiveIntensity = 0.0;
    }
    if (hasUv1 && aoModTex && !mn.includes('glass_') && !mn.includes('displaylcd') && !mn.includes('vent_led') && !mn.includes('chrome')) {
      out.aoMap = aoModTex;
      out.aoMapIntensity = mn.includes('underdesk') || mn.includes('cubby') ? 0.72 : 0.48;
    }
    if (mn.includes('chrome_polished')) { out.color.setRGB(0.68, 0.71, 0.76); out.metalness = 1.0; out.roughness = 0.90; out.envMapIntensity = 1.75; chromeMats.push(out); }
    else if (mn.includes('alum_anodized_leg')) { out.metalness = 0.85; out.roughness = 1.0; out.envMapIntensity = 1.08; }
    else if (mn.includes('arm_alum_tube')) { out.metalness = 0.90; out.roughness = 1.0; out.envMapIntensity = 1.25; }
    else if (mn.includes('stainless_hardware')) { out.metalness = 0.97; out.roughness = 1.0; out.envMapIntensity = 1.32; }
    else if (mn.includes('sink_cabinet_door')) { out.metalness = 0.10; out.roughness = 0.72; out.envMapIntensity = 0.32; }
    else if (mn.includes('vent_housing_powderwhite')) { out.metalness = 0.08; out.roughness = 0.72; out.envMapIntensity = 0.32; }
    else if (mn.includes('glass_edge')) { out.roughness = 0.040; out.clearcoat = 1.0; out.clearcoatRoughness = 0.016; out.envMapIntensity = 1.45; }
    else if (mn.includes('wire_gauze')) { out.color.setRGB(0.20, 0.22, 0.26); out.alphaTest = 0.42; out.transparent = false; out.side = THREE.DoubleSide; out.metalness = 0.58; out.roughness = 0.44; out.envMapIntensity = 0.72; }
    else if (mn.includes('retort_base_blue')) { out.metalness = 0.14; out.roughness = 0.42; out.envMapIntensity = 0.45; }
    else if (mn.includes('tripod_black') || mn.includes('stool_steel')) { out.metalness = 0.14; out.envMapIntensity = 0.36; }
    else if (mn.includes('faucet_epoxywhite')) { out.roughness = 0.09; out.clearcoat = 0.92; out.envMapIntensity = 1.15; }
    else if (mn.includes('arm_joint_white_pp') || mn.includes('hood_collar_white')) { out.roughness = 0.36; out.envMapIntensity = 0.44; }
    else if (mn.includes('rubber_trim') || mn.includes('sink_epoxy_composite')) { out.envMapIntensity = 0.14; }
    else if (mn.includes('cubby_lavender') || mn.includes('stool_seat')) { out.envMapIntensity = 0.20; }
    else { out.envMapIntensity = 0.30; }
    out.needsUpdate = true;
    return out;
  }

  function makeDaylightTint(wx, wz) {
    const t = THREE.MathUtils.clamp(1.04 - (wx + 2.26) * 0.028 - (wz + 2.28) * 0.008, 0.88, 1.07);
    return new THREE.Color(t, t, Math.min(1.08, t * (wx < 0 ? 1.015 : 0.995)));
  }

  onProgress(10, '正在连接高写实实验空间资产…');
  const urls = {
    hdr:      './textures/stage06a/room_gi_env.hdr',
    shell:    './models/stage06a_room_shell.glb',
    mods:     './models/stage06a_island_modules.glb',
    manifest: './textures/stage06a/layout_manifest.json',
    catalog:  './data/stage06b-catalog.json',
    aoMod:    './textures/stage06a/ao_island_module.png',
    lmFloor:  './textures/stage06a/lm_floor.png',
    lmWalls:  './textures/stage06a/lm_walls_ceiling.png',
    lmCurt:   './textures/stage05/lm_curtains.png',
    lmCarc:   './textures/stage05/lm_cab_carcass.png',
    lmProps:  './textures/stage05/lm_cab_props.png',
  };
  const sizes = await Promise.all(Object.values(urls).map(fetchSize));
  const totalBytes = sizes.reduce((a, b) => a + b, 0);

  let loadedSteps = 0;
  const totalSteps = 11;
  const track = (promise, label) => promise.then((res) => {
    loadedSteps += 1;
    const pct = 14 + Math.round((loadedSteps / totalSteps) * 66); // 14% -> 80%
    onProgress(pct, label);
    return res;
  });

  onProgress(14, '正在加载三维模型与烘焙光照贴图…');
  const [hdrTex, shellGltf, modsGltf, manifest, catalog, aoMod, lmFloor, lmWalls, lmCurt, lmCarc, lmProps] = await Promise.all([
    track(loadHdrAsync(urls.hdr), '环境光 HDRI 加载完成'),
    track(loadGltfAsync(urls.shell), '实验室建筑空间与仪器柜加载完成'),
    track(loadGltfAsync(urls.mods), '8 组高精度实验台与通风系统加载完成'),
    track(fetch(urls.manifest).then((r) => r.json()), '空间布局清单解析完成'),
    track(fetch(urls.catalog).then((r) => r.json()), '设备展示目录加载完成'),
    track(loadTexAsync(urls.aoMod, false, 1), '实验台环境光遮蔽贴图就绪'),
    track(loadTexAsync(urls.lmFloor, true, 1), '地面全局光照贴图就绪'),
    track(loadTexAsync(urls.lmWalls, true, 1), '墙体与吊顶光照贴图就绪'),
    track(loadTexAsync(urls.lmCurt, true, 1), '窗帘柔和采光贴图就绪'),
    track(loadTexAsync(urls.lmCarc, true, 1), '仪器柜光照贴图就绪'),
    track(loadTexAsync(urls.lmProps, true, 1), '教具细节光照贴图就绪'),
  ]);
  onProgress(84, '正在构建实例化实验台与实时桌面反射…');

  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  const envTex = pmrem.fromEquirectangular(hdrTex).texture;
  hdrTex.dispose();

  const group = new THREE.Group();
  const roomRoot = shellGltf.scene;
  const cabBoroMat = createBorosilicateGlassMaterial(true);
  const cabDoorShader = createCabinetDoorGlassMaterial();
  const hoodShader = createFumexPolycarbonateHoodMaterial();
  const deskGlassShader = createBorosilicateGlassMaterial(false);

  const lightmaps = { floor: lmFloor, walls: lmWalls, curtains: lmCurt, cabCarcass: lmCarc, cabProps: lmProps };
  let shellTris = 0, shellVerts = 0;
  const pickableTargets = [];

  roomRoot.traverse((node) => {
    if (!node.isMesh) return;
    const nn = node.name || '';
    const g = node.geometry;
    shellTris += g.index ? g.index.count / 3 : g.attributes.position.count / 3;
    shellVerts += g.attributes.position ? g.attributes.position.count : 0;

    const hasUv1 = Boolean(g?.attributes?.uv1);
    let lmTex = null, lmInt = 2.15;
    if (nn.includes('Room_Floor_LM'))           { lmTex = lightmaps.floor;      lmInt = 2.15; node.layers.set(LAYER_MAIN_ONLY); }
    else if (nn.includes('Room_WallsCeil_LM'))  { lmTex = lightmaps.walls;      lmInt = 2.10; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_Curtains_LM'))   { lmTex = lightmaps.curtains;   lmInt = 2.30; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_CabCarcass_LM')) { lmTex = lightmaps.cabCarcass; lmInt = 3.55; node.layers.set(LAYER_COMMON); }
    else if (nn.includes('Room_CabProps_LM'))   { lmTex = lightmaps.cabProps;   lmInt = 2.28; node.layers.set(LAYER_MAIN_ONLY); }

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
      if (mn.includes('led_panel')) { m.color.setRGB(1.0, 0.985, 0.95); m.emissive.setRGB(1.0, 0.98, 0.94); m.emissiveIntensity = 8.6; }
      else if (mn.includes('campusvista')) { m.color.setRGB(0.0, 0.0, 0.0); m.emissiveIntensity = 3.35; }
      else if (mn.includes('seewo_lessonscreen')) { m.emissiveIntensity = 0.65; m.roughness = 0.24; m.envMapIntensity = 0.14; }
      else if (mn.includes('seewo_ag_glass')) { m.transparent = true; m.opacity = 0.16; m.roughness = 0.038; m.clearcoat = 1.0; m.clearcoatRoughness = 0.022; m.depthWrite = false; m.envMapIntensity = 2.60; }
      else if (mn.includes('windowclearglass')) { m.transparent = true; m.opacity = 0.05; m.depthWrite = false; m.envMapIntensity = 1.15; }
      else if (mn.includes('r2_cabglassdoor')) { if (Array.isArray(node.material)) node.material[idx] = cabDoorShader; else node.material = cabDoorShader; return; }
      else if (mn.includes('r2_cabglassedgeslim')) { m.transparent = true; m.opacity = 0.70; m.roughness = 0.045; m.clearcoat = 1.0; m.depthWrite = false; m.envMapIntensity = 1.45; }
      else if (mn.includes('r2_labglasswareboro')) { if (Array.isArray(node.material)) node.material[idx] = cabBoroMat; else node.material = cabBoroMat; return; }
      else if (mn.includes('r2_glassgradmark')) { m.color.setRGB(0.96, 0.98, 1.0); m.emissive.setRGB(0.85, 0.88, 0.90); m.emissiveIntensity = 0.38; m.envMapIntensity = 0.04; }
      else if (mn.includes('r2_doorvisionglass')) { m.transparent = true; m.opacity = 0.20; m.roughness = 0.022; m.clearcoat = 1.0; m.clearcoatRoughness = 0.015; m.depthWrite = false; m.envMapIntensity = 2.80; }
      else if (mn.includes('r2_curtaindrape')) { if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; } m.roughness = 0.95; if (m.emissive) m.emissive.setRGB(0, 0, 0); m.emissiveIntensity = 0.0; m.envMapIntensity = 0.0; }
      else if (mn.includes('r2_corridorwall') || mn.includes('r2_corridorfloor') || mn.includes('r2_corridordado')) { if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; } m.emissiveIntensity = mn.includes('wall') ? 0.34 : (mn.includes('dado') ? 0.20 : 0.14); m.envMapIntensity = 0.02; }
      else {
        if (lmTex && hasUv1) { m.lightMap = lmTex; m.lightMapIntensity = lmInt; }
        if (mn.includes('floortile')) { m.color.setRGB(0.84, 0.78, 0.69); m.clearcoat = 0.24; m.clearcoatRoughness = 0.22; m.envMapIntensity = 0.14; }
        else if (mn.includes('room_wall') || mn.includes('room_ceiling') || mn.includes('wainscot')) { m.envMapIntensity = 0.01; }
        else if (mn.includes('cab_carcasslight') || mn.includes('cab_lowerdoor') || mn.includes('podium_cabinetlight')) { m.roughness = 0.38; m.envMapIntensity = 0.02; }
        else if (mn.includes('r2_doorcasing') || mn.includes('r2_doorleaf')) { m.envMapIntensity = 0.07; }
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

    if (nn.includes('Room_Seewo_AGGlass')) node.userData = { productId: 'prod_seewo_interactive_panel', sellable: true, category: 'interactive_display' };
    else if (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_Cab_DoorGlass') || nn.includes('Room_Cab_GlassEdge')) node.userData = { productId: 'prod_lab_instrument_cabinet', sellable: true, category: 'lab_storage_cabinet' };
    else if (nn.includes('Room_CabProps_LM')) node.userData = { productId: null, sellable: false, category: 'room_architecture' };
    else if (nn.includes('Room_Cab_Glassware')) node.userData = { productId: null, sellable: false, category: 'tabletop_teaching_props' };
    else if (nn.includes('Room_Floor_LM')) node.userData = { productId: null, sellable: false, category: 'floor_walkable' };
    else node.userData = { productId: null, sellable: false, category: 'room_architecture' };
    pickableTargets.push(node);
  });
  group.add(roomRoot);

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
      if (nm.startsWith('Mod_' + key + '__')) { modBuckets[key].push(n); break; }
    }
  });

  const chromeMats = [];
  const stoolInstMeshes = [];
  const lodPairs = [];
  const staticRecords = [];

  function buildModuleUserData(moduleKey, srcName) {
    if (moduleKey === 'GlassPlanar' || moduleKey === 'IslandLower' || moduleKey === 'IslandUpper') {
      return { productId: 'prod_student_lab_bench', sellable: true, category: 'student_lab_bench', moduleKey, srcName, instanceIslandIndices: [] };
    }
    if (moduleKey === 'LabStool') return { productId: null, sellable: false, category: 'lab_stool', moduleKey, srcName, instanceIslandIndices: [] };
    if (moduleKey.startsWith('Arm_')) return { productId: null, sellable: false, category: 'fumex_exhaust_arm', moduleKey, srcName, instanceIslandIndices: [] };
    return { productId: null, sellable: false, category: 'tabletop_teaching_props', moduleKey, srcName, instanceIslandIndices: [] };
  }

  function makeInst(srcMesh, maxCount, { layer, castShadow = false, isGlassPlanar = false, renderOrder = 0, moduleKey = '' }) {
    const hasUv1 = Boolean(srcMesh.geometry?.attributes?.uv1);
    const mat = isGlassPlanar ? planarGlassMaterial : calibrateModuleMaterial(srcMesh.material.clone(), aoMod, hoodShader, deskGlassShader, chromeMats, hasUv1);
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
      const r0 = makeInst(m0, entries.length, { layer: LAYER_MAIN_ONLY, castShadow: castShadow && !isHood, renderOrder: isHood ? 4 : 0, moduleKey: key0 });
      const r1 = makeInst(m1, entries.length, { layer: LAYER_MAIN_ONLY, castShadow: false, renderOrder: isHood ? 4 : 0, moduleKey: key0 });
      if (isStool) stoolInstMeshes.push(r0.im, r1.im);
      lodPairs.push({ lod0: r0.im, lod1: r1.im, entries, useColor: !isHood && !r0.isShader, tri0: r0.tri, vert0: r0.vert, tri1: r1.tri, vert1: r1.vert });

      if (isUpperRefl) {
        const rr = makeInst(m1, entries.length, { layer: LAYER_REFL_LOD1, castShadow: false, renderOrder: isHood ? 4 : 0, moduleKey: key0 });
        entries.forEach((e, i) => {
          rr.im.setMatrixAt(i, e.mat);
          if (!isHood && !rr.isShader) rr.im.setColorAt(i, e.color);
        });
        rr.im.instanceMatrix.needsUpdate = true;
        if (rr.im.instanceColor) rr.im.instanceColor.needsUpdate = true;
        staticRecords.push({ mesh: rr.im, entries, triPerInst: 0, vertPerInst: 0 });
      }
    });
  }

  const islandEntries = manifest.islands.map((isl) => {
    _dummy.position.set(isl.tx, isl.ty, isl.tz);
    _dummy.rotation.set(0, 0, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
    return { islandIdx: isl.index, pos: new THREE.Vector3(isl.tx, 1.0, isl.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(isl.tx, isl.tz) };
  });
  pairLodGroup('IslandUpper', 'IslandUpper_LOD1', islandEntries, { isUpperRefl: true, castShadow: true });
  pairLodGroup('IslandLower', 'IslandLower_LOD1', islandEntries, { isUpperRefl: false, castShadow: true });

  if (modBuckets.GlassPlanar[0]) {
    const gp = makeInst(modBuckets.GlassPlanar[0], islandEntries.length, { layer: LAYER_MAIN_ONLY, castShadow: false, isGlassPlanar: true, renderOrder: 2, moduleKey: 'GlassPlanar' });
    islandEntries.forEach((e, i) => { gp.im.setMatrixAt(i, e.mat); gp.im.userData.instanceIslandIndices[i] = e.islandIdx; });
    gp.im.instanceMatrix.needsUpdate = true;
    planarGlassInst = gp.im;
    staticRecords.push({ mesh: gp.im, entries: islandEntries, triPerInst: gp.tri, vertPerInst: gp.vert });
  }

  const stoolEntries = [];
  for (const isl of manifest.islands) {
    for (const st of isl.stools) {
      _dummy.position.set(st.tx, st.ty, st.tz);
      _dummy.rotation.set(0, st.try_rad, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
      stoolEntries.push({ islandIdx: isl.index, pos: new THREE.Vector3(st.tx, 0.4, st.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(st.tx, st.tz) });
    }
  }
  pairLodGroup('LabStool', 'LabStool_LOD1', stoolEntries, { isUpperRefl: false, castShadow: true, isStool: true });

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

  const propBuckets = { retort: [], tripod: [], glass: [] };
  for (const isl of manifest.islands) {
    for (const pr of isl.props) {
      _dummy.position.set(pr.tx, pr.ty, pr.tz);
      _dummy.rotation.set(0, pr.try_rad, 0); _dummy.scale.set(1, 1, 1); _dummy.updateMatrix();
      propBuckets[pr.type].push({ islandIdx: isl.index, pos: new THREE.Vector3(pr.tx, 0.9, pr.tz), mat: _dummy.matrix.clone(), color: makeDaylightTint(pr.tx, pr.tz) });
    }
  }
  for (const [bkey, plist, isGl] of [['Prop_Retort', propBuckets.retort, false], ['Prop_Tripod', propBuckets.tripod, false], ['Prop_GlassSet', propBuckets.glass, true]]) {
    modBuckets[bkey].forEach((m) => {
      const r = makeInst(m, plist.length, { layer: LAYER_COMMON, castShadow: !isGl, renderOrder: isGl ? 3 : 0, moduleKey: bkey });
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

  const contactAO = buildInstancedContactAO(manifest);
  group.add(contactAO.roundInst);
  group.add(contactAO.rectInst);

  scene.add(group);
  scene.environment = envTex;
  scene.environmentIntensity = 0.44;

  let lastLodCamPos = new THREE.Vector3(999, 999, 999);
  let lastCounts = { tris: Math.round(shellTris), verts: Math.round(shellVerts) };

  function updateDynamicLOD(force = false) {
    if (!force && camera.position.distanceToSquared(lastLodCamPos) < 0.25) return;
    lastLodCamPos.copy(camera.position);
    let dynTris = 0, dynVerts = 0;
    const thrSq = LOD_DIST_M * LOD_DIST_M;
    for (const p of lodPairs) {
      let c0 = 0, c1 = 0;
      const idx0 = p.lod0.userData.instanceIslandIndices;
      const idx1 = p.lod1.userData.instanceIslandIndices;
      idx0.length = 0; idx1.length = 0;
      for (let i = 0; i < p.entries.length; i++) {
        const e = p.entries[i];
        if (e.pos.distanceToSquared(camera.position) < thrSq) {
          p.lod0.setMatrixAt(c0, e.mat);
          if (p.useColor) p.lod0.setColorAt(c0, e.color);
          idx0[c0] = e.islandIdx; c0++;
        } else {
          p.lod1.setMatrixAt(c1, e.mat);
          if (p.useColor) p.lod1.setColorAt(c1, e.color);
          idx1[c1] = e.islandIdx; c1++;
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
      dynTris += rec.entries.length * rec.triPerInst;
      dynVerts += rec.entries.length * rec.vertPerInst;
    }
    lastCounts = { tris: Math.round(shellTris) + dynTris, verts: Math.round(shellVerts) + dynVerts };
  }

  updateDynamicLOD(true);
  renderer.shadowMap.needsUpdate = true;
  onProgress(90, '正在校准玻璃器皿与金属反射探针…');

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

  function handleResize() {
    const w = hostEl.clientWidth || window.innerWidth;
    const h = hostEl.clientHeight || window.innerHeight;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
    reflectRT.dispose();
    reflectRT = createReflectRT();
    planarGlassMaterial.uniforms.tReflect.value = reflectRT.texture;
    planarGlassMaterial.uniforms.uResolution.value.set(reflectRT.width, reflectRT.height);
  }

  const islandLowerGeos = modBuckets.IslandLower.map((m) => m.geometry);
  const stoolGeos = modBuckets.LabStool.map((m) => m.geometry);

  return {
    scene, camera, renderer, manifest, catalog, pickableTargets,
    roomRoot, islandLowerGeos, stoolGeos,
    updateDynamicLOD, updatePlanarReflection, handleResize,
    getCounts: () => lastCounts,
    getReflCalls: () => lastReflCalls,
    getTotalBytes: () => totalBytes,
    getGpuName: () => unmaskedRenderer,
  };
}
