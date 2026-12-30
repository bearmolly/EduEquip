# EduEquip Lab 3D V2 — 阶段 4A：金属物理分层优化与真实教室光照反射环境审计报告

> **阶段定位与红线**：本轮聚焦 **V2 阶段 3 金属真实性专项优化（5 大金属/涂层严格物理分层 + 桌底 Cycles AO + 左右双 `CubeCamera` 镀铬探针）+ 阶段 4 初步真实教室光照与反射环境搭建（将单组高精度双联实验岛台放回 `10.20 m × 12.00 m × 3.28 m` 完整教室空间联调）**；完整保留上一轮已验收的 **12 mm 钢化玻璃台面（光学绿边 + `1.8 mm` 内凹暗缝 + 实时动态平面反射 + Schlick 菲涅耳）与方案 B（轻度陈设）**。待老板验收通过后，再进入阶段 4 正式整场 Cycles Lightmap 烘焙。  
> **历史归档零修改核查**：V1 全目录、`stage01_blockout.*`、`stage02_hero_island.*`、`stage02-preview.*`、`stage03_pbr_materials.blend`、`stage03_scheme_a_empty.glb`、`stage03_scheme_b_minimal.glb`、`stage03_optional_apparatus.glb` 及 `stage03-preview.html` 均保持 100% 原始字节零改动。

---

## 一、5 大金属与表面涂层物理分层标定表（严格区分裸露金属与介电质涂层）

严格对照 `ref_v2_img4_benchmark.jpg`（图 4）、`ref_v2_img2_fumex.jpg`（图 2）与 `ref_v2_img3_lighting.jpg`（图 3），**严禁将粉末喷涂钢材或烤漆钣金误设为 `metalness = 1`**：

| 层级 | 材质名称 | 应用部件 | 物理类型 | `metalness` | `roughness` 区间与贴图 | `clearcoat` / 法线 | 线性反照率 (Linear RGB) | 关键视觉特征 |
|---|---|---|---|---:|---|---|---|---|
| **1. 镜面镀铬** | `M_Chrome_Polished` | 五脚弧形实验凳支脚、脚踏圈、升降活塞杆、龙头转接环 | **裸露金属** | `1.00` | `0.035–0.055` (`chrome_polished_rough.png`) | 无清漆；驱动于**左右独立局部 `CubeCamera` 探针** | `(0.62, 0.65, 0.70)`（对应 `#ccd2d8` 防裁白） | 顶部映出深黑桌底阴影带、底部映出暖米地砖、侧面映出黑水槽与亮窗/顶灯锐利高光 |
| **2. 拉丝阳极氧化铝** | `M_Alum_Anodized_Leg` / `M_Arm_Alum_Tube` (+ `M_Alum_Groove_Shadow`) | 实验台竖向凹槽型材桌腿、水槽柜立角压条、FUMEX 吸气臂圆管 | **阳极氧化裸金属** | `0.85–0.90` | `0.24–0.35` (`alum_anodized_leg_rough.png`) | 纵向方向性拉丝法线 (`alum_anodized_leg_norm.png`) | 桌腿 `(0.46, 0.48, 0.51)`；凹槽 `(0.22, 0.24, 0.26)`；臂管 `(0.58, 0.61, 0.65)` | 纵向凹槽层次清晰、倒角棱边呈现柔和金属高光，彻底消除旧版惨白塑料感 |
| **3. 裸露不锈钢** | `M_Stainless_Hardware` | 铁架台立杆/垫圈/六角锁母、水槽滤篮、外露螺钉/角铁螺栓/调平螺杆 | **裸露不锈钢** | `0.97` | `0.16–0.26` (`stainless_fine_rough.png`) | 细车削/拉丝法线 (`stainless_fine_norm.png`) | `(0.56, 0.585, 0.60)`（温润钢色 `#c6cacd`） | 细腻金属光泽清晰区别于镜面镀铬（`0.04`）与哑光拉丝铝（`0.30`） |
| **4. 粉末喷涂钢材** | `M_Steel_Powder_Frame` / `M_Steel_Powder_Underdesk` / `M_Retort_Base_Blue` / `M_Tripod_Black` / `M_Stool_Steel` | 实验台前后围梁、底拉梁、桌底横梁、角部 L 形加强件、深蓝铸铁铁架台座、黑三脚架、凳气压缸外筒 | **介电质涂层（非纯金属）** | **`0.08–0.12`** | `0.36–0.46` (`powder_steel_rough.png`) | 细微粉末喷涂微颗粒法线 (`powder_steel_norm.png`, 14×平铺) + `clearcoat 0.10–0.16` | 围梁 `(0.26, 0.275, 0.295)`；桌底横梁 `(0.065, 0.070, 0.078)`；蓝铸铁 `(0.008, 0.036, 0.28)` | 厚重哑光微光泽工业涂装，与拉丝铝桌腿形成真实异材装配边界，桌底深沉绝不泛白 |
| **5. 烤漆钣金** | `M_Sink_Cabinet_Door` / `M_Vent_Housing_PowderWhite` | 水槽柜正/侧面烤漆钣金门板、吊装供排风箱金属外壳 | **介电质烤漆涂层** | **`0.06–0.07`** | `0.26–0.34` (`enamel_sheet_rough.png`) | 极细烤漆微纹法线 (`enamel_sheet_norm.png`, 10×平铺) + `clearcoat 0.30–0.32 (rough=0.14)` | 柜门 `(0.25, 0.265, 0.285)`；风箱 `(0.68, 0.69, 0.70)` | 钣金 3.2 mm 折边产生柔和宽阔高光，正/侧面明暗体积感突出 |

---

## 二、三大重点金属结构精修与双局部 `CubeCamera` 探针验证

### 1. 实验桌金属支撑结构 + Cycles 真实桌底 AO (`ao_underdesk.png` → `uv1`)
- **异材结构细分**：竖向凹槽桌腿独立使用 `M_Alum_Anodized_Leg` + 槽内 `M_Alum_Groove_Shadow`，前后围梁与底拉梁使用介电质喷涂钢 `M_Steel_Powder_Frame`，桌底横梁/角撑使用深暗遮蔽喷涂钢 `M_Steel_Powder_Underdesk`；新增顶底封盖暗缝、角部 L 形连接件与外露不锈钢六角螺栓头，且全部梁板附加 `WeightedNormal (keep_sharp=True)` 杜绝斜向法线串光。
- **真实 Cycles 桌底环境遮蔽烘焙**：在 Blender 中为 `Station_L`、`Station_R` 与 `Sink_Cabinet` 的桌下及柜体结构统一生成非重叠第 2 套 UV（`UVMap_AO` / `TEXCOORD_1`），以 32 采样（关闭 OIDN 防止小 UV 岛水彩斑块 + 3×3 平滑滤波）烘焙 `1024×1024` 真实 Cycles AO 贴图 `textures/stage04a/ao_underdesk.png` 并绑至 Three.js `m.aoMap (channel=1)`，使桌底横梁、紫灰书斗内腔与桌腿转角自然深沉暗于玻璃台面。

### 2. 五脚镜面镀铬实验凳：双局部 `CubeCamera` 反射探针多位置验证
- 在真实教室内的 Hero 岛台（`X = +2.20, Z = +2.28`）下方布置 **2 个独立局部 `CubeCamera` 探针（`256×256 HalfFloat`，加载期烘焙一次 + PMREM，`0.00 ms/帧` 实时开销）**：
  - **左探针 `probeL`**（世界坐标 `(1.34, 0.32, 2.44)`，服务 `Stool_01`、`Stool_02`）：靠近中央 1.50 m 主过道与左侧黑框大窗，实测镀铬支脚外侧映出更明亮的左侧窗光亮带与过道纵深，顶部映出深暗桌底阴影，底部映出暖米地砖。
  - **右探针 `probeR`**（世界坐标 `(3.06, 0.32, 2.52)`，服务 `Stool_03`、`Stool_04`）：靠近黑色水槽柱柜与右侧建筑墙体，实测镀铬支脚清晰映出黑色水槽侧影、头顶深黑桌底暗带、暖米 600 mm 地砖及顶部 LED 面板高光。
- 实测结论（见 `02_chrome_stool_ref_vs_model.png`）：左右两组不同位置与观察角度下的镀铬支脚均呈现与图 4 高度一致的“深黑暗带 + 暖地反射 + 锐利白灯高光”三段式镜面金属质感，彻底告别旧版均匀银灰塑料感。

### 3. 水槽柜钣金折边、3 mm 门缝与正侧明暗立体感
- 为 `Sink_DoorFront`、`Sink_DoorBack`、`Sink_SidePanel_±1` 升级 `3.2 mm` 三段折边倒角 + `WeightedNormal`，补齐四立角阳极氧化铝压条（对齐图 4 特征）与 `3 mm` 深黑内凹门缝框，深化黑色内凹踢脚与地砖间的接触阴影；在左窗主斜射方向光（`winKey` 位于 `(-4.8, 3.05, 4.35)`）下，水槽柜正面与侧面形成清晰沉稳的明暗体积反差（见 `03_closeup_sink_and_underdesk.png`）。

---

## 三、放回阶段 1 完整真实教室空间（`10.20 m × 12.00 m × 3.28 m`）与初步光照

- **零误差闭合尺度**：横向严格按阶段 2 审计定稿 `0.44(柜) + 0.92(左过道) + 2.96(左列岛台) + 1.50(中央主道) + 2.96(右列岛台) + 1.42(右过道) = 10.200 m` 闭合，纵向 `12.00 m`、层高 `3.28 m`。
- **完整真实环境反射源（`stage04a_room_shell.glb`，仅 `14,252` 三角面、`4.55 MB`）**：
  - `600×600 mm` 暖米灰陶瓷地砖、`600×600 mm` 吊顶网格与 3 列 × 6 排嵌入式 HDR 亮白 LED 面板灯；
  - 左侧黑框大窗、自然垂感浅米色褶皱窗帘、结构柱蓝头安全规章挂图、以及 5 联镂空铝框玻璃门仪器柜（内部清晰透见蓝色实验器材收纳盒）；
  - 前墙推拉暗绿黑板 + 居中交互白板 + 教师演示台，后墙入口门与公告板；
  - Hero 岛台精准落位于 **Col 2, Row 1（图 4 前景主位，Blender `(2.20, -2.28, 0)` / Three.js `(2.20, 0, +2.28)`）**，其余 7 组岛台位置布置配色一致的轻量化环境占位岛台、吊装风箱与 2 段连通式万向臂轮廓，使人眼视角、玻璃平面反射与镀铬探针均呈现真实有纵深的完整教室。
- **真实教室 Cycles HDRI 与实时光照**：在真实教室内部 Hero 位置烘焙 `1024×512` 全景 `room_env.hdr`（`1.40 MB`）驱动 IBL（`environmentIntensity = 0.44`），叠加左窗斜射主光 `winKey (2.25)`、顶灯轻补光 `ceilFill (0.30)`、深暖炭底色 `HemisphereLight (0x181410, 0.16)` 及 `ACESFilmicToneMapping (exposure = 0.80)`；玻璃台面实时平面反射自动映出真实吊顶矩形 LED 灯盘、窗框与教室纵深。

---

## 四、视觉自检与迭代修复日志（Round 1 → Round 2 → Final）

1. **缺陷 1（Round 1 发现）**：`ao_underdesk.png` 初版以 16 采样叠加 Cycles OIDN 降噪导致水槽柜侧面烤漆钣金与书斗内侧出现云状水彩斑块。→ **已修正**：改用 32 采样关闭 OIDN 降噪 + 3×3 岛内像素平滑滤波，并将烤漆门板 `aoMapIntensity` 校准为 `0.62`，水槽柜侧面彻底转为细腻丝滑的工业烤漆质感（`03_closeup_sink_and_underdesk.png`）。
2. **缺陷 2（Round 1 发现）**：铝型材桌腿凹槽 `M_Alum_Groove_Shadow` 过黑像黑色竖条，且粉末喷涂围梁法线平铺偏粗（4×）近看偏粗糙。→ **已修正**：将桌腿铝色校准至 `(0.46, 0.48, 0.51)`、凹槽提至 `(0.22, 0.24, 0.26)` 对齐图 4，并将粉末喷涂法线细化为 512px 细颗粒 + `14×` 平铺、`norm_strength = 0.16`。
3. **缺陷 3（Round 1 发现）**：背景 7 组占位岛台的原直杆吸气臂与圆锥罩存在视觉悬浮感，且左墙 5 联仪器柜柜体实心盒遮挡了内部蓝色收纳盒。→ **已修正**：重构占位岛台吸气臂为严格首尾相连的 2 段折臂 + 暗关节 + 连接罩体，并将 5 联仪器柜改为前开口 U 型空腔 + 高透玻璃门（`opacity = 0.14`），蓝色收纳盒清晰可见（`05_classroom_human_eye_clean.png`）。
4. **缺陷 4（Round 1 发现）**：`04_glass_metal_plastic_trio.png` 顶部吸气罩裁切过多、白色注塑关节露出不足。→ **已修正**：微调 `trio_gmp` 机位使钢化玻璃台面、5 类金属与白色注塑关节/黑色旋钮/透明聚碳酸酯罩完整同框。
5. **性能优化（Round 2 发现与修复）**：初版完整教室内每帧重复渲染主阴影图导致 Intel UHD 630 降至 24 FPS / 414 Draw Calls。→ **已修正**：静态光照下启用按需阴影缓存（`shadowMap.autoUpdate = false`，仅启动与切换模型时更新）、关闭背景占位岛台阴影投射、反射通道剔除桌下凳子与远端柜门玻璃、精简刷纹贴图至 512px，Draw Calls 从 `414` 降至 **`304`**（-26.6%），FPS 提升至 **`30 FPS`**（开启平面反射）/ **`33 FPS`**（关闭平面反射），GLB 体积减少 `0.85 MB`。

---

## 五、Chrome 1440×900 硬件实测数据与 6 项验收截图清单

- **预览直链（零外网 CDN）**：`http://127.0.0.1:8088/lab-3d-v2/stage04a-preview.html`（支持 `?clean=1` / `H` 键隐藏 UI、新旧版金属一键同机位切换及 7 组快捷审查机位）
- **硬件实测环境**：Chrome `159.0.8154.113`（`1440×900`）· `ANGLE (Intel, Intel(R) UHD Graphics 630 (0x00003E91) Direct3D11)`
- **实测核心指标**：
  - **实时 FPS**：开启实时平面反射 + 双局部 `CubeCamera` + 4 透明 PC 罩 = **`30 FPS`**（关闭平面反射 = `33 FPS`，平面反射仅约 `3 FPS` 开销；双局部镀铬探针 `0.00 ms/帧`）
  - **几何与绘制**：总三角面 **`123,074`**（高精度岛台 `108,822` + 完整教室外壳 `14,252`）、总顶点 **`112,771`**、实时 Draw Calls **`304`**
  - **资源体积**：`stage04a_hero_island.glb` = **`10.16 MB`**、`stage04a_room_shell.glb` = **`4.55 MB`**（总 GLB `14.03 MiB / 14.71 MB`）、`room_env.hdr` = **`1.40 MB`**、`ao_underdesk.png` = **`457 KB`**
  - **控制台与异常校验**：Console Errors = **`0`**，Page Errors = **`0`**

### 全部 6 项最终验收截图（均已 `read_file` 肉眼复核）
归档路径：`C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04a-shots\`

| 项 | 文件名 | 验收内容 |
|---|---|---|
| 1 | `01_legs_before_vs_after.png` | 金属桌腿与桌底支架修改前后同机位并排对比（阶段 3 旧版 vs 阶段 4A 拉丝铝腿 + 喷涂钢梁 + Cycles 桌底 AO） |
| 2 | `02_chrome_stool_ref_vs_model.png` | 图 4 实拍镀铬凳局部 vs 本轮右台下 (`probeR`) 与左台下 (`probeL`) 镀铬凳三联对比，验证多位置深暗/暖地/高光反射 |
| 3 | `03_closeup_sink_and_underdesk.png` | 水槽柜烤漆钣金折边/3 mm 门缝/正侧明暗/踢脚接触影与深暗桌底横梁近景特写（无 UI） |
| 4 | `04_glass_metal_plastic_trio.png` | 钢化玻璃、多层级金属、白色注塑/橡胶/透明 PC 塑料三材质同画面高清特写（无 UI） |
| 5 | `05_classroom_human_eye_clean.png` | 放回 `10.20 m × 12.00 m × 3.28 m` 完整真实教室后的 `1.60 m` 自然人眼视角无 UI 实景图 |
| 6 | `06_browser_clean_and_perf.png`（另含独立原图 `06a_browser_clean_hero.png`、`06b_browser_perf_hud.png`） | Chrome `1440×900` 浏览器无 UI 整组岛台实景 + 实时 Intel UHD 630 GPU/FPS/Draw Calls/三角面 HUD 佐证图 |
