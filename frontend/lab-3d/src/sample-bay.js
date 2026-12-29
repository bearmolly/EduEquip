/**
 * EduEquip Phase 1 Photorealistic Sample Bay Renderer
 * Uses Blender 5.3 Cycles 360° Interior HDRI (PMREM IBL) + Cycles Multi-Bounce GI Lightmap & AO (uv1)
 * + Physically Based Materials (AgX Tone Mapping, clearcoat tempered glass, mirror chrome, brushed metal, polycarbonate).
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { makeDraggable } from './draggable.js';

const params = new URLSearchParams(location.search);
const START_CLEAN = params.get('clean') === '1';

const $ = (id) => document.getElementById(id);

const ui = {
  stage: $('stage'),
  canvas: $('bayCanvas'),
  loading: $('loadingOverlay'),
  loadingText: $('loadingText'),
  hoverTip: $('hoverTip'),
  btnZoomIn: $('btnZoomIn'),
  btnZoomOut: $('btnZoomOut'),
  btnReset: $('btnReset'),
  btnClean: $('btnClean'),
  btnFullscreen: $('btnFullscreen'),
  viewBtns: () => Array.from(document.querySelectorAll('[data-view]')),
  detailModal: $('detailModal'),
  detailCard: $('detailCard'),
  detailDragHandle: $('detailDragHandle'),
  detailTitle: $('detailTitle'),
  detailBadge: $('detailBadge'),
  detailInstance: $('detailInstance'),
  detailDesc: $('detailDesc'),
  detailTech: $('detailTech'),
  detailClose: $('detailClose'),
};

if (START_CLEAN) {
  ui.stage.classList.add('clean-mode');
}

// 5 Inspection Viewpoints (Three.js coords: Blender (X, Y, Z) -> Three (X, Z, -Y))
// Natural human lens FOV 43-45 deg (zero wide-angle distortion!)
const VIEWPOINTS = {
  hero: {
    label: '主视角(对标真图)',
    pos: [1.58, 1.54, 1.72],
    target: [-0.08, 1.04, -0.10],
    fov: 44,
  },
  tabletop: {
    label: '台面与仪器',
    pos: [0.88, 1.24, 0.92],
    target: [0.18, 0.85, -0.02],
    fov: 42,
  },
  sink: {
    label: '水槽与三联龙头',
    pos: [-0.14, 1.32, 0.96],
    target: [-0.74, 0.86, -0.04],
    fov: 42,
  },
  extractor: {
    label: '供排风与吸气罩',
    pos: [1.26, 2.02, 1.52],
    target: [0.16, 2.24, -0.02],
    fov: 44,
  },
  stools: {
    label: '镀铬凳与地砖',
    pos: [1.14, 0.62, 1.28],
    target: [0.20, 0.28, 0.04],
    fov: 43,
  },
};

const EQUIPMENT_INFO = {
  bay_table: {
    title: '双层钢化玻璃实验台',
    badge: '1:1 工业结构 · 双层玻璃 + 烤漆钢架',
    instance: '实验工位主体（1440 × 720 × 780 mm）',
    desc: '12 mm 浅青灰底色耐化学钢化玻璃台面，配清晰玻璃绿倒角边、深灰 PVC 防撞包边与圆角护套；下方为带纵向凹槽与加强角码的粉末喷涂方管重型钢架、螺纹调平地脚及浅紫灰学生储物格。',
    tech: 'MeshPhysicalMaterial 清漆与高折射率反射（IOR 1.52）实时映射 Cycles 360° 室内 HDRI 灯盘倒影，钢架与储物格叠加微颗粒烤漆法线及 Cycles GI 光照/AO 烘焙。',
  },
  bay_sink: {
    title: '独立深色水槽台与三联高弯水龙头',
    badge: '1:1 工业结构 · 实芯理化板 + 烤漆黄铜三联龙头',
    instance: '紧邻工位左侧水槽柱柜（540 × 740 × 805 mm）',
    desc: '独立窄体深色实芯台面与深凹哑光黑水槽内盆、底部不锈钢滤网排水口，配暖灰烤漆钢制前门与内凹黑踢脚；台面安装白色烤漆三联实验室水龙头，含高弯主鹅颈、双斜向宝塔嘴副水嘴及三枚竖纹防滑旋钮。',
    tech: '柜体与底脚由 Cycles 多跳漫反射光照图和环境遮蔽压实地面接触阴影，龙头瓷白釉面与镀铬底座直接采样室内 HDRI 高光。',
  },
  bay_stool: {
    title: '五脚镜面镀铬实验凳',
    badge: '1:1 工业结构 · 抛光不锈钢 + 荔枝纹软垫',
    instance: '工位台下两张自然非对称摆放实验凳',
    desc: '5 条弯拱镜面抛光镀铬不锈钢星形支脚、镀铬环形脚踏圈与 5 根焊接撑杆、5 枚黑色防滑蘑菇脚垫、气动升降柱与调节手柄，配细微皮革纹圆垫。两张凳子按真实使用状态自然错位收纳。',
    tech: '高金属度（metalness 1.0）低粗糙度（0.055）物理材质配合室内 Cycles HDRI 探针，真实反射地砖暖色与顶部 LED 矩形灯盘。',
  },
  bay_extractor: {
    title: '顶装供排风模块与万向吸气罩',
    badge: '1:1 工业结构 · 双风道箱体 + 透明聚碳酸酯罩',
    instance: '顶部吊装供排风箱与三段万向抽气臂',
    desc: '双白色方管吊顶风道、倒角模压白色供排风箱体，嵌入哑光炭黑控制面板条带（含国标五孔插座、空气开关、数显风速仪与铭牌）；下方经六螺栓法兰、拉丝铝管、双耳转轴关节叉、黑色关节盖、五瓣梅花旋钮连接厚壁卷口透明穹顶喇叭罩。',
    tech: '铝管采用方向性拉丝法线/粗糙度贴图，透明喇叭罩以实体双壁网格结合物理透明清漆与精确渲染排序，通透折射无发黑。',
  },
  bay_apparatus: {
    title: '中学化学分组实验器材组',
    badge: '1:1 工业结构 · 铁架台 / 三脚架石棉网 / 酒精灯 / 玻璃器皿',
    instance: '自然摆放于玻璃台面并保留充足操作区',
    desc: '包含蓝色烤漆铸铁底座铁架台（配铸铝十字夹、翼形螺钉与铁圈）、黑色铁丝三脚架与白色陶瓷心石棉网、可见透明液面与棉灯芯的模压玻璃酒精灯、六孔实木试管架与圆底卷边试管、250 mL 正向刻度烧杯、锥形瓶及试剂瓶。',
    tech: '铸铁底座叠加橘皮烤漆微法线，玻璃器皿采用双壁高硼硅物理材质与独立液面防闪烁排序，贴近细看刻度清晰正向。',
  },
};

function findBayEntity(obj) {
  let cur = obj;
  while (cur) {
    const n = cur.name || '';
    if (n === 'bay_table') return 'bay_table';
    if (n === 'bay_sink') return 'bay_sink';
    if (n === 'bay_stool_1' || n === 'bay_stool_2') return 'bay_stool';
    if (n === 'bay_extractor') return 'bay_extractor';
    if (n === 'bay_apparatus') return 'bay_apparatus';
    cur = cur.parent;
  }
  return null;
}

async function init() {
  const renderer = new THREE.WebGLRenderer({
    canvas: ui.canvas,
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  // Use AgX filmic tone mapping (matches Blender 5.3 photographic dynamic range!)
  renderer.toneMapping = THREE.AgXToneMapping ?? THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.04;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdcd8cf);

  const camera = new THREE.PerspectiveCamera(44, 16 / 9, 0.03, 45);
  const controls = new OrbitControls(camera, ui.canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.minDistance = 0.25;
  controls.maxDistance = 5.2;
  controls.maxPolarAngle = Math.PI * 0.495;
  controls.minPolarAngle = Math.PI * 0.06;

  // Track exact asset transfer size
  let assetBytes = { hdri: 0, lm: 0, ao: 0, glb: 0 };

  async function fetchArrayBuffer(url, key) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url} -> HTTP ${r.status}`);
    const b = await r.arrayBuffer();
    assetBytes[key] = b.byteLength;
    return b;
  }

  // 1. Load Cycles 360° Interior HDRI -> PMREM Physical Environment Probe
  ui.loadingText.textContent = '正在加载 Cycles 360° 室内 HDRI 环境反射探针…';
  const hdrBuf = await fetchArrayBuffer('./textures/sample-bay/sample_bay_env.hdr', 'hdri');
  const rgbeLoader = new RGBELoader();
  const hdrData = rgbeLoader.parse(hdrBuf);
  const hdrTex = new THREE.DataTexture(hdrData.data, hdrData.width, hdrData.height, THREE.RGBAFormat, hdrData.type);
  hdrTex.mapping = THREE.EquirectangularReflectionMapping;
  hdrTex.needsUpdate = true;

  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envRT = pmrem.fromEquirectangular(hdrTex);
  scene.environment = envRT.texture;
  scene.environmentIntensity = 1.08;
  hdrTex.dispose();
  pmrem.dispose();

  // 2. Load Cycles Baked GI Lightmap (lm_bay.png) & AO (ao_bay.png) for uv1 (channel 1)
  ui.loadingText.textContent = '正在加载 Cycles 多跳 GI 光照图与 AO 烘焙贴图…';
  const texLoader = new THREE.TextureLoader();
  const [lmBuf, aoBuf] = await Promise.all([
    fetchArrayBuffer('./textures/sample-bay/lm_bay.png', 'lm'),
    fetchArrayBuffer('./textures/sample-bay/ao_bay.png', 'ao'),
  ]);
  const lmUrl = URL.createObjectURL(new Blob([lmBuf], { type: 'image/png' }));
  const aoUrl = URL.createObjectURL(new Blob([aoBuf], { type: 'image/png' }));
  const [lmTex, aoTex] = await Promise.all([
    texLoader.loadAsync(lmUrl),
    texLoader.loadAsync(aoUrl),
  ]);
  lmTex.colorSpace = THREE.SRGBColorSpace;
  lmTex.flipY = false;
  lmTex.channel = 1;
  aoTex.colorSpace = THREE.NoColorSpace;
  aoTex.flipY = false;
  aoTex.channel = 1;

  // 3. Load Blender-Exported 1:1 Photorealistic Sample Bay GLB
  ui.loadingText.textContent = '正在加载 1:1 高精工业写实工位模型…';
  const glbBuf = await fetchArrayBuffer('./models/sample_bay.glb', 'glb');
  const gltfLoader = new GLTFLoader();
  const gltf = await new Promise((resolve, reject) => gltfLoader.parse(glbBuf, './models/', resolve, reject));
  const bayRoot = gltf.scene;

  // Real-time directional key + soft shadows complementing Cycles HDRI + GI Lightmap
  const hemi = new THREE.HemisphereLight(0xfaf8f2, 0xc9c2b4, 0.34);
  scene.add(hemi);

  // Overhead warm-neutral LED key light casting crisp soft shadows onto glass, apparatus & stools
  const ledKey = new THREE.DirectionalLight(0xfff9ee, 1.35);
  ledKey.position.set(1.2, 3.6, 0.8);
  ledKey.target.position.set(0.0, 0.5, 0.0);
  ledKey.castShadow = true;
  ledKey.shadow.mapSize.set(2048, 2048);
  ledKey.shadow.camera.near = 0.5;
  ledKey.shadow.camera.far = 10.0;
  ledKey.shadow.camera.left = -2.8;
  ledKey.shadow.camera.right = 2.8;
  ledKey.shadow.camera.top = 2.8;
  ledKey.shadow.camera.bottom = -2.8;
  ledKey.shadow.bias = -0.00035;
  ledKey.shadow.normalBias = 0.015;
  ledKey.shadow.radius = 2.5;
  scene.add(ledKey);
  scene.add(ledKey.target);

  // Natural bright daylight fill streaming from the rear sunlit window (-Z in Three.js!)
  const winLight = new THREE.DirectionalLight(0xfff5e2, 0.85);
  winLight.position.set(1.1, 2.3, -4.4);
  winLight.target.position.set(0.0, 0.6, 0.4);
  scene.add(winLight);
  scene.add(winLight.target);

  // Tune every physical material & attach Cycles Lightmap/AO to all meshes carrying uv1!
  let bakedMeshCount = 0;
  const pickableMeshes = [];

  bayRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    pickableMeshes.push(obj);

    const hasUv1 = Boolean(obj.geometry?.attributes?.uv1);
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];

    for (let mi = 0; mi < mats.length; mi++) {
      let mat = mats[mi];
      const mname = (mat.name || '') + ' ' + (obj.name || '');

      // Bind Cycles Multi-Bounce Diffuse GI Lightmap & AO strictly on uv1-enabled meshes!
      if (hasUv1 && !/SB_LED|SB_Campus|SB_TableGlass|SB_Glass|SB_Hood|SB_Chrome|SB_Liq/i.test(mname)) {
        // Clone shared material if needed so unbaked meshes don't accidentally inherit uv1 lightmap
        mat = mat.clone();
        mats[mi] = mat;
        mat.lightMap = lmTex;
        mat.lightMapIntensity = /Floor/i.test(mname) ? 0.78 : 0.62;
        mat.aoMap = aoTex;
        mat.aoMapIntensity = /Floor|Plinth|Leg|Door|Wall/i.test(mname) ? 0.78 : 0.58;
        bakedMeshCount++;
      }

      if (/SB_TableGlassTop/i.test(mname)) {
        // Signature Double-Layer Tempered Glass Tabletop: crystal reflection of ceiling LEDs & apparatus!
        mat.transparent = true;
        mat.opacity = 0.36;
        mat.roughness = 0.032;
        mat.metalness = 0.02;
        mat.depthWrite = false;
        mat.envMapIntensity = 2.25;
        if ('clearcoat' in mat) {
          mat.clearcoat = 1.0;
          mat.clearcoatRoughness = 0.02;
        }
        if ('ior' in mat) mat.ior = 1.52;
        if ('reflectivity' in mat) mat.reflectivity = 1.0;
        obj.renderOrder = 12;
        obj.castShadow = false;
        obj.receiveShadow = true;
      } else if (/SB_TableSubMint/i.test(mname)) {
        mat.roughness = 0.38;
        mat.envMapIntensity = 0.65;
        obj.receiveShadow = true;
        obj.castShadow = true;
      } else if (/SB_TableGlassEdge/i.test(mname)) {
        mat.roughness = 0.08;
        mat.envMapIntensity = 1.6;
        if ('clearcoat' in mat) mat.clearcoat = 1.0;
      } else if (/SB_ChromeMirror/i.test(mname)) {
        // Mirror-polished 5-star chrome stool legs & faucet rings!
        mat.metalness = 1.0;
        mat.roughness = 0.055;
        mat.envMapIntensity = 1.65;
        obj.castShadow = true;
        obj.receiveShadow = true;
      } else if (/SB_BrushedSteel/i.test(mname)) {
        mat.metalness = 0.94;
        mat.roughness = 0.24;
        mat.envMapIntensity = 1.35;
        obj.castShadow = true;
        obj.receiveShadow = true;
      } else if (/SB_HoodClearPC/i.test(mname)) {
        // Thick-walled clear polycarbonate dome hood: gleaming rim refraction, zero black artifact!
        mat.transparent = true;
        mat.opacity = 0.28;
        mat.roughness = 0.045;
        mat.metalness = 0.04;
        mat.depthWrite = false;
        mat.side = THREE.FrontSide;
        mat.envMapIntensity = 2.2;
        if ('clearcoat' in mat) {
          mat.clearcoat = 1.0;
          mat.clearcoatRoughness = 0.03;
        }
        obj.renderOrder = 22;
        obj.castShadow = false;
        obj.receiveShadow = false;
      } else if (/SB_GlassBoro/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = 0.24;
        mat.roughness = 0.04;
        mat.metalness = 0.04;
        mat.depthWrite = false;
        mat.side = THREE.FrontSide;
        mat.envMapIntensity = 2.1;
        if ('clearcoat' in mat) {
          mat.clearcoat = 1.0;
          mat.clearcoatRoughness = 0.025;
        }
        obj.renderOrder = 23;
        obj.castShadow = false;
      } else if (/SB_Liq/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = /Clear/i.test(mname) ? 0.36 : 0.72;
        mat.roughness = 0.05;
        mat.depthWrite = false;
        mat.envMapIntensity = 1.3;
        obj.renderOrder = 15;
        obj.castShadow = false;
      } else if (/SB_BeakerScaleHD/i.test(mname)) {
        mat.transparent = true;
        mat.depthWrite = false;
        mat.alphaTest = 0.04;
        mat.side = THREE.FrontSide;
        obj.renderOrder = 27;
        obj.castShadow = false;
      } else if (/SB_FloorTile/i.test(mname)) {
        // Satin warm ceramic tiles reflecting subtle chrome/LED highlights (non-mirror!)
        mat.envMapIntensity = 0.78;
        obj.receiveShadow = true;
        obj.castShadow = false;
      } else if (/SB_CurtainBeige/i.test(mname)) {
        mat.side = THREE.DoubleSide;
        // Soft natural daylight translucency through fabric pleats
        mat.emissive.setRGB(0.11, 0.10, 0.08);
        obj.castShadow = false;
        obj.receiveShadow = true;
      } else if (/SB_CurtainSheer/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = 0.38;
        mat.depthWrite = false;
        mat.side = THREE.DoubleSide;
        mat.emissive.setRGB(0.20, 0.19, 0.17);
        obj.renderOrder = 16;
        obj.castShadow = false;
      } else if (/SB_CabGlass/i.test(mname)) {
        mat.transparent = true;
        mat.opacity = 0.16;
        mat.depthWrite = false;
        mat.envMapIntensity = 1.3;
        obj.renderOrder = 18;
        obj.castShadow = false;
      } else if (/SB_LEDPanel/i.test(mname)) {
        mat.emissive.setRGB(1.0, 0.99, 0.96);
        mat.emissiveIntensity = 1.85;
        obj.castShadow = false;
      } else if (/SB_CampusView/i.test(mname)) {
        mat.emissive.setRGB(0.45, 0.44, 0.41);
        obj.castShadow = false;
      } else if (/Arch_Wall|Arch_Ceiling/i.test(obj.name)) {
        obj.castShadow = false;
        obj.receiveShadow = true;
      } else {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
      mat.needsUpdate = true;
    }
    if (mats.length === 1) obj.material = mats[0];
  });

  scene.add(bayRoot);

  // Subtle grounded contact-AO shadow accents directly beneath the 10 rubber stool glides & 4 table leveling feet
  function addMicroContactShadows() {
    const c = document.createElement('canvas');
    c.width = 64;
    c.height = 64;
    const ctx = c.getContext('2d');
    const g = ctx.createRadialGradient(32, 32, 4, 32, 32, 30);
    g.addColorStop(0, 'rgba(18, 16, 14, 0.42)');
    g.addColorStop(0.55, 'rgba(18, 16, 14, 0.18)');
    g.addColorStop(1, 'rgba(18, 16, 14, 0.0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 64, 64);
    const tex = new THREE.CanvasTexture(c);
    const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false });
    const geo = new THREE.PlaneGeometry(1, 1);

    // Table legs + sink plinth soft ground anchor
    const spots = [
      [-0.73, 0.0, 0.76, 0.96, 0.72],
      [0.26, 0.0, 1.62, 0.94, 0.46],
      [-0.02, 0.08, 0.56, 0.56, 0.52],
      [0.60, 0.15, 0.56, 0.56, 0.52],
    ];
    for (const [sx, sz, sw, sd, op] of spots) {
      const m = new THREE.Mesh(geo, mat.clone());
      m.material.opacity = op;
      m.rotation.x = -Math.PI / 2;
      m.position.set(sx, 0.0025, sz);
      m.scale.set(sw, sd, 1);
      m.renderOrder = 3;
      scene.add(m);
    }
  }
  addMicroContactShadows();

  // Smooth camera transition state
  let activeView = 'hero';
  let camAnim = null;

  function applyViewpoint(id, instant = false) {
    const vp = VIEWPOINTS[id] || VIEWPOINTS.hero;
    activeView = id;
    ui.viewBtns().forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === id)));
    if (instant) {
      camAnim = null;
      camera.position.set(...vp.pos);
      controls.target.set(...vp.target);
      camera.fov = vp.fov;
      camera.updateProjectionMatrix();
      controls.update();
      return;
    }
    camAnim = {
      startPos: camera.position.clone(),
      endPos: new THREE.Vector3(...vp.pos),
      startTarget: controls.target.clone(),
      endTarget: new THREE.Vector3(...vp.target),
      startFov: camera.fov,
      endFov: vp.fov,
      t: 0,
      dur: 0.72,
    };
  }

  applyViewpoint('hero', true);

  // Draggable non-blocking equipment card
  const detailDrag = makeDraggable(ui.detailCard, ui.detailDragHandle, {
    margin: 12,
    onDragStart: () => { ui.hoverTip.hidden = true; },
    getDefaultPos(cardEl) {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const w = cardEl.offsetWidth || Math.min(348, vw - 24);
      const h = cardEl.offsetHeight || 320;
      if (vw <= 768) return { left: Math.round((vw - w) / 2), top: Math.max(54, vh - h - 66) };
      return { left: vw - w - 18, top: 64 };
    },
  });

  function openEntityCard(key) {
    const info = EQUIPMENT_INFO[key];
    if (!info) return;
    const wasHidden = ui.detailModal.hidden;
    ui.detailTitle.textContent = info.title;
    ui.detailBadge.textContent = info.badge;
    ui.detailInstance.textContent = info.instance;
    ui.detailDesc.textContent = info.desc;
    ui.detailTech.textContent = info.tech;
    ui.detailModal.hidden = false;
    if (wasHidden || !detailDrag.isCustomPositioned()) detailDrag.dockDefault();
    else detailDrag.clampToViewport();
  }

  ui.detailClose.addEventListener('click', () => { ui.detailModal.hidden = true; });

  // Raycasting for hover & click-to-inspect
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  let ptrDown = null;

  function pickEntityAt(cx, cy) {
    const rect = ui.canvas.getBoundingClientRect();
    ndc.x = ((cx - rect.left) / rect.width) * 2 - 1;
    ndc.y = -((cy - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(ndc, camera);
    const hits = raycaster.intersectObjects(pickableMeshes, false);
    for (const h of hits) {
      if (!h.object.visible) continue;
      const k = findBayEntity(h.object);
      if (k) return k;
      if (h.object.name === 'Arch_Floor') return { floorPoint: h.point.clone() };
      break;
    }
    return null;
  }

  ui.canvas.addEventListener('pointerdown', (e) => {
    camAnim = null;
    if (e.button === 0) ptrDown = { x: e.clientX, y: e.clientY };
  });
  ui.canvas.addEventListener('pointermove', (e) => {
    if (ui.stage.classList.contains('clean-mode') || e.buttons !== 0) {
      ui.hoverTip.hidden = true;
      return;
    }
    const res = pickEntityAt(e.clientX, e.clientY);
    if (typeof res === 'string' && EQUIPMENT_INFO[res]) {
      ui.hoverTip.textContent = `${EQUIPMENT_INFO[res].title} · 点击查看`;
      ui.hoverTip.style.left = `${Math.min(window.innerWidth - 220, e.clientX + 16)}px`;
      ui.hoverTip.style.top = `${Math.max(14, e.clientY - 34)}px`;
      ui.hoverTip.hidden = false;
      ui.canvas.style.cursor = 'pointer';
    } else {
      ui.hoverTip.hidden = true;
      ui.canvas.style.cursor = 'grab';
    }
  });
  ui.canvas.addEventListener('pointerup', (e) => {
    if (!ptrDown) return;
    const moved = Math.hypot(e.clientX - ptrDown.x, e.clientY - ptrDown.y);
    ptrDown = null;
    if (moved < 6 && !ui.stage.classList.contains('clean-mode')) {
      const res = pickEntityAt(e.clientX, e.clientY);
      if (typeof res === 'string') {
        openEntityCard(res);
      } else if (res?.floorPoint) {
        // Click walkable floor to gently shift orbit focus toward that spot
        const fp = res.floorPoint;
        const clampedX = THREE.MathUtils.clamp(fp.x, -2.4, 2.4);
        const clampedZ = THREE.MathUtils.clamp(fp.z, -2.2, 2.4);
        const delta = new THREE.Vector3(clampedX - controls.target.x, 0, clampedZ - controls.target.z);
        camAnim = {
          startPos: camera.position.clone(),
          endPos: camera.position.clone().add(delta.clone().multiplyScalar(0.65)),
          startTarget: controls.target.clone(),
          endTarget: controls.target.clone().add(delta.multiplyScalar(0.65)),
          startFov: camera.fov,
          endFov: camera.fov,
          t: 0,
          dur: 0.65,
        };
      }
    }
  });

  // WASD smooth free-walk support alongside OrbitControls
  const keys = new Set();
  window.addEventListener('keydown', (e) => {
    if (e.key === 'h' || e.key === 'H') {
      ui.stage.classList.toggle('clean-mode');
      ui.hoverTip.hidden = true;
    } else if (e.key === 'Escape') {
      ui.detailModal.hidden = true;
    } else if (['KeyW', 'KeyA', 'KeyS', 'KeyD'].includes(e.code)) {
      keys.add(e.code);
      camAnim = null;
    }
  });
  window.addEventListener('keyup', (e) => keys.delete(e.code));

  // Toolbar bindings
  ui.viewBtns().forEach((b) => b.addEventListener('click', () => applyViewpoint(b.dataset.view, false)));
  ui.btnZoomIn.addEventListener('click', () => {
    camera.fov = Math.max(28, camera.fov - 4);
    camera.updateProjectionMatrix();
  });
  ui.btnZoomOut.addEventListener('click', () => {
    camera.fov = Math.min(60, camera.fov + 4);
    camera.updateProjectionMatrix();
  });
  ui.btnReset.addEventListener('click', () => applyViewpoint(activeView, false));
  ui.btnClean.addEventListener('click', () => {
    ui.stage.classList.toggle('clean-mode');
    ui.hoverTip.hidden = true;
  });
  ui.btnFullscreen.addEventListener('click', async () => {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
      else await document.exitFullscreen();
    } catch {
      ui.stage.classList.toggle('pseudo-fullscreen');
    }
  });

  function resize() {
    const w = ui.stage.clientWidth || window.innerWidth;
    const h = ui.stage.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();

  ui.loading.hidden = true;

  // Render loop & FPS telemetry
  let prev = performance.now();
  let fpsFrames = 0;
  let fpsT0 = prev;
  let currentFps = 60;
  const fwd = new THREE.Vector3();
  const right = new THREE.Vector3();

  function tick(now) {
    requestAnimationFrame(tick);
    const dt = Math.min(0.06, (now - prev) / 1000);
    prev = now;

    fpsFrames++;
    if (now - fpsT0 >= 500) {
      currentFps = Math.round((fpsFrames * 1000) / (now - fpsT0));
      fpsFrames = 0;
      fpsT0 = now;
    }

    if (camAnim) {
      camAnim.t += dt;
      const u = Math.min(1, camAnim.t / camAnim.dur);
      const e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
      camera.position.lerpVectors(camAnim.startPos, camAnim.endPos, e);
      controls.target.lerpVectors(camAnim.startTarget, camAnim.endTarget, e);
      camera.fov = THREE.MathUtils.lerp(camAnim.startFov, camAnim.endFov, e);
      camera.updateProjectionMatrix();
      if (u >= 1) camAnim = null;
    } else if (keys.size > 0) {
      camera.getWorldDirection(fwd);
      fwd.y = 0;
      if (fwd.lengthSq() > 1e-4) fwd.normalize();
      right.crossVectors(fwd, THREE.Object3D.DEFAULT_UP).normalize();
      const spd = 2.0 * dt;
      const delta = new THREE.Vector3();
      if (keys.has('KeyW')) delta.addScaledVector(fwd, spd);
      if (keys.has('KeyS')) delta.addScaledVector(fwd, -spd);
      if (keys.has('KeyD')) delta.addScaledVector(right, spd);
      if (keys.has('KeyA')) delta.addScaledVector(right, -spd);
      camera.position.add(delta);
      controls.target.add(delta);
      camera.position.x = THREE.MathUtils.clamp(camera.position.x, -3.4, 3.4);
      camera.position.z = THREE.MathUtils.clamp(camera.position.z, -3.2, 3.2);
    }

    controls.update();
    renderer.render(scene, camera);
  }
  requestAnimationFrame(tick);

  window.__SAMPLE_BAY__ = {
    applyViewpoint,
    openEntityCard,
    setCleanMode: (v) => ui.stage.classList.toggle('clean-mode', Boolean(v)),
    getStats: () => ({
      fps: currentFps,
      bakedMeshCount,
      assetBytes,
      totalMB: Number(((assetBytes.hdri + assetBytes.lm + assetBytes.ao + assetBytes.glb) / (1024 * 1024)).toFixed(2)),
      activeView,
      cleanMode: ui.stage.classList.contains('clean-mode'),
    }),
  };
}

init().catch((err) => {
  console.error(err);
  ui.loadingText.textContent = '加载失败：' + err.message;
});
