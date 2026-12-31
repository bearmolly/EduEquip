import * as THREE from 'three';
import { LAYER_MAIN_ONLY } from './engine.js';

export const QUICK_VIEWS = {
  overview: { label: '全景',         pos: [ 0.24, 1.60,  4.42], target: [-0.22, 1.28, -6.20], fov: 44.0 },
  student:  { label: '学生工位',     pos: [-0.36, 1.44,  2.36], target: [-2.26, 0.88,  0.68], fov: 40.0 },
  teacher:  { label: '教师演示区',   pos: [ 1.32, 1.50, -2.55], target: [ 0.00, 0.72, -4.82], fov: 44.0 },
  cabinet:  { label: '仪器柜',       pos: [-2.28, 1.48,  2.72], target: [-4.86, 1.12,  2.72], fov: 46.0 },
  seewo:    { label: '智慧教学设备', pos: [ 0.00, 1.72, -3.45], target: [ 0.00, 1.74, -6.51], fov: 42.0 },
};

// Smooth architectural auto-tour keyframes inside walkable aisle
const AUTO_TOUR_WAYPOINTS = [
  { pos: [ 0.24, 1.60,  4.42], target: [-0.20, 1.28, -6.00] },
  { pos: [ 0.05, 1.56,  1.60], target: [-2.20, 0.92,  0.55] },
  { pos: [-0.10, 1.56, -1.65], target: [-4.60, 1.12,  1.60] },
  { pos: [ 0.45, 1.58, -2.85], target: [ 0.00, 1.25, -5.60] },
  { pos: [ 0.30, 1.56, -0.40], target: [ 2.26, 0.92, -0.95] },
  { pos: [ 0.24, 1.60,  4.42], target: [-0.20, 1.28, -6.00] },
];

const ROOM_BOUNDS = { minX: -4.38, maxX: 4.74, minZ: -6.02, maxZ: 5.42, minY: 0.62, maxY: 2.75 };

export function createNavigation(engine, { onViewChanged = () => {}, onModeChanged = () => {}, onFirstInteract = () => {} } = {}) {
  const { scene, camera, controls, manifest } = engine;

  // Solid indoor AABB collision obstacles: teacher podium + all 8 double-bench islands
  const obstacles = [
    { name: 'teacher_podium', minX: -1.44, maxX: 1.44, minZ: -5.36, maxZ: -4.22 },
  ];
  for (const isl of manifest.islands) {
    obstacles.push({
      name: `island_${isl.index}`,
      minX: isl.tx - 1.64,
      maxX: isl.tx + 1.64,
      minZ: isl.tz - 0.44,
      maxZ: isl.tz + 0.44,
    });
  }

  function clampInsideRoom(pos, includeFurniture = true) {
    pos.x = THREE.MathUtils.clamp(pos.x, ROOM_BOUNDS.minX, ROOM_BOUNDS.maxX);
    pos.z = THREE.MathUtils.clamp(pos.z, ROOM_BOUNDS.minZ, ROOM_BOUNDS.maxZ);
    pos.y = THREE.MathUtils.clamp(pos.y, ROOM_BOUNDS.minY, ROOM_BOUNDS.maxY);

    if (includeFurniture && pos.y < 1.95) {
      for (const box of obstacles) {
        if (pos.x > box.minX && pos.x < box.maxX && pos.z > box.minZ && pos.z < box.maxZ) {
          const dL = Math.abs(pos.x - box.minX);
          const dR = Math.abs(box.maxX - pos.x);
          const dF = Math.abs(pos.z - box.minZ);
          const dB = Math.abs(box.maxZ - pos.z);
          const m = Math.min(dL, dR, dF, dB);
          if (m === dL) pos.x = box.minX;
          else if (m === dR) pos.x = box.maxX;
          else if (m === dF) pos.z = box.minZ;
          else pos.z = box.maxZ;
        }
      }
    }
    return pos;
  }

  // Restrained floor walk ring indicator
  const ringGeo = new THREE.RingGeometry(0.10, 0.145, 32);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x215de5, transparent: true, opacity: 0.72, side: THREE.DoubleSide, depthWrite: false });
  const walkRing = new THREE.Mesh(ringGeo, ringMat);
  walkRing.rotation.x = -Math.PI / 2;
  walkRing.position.set(0, 0.008, 0);
  walkRing.layers.set(LAYER_MAIN_ONLY);
  walkRing.renderOrder = 6;
  walkRing.visible = false;
  scene.add(walkRing);

  let mode = 'free'; // 'free' | 'auto'
  let tourTime = 0;
  let anim = null;
  let ringPhase = 0;
  let activeViewKey = 'overview';

  // Smooth WASD velocity (acceleration + deceleration!)
  const keys = new Set();
  const velocity = new THREE.Vector3();
  const MAX_SPEED = 2.05;
  const ACCEL = 9.5;
  const DECEL = 8.0;

  // Smart pre-focus camera memory for Esc / close restore
  let savedPreFocusPose = null;
  let focusAnchorPose = null;
  let userMovedDuringFocus = false;

  function setMode(nextMode) {
    if (mode === nextMode) return;
    mode = nextMode;
    if (mode === 'auto') {
      anim = null;
      velocity.set(0, 0, 0);
      activeViewKey = '';
      onViewChanged('');
    }
    onModeChanged(mode);
  }

  function interruptAutoTour() {
    if (mode === 'auto') setMode('free');
    onFirstInteract();
  }

  controls.addEventListener('start', () => {
    anim = null;
    interruptAutoTour();
  });

  controls.addEventListener('change', () => {
    clampInsideRoom(camera.position, !anim);
    if (focusAnchorPose && !anim) {
      if (camera.position.distanceTo(focusAnchorPose.pos) > 0.22 || controls.target.distanceTo(focusAnchorPose.target) > 0.22) {
        userMovedDuringFocus = true;
      }
    }
  });

  function startTransition(posArr, targetArr, fov = 44.0, dur = 0.56, onDone = null) {
    const endPos = clampInsideRoom(new THREE.Vector3(...posArr));
    const endTarget = new THREE.Vector3(...targetArr);
    anim = {
      t: 0, dur: Math.max(0.18, dur),
      p0: camera.position.clone(), p1: endPos,
      t0: controls.target.clone(), t1: endTarget,
      f0: camera.fov, f1: fov,
      onDone,
    };
  }

  function setPreset(key, instant = false) {
    const p = QUICK_VIEWS[key] || QUICK_VIEWS.overview;
    setMode('free');
    activeViewKey = key;
    onViewChanged(key);
    if (instant) {
      camera.fov = p.fov;
      camera.updateProjectionMatrix();
      camera.position.set(...p.pos);
      clampInsideRoom(camera.position);
      controls.target.set(...p.target);
      controls.update();
      anim = null;
      velocity.set(0, 0, 0);
      engine.updateDynamicLOD(true);
      return;
    }
    startTransition(p.pos, p.target, p.fov, 0.56);
  }

  function resetInitialView() {
    clearSavedFocusPose();
    setPreset('overview', false);
  }

  function walkToFloorPoint(worldPoint) {
    interruptAutoTour();
    const dest = clampInsideRoom(new THREE.Vector3(worldPoint.x, 1.58, worldPoint.z));
    const lookDir = new THREE.Vector3();
    camera.getWorldDirection(lookDir);
    lookDir.y = THREE.MathUtils.clamp(lookDir.y, -0.32, 0.18);
    lookDir.normalize();
    const newTarget = dest.clone().addScaledVector(lookDir, 2.4);

    walkRing.position.set(dest.x, 0.009, dest.z);
    walkRing.visible = true;
    ringPhase = 0;
    activeViewKey = '';
    onViewChanged('');
    if (focusAnchorPose) userMovedDuringFocus = true;

    const dur = THREE.MathUtils.clamp(camera.position.distanceTo(dest) * 0.28, 0.42, 1.10);
    startTransition([dest.x, dest.y, dest.z], [newTarget.x, newTarget.y, newTarget.z], 44.0, dur, () => {
      walkRing.visible = false;
    });
    return { x: Number(dest.x.toFixed(3)), y: Number(dest.y.toFixed(3)), z: Number(dest.z.toFixed(3)) };
  }

  function capturePoseSnapshot() {
    return { pos: camera.position.clone(), target: controls.target.clone(), fov: camera.fov };
  }

  function restorePoseSnapshot(pose, dur = 0.48) {
    if (!pose) return false;
    setMode('free');
    startTransition([pose.pos.x, pose.pos.y, pose.pos.z], [pose.target.x, pose.target.y, pose.target.z], pose.fov, dur);
    return true;
  }

  function focusOnEquipment(item) {
    interruptAutoTour();
    if (!savedPreFocusPose) savedPreFocusPose = capturePoseSnapshot();
    userMovedDuringFocus = false;

    const fp = item.focusPose;
    if (!fp) return { targetNdcX: 0 };
    const endPos = clampInsideRoom(new THREE.Vector3(...fp.pos));
    const endTarget = new THREE.Vector3(...fp.target);

    // Compute projected screen side of the item from the focused camera to pick smart dock side!
    const tmpCam = camera.clone();
    tmpCam.fov = fp.fov || 43.0;
    tmpCam.updateProjectionMatrix();
    tmpCam.position.copy(endPos);
    tmpCam.lookAt(endTarget);
    tmpCam.updateMatrixWorld();

    // Subtle framing offset: Seewo strictly straight-on frontal focus (no skew!); others keep clear margin
    let preferDock = 'right';
    if (item.productId === 'prod_seewo_interactive_panel') {
      preferDock = 'right';
    } else if (item.worldCenter) {
      const proj = new THREE.Vector3(...item.worldCenter).project(tmpCam);
      preferDock = proj.x >= 0.05 ? 'left' : 'right';
      // Gently nudge gaze opposite to card dock on desktop so subject sits cleanly in open viewport half
      if (window.innerWidth > 680) {
        const fwd = endTarget.clone().sub(endPos).normalize();
        const right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0, 1, 0)).normalize();
        const dist = endPos.distanceTo(endTarget);
        endTarget.addScaledVector(right, (preferDock === 'right' ? 1 : -1) * dist * 0.14);
      }
    }

    focusAnchorPose = { pos: endPos.clone(), target: endTarget.clone() };
    startTransition([endPos.x, endPos.y, endPos.z], [endTarget.x, endTarget.y, endTarget.z], fp.fov || 43.0, 0.54);
    return { preferDock };
  }

  function restoreAfterCardClose() {
    const shouldRestore = Boolean(savedPreFocusPose && !userMovedDuringFocus);
    const pose = savedPreFocusPose;
    savedPreFocusPose = null;
    focusAnchorPose = null;
    userMovedDuringFocus = false;
    if (shouldRestore && pose) {
      restorePoseSnapshot(pose, 0.46);
      return true;
    }
    return false;
  }

  function clearSavedFocusPose() {
    savedPreFocusPose = null;
    focusAnchorPose = null;
    userMovedDuringFocus = false;
  }

  function handleKeyDown(e) {
    if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if (['w', 'a', 's', 'd', 'q', 'e', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift'].includes(k)) {
      keys.add(k);
      interruptAutoTour();
    }
  }
  function handleKeyUp(e) {
    keys.delete(e.key.toLowerCase());
  }

  function stepMove(dx, dz) {
    interruptAutoTour();
    const prev = camera.position.clone();
    const next = clampInsideRoom(prev.clone().add(new THREE.Vector3(dx, 0, dz)));
    const actual = next.clone().sub(prev);
    camera.position.copy(next);
    controls.target.add(actual);
    if (focusAnchorPose && actual.lengthSq() > 0.0001) userMovedDuringFocus = true;
    return {
      moved: Number(actual.length().toFixed(4)),
      pos: [Number(camera.position.x.toFixed(3)), Number(camera.position.y.toFixed(3)), Number(camera.position.z.toFixed(3))],
    };
  }

  function updateAutoTour(dt) {
    const segDur = 5.2;
    const segCount = AUTO_TOUR_WAYPOINTS.length - 1;
    tourTime = (tourTime + dt) % (segDur * segCount);
    const segIdx = Math.floor(tourTime / segDur);
    const u = (tourTime - segIdx * segDur) / segDur;
    const s = u * u * (3 - 2 * u); // smoothstep easing
    const a = AUTO_TOUR_WAYPOINTS[segIdx];
    const b = AUTO_TOUR_WAYPOINTS[segIdx + 1];
    camera.position.set(
      THREE.MathUtils.lerp(a.pos[0], b.pos[0], s),
      THREE.MathUtils.lerp(a.pos[1], b.pos[1], s),
      THREE.MathUtils.lerp(a.pos[2], b.pos[2], s)
    );
    clampInsideRoom(camera.position);
    controls.target.set(
      THREE.MathUtils.lerp(a.target[0], b.target[0], s),
      THREE.MathUtils.lerp(a.target[1], b.target[1], s),
      THREE.MathUtils.lerp(a.target[2], b.target[2], s)
    );
    camera.fov = THREE.MathUtils.lerp(camera.fov, 44.0, Math.min(1, dt * 3));
    camera.updateProjectionMatrix();
  }

  function update(dt) {
    if (mode === 'auto') {
      updateAutoTour(dt);
      controls.update();
      return;
    }

    if (anim) {
      anim.t += dt / anim.dur;
      const s = Math.min(1, anim.t);
      const e = s < 0.5 ? 2 * s * s : 1 - Math.pow(-2 * s + 2, 2) / 2;
      camera.position.lerpVectors(anim.p0, anim.p1, e);
      clampInsideRoom(camera.position, false);
      controls.target.lerpVectors(anim.t0, anim.t1, e);
      camera.fov = THREE.MathUtils.lerp(anim.f0, anim.f1, e);
      camera.updateProjectionMatrix();
      if (s >= 1) {
        const cb = anim.onDone;
        anim = null;
        if (cb) cb();
      }
    }

    if (walkRing.visible) {
      ringPhase += dt * 4.2;
      const sc = 0.90 + Math.sin(ringPhase) * 0.12;
      walkRing.scale.set(sc, sc, 1);
    }

    // Smooth acceleration & deceleration for WASD / Arrow movement
    const desired = new THREE.Vector3();
    if (keys.size > 0) {
      anim = null;
      const fwd = new THREE.Vector3();
      camera.getWorldDirection(fwd);
      fwd.y = 0;
      if (fwd.lengthSq() > 1e-6) fwd.normalize();
      const right = new THREE.Vector3().crossVectors(fwd, camera.up).normalize();
      const mult = keys.has('shift') ? 1.55 : 1.0;
      if (keys.has('w') || keys.has('arrowup'))    desired.add(fwd);
      if (keys.has('s') || keys.has('arrowdown'))  desired.sub(fwd);
      if (keys.has('d') || keys.has('arrowright')) desired.add(right);
      if (keys.has('a') || keys.has('arrowleft'))  desired.sub(right);
      if (desired.lengthSq() > 1e-6) desired.normalize().multiplyScalar(MAX_SPEED * mult);
      if (keys.has('e')) desired.y += 1.0;
      if (keys.has('q')) desired.y -= 1.0;
    }

    const rate = desired.lengthSq() > 1e-6 ? ACCEL : DECEL;
    velocity.lerp(desired, Math.min(1, dt * rate));
    if (velocity.lengthSq() > 0.0004) {
      const prev = camera.position.clone();
      const next = clampInsideRoom(prev.clone().addScaledVector(velocity, dt));
      const actual = next.clone().sub(prev);
      camera.position.copy(next);
      controls.target.add(actual);
      if (focusAnchorPose && actual.lengthSq() > 0.00001) userMovedDuringFocus = true;
    } else if (desired.lengthSq() === 0) {
      velocity.set(0, 0, 0);
    }

    controls.update();
    clampInsideRoom(camera.position, !anim);
  }

  return {
    setPreset,
    resetInitialView,
    setMode,
    getMode: () => mode,
    walkToFloorPoint,
    focusOnEquipment,
    restoreAfterCardClose,
    clearSavedFocusPose,
    capturePoseSnapshot,
    restorePoseSnapshot,
    handleKeyDown,
    handleKeyUp,
    stepMove,
    update,
    getActiveView: () => activeViewKey,
    getPose: () => ({
      pos: [Number(camera.position.x.toFixed(3)), Number(camera.position.y.toFixed(3)), Number(camera.position.z.toFixed(3))],
      target: [Number(controls.target.x.toFixed(3)), Number(controls.target.y.toFixed(3)), Number(controls.target.z.toFixed(3))],
      fov: Number(camera.fov.toFixed(1)),
    }),
    isUserMovedDuringFocus: () => userMovedDuringFocus,
  };
}
