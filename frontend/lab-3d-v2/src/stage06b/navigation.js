import * as THREE from 'three';
import { LAYER_MAIN_ONLY } from './engine.js';

export const EYE_HEIGHT = 1.60;
export const MIN_PITCH_RAD = THREE.MathUtils.degToRad(-55);
export const MAX_PITCH_RAD = THREE.MathUtils.degToRad(35);
export const MIN_FOV = 35;
export const MAX_FOV = 60;
export const DEFAULT_FOV = 46;

// All 5 quick viewpoints strictly verified inside walkable safe zone (>=0.50m from walls, >=0.30m from obstacles, Y=1.60m)
export const QUICK_VIEWS = {
  overview: { label: '全景',         pos: [ 0.00, EYE_HEIGHT,  4.35], lookAt: [ 0.00, 1.32, -6.20], fov: 46.0 },
  student:  { label: '学生工位',     pos: [ 0.00, EYE_HEIGHT,  1.60], lookAt: [-2.26, 0.86,  0.76], fov: 45.0 },
  teacher:  { label: '教师演示区',   pos: [ 0.45, EYE_HEIGHT, -2.95], lookAt: [ 0.00, 0.82, -4.79], fov: 46.0 },
  cabinet:  { label: '仪器柜',       pos: [-3.25, EYE_HEIGHT,  4.20], lookAt: [-4.86, 1.24,  2.30], fov: 46.0 },
  seewo:    { label: '智慧教学设备', pos: [ 0.00, EYE_HEIGHT, -3.55], lookAt: [ 0.00, 1.72, -6.51], fov: 44.0 },
};

// Auto-tour waypoints inside verified walkable aisles (all legs A*-checked!)
const AUTO_TOUR_WAYPOINTS = [
  { pos: [ 0.00, EYE_HEIGHT,  4.35], lookAt: [ 0.00, 1.32, -6.20] },
  { pos: [ 0.00, EYE_HEIGHT,  1.40], lookAt: [-2.26, 0.90,  0.76] },
  { pos: [ 0.00, EYE_HEIGHT, -3.20], lookAt: [ 0.00, 1.30, -5.80] },
  { pos: [ 4.28, EYE_HEIGHT, -3.20], lookAt: [ 2.20, 0.95, -0.76] },
  { pos: [ 4.28, EYE_HEIGHT,  3.80], lookAt: [ 0.00, 1.20, -1.50] },
  { pos: [-3.25, EYE_HEIGHT,  4.15], lookAt: [-4.86, 1.22,  2.30] },
  { pos: [ 0.00, EYE_HEIGHT,  4.35], lookAt: [ 0.00, 1.32, -6.20] },
];

function yawPitchFromLook(fromPos, lookAtPos) {
  const dx = lookAtPos[0] - fromPos[0];
  const dy = lookAtPos[1] - fromPos[1];
  const dz = lookAtPos[2] - fromPos[2];
  const horiz = Math.max(1e-5, Math.hypot(dx, dz));
  // Three.js camera looks down -Z at yaw=0: forward = (-sin(yaw), 0, -cos(yaw))
  const yaw = Math.atan2(-dx, -dz);
  const pitch = THREE.MathUtils.clamp(Math.atan2(dy, horiz), MIN_PITCH_RAD, MAX_PITCH_RAD);
  return { yaw, pitch };
}

function shortestAngleDelta(from, to) {
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

export function createNavigation(engine, collision, { onViewChanged = () => {}, onModeChanged = () => {}, onFirstInteract = () => {} } = {}) {
  const { scene, camera, renderer } = engine;
  const dom = renderer.domElement;

  // Restrained floor click target ring
  const ringGeo = new THREE.RingGeometry(0.10, 0.145, 32);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x215de5, transparent: true, opacity: 0.72, side: THREE.DoubleSide, depthWrite: false });
  const walkRing = new THREE.Mesh(ringGeo, ringMat);
  walkRing.rotation.x = -Math.PI / 2;
  walkRing.position.set(0, 0.008, 0);
  walkRing.layers.set(LAYER_MAIN_ONLY);
  walkRing.renderOrder = 6;
  walkRing.visible = false;
  scene.add(walkRing);

  // First-person state (camera.position.y ALWAYS locked at EYE_HEIGHT = 1.60m!)
  let yaw = 0;
  let pitch = 0;
  let targetYaw = 0;
  let targetPitch = 0;
  let targetFov = DEFAULT_FOV;
  let mode = 'free'; // 'free' | 'auto'
  let activeViewKey = 'overview';

  // Path-following animation state (collision enforced EVERY single frame!)
  let pathAnim = null;
  let ringPhase = 0;
  let autoTourLeg = 0;

  // Smooth WASD velocity (acceleration + deceleration, NO Q/E!)
  const keys = new Set();
  const velX = { v: 0 }, velZ = { v: 0 };
  const MAX_SPEED = 2.10;
  const ACCEL = 10.0;
  const DECEL = 8.5;

  // Pre-focus camera pose memory for Esc / close restore
  let savedPreFocusPose = null;
  let focusAnchorPose = null;
  let userMovedDuringFocus = false;

  // Recorded A* detour history for verification & collision map plotting
  const recordedPaths = [];

  function applyCameraTransform() {
    camera.position.y = EYE_HEIGHT;
    pitch = THREE.MathUtils.clamp(pitch, MIN_PITCH_RAD, MAX_PITCH_RAD);
    camera.rotation.set(pitch, yaw, 0, 'YXZ');
  }

  function setMode(nextMode) {
    if (mode === nextMode) return;
    mode = nextMode;
    if (mode === 'auto') {
      pathAnim = null;
      velX.v = 0; velZ.v = 0;
      activeViewKey = '';
      onViewChanged('');
      autoTourLeg = 0;
      startNextAutoTourLeg();
    } else {
      pathAnim = null;
    }
    onModeChanged(mode);
  }

  function interruptAutoTour() {
    if (mode === 'auto') setMode('free');
    onFirstInteract();
  }

  // =========================================================================
  // FIRST-PERSON IN-PLACE LOOK (Mouse Left-Drag / 1-Finger Touch)
  // STRICTLY changes yaw/pitch ONLY — NEVER changes camera.position (X,Y,Z)!
  // =========================================================================
  const activeTouches = new Map();
  let lookDragId = null;
  let lastLookX = 0, lastLookY = 0;
  let lastPinchDist = null;
  const LOOK_SENS_MOUSE = 0.0032;
  const LOOK_SENS_TOUCH = 0.0044;

  dom.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (activeTouches.size === 1) {
      lookDragId = e.pointerId;
      lastLookX = e.clientX;
      lastLookY = e.clientY;
      lastPinchDist = null;
    } else if (activeTouches.size === 2) {
      lookDragId = null;
      const pts = Array.from(activeTouches.values());
      lastPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    }
  });

  dom.addEventListener('pointermove', (e) => {
    if (!activeTouches.has(e.pointerId)) return;
    activeTouches.set(e.pointerId, { x: e.clientX, y: e.clientY });

    // 2-finger pinch -> Pure FOV zoom ONLY (NEVER moves camera!)
    if (activeTouches.size === 2) {
      const pts = Array.from(activeTouches.values());
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      if (lastPinchDist !== null) {
        const delta = (lastPinchDist - dist) * 0.08;
        adjustFov(delta);
      }
      lastPinchDist = dist;
      return;
    }

    if (e.pointerId !== lookDragId) return;
    const dx = e.clientX - lastLookX;
    const dy = e.clientY - lastLookY;
    lastLookX = e.clientX;
    lastLookY = e.clientY;
    if (Math.abs(dx) + Math.abs(dy) < 0.5) return;

    pathAnim = null;
    interruptAutoTour();

    const sens = e.pointerType === 'touch' ? LOOK_SENS_TOUCH : LOOK_SENS_MOUSE;
    // First-person intuitive drag: LEFT (dx<0) turns left (yaw+), RIGHT (dx>0) turns right (yaw-), UP (dy<0) looks up (pitch+), DOWN (dy>0) looks down (pitch-)
    targetYaw -= dx * sens;
    targetPitch = THREE.MathUtils.clamp(targetPitch - dy * sens, MIN_PITCH_RAD, MAX_PITCH_RAD);

    if (focusAnchorPose && (Math.abs(shortestAngleDelta(focusAnchorPose.yaw, targetYaw)) > 0.20 || Math.abs(focusAnchorPose.pitch - targetPitch) > 0.16)) {
      userMovedDuringFocus = true;
    }
  });

  function releasePointer(e) {
    activeTouches.delete(e.pointerId);
    if (e.pointerId === lookDragId) lookDragId = null;
    if (activeTouches.size < 2) lastPinchDist = null;
  }
  dom.addEventListener('pointerup', releasePointer);
  dom.addEventListener('pointercancel', releasePointer);
  dom.addEventListener('pointerleave', releasePointer);

  // Pure FOV Wheel Zoom (35°–60°, ZERO camera position movement!)
  function adjustFov(deltaDeg) {
    interruptAutoTour();
    targetFov = THREE.MathUtils.clamp(targetFov + deltaDeg, MIN_FOV, MAX_FOV);
  }

  dom.addEventListener('wheel', (e) => {
    e.preventDefault();
    const step = Math.sign(e.deltaY) * Math.min(4.5, Math.max(1.8, Math.abs(e.deltaY) * 0.025));
    adjustFov(step);
  }, { passive: false });

  // =========================================================================
  // UNIFIED COLLISION-SAFE PATH NAVIGATION (A* Detour + Per-Frame Volumetric Collision!)
  // =========================================================================
  function navigateTo(goalPos, lookAtOrAngles, goalFov = DEFAULT_FOV, { speed = 2.6, minDur = 0.45, maxDur = 2.4, label = '', onDone = null } = {}) {
    const startX = camera.position.x;
    const startZ = camera.position.z;
    const { path, usedDetour, reachable } = collision.findSafePath(startX, startZ, goalPos[0], goalPos[2]);
    if (!reachable || path.length === 0) return { reachable: false, usedDetour: false, path: [] };

    const endPt = path[path.length - 1];
    let endYaw, endPitch;
    if (Array.isArray(lookAtOrAngles)) {
      const yp = yawPitchFromLook([endPt.x, EYE_HEIGHT, endPt.z], lookAtOrAngles);
      endYaw = yp.yaw;
      endPitch = yp.pitch;
    } else if (lookAtOrAngles && typeof lookAtOrAngles.yaw === 'number') {
      endYaw = lookAtOrAngles.yaw;
      endPitch = THREE.MathUtils.clamp(lookAtOrAngles.pitch, MIN_PITCH_RAD, MAX_PITCH_RAD);
    } else {
      endYaw = targetYaw;
      endPitch = targetPitch;
    }

    // Build cumulative arc-length table along safe A* polyline
    const cumLen = [0];
    for (let i = 1; i < path.length; i++) {
      cumLen.push(cumLen[i - 1] + Math.hypot(path[i].x - path[i - 1].x, path[i].z - path[i - 1].z));
    }
    const totalLen = cumLen[cumLen.length - 1];
    const dur = totalLen < 0.05 ? minDur : THREE.MathUtils.clamp(totalLen / speed, minDur, maxDur);

    if (label || usedDetour) {
      recordedPaths.push({
        label: label || (usedDetour ? 'detour' : 'direct'),
        usedDetour,
        lengthM: Number(totalLen.toFixed(2)),
        points: path.map((pt) => [Number(pt.x.toFixed(3)), Number(pt.z.toFixed(3))]),
      });
      if (recordedPaths.length > 20) recordedPaths.shift();
    }

    const clampedFov = THREE.MathUtils.clamp(goalFov, MIN_FOV, MAX_FOV);
    pathAnim = {
      t: 0,
      dur,
      path,
      cumLen,
      totalLen,
      yaw0: yaw,
      dYaw: shortestAngleDelta(yaw, endYaw),
      pitch0: pitch,
      pitch1: endPitch,
      fov0: camera.fov,
      fov1: clampedFov,
      onDone,
    };
    targetYaw = yaw + pathAnim.dYaw;
    targetPitch = endPitch;
    targetFov = clampedFov;

    return { reachable: true, usedDetour, path };
  }

  function startNextAutoTourLeg() {
    if (mode !== 'auto') return;
    const wp = AUTO_TOUR_WAYPOINTS[autoTourLeg % AUTO_TOUR_WAYPOINTS.length];
    autoTourLeg = (autoTourLeg + 1) % AUTO_TOUR_WAYPOINTS.length;
    navigateTo(wp.pos, wp.lookAt, DEFAULT_FOV, {
      speed: 1.35, minDur: 1.8, maxDur: 4.5, label: `autotour_${autoTourLeg}`,
      onDone: () => { if (mode === 'auto') startNextAutoTourLeg(); },
    });
  }

  function setPreset(key, instant = false) {
    const p = QUICK_VIEWS[key] || QUICK_VIEWS.overview;
    setMode('free');
    activeViewKey = key;
    onViewChanged(key);

    const safe = collision.projectToWalkable(p.pos[0], p.pos[2]);
    const yp = yawPitchFromLook([safe.x, EYE_HEIGHT, safe.z], p.lookAt);

    if (instant) {
      camera.position.set(safe.x, EYE_HEIGHT, safe.z);
      yaw = targetYaw = yp.yaw;
      pitch = targetPitch = yp.pitch;
      camera.fov = targetFov = THREE.MathUtils.clamp(p.fov, MIN_FOV, MAX_FOV);
      camera.updateProjectionMatrix();
      applyCameraTransform();
      pathAnim = null;
      velX.v = 0; velZ.v = 0;
      engine.updateDynamicLOD(true);
      return;
    }
    navigateTo([safe.x, EYE_HEIGHT, safe.z], p.lookAt, p.fov, { speed: 2.9, minDur: 0.45, maxDur: 2.2, label: `preset_${key}` });
  }

  function resetInitialView() {
    clearSavedFocusPose();
    setPreset('overview', false);
  }

  function walkToFloorPoint(worldPoint) {
    interruptAutoTour();
    const safe = collision.projectToWalkable(worldPoint.x, worldPoint.z, camera.position.x, camera.position.z);
    walkRing.position.set(safe.x, 0.009, safe.z);
    walkRing.visible = true;
    ringPhase = 0;
    activeViewKey = '';
    onViewChanged('');
    if (focusAnchorPose) userMovedDuringFocus = true;

    const res = navigateTo([safe.x, EYE_HEIGHT, safe.z], null, targetFov, {
      speed: 2.4, minDur: 0.38, maxDur: 2.4, label: 'floor_walk',
      onDone: () => { walkRing.visible = false; },
    });
    return { x: Number(safe.x.toFixed(3)), y: EYE_HEIGHT, z: Number(safe.z.toFixed(3)), usedDetour: res.usedDetour };
  }

  function capturePoseSnapshot() {
    return { x: camera.position.x, z: camera.position.z, yaw, pitch, fov: camera.fov };
  }

  function restorePoseSnapshot(pose) {
    if (!pose) return false;
    setMode('free');
    navigateTo([pose.x, EYE_HEIGHT, pose.z], { yaw: pose.yaw, pitch: pose.pitch }, pose.fov, {
      speed: 2.9, minDur: 0.42, maxDur: 2.2, label: 'restore_pose',
    });
    return true;
  }

  function focusOnEquipment(item) {
    interruptAutoTour();
    if (!savedPreFocusPose) savedPreFocusPose = capturePoseSnapshot();
    userMovedDuringFocus = false;

    const fp = item.focusPose;
    if (!fp) return { preferDock: 'right' };

    const safe = collision.projectToWalkable(fp.pos[0], fp.pos[2], camera.position.x, camera.position.z);
    const lookTarget = [...fp.target];
    const focusFov = THREE.MathUtils.clamp(fp.fov || 44.0, MIN_FOV, MAX_FOV);

    // Smart dock side determination
    const tmpCam = camera.clone();
    tmpCam.fov = focusFov;
    tmpCam.updateProjectionMatrix();
    tmpCam.position.set(safe.x, EYE_HEIGHT, safe.z);
    const baseYp = yawPitchFromLook([safe.x, EYE_HEIGHT, safe.z], lookTarget);
    tmpCam.rotation.set(baseYp.pitch, baseYp.yaw, 0, 'YXZ');
    tmpCam.updateMatrixWorld();

    let preferDock = 'right';
    if (item.productId === 'prod_seewo_interactive_panel') {
      preferDock = 'right';
    } else if (item.worldCenter) {
      const proj = new THREE.Vector3(...item.worldCenter).project(tmpCam);
      preferDock = proj.x >= 0.05 ? 'left' : 'right';
    }

    // Subtle yaw offset on desktop (NOT for Seewo straight-on frontal focus!) so subject stays cleanly clear of card
    let finalYaw = baseYp.yaw;
    if (window.innerWidth > 680 && item.productId !== 'prod_seewo_interactive_panel') {
      finalYaw += (preferDock === 'right' ? -0.09 : 0.09);
    }

    focusAnchorPose = { x: safe.x, z: safe.z, yaw: finalYaw, pitch: baseYp.pitch };
    navigateTo([safe.x, EYE_HEIGHT, safe.z], { yaw: finalYaw, pitch: baseYp.pitch }, focusFov, {
      speed: 2.8, minDur: 0.45, maxDur: 2.2, label: `focus_${item.productId || item.categoryKey}`,
    });
    return { preferDock };
  }

  function restoreAfterCardClose() {
    const shouldRestore = Boolean(savedPreFocusPose && !userMovedDuringFocus);
    const pose = savedPreFocusPose;
    savedPreFocusPose = null;
    focusAnchorPose = null;
    userMovedDuringFocus = false;
    if (shouldRestore && pose) {
      restorePoseSnapshot(pose);
      return true;
    }
    return false;
  }

  function clearSavedFocusPose() {
    savedPreFocusPose = null;
    focusAnchorPose = null;
    userMovedDuringFocus = false;
  }

  // Keyboard movement: WASD + Arrow keys ONLY (Q/E vertical movement COMPLETELY REMOVED!)
  function handleKeyDown(e) {
    if (e.target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return;
    const k = e.key.toLowerCase();
    if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift'].includes(k)) {
      keys.add(k);
      pathAnim = null;
      interruptAutoTour();
    }
  }
  function handleKeyUp(e) {
    keys.delete(e.key.toLowerCase());
  }

  function stepMove(dx, dz) {
    pathAnim = null;
    interruptAutoTour();
    const res = collision.sweepMove(camera.position.x, camera.position.z, camera.position.x + dx, camera.position.z + dz);
    const moved = Math.hypot(res.x - camera.position.x, res.z - camera.position.z);
    camera.position.set(res.x, EYE_HEIGHT, res.z);
    applyCameraTransform();
    if (focusAnchorPose && moved > 0.01) userMovedDuringFocus = true;
    return {
      moved: Number(moved.toFixed(4)),
      pos: [Number(camera.position.x.toFixed(3)), EYE_HEIGHT, Number(camera.position.z.toFixed(3))],
      minWallDist: Number(collision.minWallDistance(res.x, res.z).toFixed(3)),
      minObsDist: Number(collision.minObstacleDistance(res.x, res.z).toFixed(3)),
      valid: collision.isPointValid(res.x, res.z, 0.002),
    };
  }

  function setLookAngles(newYawDeg, newPitchDeg) {
    pathAnim = null;
    const yRad = THREE.MathUtils.degToRad(newYawDeg);
    const pRad = THREE.MathUtils.clamp(THREE.MathUtils.degToRad(newPitchDeg), MIN_PITCH_RAD, MAX_PITCH_RAD);
    yaw = targetYaw = yRad;
    pitch = targetPitch = pRad;
    applyCameraTransform();
  }

  function setFov(deg, instant = false) {
    targetFov = THREE.MathUtils.clamp(deg, MIN_FOV, MAX_FOV);
    if (instant) {
      camera.fov = targetFov;
      camera.updateProjectionMatrix();
    }
  }

  // Advance physics by arbitrary dt (also usable for simulated dt=0.25s low-FPS anti-tunnel testing!)
  function update(dt) {
    const safeDt = Math.min(Math.max(dt, 0.001), 0.30);

    // 1. Path animation (STRICTLY enforces volumetric collision on EVERY single frame!)
    if (pathAnim) {
      pathAnim.t += safeDt / pathAnim.dur;
      const s = Math.min(1, pathAnim.t);
      const ease = s < 0.5 ? 2 * s * s : 1 - Math.pow(-2 * s + 2, 2) / 2;

      if (pathAnim.totalLen > 1e-4) {
        const targetDist = pathAnim.totalLen * ease;
        let seg = 1;
        while (seg < pathAnim.cumLen.length - 1 && pathAnim.cumLen[seg] < targetDist) seg++;
        const segLen = Math.max(1e-5, pathAnim.cumLen[seg] - pathAnim.cumLen[seg - 1]);
        const u = THREE.MathUtils.clamp((targetDist - pathAnim.cumLen[seg - 1]) / segLen, 0, 1);
        const ax = pathAnim.path[seg - 1].x, az = pathAnim.path[seg - 1].z;
        const bx = pathAnim.path[seg].x, bz = pathAnim.path[seg].z;
        const desiredX = ax + (bx - ax) * u;
        const desiredZ = az + (bz - az) * u;

        // Volumetric collision ENFORCED on every animation frame!
        const res = collision.sweepMove(camera.position.x, camera.position.z, desiredX, desiredZ);
        camera.position.set(res.x, EYE_HEIGHT, res.z);
      }

      yaw = pathAnim.yaw0 + pathAnim.dYaw * ease;
      pitch = THREE.MathUtils.clamp(THREE.MathUtils.lerp(pathAnim.pitch0, pathAnim.pitch1, ease), MIN_PITCH_RAD, MAX_PITCH_RAD);
      targetYaw = yaw;
      targetPitch = pitch;
      camera.fov = THREE.MathUtils.clamp(THREE.MathUtils.lerp(pathAnim.fov0, pathAnim.fov1, ease), MIN_FOV, MAX_FOV);
      targetFov = camera.fov;
      camera.updateProjectionMatrix();
      applyCameraTransform();

      if (s >= 1) {
        const cb = pathAnim.onDone;
        pathAnim = null;
        if (cb) cb();
      }
    } else {
      // 2. Smooth first-person look damping (position 100% untouched!)
      const lookLerp = Math.min(1, safeDt * 18);
      yaw += shortestAngleDelta(yaw, targetYaw) * lookLerp;
      pitch = THREE.MathUtils.clamp(pitch + (targetPitch - pitch) * lookLerp, MIN_PITCH_RAD, MAX_PITCH_RAD);

      // 3. Smooth pure-FOV zoom damping (position 100% untouched!)
      if (Math.abs(camera.fov - targetFov) > 0.01) {
        camera.fov = THREE.MathUtils.clamp(camera.fov + (targetFov - camera.fov) * Math.min(1, safeDt * 14), MIN_FOV, MAX_FOV);
        camera.updateProjectionMatrix();
      }

      // 4. Smooth WASD / Arrow horizontal movement with sub-stepped volumetric collision
      let moveFwd = 0, moveRight = 0;
      if (keys.has('w') || keys.has('arrowup'))    moveFwd += 1;
      if (keys.has('s') || keys.has('arrowdown'))  moveFwd -= 1;
      if (keys.has('d') || keys.has('arrowright')) moveRight += 1;
      if (keys.has('a') || keys.has('arrowleft'))  moveRight -= 1;

      let desVx = 0, desVz = 0;
      if (moveFwd !== 0 || moveRight !== 0) {
        const len = Math.hypot(moveFwd, moveRight);
        moveFwd /= len; moveRight /= len;
        const mult = keys.has('shift') ? 1.55 : 1.0;
        const fwdX = -Math.sin(yaw), fwdZ = -Math.cos(yaw);
        const rgtX =  Math.cos(yaw), rgtZ = -Math.sin(yaw);
        desVx = (fwdX * moveFwd + rgtX * moveRight) * MAX_SPEED * mult;
        desVz = (fwdZ * moveFwd + rgtZ * moveRight) * MAX_SPEED * mult;
      }
      const rate = (desVx !== 0 || desVz !== 0) ? ACCEL : DECEL;
      const alpha = Math.min(1, safeDt * rate);
      velX.v += (desVx - velX.v) * alpha;
      velZ.v += (desVz - velZ.v) * alpha;

      if (Math.hypot(velX.v, velZ.v) > 0.005) {
        const res = collision.sweepMove(
          camera.position.x, camera.position.z,
          camera.position.x + velX.v * safeDt,
          camera.position.z + velZ.v * safeDt
        );
        const moved = Math.hypot(res.x - camera.position.x, res.z - camera.position.z);
        camera.position.set(res.x, EYE_HEIGHT, res.z);
        if (focusAnchorPose && moved > 0.005) userMovedDuringFocus = true;
      } else if (desVx === 0 && desVz === 0) {
        velX.v = 0; velZ.v = 0;
      }

      applyCameraTransform();
    }

    if (walkRing.visible) {
      ringPhase += safeDt * 4.2;
      const sc = 0.90 + Math.sin(ringPhase) * 0.12;
      walkRing.scale.set(sc, sc, 1);
    }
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
    setLookAngles,
    setFov,
    adjustFov,
    navigateTo,
    update,
    isAnimating: () => Boolean(pathAnim),
    getActiveView: () => activeViewKey,
    getRecordedPaths: () => recordedPaths.slice(),
    getPose: () => ({
      pos: [Number(camera.position.x.toFixed(4)), Number(camera.position.y.toFixed(4)), Number(camera.position.z.toFixed(4))],
      yawDeg: Number(THREE.MathUtils.radToDeg(yaw).toFixed(2)),
      pitchDeg: Number(THREE.MathUtils.radToDeg(pitch).toFixed(2)),
      fov: Number(camera.fov.toFixed(2)),
      minWallDist: Number(collision.minWallDistance(camera.position.x, camera.position.z).toFixed(3)),
      minObsDist: Number(collision.minObstacleDistance(camera.position.x, camera.position.z).toFixed(3)),
      valid: collision.isPointValid(camera.position.x, camera.position.z, 0.002),
    }),
  };
}
