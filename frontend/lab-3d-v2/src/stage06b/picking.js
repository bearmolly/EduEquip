import * as THREE from 'three';
import { LAYER_COMMON, LAYER_MAIN_ONLY } from './engine.js';

const CAB_BAY_Z = [4.42, 3.568, 2.716, 1.864, 1.012];

export function createPicker(engine) {
  const { scene, camera, manifest, catalog, pickableTargets } = engine;
  const productById = Object.fromEntries(catalog.sellableProducts.map((p) => [p.productId, p]));
  const supportByCat = catalog.supportingEquipment;

  const raycaster = new THREE.Raycaster();
  raycaster.layers.set(LAYER_COMMON);
  raycaster.layers.enable(LAYER_MAIN_ONLY);

  // Restrained architectural hover outline wireframe box (0 extra render passes, 0 FPS drop!)
  const unitBoxGeo = new THREE.EdgesGeometry(new THREE.BoxGeometry(1, 1, 1));
  const outlineMat = new THREE.LineBasicMaterial({ color: 0x215de5, transparent: true, opacity: 0.72, depthTest: true });
  const hoverOutline = new THREE.LineSegments(unitBoxGeo, outlineMat);
  hoverOutline.layers.set(LAYER_MAIN_ONLY);
  hoverOutline.renderOrder = 8;
  hoverOutline.visible = false;
  scene.add(hoverOutline);

  function setHoverHighlight(item) {
    if (!item || !item.clickable || !item.highlightBox) {
      hoverOutline.visible = false;
      return;
    }
    const { center, size } = item.highlightBox;
    hoverOutline.position.set(center[0], center[1], center[2]);
    hoverOutline.scale.set(size[0], size[1], size[2]);
    outlineMat.color.setHex(item.sellable ? 0x215de5 : 0x697b94);
    hoverOutline.visible = true;
  }

  function buildSellableItem(productId, instanceId, hitPoint, extra = {}) {
    const meta = productById[productId];
    const dims = meta.dimensionsM;
    const dimText = dims ? `${dims.width} × ${dims.depth} × ${dims.height} m` : '待后台配置';

    let focusPose, worldCenter, highlightBox;
    let instanceLabel = instanceId;

    if (productId === 'prod_seewo_interactive_panel') {
      instanceLabel = '前墙中央教学大屏（独立于两侧推拉黑板）';
      worldCenter = [0.0, 1.74, -6.51];
      focusPose = { pos: [0.00, 1.60, -3.55], target: [0.00, 1.72, -6.51], fov: 44 };
      highlightBox = { center: [0.0, 1.75, -6.52], size: [2.02, 1.18, 0.16] };
    } else if (productId === 'prod_teacher_demo_podium') {
      instanceLabel = '前排讲台演示区';
      worldCenter = [0.0, 0.56, -4.79];
      focusPose = { pos: [0.45, 1.60, -2.95], target: [0.00, 0.80, -4.79], fov: 46 };
      highlightBox = { center: [0.0, 0.56, -4.79], size: [2.50, 1.14, 0.86] };
    } else if (productId === 'prod_lab_instrument_cabinet') {
      const bayNum = Number(instanceId.split('_').pop() || 3);
      const bz = CAB_BAY_Z[Math.max(0, Math.min(4, bayNum - 1))];
      instanceLabel = `靠窗第 ${bayNum} 联仪器柜 (${instanceId})`;
      worldCenter = [-4.86, 1.04, bz];
      // Stand safely in wide left/rear corridor looking cleanly at the chosen cabinet bay
      const standX = bz > 3.1 ? -3.35 : -4.20;
      const standZ = bz > 3.1 ? Math.min(4.45, bz + 0.35) : Math.min(4.35, bz + 0.55);
      focusPose = { pos: [standX, 1.60, standZ], target: [-4.86, 1.15, bz], fov: 46 };
      highlightBox = { center: [-4.87, 1.04, bz], size: [0.46, 2.08, 0.85] };
    } else if (productId === 'prod_student_lab_bench') {
      const m = /^bench_I(\d+)_([LR])$/.exec(instanceId);
      const idx = m ? Number(m[1]) : 0;
      const side = m ? m[2] : 'L';
      const isl = manifest.islands[idx] || manifest.islands[0];
      const bx = isl.tx + (side === 'L' ? -manifest.off_t : manifest.off_t);
      const bz = isl.tz;
      const row = Math.floor(idx / 2) + 1;
      const col = idx % 2 === 0 ? '右侧列' : '靠窗列';
      instanceLabel = `第 ${row} 排${col} · ${side === 'L' ? '左工位' : '右工位'} (${instanceId})`;
      worldCenter = [bx, 0.52, bz];
      // Stand safely in the central aisle or side corridor facing the selected bench cleanly!
      const standX = Math.abs(bx) < 2.2 ? 0.0 : (bx < 0 ? -4.20 : 4.25);
      const standZ = bz + 0.95;
      focusPose = { pos: [standX, 1.60, standZ], target: [bx, 0.78, bz], fov: 45 };
      highlightBox = { center: [bx, 0.40, bz], size: [1.26, 0.80, 0.65] };
    }

    return {
      clickable: true,
      sellable: true,
      productId,
      instanceId,
      instanceLabel,
      category: meta.categoryLabel,
      nameZh: meta.nameZh,
      thumbnail: meta.thumbnail,
      summary: meta.summary,
      coreFunctions: meta.coreFunctions,
      detailsText: meta.detailsText,
      dimText,
      standaloneGlb: meta.standaloneGlb,
      hasCoursewareReader: Boolean(meta.hasCoursewareReader),
      backendReserved: meta.backendReserved || {},
      worldCenter,
      focusPose,
      highlightBox,
      hitPoint: hitPoint ? [Number(hitPoint.x.toFixed(4)), Number(hitPoint.y.toFixed(4)), Number(hitPoint.z.toFixed(4))] : null,
      ...extra,
    };
  }

  function buildSupportItem(categoryKey, hitPoint, extra = {}) {
    const info = supportByCat[categoryKey];
    if (!info) return null;
    const p = hitPoint || new THREE.Vector3(0, 1.0, 0);
    const boxSizes = {
      fumex_exhaust_arm: [0.46, 0.88, 0.46],
      overhead_vent_box: [2.20, 0.44, 0.54],
      island_sink_and_faucet: [0.56, 1.16, 0.70],
      lab_stool: [0.48, 0.50, 0.48],
      sliding_blackboard: [1.16, 1.24, 0.14],
      tabletop_teaching_props: [0.42, 0.46, 0.36],
    };
    const sz = boxSizes[categoryKey] || [0.5, 0.5, 0.5];
    const hCenter = extra.highlightCenter || [p.x, categoryKey === 'lab_stool' ? 0.25 : p.y, p.z];

    const standX = Math.abs(p.x) < 2.1 ? 0.0 : (p.x < 0 ? -4.20 : 4.25);
    const camPos = extra.focusPose?.pos || [
      standX,
      1.60,
      THREE.MathUtils.clamp(p.z + 1.15, -5.8, 4.6),
    ];

    return {
      clickable: true,
      sellable: false,
      productId: null,
      instanceId: null,
      instanceLabel: info.categoryLabel,
      categoryKey,
      category: info.categoryLabel,
      nameZh: info.nameZh,
      functionIntro: info.functionIntro,
      usageGuide: info.usageGuide,
      worldCenter: [p.x, p.y, p.z],
      focusPose: extra.focusPose || { pos: camPos, target: [p.x, p.y, p.z], fov: 43 },
      highlightBox: { center: hCenter, size: sz },
      hitPoint: hitPoint ? [Number(hitPoint.x.toFixed(4)), Number(hitPoint.y.toFixed(4)), Number(hitPoint.z.toFixed(4))] : null,
      ...extra,
    };
  }

  function resolveHit(hit) {
    if (!hit || !hit.object) return null;
    const obj = hit.object;
    const ud = obj.userData || {};
    const nn = obj.name || '';
    const p = hit.point;

    if (nn.includes('Room_Floor_LM') || ud.category === 'floor_walkable') {
      return { clickable: false, isFloor: true, sellable: false, productId: null, categoryKey: 'floor_walkable', point: p.clone() };
    }

    if (ud.moduleKey) {
      if (ud.moduleKey === 'GlassPlanar' || ud.moduleKey === 'IslandLower' || ud.moduleKey === 'IslandUpper') {
        const islandIdx = (hit.instanceId !== undefined && ud.instanceIslandIndices) ? ud.instanceIslandIndices[hit.instanceId] : -1;
        const isl = manifest.islands[islandIdx];
        if (isl) {
          const localX = p.x - isl.tx;
          if (p.y <= 0.82 && Math.abs(localX) > 0.255) {
            const side = localX < 0 ? 'L' : 'R';
            return buildSellableItem('prod_student_lab_bench', `bench_I${islandIdx}_${side}`, p, { meshName: nn, instanceIndex: hit.instanceId });
          }
          if (p.y > 1.45) {
            return buildSupportItem('overhead_vent_box', p, { meshName: nn, highlightCenter: [isl.tx, 2.38, isl.tz] });
          }
          return buildSupportItem('island_sink_and_faucet', p, { meshName: nn, highlightCenter: [isl.tx, 0.58, isl.tz] });
        }
      }
      if (ud.category && supportByCat[ud.category]) {
        return buildSupportItem(ud.category, p, { meshName: nn });
      }
      return { clickable: false, isFloor: false, sellable: false, productId: null, categoryKey: ud.category || 'non_sellable' };
    }

    if (nn.includes('Room_Seewo_AGGlass')) {
      return buildSellableItem('prod_seewo_interactive_panel', 'seewo_front_center', p, { meshName: nn });
    }
    if (nn.includes('Room_Cab_Glassware')) {
      return buildSupportItem('tabletop_teaching_props', p, { meshName: nn });
    }
    if (nn.includes('Room_CabCarcass_LM') || nn.includes('Room_CabProps_LM') || nn.includes('Room_Cab_DoorGlass') || nn.includes('Room_Cab_GlassEdge')) {
      if (p.x <= -4.52 && p.y >= 0.0 && p.y <= 2.10) {
        let bestIdx = -1, bestDist = 0.426;
        for (let bi = 0; bi < CAB_BAY_Z.length; bi++) {
          const d = Math.abs(p.z - CAB_BAY_Z[bi]);
          if (d < bestDist) { bestDist = d; bestIdx = bi; }
        }
        if (bestIdx >= 0) return buildSellableItem('prod_lab_instrument_cabinet', `cabinet_bay_${bestIdx + 1}`, p, { meshName: nn });
      }
    }
    if (nn.includes('Room_WallsCeil_LM') || nn.includes('Room_CabProps_LM')) {
      if (p.z <= -6.40 && p.z >= -6.66 && p.y >= 1.13 && p.y <= 2.34) {
        if (Math.abs(p.x) <= 1.00) return buildSellableItem('prod_seewo_interactive_panel', 'seewo_front_center', p, { meshName: nn });
        if (Math.abs(p.x) <= 2.35) {
          const sx = p.x < 0 ? -1.62 : 1.62;
          return buildSupportItem('sliding_blackboard', p, { meshName: nn, highlightCenter: [sx, 1.73, -6.51] });
        }
      }
      if (p.z <= -6.38 && p.z >= -6.68 && Math.abs(p.x) > 1.00 && Math.abs(p.x) <= 2.35 && p.y >= 1.00 && p.y <= 2.48) {
        const sx = p.x < 0 ? -1.62 : 1.62;
        return buildSupportItem('sliding_blackboard', p, { meshName: nn, highlightCenter: [sx, 1.73, -6.51] });
      }
      if (p.x >= -1.32 && p.x <= 1.32 && p.y >= 0.0 && p.y <= 1.38 && p.z >= -5.32 && p.z <= -4.30) {
        return buildSellableItem('prod_teacher_demo_podium', 'teacher_podium_front', p, { meshName: nn });
      }
    }
    return { clickable: false, isFloor: false, sellable: false, productId: null, categoryKey: 'room_architecture' };
  }

  function pickAtClient(clientX, clientY, domEl) {
    const rect = domEl.getBoundingClientRect();
    return pickAtNdc(((clientX - rect.left) / rect.width) * 2 - 1, -((clientY - rect.top) / rect.height) * 2 + 1);
  }

  function pickAtNdc(ndcX, ndcY) {
    scene.updateMatrixWorld(true);
    raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), camera);
    const hits = raycaster.intersectObjects(pickableTargets, false);
    return hits.length ? resolveHit(hits[0]) : null;
  }

  function pickWorldRay(originArr, dirArr) {
    scene.updateMatrixWorld(true);
    raycaster.set(new THREE.Vector3(...originArr), new THREE.Vector3(...dirArr).normalize());
    const hits = raycaster.intersectObjects(pickableTargets, false);
    return hits.length ? resolveHit(hits[0]) : null;
  }

  return {
    pickAtClient,
    pickAtNdc,
    pickWorldRay,
    setHoverHighlight,
    isHoverOutlineVisible: () => hoverOutline.visible,
    getSellableProducts: () => catalog.sellableProducts,
    getProductById: (id) => productById[id] || null,
  };
}
