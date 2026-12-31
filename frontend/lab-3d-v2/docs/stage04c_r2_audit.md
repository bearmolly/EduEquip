# EduEquip Lab 3D V2 — Stage 4C-R2 专项精修审计报告

- **分支**：`lab-3d-blender`（基于 Stage 4C 归档基线）
- **独立预览页**：`http://127.0.0.1:8088/lab-3d-v2/stage04c-r2-preview.html`（内置 `4C-R2 / 4C` 一键切换、8 组锁定对照相机、`H` / `?clean=1` 无 UI 截图模式）
- **归档保护边界**：`frontend/index.html`、`frontend/demo-lab-3d.html`、`frontend/lab-3d/` 及 Stage 1 / 2 / 3 / 4A / 4B / 4C 全部历史归档零改动；其余 7 张背景实验岛保持轻量占位未复制扩充。

---

## 一、三项核心整改与自检修复清单

### 1. 窗帘专项整改（参考图 01 / 02）
- **核心改动**：
  - 校准前窗内台面外挑至 `48 mm`（`X = -5.052 m`），顶滑轨/窗帘盒前移至 `X = -4.936 m`，前窗 7 褶非对称捏褶垂帘实测距窗台前缘净空 **`+76.3 mm`**（原 4C 为 `-63.1 mm` 穿插），彻底消除白窗台方块穿帮。
  - 后窗保持全高窗帘（`Z = 0.935..2.912 m`，未裁短），精准安装于 `95 mm` 窗口凹槽内（`X = -5.160..-5.107 m`），位于左墙五联柜背板后方 **`+25.0 mm`** 净空（原 4C 为 `-118.5 mm` 斜穿柜顶），零穿模。
  - 增加顶部挂钩滑轨、双折加厚下摆缝线（`95 mm`）与窗侧自然柔光背透层次。
- **自检发现并修复的 3 个问题**：
  1. 去除初版亚麻贴图中水平纬线周期性摩尔纹，并将垂直褶皱深度由 `36 mm` 加深至 `44 mm`，消除中景条纹干扰。
  2. 引入非对称褶距/褶深与轻微下摆自然起伏、前缘微弧收口，消除窗帘边缘僵直矩形感。
  3. 校准单层逆光微透与 `95 mm` 双折下摆/顶帘头的明暗反差，贴合真实日光垂帘质感。

### 2. 教室前后门专项整改（参考图 03 + 保留竖向观察玻璃窗）
- **核心改动**：
  - 在 `Wall_Right` 与 `Wall_Rear` 实体挖出门洞，踢脚线与墙裙严格截停在门套外缘。
  - 移除刺眼纯黑假门框，重构为缎面浅灰钢质烤漆门套（`72 mm` 扣板 + 清晰拼接缝 + `18 mm` 止口阶梯）、`44 mm` 错层内嵌门扇（底部 `8 mm` 离地缝）以及实体贯通 `190×650 mm` 竖向观察玻璃窗（窄深灰压条 + 清透反光玻璃）。
  - 门洞后方新建双色走廊外空间（浅灰绿下墙裙 + 米白上墙 + 走廊立柱 + 顶部走廊面光源），透窗可见清晰明暗纵深。
  - 删除悬空误摆的白色 `CloserBody` 块体；门楣上方居中新增 `化学实验室 302 / CHEMISTRY LABORATORY` 深色标牌；配装参考图 03 同款哑光黑长方形面板 + 镀铬锁芯 + L 型拉手（实测 `34 mm` 离门净距）。
- **自检发现并修复的 3 个问题**：
  1. 修复门牌 UV 朝向翻转（`uv_box=(1.0, 1.0, 0.0, 0.0)`），确保 `化学实验室 302` 居中正向、不倒置不镜像。
  2. 排查并移除初版横跨观察窗洞的实心 `OuterShadowTrim` 背板，改为仅包围门套外沿的三边 `4 mm` 细影缝，完全恢复透窗明亮双色走廊视野与斜角玻璃反光。
  3. 为走廊补充双色墙裙并提升 `M_R2_DoorVisionGlass` 镜面反射强度（`opacity=0.20, roughness=0.022, envMapIntensity=2.80`），兼顾透视走廊与斜角真实反光。

### 3. 左墙五联仪器柜专项整改（参考图 04 / 05）
- **核心改动**：
  - 拆分独立高密度 Lightmap UV2：`Room_CabCarcass_LM` 专供 5 组柜体结构大面（`560` 面独占 `2048×2048` 贴图），柜体背板 UV2 密度实测 **`252.4 texels/m`**（远超 `≥ 240 texels/m` 要求，较 4C 的 `37.7 texels/m` 提升 **6.7 倍**）；零散道具另拆 `Room_CabProps_LM`（`1024×1024`）。
  - 严格分层透明渲染顺序：`Room_Cab_Glassware`（`renderOrder=1`）→ `Room_Cab_DoorGlass`（`renderOrder=2`，单面 `FrontSide` 清晰反光，彻底去除 `DoubleSide` 灰雾）→ `Room_Cab_GlassEdge`（`renderOrder=3`，`1.6 mm` 超薄淡青绿玻璃截面边）。
  - 重制参考图 04/05 风格蓝色塑料收纳盒（`2.5°` 上宽下窄拔模斜度、圆角卷边、侧壁加强筋、底部内缩卡脚严密叠扣，哑光饱和蓝 PP 材质）与旋成高硼硅玻璃仪器（锥形瓶、带嘴烧杯、带刻度环量筒、透明/白色 HDPE 试剂瓶与红/蓝/深色螺口瓶盖、棕色广口瓶），5 个柜格分区错落陈列不机械重复。
- **自检发现并修复的 3 个问题**：
  1. 将零散五金/底座从 `Room_CabCarcass_LM` 剥离，使柜体背板像素密度从 `149.1` 提升至 `252.4 texels/m`，叠加保边双边平滑去噪后实现瓷白细腻无花斑的背板漫反射。
  2. 强化高硼硅玻璃器皿边缘菲涅耳折反与细微白色刻度环（`opacity=0.36, metalness=0.06, envMapIntensity=3.10`），确保透柜门清晰可辨。
  3. 加深哑光蓝色收纳盒本色并提高单面玻璃门斜角清漆反光（`roughness=0.020, envMapIntensity=2.55`），同时保持对内部器皿的高通透度。

---

## 二、统一 Cycles GI 重烘焙与性能对比（Intel UHD 630）

测试口径：Chrome 1440×900 视口、实时平面反射 ON、锁定 `1.6 m` 人眼全景机位（`human_eye`）、零后台重烘焙干扰。

| 指标 | Stage 4C 基线 | Stage 4C-R2 精修 | 变化说明 |
| --- | ---: | ---: | --- |
| **实时帧率（Intel UHD 630）** | `44 FPS` | **`44 FPS`** | 帧率持平，零掉帧 |
| **Draw Calls** | `186` | **`202`** | `+16`（透明分层 + 独立高密柜体/走廊） |
| **场景总三角面（Triangles）** | `168,620` | **`171,962`** | `+3,342`（`+2.0%`） |
| **总顶点数（Vertices）** | `185,929` | **`186,643`** | `+714`（`+0.4%`） |
| **资产传输体积（GLB + Lightmap/HDR/贴图）** | `33.89 MiB` | **`34.35 MiB`** | `+0.46 MiB`（`+1.4%`） |
| **柜体背板 UV2 密度** | `37.7 texels/m` | **`252.4 texels/m`** | **6.7× 提升**（达标 `≥ 240`） |
| **前窗帘距窗台 / 后窗帘距柜背净空** | `-63.1 / -118.5 mm` | **`+76.3 / +25.0 mm`** | **零穿模** |
| **Console / Page Errors** | `0 / 0` | **`0 / 0`** | 无报错 |

---

## 三、交付产物与对照截图清单

- **核心工程与模型资产**：
  - `frontend/lab-3d-v2/blender/stage04c_r2_fixtures.blend`（Blender 保持打开且已保存）
  - `frontend/lab-3d-v2/models/stage04c_r2_room_fixtures.glb`（`13.90 MiB`，`63,140` tris，`14` 网格）
  - `frontend/lab-3d-v2/textures/stage04c_r2/`（`lm_floor.png`、`lm_walls_ceiling.png`、`lm_cab_carcass.png`、`lm_cab_props.png`、`room_gi_env.hdr` 及新窗帘/门牌贴图）
  - `frontend/lab-3d-v2/stage04c-r2-preview.html`、`frontend/lab-3d-v2/src/stage04c-r2-preview.js`
- **6 张实测高清对照截图（本地临时目录，未入库）**：
  1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\01_curtain_before_after.png`
  2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\02_door_before_after.png`
  3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\03_cabinet_before_after.png`
  4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\04_cabinet_row_and_curtain_junction.png`
  5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\05_classroom_human_eye_clean.png`
  6. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04c-r2-shots\06_perf_hud_4c_vs_r2.png`
