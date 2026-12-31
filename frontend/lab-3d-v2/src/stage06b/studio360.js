import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export function createStudio360Viewer({
  sellableProducts,
  onToggleInquiry,
  isInInquiry,
  onReturnToLab,
}) {
  const overlayEl = document.getElementById('studio360-overlay');
  const stageEl = document.getElementById('s360-stage');
  const loadingEl = document.getElementById('s360-loading');
  const titleEl = document.getElementById('s360-title');
  const tabsEl = document.getElementById('s360-tabs');
  const catEl = document.getElementById('s360-cat');
  const nameEl = document.getElementById('s360-name');
  const summaryEl = document.getElementById('s360-summary');
  const dimsEl = document.getElementById('s360-dims');

  const btnBackTop = document.getElementById('s360-back-lab');
  const btnBackBot = document.getElementById('s360-return-bottom');
  const btnFront = document.getElementById('s360-front');
  const btnBack = document.getElementById('s360-back');
  const btnReset = document.getElementById('s360-reset');
  const btnSpin = document.getElementById('s360-spin');
  const btnAddInq = document.getElementById('s360-add-inq');

  const productById = Object.fromEntries(sellableProducts.map((p) => [p.productId, p]));

  tabsEl.innerHTML = '';
  sellableProducts.forEach((p) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 's360-tab';
    b.dataset.pid = p.productId;
    b.textContent = p.nameZh;
    b.addEventListener('click', () => loadProduct(p.productId));
    tabsEl.appendChild(b);
  });

  // Single lazy-created reusable WebGLRenderer -> strictly 1 context total, ZERO leaks on repeated open/close!
  let renderer = null;
  let contextCreatedCount = 0;
  let scene = null;
  let camera = null;
  let controls = null;
  let currentGroup = null;
  let currentProductId = null;
  let rafId = null;
  let autoSpin = false;
  let fitCenter = new THREE.Vector3(0, 0.5, 0);
  let fitDist = 2.6;
  const gltfCache = new Map();
  const loader = new GLTFLoader();

  function ensureRenderer() {
    if (renderer) return;
    const w = stageEl.clientWidth || 760;
    const h = stageEl.clientHeight || 520;
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    contextCreatedCount += 1;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.25));
    renderer.setSize(w, h);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.06;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    stageEl.insertBefore(renderer.domElement, stageEl.firstChild);

    scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.78;
    pmrem.dispose();

    scene.add(new THREE.HemisphereLight(0xf8fbff, 0xd8e0ea, 0.80));
    const key = new THREE.DirectionalLight(0xffffff, 1.36);
    key.position.set(4.2, 6.2, 5.2);
    key.castShadow = true;
    key.shadow.mapSize.set(1024, 1024);
    key.shadow.camera.near = 0.5; key.shadow.camera.far = 18;
    key.shadow.camera.left = -2.8; key.shadow.camera.right = 2.8;
    key.shadow.camera.top = 2.8; key.shadow.camera.bottom = -2.8;
    key.shadow.bias = -0.0004;
    scene.add(key);

    const rim = new THREE.DirectionalLight(0xdfeaff, 0.55);
    rim.position.set(-4.0, 3.6, -4.4);
    scene.add(rim);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(16, 16),
      new THREE.ShadowMaterial({ opacity: 0.14 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -0.0005;
    floor.receiveShadow = true;
    scene.add(floor);

    const grid = new THREE.GridHelper(6, 12, 0xcad3df, 0xe1e7f1);
    grid.position.y = 0.0004;
    scene.add(grid);

    camera = new THREE.PerspectiveCamera(35, w / h, 0.05, 50);
    controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.enablePan = false;
    controls.minDistance = 0.65;
    controls.maxDistance = 9.0;
    controls.maxPolarAngle = Math.PI * 0.49;
  }

  function calibrateStandaloneMaterials(root) {
    root.traverse((n) => {
      if (!n.isMesh) return;
      n.castShadow = true; n.receiveShadow = true;
      const mats = Array.isArray(n.material) ? n.material : [n.material];
      mats.forEach((m) => {
        if (!m) return;
        if ('transmission' in m) m.transmission = 0.0;
        const mn = (m.name || '').toLowerCase();
        if (mn.includes('seewo_ag_glass')) { m.transparent = true; m.opacity = 0.13; m.depthWrite = false; }
        else if (mn.includes('r2_cabglassdoor')) { m.transparent = true; m.opacity = 0.24; m.depthWrite = false; }
        else if (mn.includes('standalone_benchglass')) { m.transparent = true; m.opacity = 0.42; m.depthWrite = false; }
        else if (mn.includes('seewo_lessonscreen')) { m.emissiveIntensity = 0.55; }
        m.needsUpdate = true;
      });
    });
  }

  function setCameraAngle(mode) {
    if (!camera || !controls) return;
    if (mode === 'front') {
      camera.position.set(fitCenter.x, fitCenter.y + fitDist * 0.12, fitCenter.z + fitDist * 1.12);
    } else if (mode === 'back') {
      camera.position.set(fitCenter.x, fitCenter.y + fitDist * 0.14, fitCenter.z - fitDist * 1.12);
    } else {
      camera.position.set(fitCenter.x + fitDist * 0.58, fitCenter.y + fitDist * 0.34, fitCenter.z + fitDist * 0.94);
    }
    controls.target.copy(fitCenter);
    controls.update();
  }

  function syncInquiryButton() {
    if (!currentProductId) return;
    const added = isInInquiry(currentProductId);
    btnAddInq.textContent = added ? '已加入本地询价单 ✓' : '加入本地询价单';
  }

  function startLoop() {
    if (rafId !== null) return;
    const tick = () => {
      if (overlayEl.hidden) { rafId = null; return; }
      rafId = requestAnimationFrame(tick);
      if (controls) {
        controls.autoRotate = autoSpin;
        controls.autoRotateSpeed = 1.8;
        controls.update();
      }
      if (renderer && scene && camera) renderer.render(scene, camera);
    };
    rafId = requestAnimationFrame(tick);
  }

  function stopLoop() {
    if (rafId !== null) {
      cancelAnimationFrame(rafId);
      rafId = null;
    }
  }

  async function loadProduct(productId) {
    const meta = productById[productId];
    if (!meta) return;
    currentProductId = productId;
    titleEl.textContent = meta.nameZh;
    catEl.textContent = meta.categoryLabel;
    nameEl.textContent = meta.nameZh;
    summaryEl.textContent = meta.summary;
    const d = meta.dimensionsM;
    dimsEl.textContent = d ? `${d.width} × ${d.depth} × ${d.height} m` : '待后台配置';
    tabsEl.querySelectorAll('.s360-tab').forEach((b) => b.classList.toggle('active', b.dataset.pid === productId));
    syncInquiryButton();

    ensureRenderer();
    const w = stageEl.clientWidth || 760;
    const h = stageEl.clientHeight || 520;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);

    if (currentGroup) { scene.remove(currentGroup); currentGroup = null; }
    loadingEl.hidden = false;
    try {
      let modelRoot = gltfCache.get(productId);
      if (!modelRoot) {
        const gltf = await new Promise((res, rej) => loader.load(meta.standaloneGlb, res, undefined, rej));
        modelRoot = gltf.scene;
        calibrateStandaloneMaterials(modelRoot);
        gltfCache.set(productId, modelRoot);
      }
      currentGroup = modelRoot;
      scene.add(currentGroup);
      currentGroup.updateMatrixWorld(true);

      const box = new THREE.Box3().setFromObject(currentGroup);
      const size = new THREE.Vector3(); box.getSize(size);
      box.getCenter(fitCenter);
      fitDist = Math.max(size.x, size.y, size.z) * 1.48;
      setCameraAngle('reset');
    } finally {
      loadingEl.hidden = true;
    }
  }

  async function open(productId) {
    overlayEl.hidden = false;
    autoSpin = false;
    btnSpin.setAttribute('aria-pressed', 'false');
    await loadProduct(productId || sellableProducts[0].productId);
    startLoop();
  }

  function close() {
    if (overlayEl.hidden) return false;
    stopLoop();
    overlayEl.hidden = true;
    if (scene && currentGroup) {
      scene.remove(currentGroup);
      currentGroup = null;
    }
    if (onReturnToLab) onReturnToLab();
    return true;
  }

  btnFront.addEventListener('click', () => setCameraAngle('front'));
  btnBack.addEventListener('click', () => setCameraAngle('back'));
  btnReset.addEventListener('click', () => setCameraAngle('reset'));
  btnSpin.addEventListener('click', () => {
    autoSpin = !autoSpin;
    btnSpin.setAttribute('aria-pressed', String(autoSpin));
  });
  btnAddInq.addEventListener('click', () => {
    if (!currentProductId) return;
    onToggleInquiry(currentProductId);
    syncInquiryButton();
  });
  btnBackTop.addEventListener('click', close);
  btnBackBot.addEventListener('click', close);

  window.addEventListener('resize', () => {
    if (overlayEl.hidden || !renderer || !camera) return;
    const w = stageEl.clientWidth || 760;
    const h = stageEl.clientHeight || 520;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });

  return {
    open,
    close,
    loadProduct,
    setCameraAngle,
    refreshInquiryState: syncInquiryButton,
    isOpen: () => !overlayEl.hidden,
    isLoopRunning: () => rafId !== null,
    getContextCount: () => contextCreatedCount,
    getCurrentProductId: () => currentProductId,
    getAzimuth: () => controls ? Number(controls.getAzimuthalAngle().toFixed(3)) : 0,
  };
}
