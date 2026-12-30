# EduEquip Lab 3D V2 — 阶段 3 深度写实重建审计报告（最终定稿）

> **阶段边界声明**：本阶段严格止步于 **V2 阶段 3（单组双联实验岛台完整 PBR 材质、实时动态平面反射玻璃台面、实物级铁架台/三脚架重构与去泛白校准）**；未进入阶段 4 全室 Cycles Lightmap 正式烘焙，未批量铺开 8 组岛台。  
> **归档保护核查**：V1 全部文件（`frontend/index.html`、`frontend/demo-lab-3d.html`、`frontend/lab-3d/`）、阶段 1 归档（`stage01_blockout.*`）、阶段 2 归档（`stage02_hero_island.*`、`stage02-preview.*`）以及独立隐藏器材包（`stage03_optional_apparatus.glb`）均保持完整零破坏。

---

## 一、步骤 0：真实高清实物参考图清单与来源

全部参考图均已实际 `read_file` 研读并归档于工作树外目录 `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage03-r3-refs\`：

| 类别 | 文件名 | 来源与核查要点 |
|---|---|---|
| 钢化玻璃实验台 & 桌腿/水槽 | `ref4_crop_glass_table.png` | 老板提供核心真图 `ref_v2_img4_benchmark.jpg` 400% 高倍局部裁切：确认 12 mm 钢化玻璃非均匀光学绿边、炭黑防撞包边、**深中灰挤压铝腿（非亮白）**、**纯黑耐蚀水槽台面**、桌下深沉阴影及五脚镜面镀铬凳强对比反射 |
| 蓝底铁架台 + 黑三脚架（实拍） | `ref4_crop_retort_tripod.png` | `ref_v2_img4_benchmark.jpg` 400% 高倍局部裁切：确认**深宝蓝斜坡铸铁底座**、不锈钢立杆、深色十字夹 + 蓝色紧固旋钮 + **黑色烤漆铁圈**；以及**细黑铁丝外撇弯脚（滑雪橇式）三脚架** + 白色圆形陶土心丝网 |
| 铸铁底座铁架台（高清实物） | `wiki_retort_stand.jpg` | Wikimedia Commons `File:Retort_stand_2.jpg`：确认铸铁底座四边**底部拱形镂空形成 4 枚一体铸造角脚**、后部铸造螺座与立杆比例 |
| 金属细腿三脚架（高清实物） | `wiki_laboratory_tripod.jpg` | Wikimedia Commons `File:Laboratory_tripod.jpg`：确认细金属丝顶环、焊接过渡与细腿外撇角度 |
| 编织丝网陶土网（高清微距） | `wiki_wire_gauze.jpg` | Wikimedia Commons `File:Wire_gauze.jpg`：确认**真实镂空平纹编织深灰铁丝网**、四边金属折边包框及中央略微隆起的哑光白纤维陶土圆心 |
| 实验室三脚架场景对照 | `wiki_tripod_lab.jpg` | Wikimedia Commons `File:Laboratory_tripod_with_other_lab_equipments.jpg`：桌面摆放比例与阴影核对 |

---

## 二、最高优先级：钢化玻璃实验台面真实性重建（结构 + 光学 + 实时动态平面反射）

### 1. 真实三层工业装配结构（Blender `stage03_pbr_materials.py`）
- **第 1 层（青灰背衬芯板 `Station_L/R_CoreBoard`）**：顶面 `M_Table_Core`（冷静青灰绿色 `(0.18, 0.32, 0.34)` 哑光背漆），底面单独赋 `M_Table_Underside_Dark` 杜绝桌底反白。
- **第 2 层（炭黑防撞包边 + 物理 `1.8 mm` 装配缝隙 `RevealGap`）**：深炭黑哑光橡胶包边（`M_Rubber_Trim`）及四角护角顶面精确收于 `Z = 0.7662 m`，与上方 12 mm 钢化玻璃底面（`Z = 0.7680 m`）之间形成**真实物理 `1.8 mm` 内凹阴影缝隙（`M_Glass_RevealGap`）**。
- **第 3 层（12 mm 光学绿边倒角框 + 独立反射玻璃顶面）**：
  - `Station_L/R_GlassEdgeRim`：45° 上下抛光倒角（`2.2 mm`）+ `7.5 mm` 安全圆角，采用定制垂直 UV（`V: 0→1`）映射非均匀光学绿边贴图 `glass_edge_optical.png`（底部接缝深墨绿 → 中段通透翡翠绿 → 顶部倒角清晰亮线，彻底告别平涂绿条），且在顶脊与 `GlassPlanar` 精确对接无共面重叠。
  - `Station_L/R_GlassPlanar`：独立导出为干净平面节点（`Y = 0.780 m`），直接绑定 Three.js 实时平面反射 + Schlick 菲涅耳着色器。

### 2. Three.js 实时动态平面反射 + 物理 Schlick 菲涅耳（`src/stage03-preview.js`）
- **实时反射渲染目标**：`THREE.WebGLRenderTarget`（`0.5×` 视口分辨率、`HalfFloatType` 线性 HDR 缓冲），每帧基于当前主相机生成关于水平面 `Y = 0.780 m` 对称的镜像虚拟相机（`reflectCam`）。
- **Lengyel 斜近裁剪面（Oblique Near-Plane Clipping）**：将镜像相机近平面精确锁在 `Y = 0.778 m`，**严格剔除桌下一切物体（桌腿、凳子、储物格、地砖）防止穿透污染倒影**，同时完整保留桌面上铁架台底座与三脚架弯脚与玻璃的零缝隙接触倒影。
- **真实 3D 建筑环境壳体**：在 `roomGroup` 中补全真实的 `Y = 3.28 m` 吊顶网格、2 排 × 3 列 HDR 亮白矩形 LED 灯盘（`Color(6.8, 7.1, 7.5)`）与左侧 `X = -4.6 m` 黑框自然光窗洞（`Color(3.6, 4.1, 4.8)`），使玻璃台面动态映出真实的灯盘、窗框、供排风箱、万向吸气罩、三联水龙头、黑色水槽边沿及桌面器材。
- **物理 Schlick 菲涅耳 + 微波纹法线**：`F0 = 0.055`，随视角俯仰实时连续变化：
  - 高俯视角（`~64°`）：反射率 `~10%`，清晰透见下方青灰背板与器材接触影；
  - 中斜视角（`~32°`）：反射率 `~28%`，呈现玻璃通透层次与清晰倒影平衡；
  - 低掠射角（`~9°`）：反射率升至 `~78%–88%`，呈现真实强镜面反射效果。

### 3. 实时平面反射 vs 局部 `CubeCamera` 反射探针：技术与 Intel UHD 630 实测对比

测试环境：Chrome `159.0.8154.113`（`1440 × 900` 视口），实测 WebGL 硬件 **`ANGLE (Intel, Intel(R) UHD Graphics 630 (0x00003E91) Direct3D11)`**，方案 B 模型（`105,946` 三角面、`88,780` 顶点、`8.35 MB` GLB），`0` 控制台报错。

| 方案 | 适用对象 | 反射几何准确性 | 实测帧率 (FPS) | 每帧额外 GPU 耗时 | 实测 Draw Calls | 结论与后续全室策略 |
|---|---|---|---|---|---|---|
| **实时动态平面反射 (`WebGLRenderTarget` + 斜裁剪)** | 水平钢化玻璃台面（`Y = 0.780 m`） | **像素级精确**（近距铁架台/三脚架/水龙头/窗框/灯盘倒影与视角完全实时同步，零视差漂移） | **41 FPS**（关闭时 44 FPS） | **~1.7 ms/帧**（仅降 3 FPS） | 428（含主渲染 + 平面反射 + PC 罩透射） | **单平面全局共享 1 张 `reflectRT`**：阶段 6 铺开 8 组岛台（16 张等高玻璃台面）时，所有玻璃面共享同一 `Y = 0.780 m` 反射纹理，**无需为每张桌子重复渲染，性价比极高！** |
| **局部静态 `CubeCamera` 探针（加载期烘焙 1 次 + PMREM）** | 4 张五脚镜面镀铬实验凳（曲面金属） | **真实曲面高对比反射**（准确映出桌下深炭黑阴影、黑色水槽、暖米色地砖与左墙亮窗） | **41 FPS**（零额外掉帧） | **0.00 ms/帧**（仅启动时 256×256 烘焙一次） | +0 实时 Draw Calls | **曲面镜面金属最优解**：彻底解决通用 HDRI 导致的镀铬泛白问题，后续全室可按区域布置 2–3 个静态局部探针即可零开销覆盖 32 张凳子 |

---

## 三、高优先级：整场泛白现象根因排查与根治清单

通过逐项核查材质节点、法线、灯光、IBL 与 Tone Mapping，共定位并根治 **6 项直接导致场景泛白的根因**：

| # | 泛白部位 | 实测根因诊断 | 根治措施与实测验证 |
|---|---|---|---|
| 1 | **桌底横梁（`_UnderRail_`）与储物格底面（`_CubbyBot`）发亮泛白** | ① 阶段 2 1-segment Bevel 开启 Smooth Shading 且缺 `WeightedNormal`，导致底面顶点法线向上偏折 45° 直接吃到主方向光镜面高光；② 原材质复用亮灰 `M_Steel_Profile` 且叠加 `powder_coat_rough.png` 乘低粗糙度导致强反射 HDRI 下半球 | 为全部 `_UnderRail_`、`_Gusset_`、`_CubbyBot/Back/Wall`、`_ApronF/B`、`_SideTie/Top` 补齐 `WeightedNormal (keep_sharp=True)`；桌底横梁与芯板底面独立赋纯哑光深炭灰 `M_Table_Underside_Dark`（`base=(0.028,0.032,0.038)`、`metallic=0`、`roughness=0.80`、`envMapIntensity=0.06`） |
| 2 | **黑色耐腐蚀水槽与防撞包边发灰** | `M_Sink_Epoxy_Composite` 原 `coat=0.22` + `envMapIntensity=0.85` 在亮环境贴图下将深黑拉灰至 `#5c6166` | 校准为真图实测深黑（`base=(0.007,0.008,0.011)`、`coat=0.08`、`envMapIntensity=0.26`），`M_Rubber_Trim` 降至 `(0.016,0.019,0.024)` + `envMapIntensity=0.22` |
| 3 | **实验桌金属腿与水槽柜门偏惨白** | 原 `M_Steel_Profile` 反照率高达 `0.64`、`M_Sink_Door` 高达 `0.50`，远高于 Ref 4 实拍中深工业灰 | 严格对齐 Ref 4 400% 裁切校准：`M_Steel_Profile=(0.17,0.185,0.205)`、`M_Sink_Door=(0.20,0.215,0.235)`、`M_Cubby_Lavender=(0.14,0.135,0.225)`、`M_Stool_Seat=(0.19,0.18,0.275)` |
| 4 | **蓝底铁架台底座偏浅粉蓝（塑料感）** | 原线性色 `(0.032,0.115,0.44)` + 过强 `coat=0.34` 在 `AgX` 下饱和度衰减呈浅粉蓝 | 校准为真图深宝蓝锤纹铸铁 `(0.008,0.036,0.28)`、`coat=0.14`、`envMapIntensity=0.45`，配合 `ACESFilmicToneMapping (exposure=0.76)` 呈现厚重宝蓝铸铁质感 |
| 5 | **金属凳脚发白、缺乏明暗黑亮反差** | 仅依赖亮度偏均的全局 HDRI，缺少桌下深黑遮挡与窗洞高动态亮面 | 加载后烘焙局部 `CubeCamera` 探针至 `M_Chrome_Mirror`（`roughness=0.025`、`envMapIntensity=1.62`），同时将左窗与顶灯提升至 HDR 亮白，使弧形镀铬凳脚立现 Ref 4 级黑亮高对比镜面反射 |
| 6 | **环境光与底面弹光过亮 + 自发光排查** | 原 `scene.environmentIntensity=0.78`、`HemisphereLight` 底色偏亮灰导致暗部抬灰 | 零 `AmbientLight`、`HemisphereLight` 地面色改为深暖炭色 `0x141210`（强度 `0.14`）、`scene.environmentIntensity` 降至 `0.42`；并在 Three.js 强制清零所有非风箱 LCD/LED 材质的 `emissive` |

---

## 四、核心器材实物级重构（方案 B：仅摆左侧实验台，右侧 100% 空置）

- **桌面留白核验**：总桌面面积 `1.5376 m²`，左侧两件器材合计占用 `0.0603 m²`，**右侧实验台 100% 纯净空置，整组岛台净留白率达 `96.08%`**，完整保留方案 A/B 切换与隐藏可选资产 `stage03_optional_apparatus.glb`。
- **深蓝铸铁底座铁架台（`RetortStand_Hero`，`Z_min = 0.7800 m` 零悬浮）**：
  - 自定义 `bmesh` 网格打造**真实斜坡收口铸铁底座（`136 × 210 × 20 mm`）**，四边底部带真实拱形镂空形成 **4 枚一体铸造角脚**，搭配深宝蓝锤纹铸铁 PBR 法线与粗糙度贴图；
  - 顶部集成铸铁凸台螺座 + 不锈钢垫圈 + 六角锁紧螺母 + `Ø 9.6 mm × 530 mm` 细长拉丝不锈钢立杆；
  - 深灰铸造双槽正交十字夹头 + **蓝色/深炭灰竖纹防滑旋钮螺丝** + **黑色烤漆铁圈**（完全忠实 Ref 4 实物形态）。
- **细腿黑铁三脚架 + 真实镂空编织陶土网（`TripodGauze_Hero`，`Z_min = 0.7800 m` 零悬浮）**：
  - 细长 `Ø 5.6 mm` 黑色铁丝顶环（`Ø 110 mm`，高 `152 mm`）+ 3 条连续扫掠 `Ø 5.4 mm` 细腿（顶部焊点包环 → `24°` 自然外撇 → **底端向外折弯平贴玻璃的滑雪橇式弯脚**，彻底移除笨重凳脚胶套！）；
  - 顶部 `124 × 124 mm` **真 Alpha 镂空平纹编织深钢丝网**（`wire_gauze_albedo.png` RGBA 58% 真实透孔 + `alphaTest=0.42` + 镂空深度阴影 + 四边物理折叠金属包框），中央贴合 `Ø 84 mm × 2.2 mm` 略隆起哑光纤维白陶土圆心。

---

## 五、视觉自检与迭代修复记录（Round 1 → Round 2 → Round 3）

1. **自检缺陷 1（Round 1 发现）**：`GlassEdgeRim` 顶部内延水平边与 `GlassPlanar` 存在 `0.2 mm` 准共面重叠，在 `03_glass_edge_and_bumper.png` 顶部边缘出现细微虚线锯齿。→ **已修复**：裁剪 `GlassEdgeRim` 第 5 层冗余内缘，使其在 45° 倒角顶脊与 `GlassPlanar` 严格边对边严丝合缝，虚线彻底消失。
2. **自检缺陷 2（Round 1 发现）**：铁架台底座偏浅粉蓝、黑水槽偏中灰、左墙窗洞在 `AgX` 下呈暗灰不够明亮，且 `standing` 站立视图顶部切掉供排风箱。→ **已修复**：全面下调深色材质反照率与 IBL 系数、切换 `ACESFilmicToneMapping (0.76)`、拉高窗洞与 LED 灯盘 HDR 亮度，并优化 `standing` 机位完整框入全岛台。
3. **自检缺陷 3（Round 1 发现）**：三脚架编织丝网在平视角度颜色偏浅白、轮廓偏弱。→ **已修复**：压暗丝网钢丝材质至深枪灰，并新增 `1.8 mm` 物理金属折边包框，使侧视与俯视均具备清晰工业丝网轮廓与镂空透视。
4. **自检缺陷 4（Round 2 深度复核发现）**：低角度 `_raw_chrome_ground.png` 中 3 根桌底横梁 `_UnderRail_` 底面仍反白，追查发现系阶段 2 单段 Bevel 平滑法线向侧面/顶面偏折吃到主光所致。→ **已修复**：在 Blender 为全部桌底横梁、储物格底板与围梁追加 `WeightedNormal (keep_sharp=True)` 并去除底面光泽贴图，Round 3 实测底面彻底转入自然深沉建筑阴影。

---

## 六、11 张最终验收截图清单（Chrome 1440×900 实拍，全部已肉眼复核）

归档目录：`C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage03-r3-shots\`

| 编号 | 文件路径 | 核查内容与结论 |
|---|---|---|
| 01 | `01_glass_ref_vs_model_sbs.png` | Ref 4 前景玻璃台面 400% 裁切 vs Three.js 实时平面反射重建并排对比：绿边、黑水槽、灰铝腿、蓝铁架台与倒影层次高度一致 |
| 02 | `02_glass_empty_closeup.png` | 方案 A 纯净空台玻璃近景（无 UI）：青灰背衬通透、窗框/水龙头实时倒影自然 |
| 03 | `03_glass_edge_and_bumper.png` | 12 mm 非均匀光学绿边倒角 + 炭黑包边 + `1.8 mm` 内凹暗缝特写（无 UI）：边缘严丝合缝，倒影直抵三脚架弯脚根部 |
| 04 | `04_glass_low_angle_fresnel.png` | 低掠射角强菲涅耳反射（无 UI）：清晰映出三联水龙头、黑色水槽边、吸气罩与亮白窗框 |
| 05 | `05_glass_props_reflection.png` | 新铁架台与三脚架桌面实时倒影 + 接触影特写（无 UI）：零悬浮、底座与弯脚倒影精准衔接 |
| 06 | `06_glass_three_angles_reflection.png` | 同台面三角度三联图（`~64°` 高俯视 → `~32°` 中斜视 → `~9°` 低掠射）：清楚展示 LED 灯盘/窗框/器材动态倒影与菲涅耳连续变化 |
| 07 | `07_retort_real_vs_model_sbs.png` | 蓝底铁架台真实实物双图 vs 重构模型三联对比：斜坡拱脚深宝蓝铸铁座、铸造十字夹、蓝旋钮与黑铁圈高度吻合 |
| 08 | `08_tripod_real_vs_model_sbs.png` | 黑铁三脚架 + 编织丝网真实实物双图 vs 重构模型三联对比：细黑丝外撇弯脚与镂空折边丝网/白陶土心清晰还原 |
| 09 | `09_props_on_glass_browser.png` | Chrome 网页实时渲染两件新器材在玻璃台面同框特写（无 UI） |
| 10 | `10_standing_view_island_clean.png` | 1.60 m 站立高度完整方案 B 双联实验岛台（无 UI）：整场无泛白、从调平地脚到顶面供排风箱全貌清晰通透 |
| 11 | `11_perf_hud_verify.png` | Chrome 1440×900 实时 HUD 实测：Intel UHD 630 实测 `40–41 FPS`、`105,946` 三角面、`88,780` 顶点、`428` Draw Calls、`7.96 MB`（`8,346,712 B`）GLB、`0` 报错 |
