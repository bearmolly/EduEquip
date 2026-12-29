/**
 * Occlusion-Aware 3D Entity Picking & Subtle Hover Outline for EduEquip 3D ChemLab.
 * Raycasts against ALL scene meshes (walls, doors, desks, equipment) sorted by distance.
 * Only selects an equipment instance if it is the FIRST solid hit (cannot click through walls or occluders!).
 */
import * as THREE from 'three';

const INSTANCE_RE = /^(station|arm|kit|desk|board|cabinet)_\d{2}$/;

export function findInstanceAncestor(object) {
  let cur = object;
  let subHint = null;
  while (cur) {
    const n = cur.name || '';
    if (!subHint) {
      if (/_Beaker/i.test(n)) subHint = 'beaker';
      else if (/_Rack|_Tube/i.test(n)) subHint = 'rack';
      else if (/_ConicalFlask|_Flask/i.test(n)) subHint = 'flask';
      else if (/_RetortStand/i.test(n)) subHint = 'retort';
    }
    if (INSTANCE_RE.test(n)) {
      return { instanceId: n, root: cur, subHint };
    }
    cur = cur.parent;
  }
  return null;
}

export class LabPicker {
  constructor(camera, sceneRoot, floorMesh, equipmentMap) {
    this.camera = camera;
    this.sceneRoot = sceneRoot;
    this.floorMesh = floorMesh;
    this.equipmentMap = equipmentMap;
    this.raycaster = new THREE.Raycaster();
    this.ndc = new THREE.Vector2();

    // Subtle thin highlight box shown ONLY when hovering/focusing an equipment instance
    this.highlightBox = new THREE.Box3Helper(new THREE.Box3(), 0x2b74cf);
    this.highlightBox.visible = false;
    this.highlightBox.material.transparent = true;
    this.highlightBox.material.opacity = 0.72;
    this.hoveredInstanceId = null;

    // Collect pickable meshes (excluding exterior campus backdrop & window glass panes that shouldn't block interior clicks)
    this.rayMeshes = [];
    sceneRoot.traverse((obj) => {
      if (!obj.isMesh) return;
      if (/CampusBackdrop/i.test(obj.name)) return;
      this.rayMeshes.push(obj);
    });
  }

  /**
   * Perform occlusion-aware raycast from viewport client coordinates.
   * Returns:
   *   { kind: 'equipment', instanceId, productId, subHint, point, distance, root }
   *   { kind: 'floor', point, distance }
   *   { kind: 'occluded', hitName, distance }
   *   null
   */
  pick(clientX, clientY, domElement) {
    const rect = domElement.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    this.ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1;
    this.ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1;
    this.camera.updateMatrixWorld(true);
    this.raycaster.setFromCamera(this.ndc, this.camera);

    const hits = this.raycaster.intersectObjects(this.rayMeshes, false);
    if (!hits.length) return null;

    // Find the FIRST non-transparent-window hit along the ray so walls/cabinets/tables truly occlude behind them!
    for (const hit of hits) {
      const mesh = hit.object;
      if (!mesh.visible) continue;
      // Skip invisible/exterior window glass only if it's Arch_WinGlass
      if (/^Arch_WinGlass/i.test(mesh.name)) continue;

      // Check if this first hit belongs to an interactive equipment instance
      const inst = findInstanceAncestor(mesh);
      if (inst && this.equipmentMap.instances[inst.instanceId]) {
        const meta = this.equipmentMap.instances[inst.instanceId];
        return {
          kind: 'equipment',
          instanceId: inst.instanceId,
          productId: meta.productId,
          subHint: inst.subHint,
          point: hit.point.clone(),
          distance: hit.distance,
          root: inst.root,
        };
      }

      // Check if it's the walkable floor
      if (mesh === this.floorMesh || mesh.name === 'Arch_Floor') {
        return {
          kind: 'floor',
          point: hit.point.clone(),
          distance: hit.distance,
        };
      }

      // Otherwise hit a solid wall / door / pillar / ceiling -> occludes anything behind it!
      return {
        kind: 'occluded',
        hitName: mesh.name,
        distance: hit.distance,
      };
    }
    return null;
  }

  setHover(pickResult) {
    if (pickResult && pickResult.kind === 'equipment' && pickResult.root) {
      if (this.hoveredInstanceId !== pickResult.instanceId) {
        this.hoveredInstanceId = pickResult.instanceId;
        const box = new THREE.Box3().setFromObject(pickResult.root);
        box.expandByScalar(0.025);
        this.highlightBox.box.copy(box);
        this.highlightBox.updateMatrixWorld(true);
      }
      this.highlightBox.visible = true;
    } else {
      this.hoveredInstanceId = null;
      this.highlightBox.visible = false;
    }
  }
}
