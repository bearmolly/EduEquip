/**
 * EduEquip Smart Chemistry Lab — Standalone Interactive Three.js 3D Walkthrough
 * 100% local assets (local Three.js ESM, Blender-exported GLBs & textures, zero CDN).
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

import { isPointWalkable, EYE_HEIGHT } from './navigation.js';
import { LabController } from './controls.js';
import { LabPicker } from './picking.js';
import {
  resolveEffectiveProduct,
  resolveEffectivePhone,
  tuneGlassAndMaterials,
  InstrumentCloseupViewer,
} from './inspectors.js';
import { makeDraggable } from './draggable.js';

const params = new URLSearchParams(location.search);
const IS_EMBED = params.get('embed') === '1';
const FORCE_FALLBACK = params.get('fallback') === '1';
const IS_MOBILE = window.matchMedia('(pointer: coarse)').matches || window.innerWidth <= 768;

const $ = (id) => document.getElementById(id);

const ui = {
  stage: $('stage'),
  canvas: $('labCanvas'),
  loading: $('loadingOverlay'),
  loadingText: $('loadingText'),
  fallbackBox: $('fallbackOverlay'),
  hoverTip: $('hoverTip'),
  hotspotsLayer: $('hotspotsLayer'),
  viewBtns: () => Array.from(document.querySelectorAll('[data-view]')),
  btnZoomIn: $('btnZoomIn'),
  btnZoomOut: $('btnZoomOut'),
  btnReset: $('btnReset'),
  btnHotspots: $('btnHotspots'),
  btnFullscreen: $('btnFullscreen'),
  btnFallbackPano: $('btnFallbackPano'),
  joystickWrap: $('joystickWrap'),
  joystickKnob: $('joystickKnob'),
  // Whiteboard modal
  boardModal: $('boardModal'),
  boardCard: $('boardCard'),
  boardDragHandle: $('boardDragHandle'),
  boardImg: $('boardSlideImg'),
  boardTitle: $('boardSlideTitle'),
  boardCounter: $('boardSlideCounter'),
  boardPrev: $('boardPrev'),
  boardNext: $('boardNext'),
  boardZoomIn: $('boardZoomIn'),
  boardZoomOut: $('boardZoomOut'),
  boardZoomReset: $('boardZoomReset'),
  boardInfoBtn: $('boardInfoBtn'),
  boardClose: $('boardClose'),
  // Instrument closeup modal
  kitModal: $('kitModal'),
  kitCard: $('kitCard'),
  kitDragHandle: $('kitDragHandle'),
  kitCanvas: $('kitCanvas'),
  kitTabs: $('kitTabs'),
  kitTitle: $('kitTitle'),
  kitSubtitle: $('kitSubtitle'),
  kitUse: $('kitUse'),
  kitStructure: $('kitStructure'),
  kitMeta: $('kitMeta'),
  kitLoading: $('kitLoading'),
  kitZoomIn: $('kitZoomIn'),
  kitZoomOut: $('kitZoomOut'),
  kitReset: $('kitReset'),
  kitConsult: $('kitConsult'),
  kitClose: $('kitClose'),
  // Equipment detail floating card
  detailModal: $('detailModal'),
  detailCard: $('detailCard'),
  detailDragHandle: $('detailDragHandle'),
  detailBadge: $('detailBadge'),
  detailTitle: $('detailTitle'),
  detailInstance: $('detailInstance'),
  detailDesc: $('detailDesc'),
  detailStructure: $('detailStructure'),
  detailMeta: $('detailMeta'),
  detailConsult: $('detailConsult'),
  detailClose: $('detailClose'),
  // Sales modal
  salesModal: $('salesModal'),
  salesTopic: $('salesTopic'),
  salesPhone: $('salesPhone'),
  salesNote: $('salesNote'),
  salesDial: $('salesDial'),
  salesCopy: $('salesCopy'),
  salesClose: $('salesClose'),
};

if (IS_EMBED && ui.btnFallbackPano) {
  ui.btnFallbackPano.hidden = false;
}

function triggerFallback(reason = 'WebGL 或三维资源暂不可用') {
  if (IS_EMBED && window.parent && window.parent !== window) {
    window.parent.postMessage({ type: 'eduequip-lab3d-fallback', reason }, '*');
  }
  ui.loading.hidden = true;
  ui.fallbackBox.hidden = false;
  $('fallbackReason').textContent = reason;
}

function checkWebGL() {
  try {
    const c = document.createElement('canvas');
    return !!(c.getContext('webgl2') || c.getContext('webgl'));
  } catch {
    return false;
  }
}

async function init() {
  if (FORCE_FALLBACK || !checkWebGL()) {
    triggerFallback('当前环境未启用 WebGL 或已选择兼容模式，已切换为兼容展示。');
    return;
  }

  let equipmentMap;
  try {
    const mapResp = await fetch('./data/equipment-map.json');
    if (!mapResp.ok) throw new Error('equipment-map.json 加载失败');
    equipmentMap = await mapResp.json();
  } catch (err) {
    triggerFallback('设备配置加载失败：' + err.message);
    return;
  }

  // Renderer with mobile-adaptive quality
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: ui.canvas,
      antialias: !IS_MOBILE,
      powerPreference: 'high-performance',
    });
  } catch {
    triggerFallback('三维渲染上下文创建失败');
    return;
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, IS_MOBILE ? 1.5 : 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.88;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  ui.canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    triggerFallback('WebGL 上下文丢失，已回退至全景模式');
  });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xe6eff8);

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.42;
  pmrem.dispose();

  const camera = new THREE.PerspectiveCamera(54, 16 / 9, 0.05, 60);

  // Balanced Ref 2 architectural lighting: crisp sunlight direction from Right (+X) windows + layered soft white shading (zero overexposure!)
  const hemi = new THREE.HemisphereLight(0xf3f7fc, 0xc9cdd4, 0.62);
  scene.add(hemi);

  // Natural sunlight entering cleanly from the Right (+X) campus windows
  const sun = new THREE.DirectionalLight(0xfff3df, 1.48);
  sun.position.set(8.5, 5.8, 1.8);
  sun.target.position.set(-0.8, 0.6, -0.4);
  sun.castShadow = true;
  const shadowRes = IS_MOBILE ? 1024 : 2048;
  sun.shadow.mapSize.set(shadowRes, shadowRes);
  sun.shadow.camera.near = 1.0;
  sun.shadow.camera.far = 22.0;
  sun.shadow.camera.left = -8.0;
  sun.shadow.camera.right = 8.0;
  sun.shadow.camera.top = 7.0;
  sun.shadow.camera.bottom = -7.0;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.020;
  scene.add(sun);
  scene.add(sun.target);

  // Soft opposite-window daylight fill (-X)
  const fillLeft = new THREE.DirectionalLight(0xe5f0ff, 0.28);
  fillLeft.position.set(-7.5, 4.0, -1.0);
  scene.add(fillLeft);

  // Subtle upward warm floor bounce so micro-perforated acoustic ceiling reads crisp architectural white
  const bounceUp = new THREE.DirectionalLight(0xf2efe8, 0.30);
  bounceUp.position.set(0.0, -4.5, 0.5);
  scene.add(bounceUp);

  // Soft architectural contact-shadow AO planes under furniture so tables, desk & cabinets sit firmly grounded on tiles
  function addContactShadows() {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    const g = ctx.createRadialGradient(64, 64, 14, 64, 64, 62);
    g.addColorStop(0, 'rgba(18, 28, 44, 0.30)');
    g.addColorStop(0.65, 'rgba(18, 28, 44, 0.14)');
    g.addColorStop(1, 'rgba(18, 28, 44, 0.0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 128, 128);
    const tex = new THREE.CanvasTexture(c);
    const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false });
    const planeGeo = new THREE.PlaneGeometry(1, 1);

    const footprints = [
      // 6 Student Lab Stations (X, Z_three, W, D)
      [-2.10, -2.20, 2.85, 1.35],
      [ 2.10, -2.20, 2.85, 1.35],
      [-2.10, -0.10, 2.85, 1.35],
      [ 2.10, -0.10, 2.85, 1.35],
      [-2.10,  2.00, 2.85, 1.35],
      [ 2.10,  2.00, 2.85, 1.35],
      // Teacher Demo Desk
      [ 0.00, -4.65, 2.95, 1.25],
      // Back Wall Cabinets strip
      [ 0.00,  5.18, 6.65, 0.85],
    ];
    for (const [fx, fz, fw, fd] of footprints) {
      const m = new THREE.Mesh(planeGeo, mat);
      m.rotation.x = -Math.PI / 2;
      m.position.set(fx, 0.004, fz);
      m.scale.set(fw, fd, 1);
      m.renderOrder = 2;
      scene.add(m);
    }
  }
  addContactShadows();

  // Subtle floor walk-target feedback ring
  const walkMarker = new THREE.Mesh(
    new THREE.RingGeometry(0.11, 0.16, 32),
    new THREE.MeshBasicMaterial({ color: 0x2b74cf, transparent: true, opacity: 0.0, side: THREE.DoubleSide, depthWrite: false })
  );
  walkMarker.rotation.x = -Math.PI / 2;
  walkMarker.position.y = 0.014;
  scene.add(walkMarker);
  let walkMarkerTimer = 0;

  // Load main ChemLab GLB asset
  let loadedMainBytes = 0;
  let gltf;
  try {
    ui.loadingText.textContent = '正在加载三维智慧化学实验室…';
    const resp = await fetch('./models/chem_lab.glb');
    if (!resp.ok) throw new Error('HTTP ' + resp.status);
    const buf = await resp.arrayBuffer();
    loadedMainBytes = buf.byteLength;
    const loader = new GLTFLoader();
    gltf = await new Promise((resolve, reject) => loader.parse(buf, './models/', resolve, reject));
  } catch (err) {
    triggerFallback('三维场景资源加载失败：' + err.message);
    return;
  }

  const labRoot = gltf.scene;
  tuneGlassAndMaterials(labRoot);

  let floorMesh = null;
  let boardScreenMesh = null;
  let deskConsoleMesh = null;

  labRoot.traverse((obj) => {
    if (!obj.isMesh) return;
    if (obj.name === 'Arch_Floor') {
      floorMesh = obj;
      obj.receiveShadow = true;
      obj.castShadow = false;
      if (obj.material) {
        obj.material.roughness = 0.58;
        obj.material.metalness = 0.02;
      }
    } else if (/^board_01_Screen/i.test(obj.name)) {
      boardScreenMesh = obj;
      obj.castShadow = false;
      obj.receiveShadow = false;
    } else if (/^desk_01_ConsoleScreen/i.test(obj.name)) {
      deskConsoleMesh = obj;
    } else if (/Arch_CeilingMain|Arch_Light|Arch_CampusBackdrop|Arch_Wall/i.test(obj.name)) {
      obj.castShadow = false;
      obj.receiveShadow = /Arch_Wall/i.test(obj.name);
      if (/Arch_CeilingMain/i.test(obj.name) && obj.material) {
        obj.material.color.setRGB(0.96, 0.97, 0.99);
        obj.material.roughness = 0.76;
        obj.material.emissive.setRGB(0.16, 0.17, 0.19);
      }
    } else if (!obj.material?.transparent) {
      obj.castShadow = true;
      obj.receiveShadow = true;
    }
  });

  scene.add(labRoot);

  // Picker & subtle hover outline
  const picker = new LabPicker(camera, labRoot, floorMesh, equipmentMap);
  scene.add(picker.highlightBox);

  // App state
  let activeViewId = 'overview';
  let hotspotsVisible = true;
  let savedCameraSnap = null;
  let savedHotspotsState = true;
  let detailOpenedPose = null;
  let activeModal = null; // 'board' | 'kit' | 'detail' | 'sales' | null
  let currentSlideIdx = 0;
  let boardZoom = 1.0;
  let currentInstanceId = null;
  let currentSubInstId = 'rack';

  const isBlockingModal = () => activeModal === 'board' || activeModal === 'kit' || activeModal === 'sales';

  // Draggable managers for Equipment Floating Card, Kit Closeup Modal, and Whiteboard Modal
  const clearHoverOnDrag = () => {
    ui.hoverTip.hidden = true;
    picker.setHover(null);
  };
  const detailDrag = makeDraggable(ui.detailCard, ui.detailDragHandle, {
    margin: 12,
    onDragStart: clearHoverOnDrag,
    getDefaultPos(cardEl) {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const w = cardEl.offsetWidth || Math.min(348, vw - 24);
      const h = cardEl.offsetHeight || 360;
      if (vw <= 768) {
        // Mobile: light bottom floating card leaving upper 3D view clear
        return {
          left: Math.round((vw - w) / 2),
          top: Math.max(54, vh - h - 66),
        };
      }
      // Desktop: right side below top-right toolbar so center-left 3D equipment shines clearly
      return {
        left: vw - w - 18,
        top: 64,
      };
    },
  });
  const kitDrag = makeDraggable(ui.kitCard, ui.kitDragHandle, { margin: 12, onDragStart: clearHoverOnDrag });
  const boardDrag = makeDraggable(ui.boardCard, ui.boardDragHandle, { margin: 12, onDragStart: clearHoverOnDrag });

  // Preload slide textures for syncing live 3D Seewo whiteboard screen when flipping pages!
  const texLoader = new THREE.TextureLoader();
  const slideTextures = equipmentMap.products.board.slides.map((s) => {
    const tex = texLoader.load(s.src);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.flipY = false; // glTF UV convention
    tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    return tex;
  });

  function syncBoardSlide(idx) {
    const slides = equipmentMap.products.board.slides;
    currentSlideIdx = (idx + slides.length) % slides.length;
    const slide = slides[currentSlideIdx];
    ui.boardImg.src = slide.src;
    ui.boardTitle.textContent = slide.title;
    ui.boardCounter.textContent = `${currentSlideIdx + 1} / ${slides.length}`;
    // Update the actual 3D whiteboard screen & teacher console screen!
    const t = slideTextures[currentSlideIdx];
    if (boardScreenMesh?.material) {
      boardScreenMesh.material.map = t;
      boardScreenMesh.material.emissiveMap = t;
      boardScreenMesh.material.needsUpdate = true;
    }
    if (deskConsoleMesh?.material) {
      deskConsoleMesh.material.map = t;
      deskConsoleMesh.material.emissiveMap = t;
      deskConsoleMesh.material.needsUpdate = true;
    }
  }

  // Lazy-created independent 3D closeup viewer for Glassware Kit instruments
  let closeupViewer = null;
  function ensureCloseupViewer() {
    if (!closeupViewer) {
      closeupViewer = new InstrumentCloseupViewer(ui.kitCanvas, (st) => {
        ui.kitLoading.hidden = st !== 'loading';
      });
    }
    return closeupViewer;
  }

  // Camera state save & seamless restore
  function capturePreInspectState() {
    if (!savedCameraSnap) {
      savedCameraSnap = controller.getStateSnapshot();
      savedHotspotsState = hotspotsVisible;
    }
  }

  function hasUserExploredSinceDetailOpen() {
    if (!detailOpenedPose) return false;
    const cur = controller.getStateSnapshot();
    const moveDist = Math.hypot(cur.position[0] - detailOpenedPose.position[0], cur.position[2] - detailOpenedPose.position[2]);
    let dyaw = (cur.yaw - detailOpenedPose.yaw) % (Math.PI * 2);
    if (dyaw > Math.PI) dyaw -= Math.PI * 2;
    if (dyaw < -Math.PI) dyaw += Math.PI * 2;
    const dpitch = Math.abs(cur.pitch - detailOpenedPose.pitch);
    return moveDist > 0.35 || Math.abs(dyaw) > 0.28 || dpitch > 0.22;
  }

  function closeInspectAndRestore() {
    const wasModal = activeModal;
    const exploredFreely = wasModal === 'detail' && hasUserExploredSinceDetailOpen();
    activeModal = null;
    detailOpenedPose = null;
    ui.boardModal.hidden = true;
    ui.kitModal.hidden = true;
    ui.detailModal.hidden = true;
    ui.salesModal.hidden = true;
    if (closeupViewer) closeupViewer.stop();

    hotspotsVisible = savedHotspotsState;
    updateHotspotToggleUI();

    controller.paused = false;
    if (savedCameraSnap) {
      const snap = savedCameraSnap;
      savedCameraSnap = null;
      if (!exploredFreely) {
        controller.restoreStateSmooth(snap, 0.55);
      }
    }
    return wasModal;
  }

  function openSalesModal(topicTitle) {
    const phone = resolveEffectivePhone(equipmentMap);
    const isDemo = phone === equipmentMap.scheme.demoPhone;
    ui.salesTopic.textContent = `咨询内容 · ${topicTitle || equipmentMap.scheme.title}`;
    ui.salesPhone.textContent = phone;
    ui.salesNote.hidden = !isDemo;
    ui.salesDial.hidden = isDemo;
    if (!isDemo) {
      ui.salesDial.href = 'tel:' + phone.replace(/[^\d+]/g, '');
    }
    ui.salesCopy.textContent = '复制电话号码';
    ui.salesModal.hidden = false;
    activeModal = 'sales';
    controller.paused = true;

    // Also notify embedded parent if present (parent can optionally handle or let local modal run)
    if (IS_EMBED && window.parent && window.parent !== window) {
      window.parent.postMessage({ type: 'eduequip-lab3d-consult', title: topicTitle || equipmentMap.scheme.title }, '*');
    }
  }

  function buildMetaListHTML(prod, instanceMeta) {
    const rows = [];
    rows.push(['设备定位', instanceMeta ? instanceMeta.label : prod.displayName]);
    rows.push(['方案配置', `${prod.qty} ${prod.unit} · ${prod.isStandalonePublic ? '方案设备' : '仅作方案配套'}`]);
    rows.push(['品牌', prod.displayBrand || prod.brand]);
    if (prod.showModel && prod.model) {
      rows.push(['型号', prod.model]);
    }
    if (prod.isStandalonePublic && prod.showSupplier && prod.supplier) {
      rows.push(['供应商', prod.supplier]);
    }
    return rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
  }

  function openBoardReadingMode() {
    activeModal = 'board';
    controller.paused = true;
    ui.detailModal.hidden = true;
    ui.kitModal.hidden = true;
    boardZoom = 1.0;
    ui.boardImg.style.transform = 'scale(1)';
    syncBoardSlide(currentSlideIdx);
    ui.boardModal.hidden = false;
    boardDrag.dockDefault();
  }

  async function openKitCloseupMode(instanceId, subId = 'rack') {
    activeModal = 'kit';
    controller.paused = true;
    ui.detailModal.hidden = true;
    ui.boardModal.hidden = true;
    currentInstanceId = instanceId;
    const prod = resolveEffectiveProduct(equipmentMap, 'kit');
    const instMeta = equipmentMap.instances[instanceId];
    const subs = prod.subInstruments;
    currentSubInstId = subs.some((s) => s.id === subId) ? subId : subs[0].id;

    ui.kitSubtitle.textContent = instMeta ? instMeta.label : prod.displayName;
    ui.kitMeta.innerHTML = buildMetaListHTML(prod, instMeta);

    // Render sub-instrument selector tabs (试管架 / 烧杯 / 锥形瓶 / 铁架台)
    ui.kitTabs.innerHTML = subs
      .map(
        (s) =>
          `<button type="button" class="sub-tab${s.id === currentSubInstId ? ' active' : ''}" data-sub="${s.id}">${s.name}</button>`
      )
      .join('');
    ui.kitTabs.querySelectorAll('.sub-tab').forEach((btn) => {
      btn.addEventListener('click', () => selectSubInstrument(btn.dataset.sub));
    });

    ui.kitModal.hidden = false;
    kitDrag.dockDefault();
    await selectSubInstrument(currentSubInstId);
  }

  async function selectSubInstrument(subId) {
    const prod = resolveEffectiveProduct(equipmentMap, 'kit');
    const sub = prod.subInstruments.find((s) => s.id === subId) || prod.subInstruments[0];
    currentSubInstId = sub.id;
    ui.kitTabs.querySelectorAll('.sub-tab').forEach((b) => b.classList.toggle('active', b.dataset.sub === sub.id));
    ui.kitTitle.textContent = sub.name;
    ui.kitUse.textContent = sub.use;
    ui.kitStructure.textContent = sub.structure;
    const viewer = ensureCloseupViewer();
    await viewer.showModel(sub.glb);
  }

  function openEquipmentDetail(instanceId) {
    const instMeta = equipmentMap.instances[instanceId];
    if (!instMeta) return;
    const prod = resolveEffectiveProduct(equipmentMap, instMeta.productId);
    if (!prod) return;
    const wasHidden = ui.detailModal.hidden;
    ui.boardModal.hidden = true;
    ui.kitModal.hidden = true;
    activeModal = 'detail';
    // Keep 3D lab fully interactive (drag look, wheel zoom, WASD walk, click other equipment) while floating card is open!
    controller.paused = false;
    currentInstanceId = instanceId;

    ui.detailBadge.textContent = `${equipmentMap.scheme.title} · ${prod.isStandalonePublic ? '方案设备' : '仅作方案配套'}`;
    ui.detailTitle.textContent = prod.displayName;
    ui.detailInstance.textContent = instMeta.label + (prod.coursewareNote ? ` · ${prod.coursewareNote}` : '');
    ui.detailDesc.textContent = prod.desc;
    ui.detailStructure.textContent = prod.structure;
    ui.detailMeta.innerHTML = buildMetaListHTML(prod, instMeta);
    ui.detailModal.hidden = false;

    if (wasHidden || !detailDrag.isCustomPositioned()) {
      detailDrag.dockDefault();
    } else {
      detailDrag.clampToViewport();
    }
    detailOpenedPose = controller.getStateSnapshot();
  }

  function computeFramedLookAt(standPos, rawLookAt, willShowRightCard) {
    if (!willShowRightCard || window.innerWidth <= 768) return rawLookAt;
    // Shift lookAt slightly rightward from camera's perspective so 3D equipment sits cleanly in center-left safe zone!
    const dx = rawLookAt[0] - standPos[0];
    const dz = rawLookAt[2] - standPos[2];
    const horiz = Math.hypot(dx, dz);
    if (horiz < 0.25) return rawLookAt;
    // Camera forward = (dx, dz)/horiz; horizontal right vector = (-dz/horiz, dx/horiz)
    const rx = -dz / horiz;
    const rz = dx / horiz;
    const shift = Math.min(0.42, horiz * 0.17);
    return [rawLookAt[0] + rx * shift, rawLookAt[1], rawLookAt[2] + rz * shift];
  }

  function handleSelectEquipment(instanceId, subHint = null) {
    const instMeta = equipmentMap.instances[instanceId];
    if (!instMeta) return;
    capturePreInspectState();
    ui.hoverTip.hidden = true;
    picker.setHover(null);

    const opensFloatingDetail = instMeta.productId !== 'board' && instMeta.productId !== 'kit';
    const openAction = () => {
      if (instMeta.productId === 'board') {
        openBoardReadingMode();
      } else if (instMeta.productId === 'kit') {
        openKitCloseupMode(instanceId, subHint || 'rack');
      } else {
        openEquipmentDetail(instanceId);
      }
    };

    const stand = instMeta.standPos;
    const dist = Math.hypot(camera.position.x - stand[0], camera.position.z - stand[2]);
    // If far away, smoothly walk along walkable aisles to stand beside the equipment, then open inspection!
    if (dist > 1.75) {
      const targetLook = computeFramedLookAt(stand, instMeta.lookAt, opensFloatingDetail);
      controller.navigateTo(stand, targetLook, {
        fov: instMeta.productId === 'board' ? 46 : 48,
        speed: 3.1,
        onComplete: openAction,
      });
    } else {
      // Already close: gently aim toward it (leaving right-side room for floating card) and open directly
      const curPos = [camera.position.x, stand[1], camera.position.z];
      const targetLook = computeFramedLookAt(curPos, instMeta.lookAt, opensFloatingDetail);
      controller.navigateTo(curPos, targetLook, {
        fov: instMeta.productId === 'board' ? 46 : Math.min(camera.fov, 50),
        speed: 3.5,
        onComplete: openAction,
      });
    }
  }

  // Controller setup
  const controller = new LabController(camera, ui.canvas, {
    onHover(cx, cy) {
      if (IS_MOBILE || isBlockingModal()) {
        ui.hoverTip.hidden = true;
        picker.setHover(null);
        return;
      }
      const res = picker.pick(cx, cy, ui.canvas);
      if (res && res.kind === 'equipment') {
        picker.setHover(res);
        const inst = equipmentMap.instances[res.instanceId];
        const prod = resolveEffectiveProduct(equipmentMap, res.productId);
        ui.hoverTip.textContent = `${prod.displayName} · ${inst.label.split('·')[1]?.trim() || '点击查看'}`;
        ui.hoverTip.style.left = `${Math.min(window.innerWidth - 220, cx + 16)}px`;
        ui.hoverTip.style.top = `${Math.max(14, cy - 36)}px`;
        ui.hoverTip.hidden = false;
        ui.canvas.style.cursor = 'pointer';
      } else if (res && res.kind === 'floor' && isPointWalkable(res.point.x, res.point.z)) {
        picker.setHover(null);
        ui.hoverTip.hidden = true;
        ui.canvas.style.cursor = 'crosshair';
      } else {
        picker.setHover(null);
        ui.hoverTip.hidden = true;
        ui.canvas.style.cursor = 'grab';
      }
    },
    onClick(cx, cy) {
      if (isBlockingModal()) return;
      const res = picker.pick(cx, cy, ui.canvas);
      if (!res) return;
      if (res.kind === 'equipment') {
        handleSelectEquipment(res.instanceId, res.subHint);
      } else if (res.kind === 'floor' && isPointWalkable(res.point.x, res.point.z)) {
        walkMarker.position.set(res.point.x, 0.015, res.point.z);
        walkMarkerTimer = 1.0;
        controller.navigateTo([res.point.x, EYE_HEIGHT, res.point.z], null, { speed: 2.7 });
      }
    },
    onNavCancel() {
      // If user interrupted navigation before modal opened, discard pending snapshot
      if (!activeModal) savedCameraSnap = null;
    },
  });

  // Apply initial Entry Viewpoint (后排中轴略偏右、高约 1.6 m，朝白板)
  const overview = equipmentMap.viewpoints[0];
  controller.setPose(overview.position, overview.target, overview.fov);

  // Build lightweight optional 3D Hotspots (6 representative anchor pins, hidden cleanly when toggle OFF)
  const hotspotAnchors = [
    { instanceId: 'board_01', label: '希沃交互白板' },
    { instanceId: 'desk_01', label: '教师演示台' },
    { instanceId: 'station_06', label: '学生实验台' },
    { instanceId: 'kit_04', label: '玻璃仪器组' },
    { instanceId: 'arm_04', label: '万向吸气罩' },
    { instanceId: 'cabinet_02', label: '教学仪器柜' },
  ];
  const hotspotEls = hotspotAnchors.map((h) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'lab-pin';
    btn.dataset.instance = h.instanceId;
    btn.innerHTML = `<span class="pin-dot"></span><span class="pin-name">${h.label}</span>`;
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      handleSelectEquipment(h.instanceId);
    });
    ui.hotspotsLayer.appendChild(btn);
    return {
      btn,
      instanceId: h.instanceId,
      worldPos: new THREE.Vector3(...equipmentMap.instances[h.instanceId].hotspotPos),
    };
  });

  function updateHotspotToggleUI() {
    ui.hotspotsLayer.hidden = !hotspotsVisible;
    ui.btnHotspots.setAttribute('aria-pressed', String(hotspotsVisible));
    ui.btnHotspots.title = hotspotsVisible ? '隐藏热点标记' : '显示热点标记';
  }
  updateHotspotToggleUI();

  // Quick viewpoints ("教室全景" / "学生实验区" / "教师演示区")
  function goToViewpoint(viewId, instant = false) {
    const vp = equipmentMap.viewpoints.find((v) => v.id === viewId) || equipmentMap.viewpoints[0];
    activeViewId = vp.id;
    ui.viewBtns().forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === vp.id)));
    if (instant) {
      controller.setPose(vp.position, vp.target, vp.fov);
    } else {
      controller.navigateTo(vp.position, vp.target, { fov: vp.fov, speed: 3.6 });
    }
  }

  ui.viewBtns().forEach((btn) => {
    btn.addEventListener('click', () => goToViewpoint(btn.dataset.view, false));
  });

  ui.btnZoomIn.addEventListener('click', () => controller.zoomBy(-6));
  ui.btnZoomOut.addEventListener('click', () => controller.zoomBy(6));
  ui.btnReset.addEventListener('click', () => goToViewpoint(activeViewId, false));
  ui.btnHotspots.addEventListener('click', () => {
    hotspotsVisible = !hotspotsVisible;
    updateHotspotToggleUI();
  });
  ui.btnFullscreen.addEventListener('click', async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
      } else {
        await document.exitFullscreen();
      }
    } catch {
      ui.stage.classList.toggle('pseudo-fullscreen');
    }
  });
  ui.btnFallbackPano?.addEventListener('click', () => {
    triggerFallback('已切换为原 Canvas 全景模式');
  });

  // Whiteboard modal events
  ui.boardPrev.addEventListener('click', () => syncBoardSlide(currentSlideIdx - 1));
  ui.boardNext.addEventListener('click', () => syncBoardSlide(currentSlideIdx + 1));
  ui.boardZoomIn.addEventListener('click', () => {
    boardZoom = Math.min(2.2, boardZoom + 0.25);
    ui.boardImg.style.transform = `scale(${boardZoom.toFixed(2)})`;
  });
  ui.boardZoomOut.addEventListener('click', () => {
    boardZoom = Math.max(1.0, boardZoom - 0.25);
    ui.boardImg.style.transform = `scale(${boardZoom.toFixed(2)})`;
  });
  ui.boardZoomReset.addEventListener('click', () => {
    boardZoom = 1.0;
    ui.boardImg.style.transform = 'scale(1)';
  });
  ui.boardInfoBtn.addEventListener('click', () => {
    ui.boardModal.hidden = true;
    openEquipmentDetail('board_01');
  });
  ui.boardClose.addEventListener('click', closeInspectAndRestore);

  // Instrument closeup modal events
  ui.kitZoomIn.addEventListener('click', () => closeupViewer?.zoom(0.82));
  ui.kitZoomOut.addEventListener('click', () => closeupViewer?.zoom(1.22));
  ui.kitReset.addEventListener('click', () => closeupViewer?.resetView());
  ui.kitConsult.addEventListener('click', () => openSalesModal(equipmentMap.scheme.title));
  ui.kitClose.addEventListener('click', closeInspectAndRestore);

  // Equipment detail modal events
  ui.detailConsult.addEventListener('click', () => openSalesModal(equipmentMap.scheme.title));
  ui.detailClose.addEventListener('click', closeInspectAndRestore);

  // Sales modal events
  ui.salesClose.addEventListener('click', () => {
    ui.salesModal.hidden = true;
    if (!ui.kitModal.hidden) {
      activeModal = 'kit';
      controller.paused = true;
    } else if (!ui.detailModal.hidden) {
      activeModal = 'detail';
      controller.paused = false;
    } else if (!ui.boardModal.hidden) {
      activeModal = 'board';
      controller.paused = true;
    } else {
      closeInspectAndRestore();
    }
  });
  ui.salesCopy.addEventListener('click', async () => {
    const phone = ui.salesPhone.textContent;
    try {
      await navigator.clipboard.writeText(phone);
      ui.salesCopy.textContent = '已复制电话号码';
    } catch {
      ui.salesCopy.textContent = '请长按或手动复制';
    }
  });

  // Global keyboard shortcuts (Esc to close & restore exact camera, arrows in whiteboard reading mode)
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      if (!ui.salesModal.hidden) {
        ui.salesClose.click();
      } else if (activeModal) {
        closeInspectAndRestore();
      } else if (document.fullscreenElement) {
        document.exitFullscreen().catch(() => {});
      }
    } else if (activeModal === 'board') {
      if (e.key === 'ArrowLeft') syncBoardSlide(currentSlideIdx - 1);
      else if (e.key === 'ArrowRight') syncBoardSlide(currentSlideIdx + 1);
    }
  });

  // Mobile Virtual Joystick
  let joyPid = null;
  const maxJoyR = 36;
  function updateJoy(clientX, clientY) {
    const rect = ui.joystickWrap.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    let dx = clientX - cx;
    let dy = clientY - cy;
    const dist = Math.hypot(dx, dy);
    if (dist > maxJoyR) {
      dx = (dx / dist) * maxJoyR;
      dy = (dy / dist) * maxJoyR;
    }
    ui.joystickKnob.style.transform = `translate(${dx}px, ${dy}px)`;
    controller.setJoystick(dx / maxJoyR, dy / maxJoyR);
  }
  ui.joystickWrap.addEventListener('pointerdown', (e) => {
    e.stopPropagation();
    joyPid = e.pointerId;
    ui.joystickWrap.setPointerCapture?.(e.pointerId);
    updateJoy(e.clientX, e.clientY);
  });
  ui.joystickWrap.addEventListener('pointermove', (e) => {
    if (e.pointerId !== joyPid) return;
    e.stopPropagation();
    updateJoy(e.clientX, e.clientY);
  });
  const resetJoy = (e) => {
    if (e.pointerId !== joyPid) return;
    joyPid = null;
    ui.joystickKnob.style.transform = 'translate(0px, 0px)';
    controller.setJoystick(0, 0);
  };
  ui.joystickWrap.addEventListener('pointerup', resetJoy);
  ui.joystickWrap.addEventListener('pointercancel', resetJoy);

  // Resize handling
  function handleResize() {
    const w = ui.stage.clientWidth || window.innerWidth;
    const h = ui.stage.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    if (closeupViewer && !ui.kitModal.hidden) closeupViewer.resize();
  }
  window.addEventListener('resize', handleResize);
  handleResize();

  // Hide loading overlay
  ui.loading.hidden = true;

  // FPS measurement & render loop
  let prevTime = performance.now();
  let fpsFrames = 0;
  let fpsStart = prevTime;
  let currentFps = 60;
  const projVec = new THREE.Vector3();

  function animate(now) {
    requestAnimationFrame(animate);
    const dt = (now - prevTime) / 1000;
    prevTime = now;

    fpsFrames++;
    if (now - fpsStart >= 500) {
      currentFps = Math.round((fpsFrames * 1000) / (now - fpsStart));
      fpsFrames = 0;
      fpsStart = now;
    }

    controller.update(dt);

    if (walkMarkerTimer > 0) {
      walkMarkerTimer = Math.max(0, walkMarkerTimer - dt * 1.4);
      walkMarker.material.opacity = walkMarkerTimer * 0.72;
      const sc = 1.0 + (1.0 - walkMarkerTimer) * 0.55;
      walkMarker.scale.setScalar(sc);
    }

    renderer.render(scene, camera);

    // Project lightweight 3D hotspot anchors only when enabled and no blocking modal open
    if (hotspotsVisible && !isBlockingModal()) {
      const w = ui.stage.clientWidth;
      const h = ui.stage.clientHeight;
      for (const item of hotspotEls) {
        projVec.copy(item.worldPos).project(camera);
        if (projVec.z >= -1 && projVec.z <= 1) {
          const sx = (projVec.x * 0.5 + 0.5) * w;
          const sy = (-projVec.y * 0.5 + 0.5) * h;
          const inBounds = sx > 36 && sx < w - 36 && sy > 52 && sy < h - 72;
          item.btn.style.display = inBounds ? 'inline-flex' : 'none';
          if (inBounds) {
            item.btn.style.transform = `translate3d(${sx}px, ${sy}px, 0)`;
          }
        } else {
          item.btn.style.display = 'none';
        }
      }
    }
  }
  requestAnimationFrame(animate);

  // Expose clean inspection/test interface for automated browser verification
  window.__LAB3D__ = {
    getState: () => ({
      position: camera.position.toArray(),
      yaw: controller.yaw,
      pitch: controller.pitch,
      fov: camera.fov,
      fps: currentFps,
      activeViewId,
      activeModal,
      hotspotsVisible,
      currentSlideIdx,
      currentInstanceId,
      currentSubInstId,
      navActive: Boolean(controller.nav),
      loadedMainBytes,
      loadedCloseupBytes: closeupViewer ? closeupViewer.loadedBytes : 0,
    }),
    setPose: (pos, target, fov) => controller.setPose(pos, target, fov),
    goToViewpoint,
    selectEquipment: handleSelectEquipment,
    closeInspectAndRestore,
    pickAt: (cx, cy) => {
      const r = picker.pick(cx, cy, ui.canvas);
      return r ? { kind: r.kind, instanceId: r.instanceId, productId: r.productId, subHint: r.subHint, hitName: r.hitName, distance: r.distance } : null;
    },
    projectInstanceToScreen: (instanceId) => {
      const inst = equipmentMap.instances[instanceId];
      if (!inst) return null;
      const v = new THREE.Vector3(...inst.hotspotPos).project(camera);
      const rect = ui.canvas.getBoundingClientRect();
      return {
        x: rect.left + (v.x * 0.5 + 0.5) * rect.width,
        y: rect.top + (-v.y * 0.5 + 0.5) * rect.height,
        inFront: v.z >= -1 && v.z <= 1,
      };
    },
    equipmentMap,
  };
}

init();
