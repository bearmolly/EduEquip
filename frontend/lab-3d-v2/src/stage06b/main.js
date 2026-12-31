import * as THREE from 'three';
import { createLabSceneEngine } from './engine.js';
import { createCollisionSystem } from './collision.js';
import { createNavigation } from './navigation.js';
import { createPicker } from './picking.js';
import { createFloatingCard } from './floating-card.js';
import { createStudio360Viewer } from './studio360.js';
import { createWhiteboardReader } from './whiteboard-reader.js';
import { createInquiryDrawer } from './inquiry-drawer.js';

const params = new URLSearchParams(window.location.search);
const isDebug = params.get('debug') === '1';
const startClean = params.get('clean') === '1';
if (startClean) document.body.classList.add('clean-ui');

const canvasHost = document.getElementById('canvas-host');
const loadingOverlay = document.getElementById('loading-overlay');
const loadingText = document.getElementById('loading-text');
const introGuide = document.getElementById('intro-guide');
const introClose = document.getElementById('intro-close');
const hoverTip = document.getElementById('hover-tip');
const toastNotice = document.getElementById('toast-notice');

const btnModeFree = document.getElementById('btn-mode-free');
const btnModeTour = document.getElementById('btn-mode-tour');
const btnResetView = document.getElementById('btn-reset-view');
const btnHideUi = document.getElementById('btn-hide-ui');
const btnRestoreUi = document.getElementById('btn-restore-ui');
const stationBtns = Array.from(document.querySelectorAll('[data-view]'));

// Debug HUD: STRICTLY hidden in formal display mode, ONLY shown when ?debug=1
const debugHud = document.getElementById('debug-hud');
const dbgFps = document.getElementById('dbg-fps');
const dbgCalls = document.getElementById('dbg-calls');
const dbgRefl = document.getElementById('dbg-refl');
const dbgTris = document.getElementById('dbg-tris');
const dbgSize = document.getElementById('dbg-size');
const dbgMem = document.getElementById('dbg-mem');
const dbgGpu = document.getElementById('dbg-gpu');
if (isDebug) debugHud.hidden = false;

let toastTimer = null;
function showToast(msg) {
  toastNotice.textContent = msg;
  toastNotice.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastNotice.hidden = true; }, 2400);
}

let introDismissed = false;
function dismissIntroGuide() {
  if (introDismissed || !introGuide) return;
  introDismissed = true;
  introGuide.classList.add('is-fading');
  setTimeout(() => { introGuide.hidden = true; }, 260);
}
introClose.addEventListener('click', dismissIntroGuide);

function setCleanUi(on, showRestore = true) {
  document.body.classList.toggle('clean-ui', Boolean(on));
  document.body.classList.toggle('show-restore', Boolean(on) && showRestore);
}
btnHideUi.addEventListener('click', () => setCleanUi(!document.body.classList.contains('clean-ui'), true));
btnRestoreUi.addEventListener('click', () => setCleanUi(false, false));

async function bootstrap() {
  let engine;
  try {
    engine = await createLabSceneEngine(canvasHost, (t) => { loadingText.textContent = t; });
  } catch (err) {
    console.error('[Stage06B] Init Failed:', err);
    loadingText.textContent = '三维引擎初始化失败：' + err.message;
    return;
  }

  dbgGpu.textContent = 'WebGL GPU: ' + engine.getGpuName();
  dbgSize.textContent = (engine.getTotalBytes() / (1024 * 1024)).toFixed(2) + ' MB';

  const collision = createCollisionSystem({
    roomRoot: engine.roomRoot,
    islandLowerGeos: engine.islandLowerGeos,
    stoolGeos: engine.stoolGeos,
    manifest: engine.manifest,
  });

  const nav = createNavigation(engine, collision, {
    onViewChanged: (key) => {
      stationBtns.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === key)));
    },
    onModeChanged: (mode) => {
      const isFree = mode === 'free';
      btnModeFree.classList.toggle('active', isFree);
      btnModeFree.setAttribute('aria-pressed', String(isFree));
      btnModeTour.classList.toggle('active', !isFree);
      btnModeTour.setAttribute('aria-pressed', String(!isFree));
    },
    onFirstInteract: dismissIntroGuide,
  });

  const picker = createPicker(engine);
  let floatingCard = null;
  let studio360 = null;
  let reader = null;
  let inquiryDrawer = null;

  // Pose snapshots for 360° Studio & Seewo Reader so returning restores exact prior lab view!
  let preOverlayPose = null;

  inquiryDrawer = createInquiryDrawer({
    sellableProducts: picker.getSellableProducts(),
    onChanged: () => {
      floatingCard?.refreshInquiryState();
      studio360?.refreshInquiryState();
    },
    onToast: showToast,
  });

  studio360 = createStudio360Viewer({
    sellableProducts: picker.getSellableProducts(),
    onToggleInquiry: (pid) => inquiryDrawer.toggleProduct(pid),
    isInInquiry: (pid) => inquiryDrawer.isInInquiry(pid),
    onReturnToLab: () => {
      if (preOverlayPose) {
        nav.restorePoseSnapshot(preOverlayPose, 0.35);
        preOverlayPose = null;
      }
    },
  });

  reader = createWhiteboardReader({
    onClose: () => {
      if (preOverlayPose) {
        nav.restorePoseSnapshot(preOverlayPose, 0.42);
        preOverlayPose = null;
      }
    },
  });

  floatingCard = createFloatingCard({
    onOpen360: (pid) => {
      preOverlayPose = nav.capturePoseSnapshot();
      studio360.open(pid);
    },
    onOpenReader: () => {
      preOverlayPose = nav.capturePoseSnapshot();
      reader.open(0);
    },
    onToggleInquiry: (pid) => inquiryDrawer.toggleProduct(pid),
    isInInquiry: (pid) => inquiryDrawer.isInInquiry(pid),
    onClose: () => {
      picker.setHoverHighlight(null);
      nav.restoreAfterCardClose();
    },
  });

  function selectEquipment(item) {
    if (!item || !item.clickable) return;
    dismissIntroGuide();
    const { preferDock } = nav.focusOnEquipment(item);
    floatingCard.open(item, preferDock);
  }

  // Top & Bottom Controls
  btnModeFree.addEventListener('click', () => nav.setMode('free'));
  btnModeTour.addEventListener('click', () => {
    dismissIntroGuide();
    floatingCard.close(false);
    nav.clearSavedFocusPose();
    nav.setMode('auto');
  });
  btnResetView.addEventListener('click', () => {
    dismissIntroGuide();
    floatingCard.close(false);
    nav.resetInitialView();
  });
  stationBtns.forEach((b) => {
    b.addEventListener('click', () => {
      dismissIntroGuide();
      floatingCard.close(false);
      nav.clearSavedFocusPose();
      nav.setPreset(b.dataset.view, false);
    });
  });

  // Canvas pointer click/tap & restrained hover highlight
  const dom = engine.renderer.domElement;
  let downPos = null;
  let downTs = 0;

  dom.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    downPos = { x: e.clientX, y: e.clientY, type: e.pointerType };
    downTs = performance.now();
  });

  dom.addEventListener('pointerup', (e) => {
    if (!downPos) return;
    const dist = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
    const dt = performance.now() - downTs;
    const thresh = downPos.type === 'touch' ? 11 : 6;
    downPos = null;
    if (dist > thresh || dt > 450) return;

    const hit = picker.pickAtClient(e.clientX, e.clientY, dom);
    if (!hit) return;
    if (hit.isFloor && hit.point) {
      nav.walkToFloorPoint(hit.point);
      return;
    }
    if (hit.clickable) {
      selectEquipment(hit);
    }
  });

  let lastHoverTs = 0;
  dom.addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || e.buttons !== 0 || document.body.classList.contains('clean-ui') || studio360.isOpen() || reader.isOpen()) {
      hoverTip.hidden = true;
      picker.setHoverHighlight(null);
      dom.classList.remove('is-hover-equip', 'is-hover-floor');
      return;
    }
    const now = performance.now();
    if (now - lastHoverTs < 75) return;
    lastHoverTs = now;

    const hit = picker.pickAtClient(e.clientX, e.clientY, dom);
    if (hit && hit.clickable) {
      dom.classList.add('is-hover-equip');
      dom.classList.remove('is-hover-floor');
      picker.setHoverHighlight(hit);
      hoverTip.innerHTML = `<span>${hit.nameZh}</span><span class="ht-badge ${hit.sellable ? 'sellable' : 'support'}">${hit.sellable ? '可售商品' : '配套设施'}</span>`;
      hoverTip.style.left = `${Math.min(window.innerWidth - 220, e.clientX + 14)}px`;
      hoverTip.style.top = `${Math.max(12, e.clientY - 34)}px`;
      hoverTip.hidden = false;
    } else if (hit && hit.isFloor) {
      dom.classList.add('is-hover-floor');
      dom.classList.remove('is-hover-equip');
      picker.setHoverHighlight(null);
      hoverTip.hidden = true;
    } else {
      dom.classList.remove('is-hover-equip', 'is-hover-floor');
      picker.setHoverHighlight(null);
      hoverTip.hidden = true;
    }
  });

  dom.addEventListener('pointerleave', () => {
    hoverTip.hidden = true;
    picker.setHoverHighlight(null);
  });

  // Keyboard shortcuts
  window.addEventListener('keydown', (e) => {
    if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if (k === 'h') {
      setCleanUi(!document.body.classList.contains('clean-ui'), true);
      return;
    }
    if (k === 'escape') {
      if (reader.isOpen()) { reader.close(); return; }
      if (studio360.isOpen()) { studio360.close(); return; }
      if (floatingCard.isOpen()) { floatingCard.close(true); return; }
      if (inquiryDrawer.isOpen()) { inquiryDrawer.setOpen(false); return; }
      return;
    }
    nav.handleKeyDown(e);
  });
  window.addEventListener('keyup', (e) => nav.handleKeyUp(e));
  window.addEventListener('resize', () => engine.handleResize());

  // Initial pose: 1.60m human-eye central aisle overview
  nav.setPreset(params.get('view') || 'overview', true);
  loadingOverlay.hidden = true;

  // Main render loop (pauses main 3D draw cleanly while fullscreen 360 Studio or Reader covers viewport!)
  const clock = new THREE.Clock();
  let frames = 0, lastFpsTime = performance.now(), lastFps = 0, lastMainCalls = 0;

  function animate() {
    requestAnimationFrame(animate);
    const dt = Math.min(clock.getDelta(), 0.05);

    if (studio360.isOpen() || reader.isOpen()) return;

    nav.update(dt);
    engine.updateDynamicLOD(false);
    engine.updatePlanarReflection();
    engine.renderer.render(engine.scene, engine.camera);
    lastMainCalls = engine.renderer.info.render.calls;

    frames++;
    const now = performance.now();
    const elapsed = (now - lastFpsTime) * 0.001;
    if (elapsed >= 0.45) {
      lastFps = Math.round(frames / elapsed);
      if (!debugHud.hidden) {
        const c = engine.getCounts();
        dbgFps.textContent = String(lastFps);
        dbgFps.className = 'dbg-val ' + (lastFps >= 45 ? 'good' : '');
        dbgCalls.textContent = String(lastMainCalls);
        dbgRefl.textContent = String(engine.getReflCalls());
        dbgTris.textContent = c.tris.toLocaleString();
        const heapMb = performance.memory ? (performance.memory.usedJSHeapSize / (1024 * 1024)).toFixed(1) + ' MB' : 'N/A';
        dbgMem.textContent = heapMb;
      }
      frames = 0;
      lastFpsTime = now;
    }
  }
  requestAnimationFrame(animate);

  // Public E2E verification & inspection handle
  window.__STAGE06B_APP__ = {
    collision,
    nav,
    picker,
    floatingCard,
    studio360,
    reader,
    inquiryDrawer,
    selectEquipment,
    setCleanUi,
    dismissIntroGuide,
    getCanvas: () => engine.renderer.domElement,
    triggerHoverAtRay: (orig, dir, screenX = 640, screenY = 420) => {
      const hit = picker.pickWorldRay(orig, dir);
      if (hit && hit.clickable) {
        picker.setHoverHighlight(hit);
        hoverTip.innerHTML = `<span>${hit.nameZh}</span><span class="ht-badge ${hit.sellable ? 'sellable' : 'support'}">${hit.sellable ? '可售商品' : '配套设施'}</span>`;
        hoverTip.style.left = `${screenX}px`;
        hoverTip.style.top = `${screenY}px`;
        hoverTip.hidden = false;
      } else {
        picker.setHoverHighlight(null);
        hoverTip.hidden = true;
      }
      return hit;
    },
    getStats: () => {
      const c = engine.getCounts();
      return {
        fps: lastFps,
        drawCalls: lastMainCalls,
        reflCalls: engine.getReflCalls(),
        tris: c.tris,
        verts: c.verts,
        totalBytes: engine.getTotalBytes(),
        heapMB: performance.memory ? Number((performance.memory.usedJSHeapSize / (1024 * 1024)).toFixed(1)) : null,
        gpu: engine.getGpuName(),
        debugHudVisible: !debugHud.hidden,
      };
    },
  };
}

bootstrap();
