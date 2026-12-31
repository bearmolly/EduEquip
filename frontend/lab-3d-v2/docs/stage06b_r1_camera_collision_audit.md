# EduEquip 智慧化学实验室 V2 — 阶段 6B-R1 相机控制与全路径实体碰撞重构审计报告

- **分支**：`lab-3d-blender`（基于 Stage 6B `d0831f5` 专项重构；3D 模型/贴图/灯光/UI 外观及 `frontend/index.html`、V1、Stage 1–6A 归档 **100% 零改动**；未进入 6C 网站集成）
- **预览入口**：正式模式 `http://127.0.0.1:8088/lab-3d-v2/stage06b-preview.html` ｜ 测帧模式 `?debug=1`
- **独立 360° 展示空间**：保留原有独立轨道旋转与缩放，与主场景第一人称漫游彻底解耦。

---

## 一、核心重构内容

1. **彻底移除主场景 `OrbitControls`，重构第一人称原地环顾相机（`src/stage06b/engine.js`、`navigation.js`）**：
   - 使用 `YXZ` 欧拉角控制：鼠标左键 / 触屏单指拖拽**仅改变观察方向（yaw 360° 连续自由旋转、pitch 严格限位 `+35° / -55°`），绝不改变相机世界坐标 `(X, Y, Z)`**。
   - 自由漫游眼高严格锁定为 **`1.60 m`**，彻底移除 `Q/E` 垂直升降。
   - 滚轮 / 双指缩放**仅调整相机 `FOV`（严格限位 `35°–60°` 并平滑更新投影矩阵）**，绝不通过滚轮移动相机位置。
   - 校准近裁剪面 `camera.near = 0.08 m`，配合 `0.50 m` 墙窗安全距与 `0.30 m` 体积碰撞半径，在 `FOV = 60°` 紧贴墙边/窗边/柜边/立柱任意旋转时零裁切穿模。
2. **基于真实模型包围盒的体积碰撞系统（`src/stage06b/collision.js`）**：
   - 运行时直接读取已加载 `Room_Floor_LM`（实测 `X ∈ [-5.10, +5.10], Z ∈ [-6.60, +5.40] m`）、`Room_CabCarcass_LM`（五联仪器柜）、`Room_Curtains_LM`（窗帘）、教师演示台及全部 8 组实例岛台（16 张实验台、8 组水槽柜与 32 张实验凳实测占地）构建 **43 个真实几何碰撞体**。
   - 严格保证距四面墙与窗户 **`>= 0.50 m`**，相机采用 **`radius = 0.30 m`** 圆柱体体积碰撞器（精确圆-AABB 推离），移动经 **`<= 0.04 m` 子步进扫掠**，高移动速度或极端低帧率（`dt = 0.25 s`）下 0 穿透、0 抖动、自然沿墙滑动。
3. **全路径统一碰撞与 A* 自动绕行（`collision.js`、`navigation.js`、`picking.js`）**：
   - 初始化以 `0.10 m` 精度构建 `102 × 120` 2D 室内可行走网格（实测建网仅 `10.8 ms`，运行时 0 帧率开销）。
   - `WASD`/方向键、点击地面漫步、自动导览、5 组快捷视角、点击设备/产品聚焦、关闭卡片/退出阅读返回、一键恢复初始视角**全部 7 类移动统一经过同一碰撞检测与 A* 自动绕行+无切角平滑折线系统**，且过渡动画**每一帧**强制执行体积碰撞约束（严禁过渡期关碰撞）。

---

## 二、真实 Chrome 4 项压力测试实测结果（Intel UHD 630，1440×900，共享平面反射 ON）

| 压力测试项 | 核心实测指标 | 结论 |
| --- | --- | --- |
| **1. 四墙/四角/窗帘/五联柜/讲台后方边界** | 沿四墙与四角推挤极限实测 `minWallDist = 0.500 m`（`>= 0.50 m`）、`minObsDist = 0.300 m`、讲台后方通道 `[0.005, 1.60, -6.10]` 顺畅可达、`0` 穿墙、`0` 露外部 | **PASS** |
| **2. 贴障旋转/极限俯仰/FOV/低帧防穿透** | 同 240px 拖拽+6 格滚轮位置漂移 **`0.0000 m`**；俯仰严锁 **`+35.0° / -55.0°`**；FOV 严锁 **`35.0°–60.0°`**；`Q/E` 后眼高严锁 **`1.600 m`**；模拟 `dt = 0.25 s` 冲撞 16 帧 **`0` 穿透（`minWall 0.532 m / minObs 0.300 m`）** | **PASS** |
| **3. 跨桌 A* 绕行与 100% 动画帧校验** | 跨室切换 5 快捷视角 + 4 类可售单品聚焦 + Esc 返回 + 自动导览 + 复位，全程监控 **`781 / 781` 帧 100% 合法（`0` 违规帧、`0` 眼高漂移）**，记录 **`3` 条跨实验台 A* 自动绕行路径** | **PASS** |
| **4. 动态漫游实时性能与稳定性（`?debug=1`）** | 静止全景 **`51 FPS`**（`138` Calls / `65` Refl / `29.4 MB` Heap），WASD 动态漫游+环视 **`55 FPS`**（`137` Calls / `64` Refl / `307,300` tris / `35.9 MB` Heap），**`0` Console/Page Errors** | **PASS** |

---

## 三、视觉核验图与连续漫游录屏清单（本地临时目录，未入库）

1. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-r1-shots\01_before_after_wall_clip_fix.png`（修复前 `OrbitControls` 甩入后右墙 5.6cm vs 修复后原地环顾+纯 FOV 60° 并排对比）
2. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-r1-shots\02_collision_map_and_detour_paths.png`（真实几何 0.10m 2D 可行走网格、0.50m 墙窗安全区、43 个实体障碍与实测 A* 自动绕行轨迹图）
3. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-r1-shots\03_walls_corners_podium_stress.png`（4 合 1：后右墙角 / 左窗帘边 / 五联柜通道边 / 教师讲台后方 `FOV = 60°` 零穿模实截）
4. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-r1-shots\04_roaming_perf_hud_6br1.png`（`?debug=1` Intel UHD 630 `1440×900` 动态漫游 **`55 FPS`** / `0` 报错实测留证）
5. `C:\Users\Administrator\AppData\Local\Temp\eduequip-v2-stage06b-r1-shots\stage06b_r1_continuous_roam.webm`（**`18.32 s` / `3.42 MB` / VP9** 真实 Chrome 连续漫游录屏：原地 360° 与俯仰限位 → 纯 FOV 缩放 → 沿墙滑动 → 跨实验台 A* 绕行切视角与希沃聚焦 → Esc 安全返原机位）
