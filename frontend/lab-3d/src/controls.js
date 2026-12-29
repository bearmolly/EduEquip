/**
 * First-Person Walk & Look Controller + Auto-Pathing + Mobile Virtual Joystick + State Restore.
 * Supports:
 *   - Desktop: WASD movement, mouse drag look, Arrow keys look, wheel zoom, click floor to walk.
 *   - Mobile: Left virtual joystick, right-area drag look, tap select, two-finger pinch zoom.
 *   - Smooth path-guided auto-navigation that can be interrupted immediately by any user input.
 */
import * as THREE from 'three';
import { EYE_HEIGHT, resolveCollision, findWalkPath } from './navigation.js';

const PITCH_MIN = THREE.MathUtils.degToRad(-55);
const PITCH_MAX = THREE.MathUtils.degToRad(52);
const FOV_MIN = 30;
const FOV_MAX = 72;

export function shortestAngleDelta(from, to) {
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d < -Math.PI) d += Math.PI * 2;
  return d;
}

export class LabController {
  constructor(camera, domElement, callbacks = {}) {
    this.camera = camera;
    this.dom = domElement;
    this.callbacks = callbacks;

    this.yaw = 0;
    this.pitch = 0;
    this.eyeHeight = EYE_HEIGHT;
    this.paused = false;

    this.keys = new Set();
    this.activePointers = new Map();
    this.dragOrigin = null;
    this.dragMoved = false;
    this.pinchDist = 0;

    // Virtual joystick vector (-1..+1)
    this.joyX = 0;
    this.joyY = 0;

    // Active path-guided navigation / camera transition
    this.nav = null;

    this._bindEvents();
  }

  setPose(pos, target, fov = 54) {
    this.nav = null;
    const clamped = resolveCollision(pos[0], pos[2]);
    this.camera.position.set(clamped.x, pos[1] ?? this.eyeHeight, clamped.z);
    this.lookAtPoint(target[0], target[1], target[2]);
    this.camera.fov = THREE.MathUtils.clamp(fov, FOV_MIN, FOV_MAX);
    this.camera.updateProjectionMatrix();
  }

  lookAtPoint(tx, ty, tz) {
    const dx = tx - this.camera.position.x;
    const dy = ty - this.camera.position.y;
    const dz = tz - this.camera.position.z;
    const horiz = Math.max(1e-4, Math.hypot(dx, dz));
    this.yaw = Math.atan2(-dx, -dz);
    this.pitch = THREE.MathUtils.clamp(Math.atan2(dy, horiz), PITCH_MIN, PITCH_MAX);
    this._applyRotation();
  }

  getStateSnapshot() {
    return {
      position: [this.camera.position.x, this.camera.position.y, this.camera.position.z],
      yaw: this.yaw,
      pitch: this.pitch,
      fov: this.camera.fov,
    };
  }

  restoreStateSmooth(snap, duration = 0.55, onComplete = null) {
    if (!snap) return;
    this.nav = {
      type: 'restore',
      startPos: this.camera.position.clone(),
      endPos: new THREE.Vector3(...snap.position),
      startYaw: this.yaw,
      endYaw: snap.yaw,
      startPitch: this.pitch,
      endPitch: snap.pitch,
      startFov: this.camera.fov,
      endFov: snap.fov,
      elapsed: 0,
      duration,
      onComplete,
    };
  }

  /**
   * Smoothly walk along A* corridor path to target (x, y, z) and orient to lookAt.
   */
  navigateTo(destPos, lookTarget = null, opts = {}) {
    const { fov = null, speed = 2.6, onComplete = null } = opts;
    const path2d = findWalkPath(this.camera.position.x, this.camera.position.z, destPos[0], destPos[2]);
    const segLens = [];
    let totalLen = 0;
    for (let i = 0; i < path2d.length - 1; i++) {
      const l = path2d[i].distanceTo(path2d[i + 1]);
      segLens.push(l);
      totalLen += l;
    }

    const endY = destPos[1] ?? this.eyeHeight;
    let endYaw = this.yaw;
    let endPitch = this.pitch;
    if (lookTarget) {
      const endPt = path2d[path2d.length - 1];
      const dx = lookTarget[0] - endPt.x;
      const dy = lookTarget[1] - endY;
      const dz = lookTarget[2] - endPt.y;
      endYaw = Math.atan2(-dx, -dz);
      endPitch = THREE.MathUtils.clamp(Math.atan2(dy, Math.max(1e-4, Math.hypot(dx, dz))), PITCH_MIN, PITCH_MAX);
    }

    const duration = Math.max(0.45, totalLen / speed);
    this.nav = {
      type: 'path',
      path2d,
      segLens,
      totalLen,
      startY: this.camera.position.y,
      endY,
      startYaw: this.yaw,
      endYaw,
      startPitch: this.pitch,
      endPitch,
      startFov: this.camera.fov,
      endFov: fov ?? this.camera.fov,
      hasLookTarget: Boolean(lookTarget),
      elapsed: 0,
      duration,
      onComplete,
    };
  }

  cancelNavigation() {
    if (this.nav) {
      this.nav = null;
      this.callbacks.onNavCancel?.();
    }
  }

  zoomBy(deltaFov) {
    this.cancelNavigation();
    this.camera.fov = THREE.MathUtils.clamp(this.camera.fov + deltaFov, FOV_MIN, FOV_MAX);
    this.camera.updateProjectionMatrix();
  }

  setJoystick(jx, jy) {
    this.joyX = jx;
    this.joyY = jy;
    if (Math.hypot(jx, jy) > 0.05) this.cancelNavigation();
  }

  _applyRotation() {
    this.camera.rotation.order = 'YXZ';
    this.camera.rotation.y = this.yaw;
    this.camera.rotation.x = this.pitch;
    this.camera.rotation.z = 0;
  }

  _bindEvents() {
    this._onKeyDown = (e) => {
      if (this.paused) return;
      const code = e.code;
      if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(code)) {
        this.keys.add(code);
        this.cancelNavigation();
      }
    };
    this._onKeyUp = (e) => {
      this.keys.delete(e.code);
    };
    this._onBlur = () => {
      this.keys.clear();
      this.activePointers.clear();
      this.joyX = 0;
      this.joyY = 0;
    };

    this._onPointerDown = (e) => {
      if (this.paused || e.button !== 0) return;
      this.dom.setPointerCapture?.(e.pointerId);
      const pt = { x: e.clientX, y: e.clientY, pointerType: e.pointerType };
      this.activePointers.set(e.pointerId, pt);
      if (this.activePointers.size === 1) {
        this.dragOrigin = { x: e.clientX, y: e.clientY };
        this.dragMoved = false;
      } else if (this.activePointers.size === 2) {
        this.dragOrigin = null;
        this.dragMoved = true;
        this.pinchDist = this._getPinchDist();
      }
    };

    this._onPointerMove = (e) => {
      if (this.paused) return;
      const prev = this.activePointers.get(e.pointerId);
      if (!prev) {
        if (e.pointerType === 'mouse') {
          this.callbacks.onHover?.(e.clientX, e.clientY);
        }
        return;
      }
      const dx = e.clientX - prev.x;
      const dy = e.clientY - prev.y;
      prev.x = e.clientX;
      prev.y = e.clientY;

      if (this.activePointers.size === 1) {
        if (this.dragOrigin && Math.hypot(e.clientX - this.dragOrigin.x, e.clientY - this.dragOrigin.y) > 6) {
          this.dragMoved = true;
          this.cancelNavigation();
        }
        if (this.dragMoved) {
          const sens = 0.0030 * (this.camera.fov / 54);
          this.yaw -= dx * sens;
          this.pitch = THREE.MathUtils.clamp(this.pitch - dy * sens, PITCH_MIN, PITCH_MAX);
          this._applyRotation();
        }
      } else if (this.activePointers.size === 2) {
        const d = this._getPinchDist();
        if (this.pinchDist > 1 && d > 1) {
          const ratio = this.pinchDist / d;
          this.zoomBy((ratio - 1) * 32);
        }
        this.pinchDist = d;
      }
    };

    this._onPointerUp = (e) => {
      const hadSingle = this.activePointers.size === 1 && this.activePointers.has(e.pointerId);
      const wasClick = hadSingle && !this.dragMoved && !this.paused;
      this.activePointers.delete(e.pointerId);
      if (this.activePointers.size === 0) {
        this.dragOrigin = null;
        this.dragMoved = false;
      }
      if (wasClick) {
        this.callbacks.onClick?.(e.clientX, e.clientY, e.pointerType);
      }
    };

    this._onPointerCancel = (e) => {
      this.activePointers.delete(e.pointerId);
      if (this.activePointers.size === 0) {
        this.dragOrigin = null;
        this.dragMoved = false;
      }
    };

    this._onWheel = (e) => {
      if (this.paused) return;
      e.preventDefault();
      const delta = THREE.MathUtils.clamp(e.deltaY * 0.032, -5, 5);
      this.zoomBy(delta);
    };

    window.addEventListener('keydown', this._onKeyDown);
    window.addEventListener('keyup', this._onKeyUp);
    window.addEventListener('blur', this._onBlur);
    this.dom.addEventListener('pointerdown', this._onPointerDown);
    this.dom.addEventListener('pointermove', this._onPointerMove);
    this.dom.addEventListener('pointerup', this._onPointerUp);
    this.dom.addEventListener('pointercancel', this._onPointerCancel);
    this.dom.addEventListener('wheel', this._onWheel, { passive: false });
  }

  _getPinchDist() {
    const [a, b] = this.activePointers.values();
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  update(dt) {
    if (this.paused) return;
    const clampedDt = Math.min(dt, 0.08);

    // 1. Active auto-navigation / smooth camera restore
    if (this.nav) {
      const n = this.nav;
      n.elapsed += clampedDt;
      const rawT = Math.min(1, n.elapsed / n.duration);
      const ease = rawT < 0.5 ? 2 * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 2) / 2;

      if (n.type === 'restore') {
        this.camera.position.lerpVectors(n.startPos, n.endPos, ease);
        this.yaw = n.startYaw + shortestAngleDelta(n.startYaw, n.endYaw) * ease;
        this.pitch = THREE.MathUtils.lerp(n.startPitch, n.endPitch, ease);
        this.camera.fov = THREE.MathUtils.lerp(n.startFov, n.endFov, ease);
        this.camera.updateProjectionMatrix();
        this._applyRotation();
      } else if (n.type === 'path') {
        // Sample position along smooth polyline
        const targetDist = n.totalLen * ease;
        let acc = 0;
        let px = n.path2d[n.path2d.length - 1].x;
        let pz = n.path2d[n.path2d.length - 1].y;
        let segDirX = 0;
        let segDirZ = -1;
        for (let i = 0; i < n.segLens.length; i++) {
          const sl = n.segLens[i];
          if (acc + sl >= targetDist || i === n.segLens.length - 1) {
            const localT = sl > 1e-4 ? THREE.MathUtils.clamp((targetDist - acc) / sl, 0, 1) : 1;
            const a = n.path2d[i];
            const b = n.path2d[i + 1];
            px = THREE.MathUtils.lerp(a.x, b.x, localT);
            pz = THREE.MathUtils.lerp(a.y, b.y, localT);
            segDirX = b.x - a.x;
            segDirZ = b.y - a.y;
            break;
          }
          acc += sl;
        }
        const safe = resolveCollision(px, pz);
        this.camera.position.set(safe.x, THREE.MathUtils.lerp(n.startY, n.endY, ease), safe.z);

        // Smoothly orient toward walking direction mid-walk, then smoothly align onto final target
        if (n.hasLookTarget) {
          this.yaw = n.startYaw + shortestAngleDelta(n.startYaw, n.endYaw) * ease;
          this.pitch = THREE.MathUtils.lerp(n.startPitch, n.endPitch, ease);
        } else if (Math.hypot(segDirX, segDirZ) > 0.05) {
          const walkYaw = Math.atan2(-segDirX, -segDirZ);
          this.yaw += shortestAngleDelta(this.yaw, walkYaw) * Math.min(1, clampedDt * 4.0);
        }
        this.camera.fov = THREE.MathUtils.lerp(n.startFov, n.endFov, ease);
        this.camera.updateProjectionMatrix();
        this._applyRotation();
      }

      if (rawT >= 1) {
        const cb = n.onComplete;
        this.nav = null;
        cb?.();
      }
      return;
    }

    // 2. Arrow keys look-around
    const rotSpeed = 1.45;
    if (this.keys.has('ArrowLeft')) this.yaw += rotSpeed * clampedDt;
    if (this.keys.has('ArrowRight')) this.yaw -= rotSpeed * clampedDt;
    if (this.keys.has('ArrowUp')) this.pitch = THREE.MathUtils.clamp(this.pitch + rotSpeed * 0.8 * clampedDt, PITCH_MIN, PITCH_MAX);
    if (this.keys.has('ArrowDown')) this.pitch = THREE.MathUtils.clamp(this.pitch - rotSpeed * 0.8 * clampedDt, PITCH_MIN, PITCH_MAX);

    // 3. WASD + Virtual Joystick horizontal movement (no vertical bobbing, strict collision!)
    let moveFwd = 0;
    let moveRight = 0;
    if (this.keys.has('KeyW')) moveFwd += 1;
    if (this.keys.has('KeyS')) moveFwd -= 1;
    if (this.keys.has('KeyD')) moveRight += 1;
    if (this.keys.has('KeyA')) moveRight -= 1;

    moveFwd += -this.joyY;
    moveRight += this.joyX;

    const mag = Math.hypot(moveFwd, moveRight);
    if (mag > 0.01) {
      const clampedMag = Math.min(1, mag);
      const nf = (moveFwd / mag) * clampedMag;
      const nr = (moveRight / mag) * clampedMag;
      const walkSpeed = 2.45;
      const sinY = Math.sin(this.yaw);
      const cosY = Math.cos(this.yaw);
      // Forward vector in Three.js for camera yaw: (-sin(yaw), 0, -cos(yaw)); Right: (cos(yaw), 0, -sin(yaw))
      const dx = (-sinY * nf + cosY * nr) * walkSpeed * clampedDt;
      const dz = (-cosY * nf - sinY * nr) * walkSpeed * clampedDt;
      const next = resolveCollision(this.camera.position.x + dx, this.camera.position.z + dz);
      this.camera.position.x = next.x;
      this.camera.position.z = next.z;
    }

    // Keep natural eye height gently restored after low look-down poses
    if (Math.abs(this.camera.position.y - this.eyeHeight) > 0.005) {
      this.camera.position.y = THREE.MathUtils.lerp(this.camera.position.y, this.eyeHeight, Math.min(1, clampedDt * 5.0));
    }
    this._applyRotation();
  }

  dispose() {
    window.removeEventListener('keydown', this._onKeyDown);
    window.removeEventListener('keyup', this._onKeyUp);
    window.removeEventListener('blur', this._onBlur);
    this.dom.removeEventListener('pointerdown', this._onPointerDown);
    this.dom.removeEventListener('pointermove', this._onPointerMove);
    this.dom.removeEventListener('pointerup', this._onPointerUp);
    this.dom.removeEventListener('pointercancel', this._onPointerCancel);
    this.dom.removeEventListener('wheel', this._onWheel);
  }
}
