# EduEquip 智慧化学实验室 V2 — 阶段 3 完整 PBR 材质、实景 HDRI 反射与性能规划审计报告

> **严格阶段边界**：本阶段聚焦单组双联实验岛台的完整 PBR 物理材质体系、真实窗户/灯具测试 HDRI 反射与 Blender/Three.js 一致性联调。**未进入阶段 4（全场景正式 Cycles Lightmap 全局光照烘焙），未批量复制 8 组岛台**。V1 全目录（`frontend/index.html`、`frontend/demo-lab-3d.html`、`frontend/lab-3d/`）、阶段 1 归档（`stage01_blockout.py` / `.blend`）及阶段 2 归档（`stage02_hero_island.py` / `.blend` / `.glb` / `stage02-preview.html`）全部保持 **零修改**。

---

## 一、真实窗户/灯具测试 HDRI 与 PBR 物理材质体系总览

### 1.1 Cycles 实景教室测试 HDRI（`textures/stage03/lab_test_env.hdr`）
- **摒弃通用 `RoomEnvironment`**：在 Blender 5.3 独立环境场景 `LabV2_Stage03_EnvBake` 中，按真实中学化学实验室尺寸（`10.2 m × 12.0 m × 3.28 m`）构建「左侧整排黑框大窗（上层高亮天光 `emit=20` + 下层校园建筑/绿植天际亮度梯度 `emit=7` + 竖向黑窗棂与米色窗帘）+ 顶部 `600×600 mm` 吊顶网格与嵌入式高亮 LED 方灯阵（`emit=24`）+ 纵向线性灯带（`emit=18`）+ `600 mm` 暖米灰地砖反弹与暗色实验台轮廓」，在桌面/吸气罩反射高度（`Z = 1.35 m`）使用 **Cycles CPU（24 spp + OpenImageDenoise）** 渲染 `1024×512` 32-bit Radiance 等距柱状 `.hdr`（`1.25 MB`）。
- **双端同步驱动**：Blender World 与 Three.js（本地 `HDRLoader` + `PMREMGenerator.fromEquirectangular`，零 CDN）加载同一张 `lab_test_env.hdr`，配 `AgX` 色调映射，使玻璃台面、高透明聚碳酸酯吸气罩与镜面镀铬凳脚均真实倒映规则顶灯矩阵与侧窗自然光带。

### 1.2 核心材质物理分层明细（共 42 个导出独立材质槽、57 张打包纹理）

| 材质大类 | 独立材质槽名称 | 关键物理参数与毫米尺度纹理 | 对标参考与视觉表现 |
|---|---|---|---|
| **12mm 钢化玻璃台面** | `M_Glass_Top`、`M_Glass_Edge`、`M_Table_Core`、`M_Rubber_Trim` | 玻璃主体 `transmission=0.72, ior=1.52, roughness=0.032, clearcoat=1.0`；倒角绿边 `M_Glass_Edge` 深青绿光学切面；下方青灰承托板可见视差；四周橡胶包边配 `rubber_nylon_rough/norm`（`0.62–0.77`） | 对标图 4：清晰反射顶灯方阵，倒角青绿厚玻璃边缘与哑光防撞包边反差锐利 |
| **高透聚碳酸酯吸气罩** | `M_Hood_Clear_PC` | `baseColor=(0.99,0.996,1.0)`、`transmission=0.95`、`ior=1.58`、`thickness=0.008`、`roughness=0.042`、`clearcoat=1.0`（Three.js 走独立物理 `transmission` 通道，`transparent=false`） | 对标图 2 FUMEX：彻底消除“发白灯罩感”，可透过罩壁清晰看清后方墙线/踢脚线，弯曲穹顶呈现锐利顶灯格栅反射与边缘折射加厚感 |
| **四大物理金属分层** | ① 镜面镀铬 `M_Chrome_Mirror`<br>② 拉丝阳极氧化铝 `M_Arm_Aluminum` / `M_Steel_Profile`<br>③ 机加工不锈钢 `M_Hardware_Metal`<br>④ 烤漆/砂纹铸铁 `M_Retort_Blue` / `M_Tripod_Black` / `M_Stool_Steel` | ① `metallic=1.0`，`chrome_micro_rough.png`（`0.055–0.09`）<br>② `metallic=0.88–0.94`，方向性轴向拉丝 `alum_brushed_rough/norm`（`0.22–0.34`）+ `FUMEX ME` 规格铭牌<br>③ `metallic=0.98`，`stainless_rough/norm`（`0.16–0.26`）<br>④ 细砂/橘皮法线 `cast_iron_rough/norm` 与 `powder_coat_rough/norm` + 柔和清漆 | 镜面镀铬凳脚、拉丝铝管/凹槽桌腿、不锈钢立杆/滤篮、蓝烤漆铸铁座四层反光质感截然分明 |
| **5 种差异化工业白** | ① `M_Arm_Joint_White_PP`（暖调半哑光注塑 PP）<br>② `M_Hood_Collar_White_Ribbed`（冷调硬质螺纹塑料）<br>③ `M_Vent_Housing_PowderWhite`（工业半光烤漆钢板白）<br>④ `M_Faucet_EpoxyWhite`（高光耐蚀烤漆白 `clearcoat=0.92`）<br>⑤ `M_Socket_ABS_White`（电工细腻哑光 ABS 白） | 严禁共用单一白材质；分别匹配 `plastic_pp_rough/norm`、`powder_coat_rough/norm` 与差异化冷暖色温、清漆与粗糙度梯度 | 近景可清晰分辨注塑关节、螺纹领圈、金属烤漆风箱、高光水龙头与电工插座 5 种白质感 |
| **哑光黑水槽与三联龙头** | `M_Sink_Epoxy_Composite`、`M_Sink_Door`、`M_Faucet_Knob`、`M_Faucet_IndexBlue`、`M_Faucet_IndexGreen` | 水槽采用深炭灰环氧复合材料（`epoxy_sink_rough/norm`, `0.42–0.55`, 圆角内沿柔和微反光非死黑）；三联龙头配镀铬锁紧螺母/起泡器套圈 + 蓝（冷水）/绿（纯水）色标顶帽 + 竖纹防滑旋钮 | 对标图 4 与图 2：水槽沉稳有微颗粒质感，龙头金属件与双色阀帽细节清晰 |
| **实验器材、弯月面与正向贴图** | `M_Glass_Labware`、`M_Liquid_Cyan/Amber/Ethanol`、`M_Wood_Rack`、`M_Wire_Gauze`、`M_Decal_BeakerScale`、`M_Decal_ReagentLabel`、`M_Arm_FumexLabel`、`M_Vent_DisplayLCD` | 高硼硅玻璃 `transmission=0.95, ior=1.47`；全部液体升级为**真实凹形毛细弯月面几何**并归入不透明通道被玻璃物理折射；250mL 烧杯正向白字刻度、中文试剂瓶纸质标签（`硫酸铜溶液 CuSO4 · 0.1 mol/L`）、`FUMEX ME` 铭牌、发光 `0.52 m/s` 风速屏与自然榉木纹理、金属丝网法线；底面精度 `0.7800 m` 零悬空零下陷 | 新建现代学校实验室整洁度，无过度做旧脏污 |

---

## 二、Blender 原始 / 评估 vs GLB 导出顶点与三角面差异审计

通过 `stage03_pbr_materials.py` 直接解析 `stage03_hero_island_pbr.glb` 二进制 JSON Chunk 并与 Blender 原始可编辑网格（修改器前）及评估网格（应用 `Bevel`/`Solidify`/`WeightedNormal` 后）逐部件精确对账：

| 顶层交互节点 | Blender 原始顶点（修改器前） | Blender 评估顶点（修改器后） | GLB 导出顶点 | 顶点增长倍率（GLB / 评估） | 顶点数增长倍率（GLB / 原始） | 三角面数（Blender = GLB） |
|---|---:|---:|---:|---:|---:|---:|
| `Arm_01` – `Arm_04`（×4 支） | 14,632 | 24,504 | **38,419** | `1.568×` | `2.626×` | **47,672** |
| `Stool_01` – `Stool_04`（×4 张） | 11,448 | 14,872 | **23,076** | `1.552×` | `2.016×` | **29,216** |
| `Apparatus_L` / `Apparatus_R`（×2 组） | 7,388 | 11,216 | **17,590** | `1.568×` | `2.381×` | **21,800** |
| `Station_L` / `Station_R`（×2 张） | 2,468 | 6,116 | **11,420** | `1.867×` | `4.627×` | **11,728** |
| `Faucet_Triple`（×1 套） | 1,926 | 2,142 | **3,556** | `1.660×` | `1.846×` | **4,170** |
| `Vent_Module`（×1 套） | 652 | 2,060 | **4,004** | `1.944×` | `6.141×` | **3,832** |
| `Sink_Cabinet`（×1 座） | 448 | 1,392 | **2,539** | `1.824×` | `5.667×` | **2,620** |
| **总计 (`Hero_Island_Double`)** | **38,962** | **62,302** | **100,604** | **`1.615×`** | **`2.582×`** | **121,038** |

### 顶点增长定量成因分析
1. **非破坏性修改器评估（`38,962 → 62,302`，`+59.9%`）**：`Station`、`Vent_Module` 与 `Sink_Cabinet` 大量硬质方框保留了非破坏性 `Bevel(segments=2)` 与 `Solidify` 修改器，导出时自动评估展开，使方框类组件顶点数翻倍至 2–3 倍（同时保留 `.blend` 原工程极高的可编辑性）。
2. **glTF 顶点属性拆分（`62,302 → 100,604`，`1.615×`）**：glTF 2.0 要求每个顶点属性（`POSITION / NORMAL / TANGENT / TEXCOORD_0`）共享同一索引，因此在以下边界必然触发顶点复制：
   - **三平面盒式 UV0 接缝**：棱边相邻面分属不同 UV 投影面，约贡献 **+38%–45%** 顶点增量；
   - **硬边 / 加权法线（`WeightedNormal`）与切线空间不连续**：直角折边及金属型材凹槽处法线/切线方向跳变，约贡献 **+12%–18%** 增量；
   - **多材质槽与透明/不透明拆分**：同一节点内不同材质槽输出为独立 glTF Primitive，在材质交界边复制共用顶点，约贡献 **+3%–6%** 增量。

---

## 三、面向阶段 6（8 组双联岛台 = 32 工位）的整场 WebGL 性能优化规划

若直接将单组 `121,038` 三角面、`356` Draw Calls 朴素复制 8 份，整场将高达 `~96.8 万` 三角面与 `~2,800` Draw Calls，在 Intel UHD 630 集显或移动端将跌破 15 FPS。阶段 6 全室集成必须落地以下四项量化优化策略：

| 优化维度 | 具体落地方案 | 量化收益（8 组双联岛台 + 建筑壳体 + 仪器柜/白板） |
|---|---|---|
| **1. `InstancedMesh` 与共享 `BufferGeometry` / 材质库** | 16 张学生实验台、8 座水槽柜、8 套三联龙头、8 套吊装风箱、32 张实验凳及 32 支吸气臂的**静止同构子件**全部共享同一份 `BufferGeometry` 与 42 槽共享材质库，通过 `THREE.InstancedMesh` 按实例矩阵渲染（32 支吸气臂按 4 套姿态原型实例化，每套 8 实例，兼顾自然差异与合批） | 8 组岛台 Draw Calls 由 `~2,848` 骤降至 **`~140–190`（降幅 >15×）**；几何显存由 `~92 MB` 降至 **`~18 MB`（降幅 5×）** |
| **2. LOD0 / LOD1 分级网格策略** | 近距观察工位（距离相机 `< 3.5 m`）保留 **LOD0**（完整滚花旋钮、螺钉、弯月面与高段曲面）；中远排工位（`> 3.5 m`）自动切换 **LOD1**（简化 20 齿滚花为 12 边圆柱、隐藏微小螺栓/滤篮细肋、减少弧管段数，单组三角面由 `121k` 降至 `~42k`） | 漫游视锥内有效渲染三角面稳定控制在 **`28 万–42 万`** 以内（原朴素 8 组需 `97 万+`） |
| **3. 纹理图集 + ORM 通道合并 + KTX2 (Basis Universal) 压缩** | 将 57 张独立 PNG 纹理合并打包为 `R=AO / G=Roughness / B=Metalness` ORM 贴图，并对 Albedo/ORM/Normal 采用 KTX2 (`ETC1S` / `UASTC`) GPU 硬件纹理压缩；所有 8 组岛台与建筑壳体共享 1 套微纹理库 | 单组 GLB 体积由 `8.82 MB` 压缩至 **`~2.2–3.0 MB`**；全室纹理显存由 `~140 MB` 压缩至 **`~28–38 MB`** |
| **4. 物理透射与阴影分级控制** | 桌面端中低配集显（如 Intel UHD 630）默认 `transmissionResolutionScale = 0.5`（阶段 3 已实测提速 `+47%`），全室中仅对距离 `< 4.0 m` 的近景 2 组玻璃台面/聚碳酸酯罩开启物理 `transmission`、远排无缝回退为轻量化高光反射+低透明菲涅尔材质；主光源阴影结合阶段 4 Cycles Lightmap 静态烘焙，动态阴影仅覆盖近景主角区 | **目标整场帧率**：<br>• Intel UHD 630 集显（1440×900）：**`45–55 FPS`**<br>• 独立显卡（RTX/GTX/M 系列）：**`60 FPS` 满帧**<br>• 移动端中端机（自适应 `DPR ≤ 1.5`）：**`40–55 FPS`** |

---

## 四、本轮强制视觉自检与实质修正记录

首轮在 Chrome `1440×900` 截出无 UI 画面并与图 2、图 3、图 4 逐项比对后，主动定位并落地修正了 **5 项核心材质与渲染问题**：

1. **问题 1：首轮整体过曝 ~1.5 档，洗淡了深炭黑水槽、镀铬反差、浅紫灰凳垫与地砖层次**
   - *原因*：`lab_test_env.hdr` 含真实 20–24× 高亮灯盘/天光，叠加 `toneMappingExposure=1.02` 与 `winKey=1.35` 造成高光过曝发白。
   - *已落地修正*：将 Three.js `AgX` 曝光精准校准至 `0.58`、`environmentIntensity=0.64`，并压实 `M_Sink_Epoxy_Composite`、`M_Table_Core`、`M_Stool_Seat`、`M_Cubby_Lavender` 与 `M_Vent_Charcoal` 反照率；终版呈现沉稳哑光深炭灰水槽、高对比度镜面镀铬与饱满的新建实验室色彩层次。
2. **问题 2：首轮左侧 250 mL 烧杯内青色弯月面液体在 Three.js 透射通道中被“吞没”消失**
   - *原因*：导出分组时将液体误并入含 `KHR_materials_transmission` 的 `Apparatus_L_Glass` 网格，导致 Three.js 透射背景缓冲跳过同组液体。
   - *已落地修正*：将全部凹形弯月面液体（青色/琥珀色/酒精）迁入 `Opaque` 导出组（保留独立 `M_Liquid_*` 材质槽与 `clearcoat=1.0`），终版全部烧杯、锥形瓶、试管与酒精灯均透过高硼硅玻璃清晰折射出凹形液体弯月面。
3. **问题 3：烧杯外壁白色刻度在亮背景玻璃上辨识度偏弱，且阶段 2 旧场景残留引发 `.001` 命名冲突**
   - *原因*：纯白细字叠加亮桌面反光对比不足；首轮未安全隔离阶段 2 场景导致 `Apparatus_L.001` 漏挂贴图。
   - *已落地修正*：重构 `stage03_pbr_materials.py` 安全场景隔离逻辑（不重置 MCP 插件）实现全量零 `.001` 洁净命名；为 `decal_beaker_scale.png` 增加细腻暗边蚀刻微轮廓，终版 `250 mL / 200 / 150 / 100 / 50 / GG-17` 正向清晰可读。
4. **问题 4：测试背景墙蓝色方块偏概念化，且 `chrome_sink` 机位偏低未露出水槽内盆**
   - *已落地修正*：替换为克制现代实验室墙面铝合金分格线（作为聚碳酸酯吸气罩高透见后方的真实参照物），并抬高 `chrome_sink` 视角，同框展现哑光黑水槽、双色阀帽龙头、拉丝铝腿与镀铬凳脚。
5. **问题 5：Intel UHD 630 集显首轮全分辨率透射渲染仅 `30 FPS`**
   - *已落地修正*：启用 `renderer.transmissionResolutionScale = 0.5`、`DPR ≤ 1.5` 与 `1024×1024` 阴影图，在不损失任何倒角与镜面高光锐度的前提下，Chrome `1440×900` 实测帧率由 `30 FPS` 跃升至 **`44 FPS`（+47%）**。

---

## 五、实测测试硬件环境与 Chrome 1440×900 运行验收记录

- **CPU**：`Intel(R) Core(TM) i3-8350K CPU @ 4.00GHz`
- **Windows 显卡**：`Intel(R) UHD Graphics 630 (Driver 30.0.100.9805)`
- **Chrome WebGL 实报渲染器（`UNMASKED_RENDERER_WEBGL`）**：`ANGLE (Intel, Intel(R) UHD Graphics 630 (0x00003E91) Direct3D11 vs_5_0 ps_5_0, D3D11)`
- **浏览器与分辨率**：`Google Chrome 159.0.8154.113` · `1440 × 900`
- **本地预览地址（8088 服务常开，零外网 CDN）**：`http://127.0.0.1:8088/lab-3d-v2/stage03-preview.html`
- **资产加载体积**：
  - `stage03_hero_island_pbr.glb`：`9,265,780` 字节（`8.84 MB`）
  - `lab_test_env.hdr`：`1,313,086` 字节（`1.25 MB`）
  - 地砖 PBR 贴图（Albedo/Rough/Normal）：`769,167` 字节（`0.73 MB`）
  - **页面实测总加载体积**：**`10.82 MB`（`11,348,033` 字节）**
- **实测实时性能与零报错验证**：
  - 实测 FPS：**`44 FPS`**（Intel UHD 630 集成显卡全物理 `transmission` + 实景 HDRI）
  - 总三角面 / GLB 顶点数：**`121,038` / `100,604`**
  - 实时 Draw Calls：**`356`**
  - `console.error` / `pageerror` / HTTP 404：**`0` / `0` / `0`**

---

## 六、全部 9 张实图复检验收截图清单

全部截图保存于工作树外临时目录 `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage03-shots\`（均已逐张实图复检）：

1. `01_stage2_vs_stage3_compare.png` — 同角度阶段 2 vs 阶段 3 整组岛台与聚碳酸酯吸气罩前后并排对比图
2. `02_ref_photo_material_compare.png` — 图 2（FUMEX）与图 4（真实中学实验室）参考真图 vs 阶段 3 Three.js 实时 PBR 并排对比图
3. `03_closeup_glass_tabletop.png` — 12mm 钢化玻璃台面青绿倒角边缘、顶灯方阵倒影与烧杯刻度高清无 UI 特写
4. `04_closeup_polycarbonate_hood.png` — 高透明聚碳酸酯吸气罩（透视后墙+真实顶灯反射不发白）与 FUMEX 拉丝铝管/注塑白件/滚花旋钮无 UI 特写
5. `05_closeup_chrome_stools.png` — 镜面镀铬五脚凳脚、拉丝铝桌腿、哑光深炭灰水槽与三联龙头双色阀帽无 UI 对比特写
6. `06_closeup_apparatus_meniscus.png` — 高透玻璃器皿、液体凹形弯月面、中文试剂标签、实木试管架与金属丝网石棉网无 UI 特写
7. `07_browser_threejs_clean_ui_free.png` — 完全无 UI（`?clean=1`）Three.js Chrome `1440×900` 完整岛台实测截图
8. `08_browser_threejs_clean_closeups.png` — 完全无 UI Three.js Chrome 实时四视角局部特写拼图
9. `08b_browser_hud_perf.png` — 带实测性能 HUD 截图（佐证 GPU 型号、`44 FPS`、`121,038 Tris`、`100,604 Verts`、`356 Calls`、`10.82 MB`）
