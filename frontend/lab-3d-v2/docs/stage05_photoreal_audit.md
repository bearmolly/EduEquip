# EduEquip Lab 3D V2 — 阶段 5 浏览器摄影级写实度专项校准审计报告

- **分支**：`lab-3d-blender`（基于 Stage 4C-R2 `051e98c` 增量新建，V1 及 Stage 1–4C-R2 全部历史归档 **100% 零改动**）
- **独立预览页**：`http://127.0.0.1:8088/lab-3d-v2/stage05-preview.html`（支持 `阶段 5 / 4C-R2` 实时对比、`AgX / ACESFilmic` 实时切换、6 组标准验收机位、`H` / `?clean=1` 无 UI 模式）
- **边界遵守**：严格止步阶段 5，未批量复制其余 7 组岛台，未开发自由漫游或悬浮卡片交互；已验收的教室门、12mm 绿边玻璃台面 + 实时平面反射、镀铬五脚凳 + 双局部探针、拉丝铝腿与方案 B 轻度陈设零退化。

---

## 一、第一步低成本诊断与色调映射选型结论

1. **通道隔离诊断发现**：
   - 在 `stage05-preview.js` 通过 `?diag=lm_only` / `?diag=no_env` 隔离验证发现原 4C-R2 灰白平淡存在双根因：
     1. **Cycles 烘焙本身动态范围过平**：旧版 6 条 4.8 m 连续 LED 巨型面光 + 窗内侧 `720W` 巨型面光 + 墙顶偏高反照率（`0.74/0.80`）导致地砖 Lightmap 70% 区域压缩在 `0.57–0.74`；
     2. **Three.js 双重漫反射洗白**：未遮挡的 `winKey = 0.80` 与哑光墙顶/柜体上较高的 `envMapIntensity`（`0.12–0.36`）叠加在 Lightmap 上，进一步冲淡了阴影梯度；
     3. **柜背板细灰散点**：22 采样无 OIDN 的 `lm_cab_carcass.png` 与 `enamel_sheet_norm.png` 叠加造成暗点残留。
2. **色调映射实测选型（`AgX` vs `ACESFilmic`）**：
   - 在 Three.js r188 同机位、平衡曝光实测对比 `THREE.AgXToneMapping` 与 `THREE.ACESFilmicToneMapping`：
     - `AgX`（Three.js r188 基础版，无 Blender `Punchy` Look）在高光滚降上平滑柔和，但整体中灰与暗部反差略平；
     - **`ACESFilmic`** 在重新标定后的高动态 Cycles GI 基础上呈现更扎实的桌底阴影池、更立体的镀铬/玻璃高光微反差与更贴近图 4 实拍的色相饱和度，且帧率略优（`43 FPS` vs `41 FPS`）。
   - **结论**：选定 **`THREE.ACESFilmicToneMapping`** 为默认色调映射，并在预览页底栏保留 `AgX / ACESFilmic` 实时一键切换按钮。

---

## 二、核心四项写实改造概要

1. **全室高动态物理光照重校准（对照图 3、图 4）**：
   - 墙顶反照率降至真实建筑物理值（墙 `0.62`、吊顶 `0.64`、龙骨 `0.35`）；6 条连续灯带改为 **18 盏独立嵌入式 LED 面光**（呈现真实灯盘亮斑与吊顶四角自然压暗）；左窗采光面光外移至 220 mm 窗洞外侧（`X = -5.32 m`，扩散角 `78°`），自然形成背光左窗墙暗部与跨室衰减；Three.js 实时漫反射 IBL 与补光彻底解耦（哑光建筑面 `envMapIntensity = 0.01–0.02`，`winKey = 0.26` 仅辅助主岛台阴影与高光）。
2. **88 mm 深度 3D 捏褶逆光窗帘（对照 01、02）**：
   - 保持零穿模净空（前帘距窗台 **`+95.1 mm`**，后帘在柜背之后 **`+32.4 mm`**）；前帘 3D 几何褶深增至 **`88.0 mm`**（顶部收紧捏褶、中下部自然舒展、95 mm 双折压脚下摆微弧起伏）；独立拆分 `Room_Curtains_LM`（`512×512`）在 Cycles 中开启物理 `Translucent BSDF` 烘焙透光自阴影，实拍级还原窗框横梁暗影透射、逆光柔光褶峰与深色双折下摆。
3. **仪器柜实景玻璃倒影、高硼硅器皿与洁净背板（对照 04、05）**：
   - 移除 `M_Cab_CarcassLight` 噪点法线图并采用 **Blender 5.3 原生 Intel OIDN 去噪** 烘焙 `2048×2048` 柜体 Lightmap，彻底根治背板细灰散点并增强层板下柔影；
   - 玻璃器皿升级为 **暗折射轮廓菲涅耳 + 双垂直高光条 + 底部厚玻璃折射环 + 刻度线** 光学着色器，透门清晰可辨；
   - 推拉玻璃门升级为采样 **柜前专属 `256px` 锐利 `CubeCamera` 探针** 的 Schlick 菲涅耳玻璃（0 ms/帧），正面通透、斜角清晰映出真实顶灯灯盘倒影。
4. **统一 Cycles + OIDN 重烘焙与探针刷新**：
   - 分步安全完成 `lm_floor.png`、`lm_walls_ceiling.png`、`lm_curtains.png`、`lm_cab_carcass.png`、`lm_cab_props.png`、`lm_room_context.png` 与 `room_gi_env.hdr` 重烘焙，并在 GI 加载后刷新左右双局部镀铬探针、柜前门反射探针与中室玻璃反射探针。

---

## 三、强制「对照原实拍图」自查并实修的最假 3 处

1. **仪器柜新增器皿与试剂瓶坐标偏移悬空**：首轮核验 `05_cabinet_closeup_clean.png` 发现新增器皿悬空约 15 cm 且右侧 1 只烧瓶越出柜边 → 对齐 `s4r2` 精确层板顶面标高（`tz1=1.159 m`, `tz2=1.574 m`）与格心坐标（`cy4=-1.864 m`, `cy5=-1.012 m`）及着色器底部折射环高度，重导出并重烘 `lm_cab_props.png`，所有器皿/试剂瓶严密落座零悬空。
2. **全室曝光偏暗发闷、窗外日光与逆光窗帘亮度不足**：对照图 4 与窗帘 01/02 实拍，首轮 AgX 曝光偏灰暗 → 校准各通道 Lightmap 权重与 `ACESFilmic` 曝光（`1.00`）、提亮逆光窗帘透光与窗外校园曝光（`3.35`），画面恢复明快通透的实拍日光感且完整保留桌底暗部与背光墙反差。
3. **7 组背景占位台面偏暗哑且主岛台平面反射略有锯齿**：对照图 4 实拍全室台面统一的淡青亮面玻璃反光 → 升级背景占位台面为带局部顶灯高光反射的淡青钢化玻璃着色器（零新增三角面），并将主岛台实时平面反射 RT 分辨率比例由 `0.42` 提升至 `0.56`，顶灯与万向臂倒影边缘更锐利平滑。

---

## 四、Intel UHD Graphics 630 实测性能（1440×900，平面反射 ON，1.6m 全景机位）

| 指标 | Stage 4C-R2 基线 | Stage 5 摄影级校准（ACESFilmic） | Stage 5（AgX 对照） |
| --- | ---: | ---: | ---: |
| **稳定实时 FPS** | `44 FPS` | **`43 FPS`** | `41 FPS` |
| **Draw Calls** | `202` | **`202`** | `202` |
| **总三角面（Triangles）** | `171,962` | **`193,498`** | `193,498` |
| **总顶点数（Vertices）** | `186,643` | **`205,551`** | `205,551` |
| **总资源体积** | `34.35 MiB` | **`39.77 MiB`** | `39.77 MiB` |
| **Console / Page Errors** | `0 / 0` | **`0 / 0`** | `0 / 0` |

---

## 五、7 张高清验收截图清单（本地临时目录，未入库）

1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\01_human_eye_panorama_clean.png`
2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\02_ref4_match_clean.png`
3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\03_hero_island_closeup_clean.png`
4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\04_curtain_closeup_clean.png`
5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\05_cabinet_closeup_clean.png`
6. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\06_sbs_vs_real_photos.png`
7. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage05-shots\07_agx_vs_aces_and_perf.png`
