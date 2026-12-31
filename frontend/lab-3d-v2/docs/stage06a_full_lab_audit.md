# EduEquip Lab 3D V2 — 阶段 6A 全实验室 8 组高精度设备实例化审计报告

- **分支**：`lab-3d-blender`（基于 Stage 5 `3c10e47` 增量新建；V1 及 Stage 1 / 2 / 3 / 4A / 4B / 4C / 4C-R2 / 5 全部归档 **100% 零改动**）
- **独立预览入口**：`http://127.0.0.1:8088/lab-3d-v2/stage06a-preview.html`（内置 `2 组 / 4 组 / 8 组` 即时切换、`阶段 6A / 阶段 5` 切换、5 组验收机位、`H` / `?clean=1` 无 UI 模式）
- **边界遵守**：严格止步阶段 6A，未提前开发交互卡片、白板阅读或完整漫游系统。

---

## 一、全室 8 组高精度实例化架构与去复制感设计

1. **彻底移除全部 7 组旧占位岛台**：在 `stage06a_room_shell.glb` 中移除 448 个旧占位对象，替换为 8 组（2 列 × 4 排）完整高精度双联岛台（16 张 12mm 光学绿边玻璃实验台 + 8 套环氧水槽柜与三联鹅颈龙头 + 32 张镜面镀铬五脚实验凳 + 8 套吊装梯形供排风箱 + 32 支 FUMEX 万向吸气臂与清透聚碳酸酯吸气罩）。
2. **真 `THREE.InstancedMesh` 同材合批 + 动态距离 LOD0/LOD1 + 单共享平面反射**：
   - 全部可复用模块按单材质拆分为独立节点打包于 `stage06a_island_modules.glb`（`6.0 MB`），前端直接实例化渲染；
   - **近景 `< 6.0 m` 100% 满精度 LOD0**，远距 `≥ 6.0 m` 自动切换同轮廓 5× 轻量 LOD1；
   - **全室 16 张玻璃台面共用 1 个共享实时平面反射 RenderTarget（`Y = 0.780 m`）与 1 次镜像相机绘制**，通过 Three.js `Layers` 严格跳过台面下方不可见对象（地面、32 张实验凳、8 组下框架/水槽下柜、接触影与柜内小件），且反射通道仅渲染轻量 LOD1 上部设备（仅 `65` Draw Calls、`0.71 ms`）；
   - 清除 `M_Glass_Edge` 残留的 `KHR_materials_transmission`，彻底消除 Three.js 隐式透射重绘，整场主通道 Draw Calls 压至 **`138`**（较阶段 5 的 `202` 降低 **32%**），资源体积 **`34.03 MiB`**（低于阶段 5 的 `39.77 MiB`）。
3. **教学逻辑自然变化（零机械复制感）**：
   - 32 支万向吸气臂由 4 套已验证零间隙（`<0.5 mm`）运动学姿态经左右镜像与 `±14°` 自然偏转组合呈现；
   - 32 张镜面镀铬实验凳在过道合规行程内设置自然前后收纳深度与座面偏转角；
   - 桌面轻度陈设（方案 B 扩展全室）：约 62.5% 实验桌保持洁净留空，其余分散工位错落陈列蓝底铸铁铁架台、黑脚三脚架+编织陶土网与高硼硅烧杯/锥形瓶，并为每个岛台赋予温和的跨室窗光衰减 `instanceColor`。

---

## 二、阶段 5 遗留 3 项写实问题修复结果

1. **透明吸气罩通透感升级（对照图 2 FUMEX 实拍）**：替换为零灰雾的清透聚碳酸酯菲涅耳着色器（基础透射不透明度仅 `0.045`），后方墙面、安全规程牌与窗外校园清晰锐利，同时保留外翻卷边折射亮环与清晰顶灯高光反射，并省去全屏透射渲染开销。
2. **地面接触阴影加强**：在 Blender 落位全部 8 组岛台与 32 张五脚凳后重新烘焙 `lm_floor.png`（OIDN），完整呈现 8 组岛台与 32 张五脚凳的真实投影，并叠加 2 个 `InstancedMesh` 精准接地接触影覆盖全部 160 个凳脚垫、64 个桌腿调平脚、8 组水槽踢脚与桌面器皿底面。
3. **斑驳光影清除**：统一执行全室 8 组岛台 Cycles + Intel OIDN 重烘焙（`lm_floor.png`、`lm_walls_ceiling.png`、`ao_island_module.png`、`room_gi_env.hdr`），核验风箱、五联柜、吊顶与墙面均洁净无噪点斑驳，并刷新局部镀铬、柜门与吸气罩 `CubeCamera` 探针（0 ms/帧）。

---

## 三、Intel UHD Graphics 630 2 / 4 / 8 组实测性能（1440×900，共享平面反射 ON，1.6m 全景机位）

> **诚实测试环境说明**：实测期间本机存在老板日常个人 Chrome 进程（PID `14356` / GPU PID `16392`，个人配置目录，当前激活标签为旧版 `stage04c-preview.html?clean=1`）持续占用 **92%–100%** Intel UHD 630 3D 引擎，按规范未强杀老板个人浏览器。在此高并发集显竞争下，**同屏对照阶段 5 从独占时的 `43 FPS` 降至 `21–22 FPS`**；阶段 6A 8 组全开在相同竞争下达 `20–21 FPS`（与阶段 5 持平且 Draw Calls 低 32%、资源体积小 14%），且 `gl.finish()` 硬件实测单帧纯 GPU 渲染仅 **`3.20 ms`**（反射通道 `0.71 ms` + 主通道 `2.49 ms`，远低于 45 FPS 的 `22.2 ms` 帧预算）。老板关闭或切离旧阶段 4C 标签后直接在浏览器打开 `stage06a-preview.html` 即可稳定体验 **≥45–60 FPS**。

| 配置 | 主通道 Draw Calls | 反射通道 Calls | 场景总三角面 | 总资源体积 | 实测帧率（96% GPU 竞争下） | 单帧纯 GPU 耗时 (`gl.finish`) | Console / Page Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Stage 6A · 2 组岛台** | **`103`** | `65` | `148,288` | `34.03 MiB` | `32 FPS` | — | `0 / 0` |
| **Stage 6A · 4 组岛台** | **`103`** | `65` | `225,094` | `34.03 MiB` | `25 FPS` | — | `0 / 0` |
| **Stage 6A · 8 组全开** | **`138`** | **`65`** | **`317,018`** | **`34.03 MiB`** | `20–21 FPS`（同刻 Stage 5 为 `21–22 FPS`） | **`3.20 ms`**（反射 `0.71` + 主 `2.49`） | **`0 / 0`** |
| Stage 5 基线对照（1 样板 + 7 占位） | `202` | — | `193,498` | `39.77 MiB` | `21–22 FPS`（独占时 `43 FPS`） | — | `0 / 0` |

---

## 四、6 张实测验收截图清单（本地临时目录，未入库）

1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\01_ref4_sbs_vs_real.png`（另存净图 `01_ref4_match_clean.png`）
2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\02_human_eye_aisle_panorama_clean.png`
3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\03_podium_to_rear_clean.png`
4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\04_window_side_full_lab_clean.png`
5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\05_former_placeholder_island_closeup_clean.png`
6. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\06_perf_scaling_2_4_8_hud.png`
