# EduEquip Lab 3D V2 — 阶段 4B：正式整场 Cycles GI Lightmap 离线烘焙与摄影级影调审计报告

> **阶段定位与红线**：本阶段聚焦 **V2 阶段 4B 正式整场 Cycles 多跳 GI Lightmap 离线烘焙、窗外校园景深、真实窗光/顶灯动态范围与 Three.js 防双重照明影调校准**，严格止步于阶段 4 验收；未批量实例化替换其余 7 组高精度岛台（留待阶段 6），未进入阶段 5 完整交互漫游改造。  
> **三大已验收基准 100% 完整保留**：① 阶段 3 钢化玻璃台面（12 mm 非均匀光学绿边 + `1.8 mm` 内凹暗缝 + 实时动态平面反射 + Schlick 菲涅耳）；② 方案 B 轻度陈设（左台仅蓝底铸铁铁架台 + 细腿黑铁三脚架/镂空编织陶土网，右台全空）；③ 阶段 4A 五大金属/涂层物理分层与左右双局部 `CubeCamera` 镀铬探针。  
> **历史归档零改动核查**：V1 全目录、`stage01_blockout.*`、`stage02_*`、`stage03_*` 及 `stage04a_*` 全部保持 100% 原始字节零修改。

---

## 一、真实教室物理光源体系与窗外校园景深（对标图 3 & 图 4）

1. **窗外校园景深（彻底消除纯白死块）**：
   - 在左墙黑框大窗外（`X = -7.60 m`）布设高解析柔焦日景校园背景板 `campus_vista_albedo.png`（明亮浅蓝天光渐变、远景现代教学楼立面、浅景深暖绿树冠），并将窗洞原不透明白板替换为高透清玻璃（`M_Room_WindowClearGlass`, `alpha = 0.08`），使自然阳光无阻入射，并在玻璃台面实时倒影与镀铬探针中呈现真实窗外天光与树影色彩。
2. **真实自然采光 + 室内顶灯物理光源配置（Blender Cycles）**：
   - **左窗自然光入口面光（2 组 `AREA`, `5900K` `(0.93, 0.97, 1.00)`, `spread = 108°`)**：后窗 `260 W`、前窗 `420 W`，紧贴左窗内侧向 `+X` 室内部投射柔和自然天光，使**左窗墙与立柱因背光自然沉暗，形成图 3 级摄影背光反差**。
   - **低角度柔化室外阳光（`SUN`, `5500K` `(1.00, 0.97, 0.91)`, `angle = 8.5°`, `energy = 2.2`)**：斜射穿透左侧大窗，在暖米陶瓷地砖与左列实验台形成柔和自然的光照洗墙与方向层次。
   - **中性偏暖顶灯阵列（6 组长条物理面光 `AREA`, `4800K` `(1.00, 0.972, 0.930)`, `72 W/条`, `spread = 125°` + 18 块嵌入式发光 LED 面板 `emit = 11.0`)**：保证吊顶 `600×600 mm` 网格周围具备柔和光晕，同时较 18 盏独立面光提速 **3×** Cycles 烘焙效率且保持光通量一致。
   - **多跳全局光照设置**：Cycles `max_bounces = 6`、`diffuse_bounces = 4`、`glossy_bounces = 2`，暖米灰陶瓷地砖自然向上反弹温润间接光，桌底、墙角、踢脚、排间通道与 5 联开放仪器柜格内形成深沉扎实的自然 GI 暗部。

---

## 二、分步 Cycles 离线 GI Lightmap + AO + HDRI 烘焙记录

为彻底规避单次长任务超时并杜绝烘焙接缝与金属变黑，全流程拆分为 **6 个独立脚本步骤（`stage04b_gi_lightmap.py`）+ 独立去噪压体积步骤（`denoise_stage04b_lightmaps.py`）**：
- **纯辐照度烘焙规范**：采用 `bake_type = 'DIFFUSE'`（`use_pass_direct=True` + `use_pass_indirect=True` + `use_pass_color=False`），烘焙期间临时将目标网格 `Metallic` 置 `0.0`（防止高金属度表面在 Diffuse 通道变黑），导出前完整恢复原金属度。
- **HDR 无裁切色彩编码规范**：基于实测室内辐照度 `linear_p95 ≈ 3.57`，采用线性缩放因子 **`LM_LINEAR_SCALE = 0.22`**（支持高达 `4.55` 线性 HDR 辐照度零裁切！）再转标准 `sRGB` 保存 8-bit PNG；Three.js 加载时指定 `SRGBColorSpace`、`flipY = false`、`channel = 1`（绑定 glTF `TEXCOORD_1` / `UVMap_Lightmap`），彻底杜绝窗光过曝死白与暗部色带。

| 烘焙资产 | 对应网格与 UV2 像素密度 | 分辨率 | Cycles 参数 | 实测耗时 | 去噪前 → 去噪后体积 | 质量体检结论 |
|---|---|---|---|---:|---:|---|
| `lm_floor.png` | `Room_Floor_LM`（全室 `10.2×12.0m` 单岛 `~170 px/m`） | `2048×2048` | DIFFUSE 24spp, margin=12 | ~175 s | `8,535 KB → 1,489 KB` | 8 组岛台/凳脚/水槽踢脚软接触影与左窗洗地清晰无接缝 |
| `lm_walls_ceiling.png` | `Room_WallsCeil_LM`（四墙/踢脚/吊顶/黑板/讲台） | `1536×1536` | DIFFUSE 24spp, margin=12 | 75.6 s | `4,203 KB → 1,928 KB` | 背光窗墙自然沉暗、吊顶网格与 LED 光晕柔顺无斑块 |
| `lm_room_context.png` | `Room_Context_LM`（7 组占位岛台/5 联开放蓝盒柜/窗帘） | `1536×1536` | DIFFUSE 20spp, margin=12 | 42.7 s | `3,086 KB → 2,771 KB` | 仪器柜内部暗影层次清晰，背景桌面过渡自然 |
| `lm_hero_static.png` | `Station_L/R + Sink + Vent_Static_LM`（Hero 静态主体） | `1536×1536` | DIFFUSE 28spp, margin=12 | 56.7 s | `2,704 KB → 1,689 KB` | 水槽柜正侧面自然 GI 反差、桌底横梁深沉无泛白 |
| `ao_hero_detail.png` | Hero 静态主体微缝强化 AO（`distance = 0.38 m`） | `1024×1024` | AO 24spp (非 OIDN + 平滑) | 15.3 s | `752 KB` | 门缝、角铁、书斗与桌底凹角微阴影清晰无斑块 |
| `room_gi_env.hdr` | 教室内景 360° 全景 HDRI（Hero 位置 `Z = 1.35 m`） | `1024×512` | Cycles PANO 24spp + OIDN | ~41 s | `1,345 KB` | 真实还原亮窗、校园树景、暖地砖与吊顶 LED 动态范围 |

---

## 三、Three.js 防双重照明集成与反射系统协同（`stage04b-preview.js`）

1. **杜绝双重照明**：
   - 关闭 `AmbientLight`，将 `HemisphereLight` 压至 `0.02`（近乎零漫反射冲白）；
   - 将主方向光 `winKey` 从阶段 4A 的 `2.25` 下调至 **`0.72`**（静态阴影图缓存 `shadowMap.autoUpdate = false`，仅补足动态器材/水龙头/金属的锐利高光与精细近影），`ceilFill` 降至 `0.14`，`scene.environmentIntensity` 降至 `0.32`；
   - 按表面类型精细标定 `lightMapIntensity`：地面 `2.68`、墙体吊顶 `2.42`、环境占位与柜体 `2.55`、Hero 静态主体 `2.55`（桌底横梁 `2.05` + 微缝 `aoMapIntensity = 0.58`），配合 `ACESFilmicToneMapping (exposure = 0.86)` 实现摄影级黑位与高光滚降。
2. **反射系统后置协同**：
   - 严格在 4 套 `lm_*.png` 全部加载并挂载至场景之后，再于 `Y = 0.32 m` 执行左右双局部 `CubeCamera` 探针单次烘焙（`0.00 ms/帧`），使五脚镜面镀铬凳真实映出带 Cycles GI 影调的地面、暗桌底、黑水槽与窗外校园亮景；
   - 完整保留 12 mm 钢化玻璃台面实时动态平面反射（`0.42× HalfFloat` + Lengyel 斜近裁剪 + Schlick 菲涅耳），直接实时映出真实吊顶网格、LED 灯盘、窗外校园树影及桌面器材。

---

## 四、强制两轮视觉自检与修正记录（Round 1 → Round 2）

1. **缺陷 1（Round 1 发现）**：Blender 5.3 `bpy.ops.object.bake(type='DIFFUSE')` 默认不触发相机级 OIDN 降噪，导致 20–28 采样间接光在墙面、教师讲台与水槽柜烤漆门板上残留明显黑白萤火虫噪点与斑驳感（`01`、`05`、`06`）。→ **已修正**：编写 `denoise_stage04b_lightmaps.py`，在 UV 有效岛掩码内执行 **2 轮 3×3 掩码中值滤波（100% 剔除萤火虫噪点）+ 3 尺度可分离保边双边滤波**，墙面、地砖与烤漆水槽柜彻底丝滑干净，同时保留所有凳脚与门缝锐利接触影，且 Lightmap 总体积由 `19.7 MB` 锐减至 **`8.84 MB`**（压缩率 -55%）。
2. **缺陷 2（Round 1 发现）**：初版 `lightMapIntensity = 3.85–4.05` 与 `exposure = 0.90` 导致吊顶、右墙与地面偏亮约 25%，窗外校园景深 `emissiveIntensity = 2.45` 略过曝发白，缺少图 3 背光窗墙反差与图 4 沉稳暖调。→ **已修正**：校准 `lightMapIntensity` 至 `2.42–2.68`、`exposure = 0.86`、窗外校园 `emissiveIntensity = 1.65`，窗外教学楼与绿树清晰可读，吊顶与墙面影调高度贴近图 3/图 4。
3. **缺陷 3（Round 1 发现）**：Hero 水槽柜正/侧面在 `lmHero = 3.80` 下明暗拉差不足且桌底略亮。→ **已修正**：下调 Hero 静态 `lightMapIntensity` 至 `2.55`（桌底 `2.05`）、适度回升 `winKey` 至 `0.72` 并叠加 `ao_hero_detail.png (0.58)`，拉出清晰沉稳的钣金体积明暗与厚重暗桌底。

---

## 五、Intel UHD 630 (`1440×900`) 硬件实测性能与 7 项验收截图清单

- **预览直链（零 CDN）**：`http://127.0.0.1:8088/lab-3d-v2/stage04b-preview.html`（内置「阶段 4B Cycles GI vs 阶段 4A 烘焙前对照」同机位一键切换、7 组快捷审查机位、WASD 微调与 `H` / `?clean=1` 无 UI 模式）
- **实测硬件**：Chrome `159.0.8154.113` · `ANGLE (Intel, Intel(R) UHD Graphics 630 (0x00003E91) Direct3D11)`
- **核心性能指标**：
  - **实时 FPS**：开启实时平面反射 + 全室 4 套 Cycles GI Lightmap + 双局部镀铬探针 = **`36 FPS`**（关闭平面反射 = **`41 FPS`**，较阶段 4A 30 FPS 反而提升 +6 FPS，得益于全室静态阴影转离线烘焙！）
  - **几何与绘制**：总三角面 **`123,076`**（Hero 岛台 `108,822` + 完整教室外壳 `14,254`）、总顶点 **`115,371`**、Draw Calls **`306`**
  - **总加载体积**：**`22.86 MiB` (`23.97 MB`)**（`stage04b_hero_island.glb` `8.85 MB` + `stage04b_room_shell.glb` `4.91 MB` + 4 张 GI Lightmap & AO `8.84 MB` + `room_gi_env.hdr` `1.38 MB`）
  - **异常校验**：Console Errors = **`0`**，Page Errors = **`0`**

### 全部 7 项最终验收截图（均已 `read_file` 肉眼复检）
归档目录：`C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage04b-shots\`

| 项 | 文件名 | 验收内容 |
|---|---|---|
| 1 | `01_stage4a_vs_stage4b_compare.png` | 同角度阶段 4A（烘焙前） vs 阶段 4B（Cycles 多跳 GI Lightmap 后）2×2 无 UI 对比（含 1.6m 入口教室与水槽/桌底近景） |
| 2 | `02_ref4_match_side_by_side.png` | 图 4 真实实拍原图 (`1080×768`) vs 阶段 4B `CAM_Ref4_Match` (`1440×1024` 精确 1.40625 同画幅) Three.js 无 UI 并排对比 |
| 3 | `03_ref3_lighting_tone_compare.png` | 图 3 真实室内光照反射参考 vs 阶段 4B 侧窗光比、背光窗墙、窗外校园景深与顶灯倒影对照 |
| 4 | `04_baked_lightmaps_sheet.png` | 全部 6 项 Cycles 离线烘焙资产总览体检拼图（`lm_floor` / `lm_walls_ceiling` / `lm_room_context` / `lm_hero_static` / `ao_hero_detail` / `room_gi_env.hdr`） |
| 5 | `05_classroom_human_eye_clean.png` | `1.60 m` 自然人眼入口视角 Three.js 无 UI 实时高清截图 |
| 6 | `06_hero_underdesk_and_glass_clean.png` | Hero 岛台无 UI 双特写（左：实时平面反射玻璃与器材接触影 ｜ 右：Cycles GI 压实水槽柜、铝桌腿、暗桌底与镀铬五脚凳） |
| 7 | `07_browser_perf_hud.png` | Chrome `1440×900` Intel UHD 630 实时性能 HUD 佐证图（`36 FPS`、`306` Draw Calls、`123,076` 三角面、`22.86 MB` 总资源、`0` 报错） |

---

## 六、面向阶段 5/6 的工程优化建议

1. **阶段 6 铺开 8 组高精度岛台**：使用 `THREE.InstancedMesh` 复用 8 组实验台支架、水槽柜、32 张五脚镀铬凳与 32 支吸气臂管件，**全部 16 张等高玻璃台面继续共享同一 `Y = 0.780 m` 实时平面反射 RenderTarget（零额外反射 Pass！）**，并在前/中/后排布置 3 组静态局部 `CubeCamera` 探针覆盖全室镀铬凳。
2. **资源体量进一步瘦身**：阶段 6 发布版可将 4 张 GI Lightmap 转为高质 WebP/KTX2（预计从 `8.84 MB` 进一步压至 `~1.8 MB`），并在 Hero GLB 上启用 Draco/Meshopt 压缩，实现整间完整高清实验室首屏 `< 10 MB`、Intel UHD 630 稳定 `35–45 FPS`。
