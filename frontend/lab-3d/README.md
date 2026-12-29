# EduEquip「智慧化学实验室」3D 可行走三维展厅 (`frontend/lab-3d`)

基于 **Blender 5.3（Blender MCP 真实米制建模）** 与 **Three.js（本地 ESM 离线运行，无 CDN / Blender 运行时依赖）** 构建的智慧化学实验室三维互动展厅。

## 目录结构

```text
frontend/
├─ index.html                       # 原教装智选学校端离线原型（原样保留未修改）
├─ demo-lab-3d.html                 # 接入新 3D 实验室的演示入口（保留原商城与 Canvas 全景回退）
└─ lab-3d/
   ├─ index.html                    # 可独立运行的 3D 智慧化学实验室页面
   ├─ style.css                     # 轻量半透明 HUD、阅读模式与近景查看样式
   ├─ data/
   │  └─ equipment-map.json         # s0 方案设备映射、实例定位、可见性与白板独立展示名配置
   ├─ src/
   │  ├─ main.js                    # 主渲染管线、光影、热点、快捷机位与状态恢复
   │  ├─ navigation.js              # 房间碰撞体、可行走区域与 A* 走廊路径规划
   │  ├─ controls.js                # 桌面端 WASD/拖动/滚轮 与 移动端虚拟摇杆/触控/双指缩放
   │  ├─ picking.js                 # 隔物遮挡射线拾取与悬停轮廓提示
   │  └─ inspectors.js              # 希沃白板课件阅读、按需加载仪器独立 3D 近景与销售咨询
   ├─ blender/
   │  ├─ chem_lab.blend             # 可编辑 Blender 真实米制源文件
   │  ├─ lab_materials.py           # glTF 兼容 PBR 材质构建模块
   │  ├─ lab_assets.py              # 学生实验台/万向吸气罩/玻璃仪器组高精度建模模块
   │  └─ lab_scene_builder.py       # 建筑空间/演示台/白板/仪器柜构建与 GLB 导出脚本
   ├─ models/
   │  ├─ chem_lab.glb               # 完整三维实验室（含实例层级命名）
   │  ├─ closeup_rack.glb           # 高精度独立近景：六孔试管架与圆底试管
   │  ├─ closeup_beaker.glb         # 高精度独立近景：250 mL 刻度烧杯
   │  ├─ closeup_flask.glb          # 高精度独立近景：250 mL 锥形瓶
   │  └─ closeup_retort.glb         # 高精度独立近景：蓝色铸铁底座铁架台与夹具
   ├─ textures/                     # 本地 PBR 贴图与 3 页离线中文化学课件
   └─ vendor/three/                 # 本地 Three.js ESM 运行时依赖（零在线 CDN）
```

## 本地启动与预览

在仓库根目录执行任一静态 HTTP 服务命令（需通过 HTTP 打开以加载 ES Module 与 GLB）：

```powershell
# 方式一：Node 一行静态服务（推荐，无需额外全局依赖）
node -e "const http=require('http'),fs=require('fs'),path=require('path');const mime={'.html':'text/html;charset=utf-8','.js':'application/javascript;charset=utf-8','.css':'text/css;charset=utf-8','.json':'application/json;charset=utf-8','.png':'image/png','.glb':'model/gltf-binary'};http.createServer((q,s)=>{const u=decodeURIComponent(q.url.split('?')[0]);const f=path.join('frontend',u==='/'?'demo-lab-3d.html':u);if(fs.existsSync(f)&&fs.statSync(f).isFile()){s.writeHead(200,{'Content-Type':mime[path.extname(f)]||'application/octet-stream'});fs.createReadStream(f).pipe(s)}else{s.writeHead(404);s.end('Not Found')}}).listen(8088,'127.0.0.1',()=>console.log('Preview: http://127.0.0.1:8088/demo-lab-3d.html'))"
```

打开以下地址：
- **带商城与原全景回退的演示入口**：`http://127.0.0.1:8088/demo-lab-3d.html`（点击「进入 VR 全景」进入新 3D 实验室；可随时点击右上角「原全景」或访问 `?fallback=canvas` 体验原 Canvas 全景回退）
- **独立 3D 智慧化学实验室**：`http://127.0.0.1:8088/lab-3d/index.html`

## 交互说明

- **桌面端**：`WASD` 行走、鼠标左键拖动环顾、方向键环顾、滚轮缩放视野、点击可行走地面沿过道自动寻路、直接点击任意三维设备查看（关闭热点标记后依然支持直接点击模型）。
- **移动端**：左下角虚拟摇杆移动、右侧滑动环顾、轻点地面或设备交互、双指捏合缩放。
- **快捷机位**：底部「教室全景 / 学生实验区 / 教师演示区」在同一连续三维空间内平滑切换，任意键盘/鼠标/摇杆操作可立即打断自动移动。
- **白板阅读模式与仪器近景**：点击白板自动沿过道走至讲台前进入正面阅读模式（支持 3 页本地中文化学课件翻页与放大）；点击玻璃仪器组进入独立三维近景（按需加载独立高精度 GLB，支持在试管架、烧杯、锥形瓶、铁架台之间切换并 360° 旋转缩放）。退出或按 `Esc` 后平滑恢复至点击前的精确位置与视角。
