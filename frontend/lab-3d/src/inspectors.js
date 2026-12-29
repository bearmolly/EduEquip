/**
 * Inspectors for EduEquip 3D ChemLab:
 *  1. Whiteboard Reading Mode (Seewo Interactive Whiteboard: prev/next local Chinese slides, zoom, sync 3D screen texture, back/Esc)
 *  2. Instrument Independent 3D Close-Up Viewer (lazy-loads high-detail GLBs: Test Tube Rack / Beaker / Conical Flask / Retort Stand)
 *  3. Equipment Detail & Sales Consultation Modal (preserves s0 visibility & CMS rules)
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function resolveEffectiveProduct(equipmentMap, productId) {
  const base = equipmentMap.products[productId];
  if (!base) return null;
  const merged = { ...base };

  // Respect prototype CMS overrides from localStorage if present (without breaking independent board display name!)
  try {
    const raw = localStorage.getItem(equipmentMap.scheme.cmsStorageKey);
    if (raw) {
      const cms = JSON.parse(raw);
      const cmsProd = cms?.products?.find?.((p) => p.id === productId);
      if (cmsProd) {
        merged.standalone = Boolean(cmsProd.standalone);
        merged.published = Boolean(cmsProd.published);
        if (!merged.independentDisplayConfig) {
          merged.name = cmsProd.name || merged.name;
          merged.displayName = cmsProd.name || merged.displayName;
          merged.brand = cmsProd.brand || merged.brand;
          merged.desc = cmsProd.desc || merged.desc;
          merged.showModel = Boolean(cmsProd.showModel);
          merged.showSupplier = Boolean(cmsProd.showSupplier);
          merged.model = cmsProd.model || merged.model;
          merged.supplier = cmsProd.supplier || merged.supplier;
        }
      }
    }
  } catch {
    // ignore storage errors
  }

  // Strictly enforce visibility rule from prototype & SPEC.md:
  // Standalone + published => "方案设备"; otherwise => "仅作方案配套"
  merged.isStandalonePublic = Boolean(merged.standalone && merged.published);
  // Board uses independent display config: NEVER show old prototype model MY-A5 as Seewo model!
  if (merged.independentDisplayConfig) {
    merged.showModel = false;
    merged.showSupplier = false;
  }
  return merged;
}

export function resolveEffectivePhone(equipmentMap) {
  try {
    const raw = localStorage.getItem(equipmentMap.scheme.cmsStorageKey);
    if (raw) {
      const cms = JSON.parse(raw);
      if (cms?.phone) return cms.phone;
    }
  } catch {
    // ignore
  }
  return equipmentMap.scheme.defaultPhone;
}

/**
 * Enhance glass & liquid PBR materials on any loaded GLB so glass NEVER turns black or z-fights.
 */
export function tuneGlassAndMaterials(root) {
  root.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const mat of mats) {
      const mname = (mat.name || '') + ' ' + (obj.name || '');
      if (/Mat_GlassBoro|Mat_HoodClearPC/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = /Hood/i.test(mname) ? 0.30 : 0.28;
        mat.roughness = 0.08;
        mat.metalness = 0.05;
        mat.depthWrite = false;
        mat.side = THREE.FrontSide;
        if ('clearcoat' in mat) {
          mat.clearcoat = 1.0;
          mat.clearcoatRoughness = 0.06;
        }
        obj.renderOrder = 22;
        obj.castShadow = false;
        obj.receiveShadow = false;
      } else if (/Mat_Liq/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = /Clear/i.test(mname) ? 0.45 : 0.74;
        mat.roughness = 0.10;
        mat.metalness = 0.02;
        mat.depthWrite = false;
        obj.renderOrder = 14;
        obj.castShadow = false;
      } else if (/Mat_BeakerScale/i.test(mname)) {
        mat.transparent = true;
        mat.depthWrite = false;
        mat.alphaTest = 0.04;
        mat.side = THREE.BackSide;
        if (mat.map) {
          mat.map.wrapS = THREE.RepeatWrapping;
          mat.map.repeat.x = -1;
          mat.map.offset.x = 1;
          mat.map.needsUpdate = true;
        }
        obj.renderOrder = 26;
        obj.castShadow = false;
      } else if (/Mat_WindowGlass/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = 0.14;
        mat.roughness = 0.08;
        mat.depthWrite = false;
        obj.renderOrder = 18;
        obj.castShadow = false;
      } else if (/Mat_CurtainSheer/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = 0.36;
        mat.depthWrite = false;
        mat.side = THREE.DoubleSide;
        obj.renderOrder = 16;
        obj.castShadow = false;
      } else if (/Mat_CurtainBlue/i.test(mname)) {
        mat.side = THREE.DoubleSide;
      } else if (/Mat_BackSlogan/i.test(mname)) {
        mat.transparent = true;
        mat.depthWrite = false;
        mat.alphaTest = 0.05;
      }
    }
  });
}

export class InstrumentCloseupViewer {
  constructor(canvasEl, onStatus) {
    this.canvas = canvasEl;
    this.onStatus = onStatus;
    this.loader = new GLTFLoader();
    this.cache = new Map();
    this.loadedBytes = 0;

    this.renderer = new THREE.WebGLRenderer({ canvas: canvasEl, antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.92;

    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environment = this.envTex;
    this.scene.environmentIntensity = 0.65;
    pmrem.dispose();

    this.camera = new THREE.PerspectiveCamera(36, 1, 0.01, 20);
    this.camera.position.set(0.32, 0.24, 0.42);

    this.controls = new OrbitControls(this.camera, canvasEl);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 0.14;
    this.controls.maxDistance = 1.4;
    this.controls.enablePan = false;

    const key = new THREE.DirectionalLight(0xfffaf0, 1.45);
    key.position.set(1.5, 2.4, 2.0);
    this.scene.add(key);
    const fill = new THREE.DirectionalLight(0xc8e2ff, 0.72);
    fill.position.set(-1.6, 1.2, -1.2);
    this.scene.add(fill);
    this.scene.add(new THREE.HemisphereLight(0xeef5ff, 0x3b4d63, 0.65));

    // Sleek dark studio turntable pedestal so transparent glass, white graduations & liquids pop!
    const baseGeo = new THREE.CylinderGeometry(0.24, 0.25, 0.012, 48);
    const baseMat = new THREE.MeshStandardMaterial({ color: 0x384b61, roughness: 0.62, metalness: 0.12 });
    this.pedestal = new THREE.Mesh(baseGeo, baseMat);
    this.pedestal.position.y = -0.006;
    this.scene.add(this.pedestal);

    this.modelGroup = new THREE.Group();
    this.scene.add(this.modelGroup);

    this.running = false;
    this._raf = 0;
    this.defaultCamPos = new THREE.Vector3(0.32, 0.24, 0.42);
    this.defaultTarget = new THREE.Vector3(0, 0.08, 0);
  }

  resize() {
    const w = this.canvas.clientWidth || 480;
    const h = this.canvas.clientHeight || 360;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  async showModel(glbUrl) {
    this.onStatus?.('loading');
    this.modelGroup.clear();

    let model;
    if (this.cache.has(glbUrl)) {
      model = this.cache.get(glbUrl).clone(true);
    } else {
      const resp = await fetch(glbUrl);
      const buf = await resp.arrayBuffer();
      this.loadedBytes += buf.byteLength;
      const gltf = await new Promise((resolve, reject) => {
        this.loader.parse(buf, '', resolve, reject);
      });
      tuneGlassAndMaterials(gltf.scene);
      this.cache.set(glbUrl, gltf.scene);
      model = gltf.scene.clone(true);
    }

    // Center X/Z and place bottom neatly on pedestal Y = 0; orient beaker graduations toward camera!
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    model.position.set(-center.x, -box.min.y, -center.z);
    if (/beaker/i.test(glbUrl)) {
      model.rotation.y = -Math.PI * 0.45;
    }
    this.modelGroup.add(model);

    const maxDim = Math.max(size.x, size.y, size.z, 0.12);
    this.pedestal.scale.setScalar(Math.max(0.75, maxDim * 2.8));
    this.defaultTarget.set(0, size.y * 0.48, 0);
    const dist = maxDim * 2.15;
    this.defaultCamPos.set(dist * 0.68, size.y * 0.65 + dist * 0.36, dist * 0.88);
    this.resetView();
    this.onStatus?.('ready');
    this.start();
  }

  resetView() {
    this.camera.position.copy(this.defaultCamPos);
    this.controls.target.copy(this.defaultTarget);
    this.controls.update();
  }

  zoom(factor) {
    const dir = this.camera.position.clone().sub(this.controls.target);
    const len = THREE.MathUtils.clamp(dir.length() * factor, this.controls.minDistance, this.controls.maxDistance);
    dir.setLength(len);
    this.camera.position.copy(this.controls.target).add(dir);
    this.controls.update();
  }

  start() {
    if (this.running) return;
    this.running = true;
    this.resize();
    const tick = () => {
      if (!this.running) return;
      this._raf = requestAnimationFrame(tick);
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
    };
    tick();
  }

  stop() {
    this.running = false;
    cancelAnimationFrame(this._raf);
  }
}
