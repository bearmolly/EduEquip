# EduEquip Lab 3D V2 — 阶段 6A 全实验室 8 组高精度设备实例化与独立销售产品架构预留审计报告

- **分支**：`lab-3d-blender`（基于 Stage 5 `3c10e47` 增量新建；V1 及 Stage 1 / 2 / 3 / 4A / 4B / 4C / 4C-R2 / 5 全部归档 **100% 零改动**）
- **独立预览入口**：`http://127.0.0.1:8088/lab-3d-v2/stage06a-preview.html`（内置 `2 组 / 4 组 / 8 组` 即时切换、`阶段 6A / 阶段 5` 切换、5 组验收机位、`H` / `?clean=1` 无 UI 模式）
- **边界遵守**：严格止步阶段 6A + 独立销售产品架构预留（模型拆分、数据注册表与实例化拾取识别接口），**未提前开发任何销售卡片、询价弹窗、白板阅读或完整漫游 UI**。

---

## 一、全室 8 组高精度实例化架构与去复制感设计

1. **彻底移除全部 7 组旧占位岛台**：在 `stage06a_room_shell.glb` 中移除 448 个旧占位对象，替换为 8 组（2 列 × 4 排）完整高精度双联岛台（16 张 12mm 光学绿边玻璃实验台 + 8 套环氧水槽柜与三联鹅颈龙头 + 32 张镜面镀铬五脚实验凳 + 8 套吊装梯形供排风箱 + 32 支 FUMEX 万向吸气臂与清透聚碳酸酯吸气罩）。
2. **真 `THREE.InstancedMesh` 同材合批 + 动态距离 LOD0/LOD1 + 单共享平面反射**：
   - 全部可复用模块按单材质拆分为独立节点打包于 `stage06a_island_modules.glb`（`6.34 MiB`），前端直接实例化渲染；
   - **近景 `< 3.85 m` 100% 满精度 LOD0**（覆盖前景岛台及近距特写岛台），远距 `≥ 3.85 m` 自动切换同轮廓轻量 LOD1；
   - **全室 16 张玻璃台面共用 1 个共享实时平面反射 RenderTarget（`Y = 0.780 m`，`0.34×` 分辨率）与 1 次镜像相机绘制**，通过 Three.js `Layers` 严格跳过台面下方不可见对象（地面、32 张实验凳、8 组下框架/水槽下柜、接触影与柜内小件），且反射通道仅渲染轻量 LOD1 上部设备（仅 `65` Draw Calls、`0.71 ms`）；
   - 清除 `M_Glass_Edge` 残留的 `KHR_materials_transmission`，彻底消除 Three.js 隐式透射重绘，整场主通道 Draw Calls 压至 **`138`**（较阶段 5 的 `202` 降低 **32%**），资源体积 **`33.92 MiB`**（低于阶段 5 的 `39.77 MiB`）。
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

## 三、Intel UHD Graphics 630 实测性能（1440×900，共享平面反射 ON，1.6m 全景机位）

实测环境：`ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11)`，关闭旧版阶段 4C 标签后在 `1440×900` 全屏窗口下实测：

| 配置 | 主通道 Draw Calls | 反射通道 Calls | 场景总三角面 | 总资源体积 | 实测帧率 (FPS) | Console / Page Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Stage 6A · 2 组岛台** | **`110`** | `65` | `143,907` | `33.92 MiB` | **`60 FPS`** | `0 / 0` |
| **Stage 6A · 4 组岛台** | **`138`** | `65` | `172,683` | `33.92 MiB` | **`60 FPS`** | `0 / 0` |
| **Stage 6A · 8 组全开（1.6m 全景）** | **`138`** | **`65`** | **`207,479`** | **`33.92 MiB`** | **`49–52 FPS`**（HUD `49` / 净图 `52`） | **`0 / 0`** |
| **Stage 6A · 8 组原占位近景特写** | `137` | `67` | `281,710` | `33.92 MiB` | **`46 FPS`** | `0 / 0` |
| **Stage 6A · 8 组讲台望向后方** | `146` | `66` | `186,227` | `33.92 MiB` | **`45 FPS`** | `0 / 0` |
| Stage 5 基线对照（1 样板 + 7 占位） | `202` | — | `193,498` | `39.77 MiB` | `43 FPS` | `0 / 0` |

**性能达标结论**：8 组全精度实例化开满（16 张实时反射玻璃台面 + 32 凳 + 32 臂）在 Intel UHD 630 集显上实测稳定 **`49–52 FPS`（超额完成 ≥45 FPS 门禁）**，Draw Calls 较阶段 5 下降 32%，总包体积下降 15%，`0` 控制台/页面报错。

---

## 四、独立销售产品架构预留验收（4 类独立单品 GLB + 注册表 + 实例化拾取）

严格遵循「仅 4 类核心教学设备独立可售，其余凳子/吸气臂/风箱/岛台水槽与龙头/推拉黑板/教学器皿仅作非售配套（`sellable=false`）」规则：

### 1. 独立单品 GLB 导出与中性影棚 360° 核验（`frontend/lab-3d-v2/models/products/`）

全部 4 类产品同步完整保留于 `stage06a_full_lab.blend` 的独立集合 `Stage06A_Standalone_Products`，均已剥离教室 Lightmap `UV1` 通道（`uv1Count = 0`，零教室阴影残留）、局部坐标底部居中对齐 `(0, 0, 0)`、正面朝向 Blender `-Y`（Three.js `+Z`），并在独立中性灰影棚中完成正前 3/4 与正后 3/4 双视图 360° 完整性核验（详见 `07_standalone_4_products_check.png`）：

| 产品唯一 ID | 独立 GLB 文件 | 体积 | 网格 / 三角面 | 实测尺寸 W×D×H (m) | 原点最小值 (X, Y, Z) | UV1 残留 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `prod_seewo_interactive_panel` | `seewo_interactive_panel.glb` | `1.42 MiB` | `16` / `580` | `1.980 × 0.132 × 1.150` | `[-0.990, 0.000, -0.066]` | `0`（严格独立于推拉黑板，含背部 VESA 挂架） |
| `prod_lab_instrument_cabinet` | `lab_instrument_cabinet.glb` | `1.02 MiB` | `44` / `1,212` | `0.842 × 0.442 × 2.072` | `[-0.421, 0.000, -0.221]` | `0`（单联完整框架/玻璃推拉门/层板/下柜/闭合背板） |
| `prod_student_lab_bench` | `student_lab_bench.glb` | `2.39 MiB` | `68` / `5,864` | `1.240 × 0.620 × 0.780` | `[-0.620, 0.000, -0.310]` | `0`（12mm 玻璃台面/绿边/铝型材腿/调平脚/双格书斗，无凳/水槽/器材） |
| `prod_teacher_demo_podium` | `teacher_demo_podium.glb` | `4.24 MiB` | `75` / `4,422` | `2.460 × 0.816 × 1.108` | `[-1.230, 0.000, -0.408]` | `0`（360° 完整演示台 + 一体化小水槽/鹅颈龙头/中控盒/前后门屉） |

### 2. 数据注册表（`frontend/lab-3d-v2/data/stage06a-products.json`）

- 登记 4 类可售产品唯一 `productId`、`standaloneGlb` 路径、场景节点 / `InstancedMesh` 映射规则及后续 360° 展示 / 详情 / 规格 / 询价单 / 后台关联预留字段（所有未确认型号、SKU、规格、价格字段一律严格填 `null`，零虚构）；
- 显式登记 7 大非售场景配套类别（`sellable: false`）：实验圆凳、万向吸气臂、吊装风箱、岛台水槽与龙头、左右推拉绿黑板、台面/柜内器材、建筑硬装。

### 3. 实例化拾取接口（`window.__labProductPicker`）Chrome 自动化 Raycaster 核验

在 `stage06a-preview.js` 中完成场景节点与 `InstancedMesh` `userData.productId` / `sellable` / 动态 LOD 实例索引表绑定，并通过 Chrome 自动化 Raycaster 执行 **33 项端到端拾取断言，全部 `33 / 33` 通过（0 报错、0 ms/帧常驻开销）**：

- **16 张学生实验台（横跨近景 LOD0 与远景 LOD1）**：`16 / 16` 精准返回 `prod_student_lab_bench` 与唯一实例 ID（`bench_I0_L` ~ `bench_I7_R`）；
- **5 联实验室仪器柜**：`5 / 5` 精准返回 `prod_lab_instrument_cabinet` 与唯一实例 ID（`cabinet_bay_1` ~ `cabinet_bay_5`）；
- **希沃交互智能平板**：中/左/右 `3 / 3` 返回 `prod_seewo_interactive_panel`；
- **左右两侧推拉绿黑板（防误判负面测试）**：`2 / 2` 严格返回 `sellable: false, productId: null, category: 'sliding_blackboard'`，绝不误判为希沃大屏；
- **教师演示台**：台面与正面 `2 / 2` 返回 `prod_teacher_demo_podium`；
- **非售配套资产（负面测试）**：实验凳、万向吸气臂、吊装风箱、岛台中央水槽、地面 `5 / 5` 全部严格返回 `sellable: false, productId: null`。

---

## 五、7 张实测验收截图清单（本地临时目录，未入库）

1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\01_ref4_sbs_vs_real.png`（另存净图 `01_ref4_match_clean.png`）
2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\02_human_eye_aisle_panorama_clean.png`
3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\03_podium_to_rear_clean.png`
4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\04_window_side_full_lab_clean.png`
5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\05_former_placeholder_island_closeup_clean.png`
6. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\06_perf_scaling_2_4_8_hud.png`
7. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06a-shots\07_standalone_4_products_check.png`
