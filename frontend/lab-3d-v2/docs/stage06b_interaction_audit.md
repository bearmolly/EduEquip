# EduEquip 智慧化学实验室 V2 — 阶段 6B 自由漫游与交互体验审计报告

- **分支**：`lab-3d-blender`（基于 Stage 6A `517ba54` 增量新建；`frontend/index.html`、V1 及 Stage 1–6A 归档 **100% 零改动**；网站集成按要求留至阶段 6C，本轮未建 `demo-lab-3d-v2.html`）
- **独立预览入口**：
  - 正式展示模式（默认无 FPS/调试栏）：`http://127.0.0.1:8088/lab-3d-v2/stage06b-preview.html`
  - 测帧调试模式：`http://127.0.0.1:8088/lab-3d-v2/stage06b-preview.html?debug=1`
  - 纯净无 UI 模式：`http://127.0.0.1:8088/lab-3d-v2/stage06b-preview.html?clean=1`（或按 `H` 键切换）

---

## 一、品牌视觉对齐与界面架构

1. **教装智选视觉语言统一**：严格沿用 `frontend/index.html` 设计规范（品牌蓝 `#215de5` / 悬停 `#114acc` / 浅蓝 `#ecf3ff`、主字 `#14233e`、正文 `#51647f`、辅字 `#697b94`、底色 `#f5f7fb`、纯白卡 `#ffffff`、细框 `#e1e7f1`、状态绿 `#087754/#e3f7ef`、橙 `#ac5a00/#fff2dc`、字体栈 `Inter/-apple-system/PingFang SC/Microsoft YaHei`、圆角卡 `16px`/按钮 `10px`/标签 `6px`、轻阴影），摒弃游戏化 HUD、廉价蓝光与大面积毛玻璃。
2. **新增交付清单**：
   - `frontend/lab-3d-v2/stage06b-preview.html`、`frontend/lab-3d-v2/stage06b.css`
   - `frontend/lab-3d-v2/src/stage06b/{engine,navigation,picking,floating-card,studio360,whiteboard-reader,inquiry-drawer,main}.js`
   - `frontend/lab-3d-v2/data/stage06b-catalog.json`（预留 `cmsProductId`/`skuCode`/`modelCode`/`price`/`specDetails` 全部为 `null`，零虚构）
   - `frontend/lab-3d-v2/textures/stage06b/thumbs/{seewo,cabinet,bench,podium}.png`（基于 6A 独立 GLB 洁净棚拍真实渲染）

---

## 二、Chrome 桌面（1440×900）与移动端（390×844）全链路实测结果（25 / 25 全部通过）

| 模块 | 验证项目 | 实测结果 |
| --- | --- | --- |
| 正式展示模式 | 默认隐藏 FPS/调试栏、零满屏热点、5 组快捷视角、`H` 键隐藏/恢复 UI | **PASS**（4 / 4） |
| 自由漫游与导览 | 墙体与 8 组岛台防穿模碰撞、点击地砖平滑漫步、WASD 平滑加减速、自由漫游/自动导览切换与键鼠打断、一键恢复初始视角 | **PASS**（5 / 5） |
| 悬停与单主悬浮卡 | 悬停细轮廓高亮+名称轻标签、智能避让停靠、鼠标拖动+视口钳制（`left: 1068→159`）、拖动与滚轮零穿透（镜头姿态 0 偏移）、收起/展开/复位、`Esc` 平滑回原位 | **PASS**（6 / 6） |
| 4 类商品 360° 空间 | 希沃平板/仪器柜/学生实验台/教师演示台全切换、正面(`0`)/背面(`3.142 rad`)/重置/自动旋转、连续开关 4 次仅 `1` 个复用 WebGL 上下文且关闭即停 RAF 循环 | **PASS**（2 / 2） |
| 希沃双入口与防误判 | 左右推拉绿黑板严格判为非售配套不误触希沃；希沃正面聚焦双入口（「产品介绍」+「课件放大阅读」）、高清缩放阅读、`Esc` 恢复原位 | **PASS**（3 / 3） |
| 非售边界与本地询价 | 吸气臂等非售设备仅展示「功能介绍」与「使用说明」（无独立销售/加购按钮）；本地询价单 `localStorage` 增减清空暂存 | **PASS**（2 / 2） |
| 移动端适配 | `390×844` 顶部无重叠、卡片底部停靠留出 `49%` 上半屏清晰 3D 视口 | **PASS**（1 / 1） |

---

## 三、Intel UHD Graphics 630 实测性能留证（`?debug=1`，1440×900，共享平面反射 ON）

- **实时帧率**：**`52 FPS`**（稳定高于 ≥45 FPS 底线）
- **渲染开销**：Main Draw Calls **`138`** | Refl Calls **`65`** | 三角面 **`207,479`** | 顶点 **`273,399`** | 总资产 **`33.91 MiB`**
- **稳定性**：`0 Console Errors` / `0 Page Errors`；360° 展示空间反复开关 4 次保持单一复用 WebGL 上下文（`ctxCount = 1`），关闭即停渲染循环无泄漏。

---

## 四、6 张实测核验截图（本地临时目录，未入库）

1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\01_roaming_formal_ui.png`
2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\02_hover_and_floating_card_dragged.png`
3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\03_standalone_360_studio.png`
4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\04_seewo_dual_entry_and_reader.png`
5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\05_supporting_inquiry_and_mobile.png`
6. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-shots\06_perf_debug_hud_stage06b.png`
