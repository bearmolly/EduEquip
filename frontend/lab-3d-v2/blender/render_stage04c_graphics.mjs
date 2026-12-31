/**
 * Renders ultra-sharp Chinese laboratory graphics for Stage 4C using headless Chrome HTML5 Canvas
 * (`Microsoft YaHei` typography) directly to `frontend/lab-3d-v2/textures/stage04c/`:
 *   1. bin_labels_atlas.png   (1024x1024, 2x3 5S category paper labels for blue storage bins)
 *   2. seewo_lesson_screen.png (1440x810, authentic restrained middle-school chemistry teaching UI)
 *   3. safety_poster_hd.png    (768x1024, crisp framed 《中学化学实验室安全操作规程》)
 *   4. podium_control_panel.png (512x512, recessed teacher desk AV/multimedia/220V control box)
 *   5. lab_manual_cover.png    (512x512, neat 《化学实验活动手册》 & apparatus kit label)
 */
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { spawn } from 'node:child_process';

const OUT_DIR = path.resolve('frontend/lab-3d-v2/textures/stage04c');
fs.mkdirSync(OUT_DIR, { recursive: true });

const HTML_PAGE = `<!doctype html>
<html><head><meta charset="utf-8"><style>body{margin:0;background:#000;}</style></head>
<body><canvas id="c"></canvas>
<script>
function makeCanvas(w, h) {
  const c = document.getElementById('c');
  c.width = w; c.height = h;
  const ctx = c.getContext('2d');
  ctx.clearRect(0, 0, w, h);
  return { c, ctx };
}

window.renderAll = function() {
  const out = {};

  // 1. BIN LABELS ATLAS (1024x1024 -> 2 cols x 3 rows of crisp white 5S paper cards)
  {
    const { c, ctx } = makeCanvas(1024, 1024);
    ctx.fillStyle = '#f6f7f8';
    ctx.fillRect(0, 0, 1024, 1024);
    const items = [
      ['基础玻璃仪器', 'A-01', '烧杯 · 锥形瓶 · 量筒', '常规分组实验'],
      ['加热与夹持件', 'A-02', '铁架台夹 · 试管夹 · 坩埚钳', '耐热金属件'],
      ['定量实验器材', 'A-03', '滴定管 · 胶头滴管 · 托盘', '校准计量类'],
      ['备用实验耗材', 'B-01', '定量滤纸 · 橡胶塞 · 火柴', '教学耗材库'],
      ['导气与连接件', 'B-02', '玻璃导管 · 乳胶管 · 弹簧夹', '气密组装件'],
      ['安全防护用品', 'B-03', '护目镜 · 实验手套 · 抹布', '5S 安全定置'],
    ];
    const cw = 512, ch = 341;
    items.forEach((it, idx) => {
      const col = idx % 2, row = Math.floor(idx / 2);
      const x = col * cw + 14, y = row * ch + 14, w = cw - 28, h = ch - 28;
      // Card background & subtle border
      ctx.fillStyle = '#fbfcfc';
      ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = '#1c4f9c';
      ctx.lineWidth = 6;
      ctx.strokeRect(x + 3, y + 3, w - 6, h - 6);
      // Blue top header band
      ctx.fillStyle = '#184b96';
      ctx.fillRect(x + 3, y + 3, w - 6, 74);
      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 34px "Microsoft YaHei", sans-serif';
      ctx.fillText('化学实验室 5S 分类卡', x + 22, y + 52);
      // Code badge on right
      ctx.fillStyle = '#e7f0fb';
      ctx.fillRect(x + w - 118, y + 16, 98, 46);
      ctx.fillStyle = '#133d7c';
      ctx.font = 'bold 30px Consolas, monospace';
      ctx.fillText(it[1], x + w - 104, y + 50);
      // Main large category title
      ctx.fillStyle = '#111827';
      ctx.font = 'bold 58px "Microsoft YaHei", sans-serif';
      ctx.fillText(it[0], x + 24, y + 168);
      // Divider
      ctx.fillStyle = '#d1d9e6';
      ctx.fillRect(x + 22, y + 194, w - 44, 3);
      // Detail line
      ctx.fillStyle = '#334155';
      ctx.font = '28px "Microsoft YaHei", sans-serif';
      ctx.fillText(it[2], x + 24, y + 240);
      // Bottom sub-tag & crisp barcode lines
      ctx.fillStyle = '#64748b';
      ctx.font = '22px "Microsoft YaHei", sans-serif';
      ctx.fillText(it[3], x + 24, y + 286);
      ctx.fillStyle = '#1e293b';
      for (let b = 0; b < 26; b++) {
        const bw = ((b * 7 + idx * 3) % 3) + 2;
        ctx.fillRect(x + w - 175 + b * 6, y + 258, bw, 34);
      }
    });
    out['bin_labels_atlas.png'] = c.toDataURL('image/png');
  }

  // 2. SEEWO INTERACTIVE WHITEBOARD CHEMISTRY LESSON SCREEN (1440x810, restrained non-blown-out!)
  {
    const { c, ctx } = makeCanvas(1440, 810);
    // Restrained mid-bright classroom teaching canvas (prevents HDR bloom whiteout!)
    const bg = ctx.createLinearGradient(0, 0, 1440, 810);
    bg.addColorStop(0, '#c8d6df');
    bg.addColorStop(1, '#b8cad6');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 1440, 810);

    // Subtle scientific grid lines
    ctx.strokeStyle = 'rgba(30, 64, 96, 0.08)';
    ctx.lineWidth = 1;
    for (let gx = 0; gx < 1440; gx += 48) { ctx.beginPath(); ctx.moveTo(gx, 86); ctx.lineTo(gx, 742); ctx.stroke(); }
    for (let gy = 86; gy < 742; gy += 48) { ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(1440, gy); ctx.stroke(); }

    // Top Seewo dark slate-teal header bar
    ctx.fillStyle = '#16374f';
    ctx.fillRect(0, 0, 1440, 86);
    ctx.fillStyle = '#2da6a0';
    ctx.fillRect(0, 82, 1440, 5);
    ctx.fillStyle = '#e8f4f8';
    ctx.font = 'bold 34px "Microsoft YaHei", sans-serif';
    ctx.fillText('九年级化学（上册）· 第二单元 课题3  氧气的实验室制取与性质', 42, 54);
    ctx.fillStyle = '#9ec5d8';
    ctx.font = '24px "Microsoft YaHei", sans-serif';
    ctx.fillText('希沃智慧教学白板 · 互动实验课件', 1045, 54);

    // Left Card: Apparatus Schematic (Heating KMnO4 + Water Displacement Collection)
    ctx.fillStyle = '#dce6ec';
    ctx.fillRect(42, 114, 790, 594);
    ctx.strokeStyle = '#7e9bb0';
    ctx.lineWidth = 2;
    ctx.strokeRect(42, 114, 790, 594);
    ctx.fillStyle = '#1c4460';
    ctx.fillRect(42, 114, 790, 48);
    ctx.fillStyle = '#eaf2f7';
    ctx.font = 'bold 24px "Microsoft YaHei", sans-serif';
    ctx.fillText('一、固固加热型发生装置与排水集气法示意', 64, 147);

    // Draw clean schematic diagram on Left Card
    // Retort stand
    ctx.fillStyle = '#204d94';
    ctx.fillRect(105, 590, 170, 20);
    ctx.fillStyle = '#52606d';
    ctx.fillRect(174, 240, 12, 350);
    // Clamp
    ctx.fillStyle = '#334155';
    ctx.fillRect(170, 344, 112, 12);
    // Tilted test tube (slightly tilted down to mouth!)
    ctx.save();
    ctx.translate(295, 348);
    ctx.rotate(0.14);
    ctx.fillStyle = 'rgba(255,255,255,0.62)';
    ctx.strokeStyle = '#1e3a52';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.roundRect(-115, -20, 225, 40, [20, 4, 4, 20]);
    ctx.fill(); ctx.stroke();
    // Solid KMnO4 granules inside bottom of tube
    ctx.fillStyle = '#4c1d57';
    ctx.beginPath();
    ctx.ellipse(-72, 10, 34, 8, 0, 0, Math.PI * 2);
    ctx.fill();
    // Cotton plug near mouth
    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(72, -14, 18, 28);
    // Rubber stopper
    ctx.fillStyle = '#26323d';
    ctx.fillRect(98, -22, 24, 44);
    ctx.restore();

    // Alcohol lamp beneath test tube
    ctx.fillStyle = '#c2d4e2';
    ctx.strokeStyle = '#2c4254';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(192, 590); ctx.lineTo(256, 590); ctx.lineTo(244, 524); ctx.lineTo(204, 524); ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#e07a24';
    ctx.beginPath();
    ctx.ellipse(224, 492, 12, 26, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#fde047';
    ctx.beginPath();
    ctx.ellipse(224, 498, 6, 14, 0, 0, Math.PI * 2);
    ctx.fill();

    // Glass delivery tube to water trough
    ctx.strokeStyle = '#1e3a52';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(412, 364);
    ctx.lineTo(482, 374);
    ctx.lineTo(498, 565);
    ctx.lineTo(590, 565);
    ctx.lineTo(590, 535);
    ctx.stroke();

    // Water trough
    ctx.fillStyle = 'rgba(86, 168, 212, 0.35)';
    ctx.fillRect(508, 492, 265, 118);
    ctx.strokeStyle = '#1d4d6b';
    ctx.lineWidth = 4;
    ctx.strokeRect(508, 466, 265, 144);
    // Inverted gas collection jar
    ctx.fillStyle = 'rgba(225, 242, 250, 0.55)';
    ctx.fillRect(560, 344, 108, 224);
    ctx.strokeRect(560, 344, 108, 224);
    // Gas bubbles
    ctx.fillStyle = '#ffffff';
    [[592, 515, 6], [608, 478, 7], [600, 438, 5], [616, 400, 8]].forEach(([bx, by, br]) => {
      ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fill();
    });

    // Crisp Chinese callout labels on diagram
    ctx.fillStyle = '#102a43';
    ctx.font = 'bold 21px "Microsoft YaHei", sans-serif';
    ctx.fillText('铁架台', 82, 286);
    ctx.fillText('高锰酸钾 (KMnO₄)', 195, 278);
    ctx.fillText('棉花团', 392, 310);
    ctx.fillText('酒精灯外焰加热', 162, 650);
    ctx.fillText('导气管', 402, 456);
    ctx.fillText('集气瓶（排水法收集 O₂）', 524, 326);
    ctx.fillText('水槽', 710, 560);

    // Right Column Top Card: Reaction Equations
    ctx.fillStyle = '#dce6ec';
    ctx.fillRect(860, 114, 538, 256);
    ctx.strokeStyle = '#7e9bb0';
    ctx.lineWidth = 2;
    ctx.strokeRect(860, 114, 538, 256);
    ctx.fillStyle = '#1c4460';
    ctx.fillRect(860, 114, 538, 48);
    ctx.fillStyle = '#eaf2f7';
    ctx.font = 'bold 24px "Microsoft YaHei", sans-serif';
    ctx.fillText('二、化学反应原理与文字表达式', 882, 147);

    ctx.fillStyle = '#0f2942';
    ctx.font = 'bold 28px Consolas, "Microsoft YaHei", sans-serif';
    ctx.fillText('2KMnO₄  ===  K₂MnO₄ + MnO₂ + O₂↑', 884, 224);
    ctx.fillStyle = '#b45309';
    ctx.font = 'bold 20px "Microsoft YaHei", sans-serif';
    ctx.fillText('△ 加热', 1004, 198);

    ctx.fillStyle = '#1e3a52';
    ctx.font = '23px "Microsoft YaHei", sans-serif';
    ctx.fillText('• 分解反应：一种反应物生成多种产物', 884, 286);
    ctx.fillText('• 验满方法：带火星木条置于瓶口复燃', 884, 330);

    // Right Column Bottom Card: 7-Step Lab Procedure
    ctx.fillStyle = '#dce6ec';
    ctx.fillRect(860, 396, 538, 312);
    ctx.strokeStyle = '#7e9bb0';
    ctx.strokeRect(860, 396, 538, 312);
    ctx.fillStyle = '#1a5f5d';
    ctx.fillRect(860, 396, 538, 48);
    ctx.fillStyle = '#eaf2f7';
    ctx.font = 'bold 24px "Microsoft YaHei", sans-serif';
    ctx.fillText('三、规范操作七字口诀（茶庄定点收利息）', 882, 429);

    const steps = [
      '1. 查：组装仪器后先检查装置气密性',
      '2. 装：装入药品并在试管口放一小团棉花',
      '3. 定：试管口略向下倾斜固定于铁架台',
      '4. 点：先预热试管，再集中外焰加热',
      '5. 收：气泡连续均匀冒出时再开始收集',
      '6. 离 / 熄：先移出导管，后熄灭酒精灯'
    ];
    ctx.fillStyle = '#102a43';
    ctx.font = '22px "Microsoft YaHei", sans-serif';
    steps.forEach((s, i) => ctx.fillText(s, 884, 486 + i * 37));

    // Bottom Seewo Floating Dock Toolbar
    ctx.fillStyle = '#1a2b3c';
    ctx.fillRect(0, 742, 1440, 68);
    const tools = ['选择', '板书笔', '橡皮擦', '化学工具', '元素周期表', '实物展台', '上一页', '2 / 14', '下一页'];
    tools.forEach((t, i) => {
      const tx = 140 + i * 130;
      ctx.fillStyle = i === 1 ? '#1e6f8c' : '#263d52';
      ctx.fillRect(tx, 754, 114, 44);
      ctx.fillStyle = '#dce8f2';
      ctx.font = '20px "Microsoft YaHei", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(t, tx + 57, 783);
    });
    ctx.textAlign = 'left';
    out['seewo_lesson_screen.png'] = c.toDataURL('image/png');
  }

  // 3. SAFETY POSTER HD (768x1024, matches Ref 4 blue-header pillar poster!)
  {
    const { c, ctx } = makeCanvas(768, 1024);
    ctx.fillStyle = '#edf1f4';
    ctx.fillRect(0, 0, 768, 1024);
    ctx.strokeStyle = '#1d569e';
    ctx.lineWidth = 10;
    ctx.strokeRect(18, 18, 732, 988);

    // Iconic Ref 4 cobalt-blue rounded header banner
    ctx.fillStyle = '#1954a6';
    ctx.fillRect(36, 36, 696, 116);
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.font = 'bold 42px "Microsoft YaHei", sans-serif';
    ctx.fillText('中学化学实验室安全操作规程', 384, 108);
    ctx.textAlign = 'left';

    const rules = [
      ['一、实验前准备', '进入实验室保持安静有序，按规定位置就座；实验前仔细清点桌面仪器并检查破损与电源状态。'],
      ['二、通风与万向排风', '凡涉及挥发性、刺激性或加热产生气体的实验，必须提前开启上方万向吸气罩并调至合理高度。'],
      ['三、试剂取用规范', '严格遵守“三不原则”：不直接接触药品、不凑近闻气味、不尝任何药品；取用后立即盖紧瓶塞。'],
      ['四、加热与用火安全', '使用酒精灯须用火柴点燃，严禁用燃着的酒精灯引燃另一盏；加热试管时管口严禁对着人。'],
      ['五、浓酸浓碱防护', '稀释浓硫酸时必须将浓硫酸沿器壁缓缓注入水中并不断搅拌；不慎溅到皮肤立即用大量清水冲洗。'],
      ['六、废液分类回收', '实验后的废液和固体残渣须倒入指定回收容器，严禁直接倒入水槽或随意丢弃。'],
      ['七、结束整理复位', '实验完毕先熄火断水断电，清洗并擦干桌面玻璃台面，将仪器归位摆放整齐后方可离开。']
    ];
    let ry = 198;
    rules.forEach(([title, body]) => {
      ctx.fillStyle = '#15468c';
      ctx.font = 'bold 26px "Microsoft YaHei", sans-serif';
      ctx.fillText(title, 54, ry);
      ry += 32;
      ctx.fillStyle = '#243447';
      ctx.font = '21px "Microsoft YaHei", sans-serif';
      // Wrap at ~28 chars
      const l1 = body.slice(0, 29), l2 = body.slice(29);
      ctx.fillText(l1, 54, ry);
      ry += 30;
      if (l2) { ctx.fillText(l2, 54, ry); ry += 30; }
      ry += 16;
    });
    ctx.fillStyle = '#475569';
    ctx.textAlign = 'center';
    ctx.font = '20px "Microsoft YaHei", sans-serif';
    ctx.fillText('安全第一 · 规范操作 · 科学严谨', 384, 976);
    ctx.textAlign = 'left';
    out['safety_poster_hd.png'] = c.toDataURL('image/png');
  }

  // 4. PODIUM AV / POWER CONTROL PANEL (512x512)
  {
    const { c, ctx } = makeCanvas(512, 512);
    ctx.fillStyle = '#22262c';
    ctx.fillRect(0, 0, 512, 512);
    ctx.strokeStyle = '#4b5563';
    ctx.lineWidth = 6;
    ctx.strokeRect(10, 10, 492, 492);
    // Title header
    ctx.fillStyle = '#111418';
    ctx.fillRect(20, 20, 472, 56);
    ctx.fillStyle = '#cbd5e1';
    ctx.font = 'bold 24px "Microsoft YaHei", sans-serif';
    ctx.fillText('教师演示台 · 电源与多媒体中控', 38, 56);
    // Two 5-hole 220V sockets on left
    [104, 244].forEach((sy) => {
      ctx.fillStyle = '#e2e6ea';
      ctx.fillRect(36, sy, 180, 118);
      ctx.strokeStyle = '#94a3b8';
      ctx.lineWidth = 3;
      ctx.strokeRect(36, sy, 180, 118);
      ctx.fillStyle = '#181c20';
      // 2-pin top
      ctx.fillRect(92, sy + 20, 10, 28);
      ctx.fillRect(150, sy + 20, 10, 28);
      // 3-pin bottom
      ctx.fillRect(121, sy + 60, 10, 20);
      ctx.save(); ctx.translate(94, sy + 92); ctx.rotate(-0.5); ctx.fillRect(-5, -14, 10, 26); ctx.restore();
      ctx.save(); ctx.translate(158, sy + 92); ctx.rotate(0.5); ctx.fillRect(-5, -14, 10, 26); ctx.restore();
    });
    // Backlit multimedia control buttons on right
    const btns = [
      ['系统开启', '#16a34a'], ['一键关闭', '#dc2626'],
      ['希沃大屏', '#2563eb'], ['实物展台', '#0284c7'],
      ['总电源', '#d97706'],   ['万向风机', '#0d9488'],
    ];
    btns.forEach(([lbl, col], i) => {
      const bx = 246 + (i % 2) * 122, by = 104 + Math.floor(i / 2) * 86;
      ctx.fillStyle = '#15191e';
      ctx.fillRect(bx, by, 108, 70);
      ctx.strokeStyle = col;
      ctx.lineWidth = 3;
      ctx.strokeRect(bx + 2, by + 2, 104, 66);
      ctx.fillStyle = col;
      ctx.beginPath(); ctx.arc(bx + 54, by + 22, 7, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#e2e8f0';
      ctx.font = 'bold 18px "Microsoft YaHei", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(lbl, bx + 54, by + 54);
    });
    ctx.textAlign = 'left';
    // Lower AV ports bar (HDMI, USB x2, LAN)
    ctx.fillStyle = '#14181e';
    ctx.fillRect(36, 386, 440, 92);
    const ports = ['HDMI', 'USB 3.0', 'USB-C', 'RJ45 网口', 'MIC'];
    ports.forEach((p, i) => {
      const px = 52 + i * 84;
      ctx.fillStyle = '#334155';
      ctx.fillRect(px, 404, 66, 34);
      ctx.fillStyle = '#090c10';
      ctx.fillRect(px + 10, 412, 46, 18);
      ctx.fillStyle = '#94a3b8';
      ctx.font = '15px Consolas, "Microsoft YaHei", sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(p, px + 33, 464);
    });
    ctx.textAlign = 'left';
    out['podium_control_panel.png'] = c.toDataURL('image/png');
  }

  // 5. LAB MANUAL & APPARATUS KIT LABEL (512x512)
  {
    const { c, ctx } = makeCanvas(512, 512);
    // Top half: Lab Manual cover, Bottom half: Clean apparatus box label
    ctx.fillStyle = '#dde5ec';
    ctx.fillRect(0, 0, 512, 256);
    ctx.fillStyle = '#1d4d8f';
    ctx.fillRect(0, 0, 512, 82);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 30px "Microsoft YaHei", sans-serif';
    ctx.fillText('义务教育 · 化学实验手册', 48, 54);
    ctx.fillStyle = '#1e293b';
    ctx.font = 'bold 34px "Microsoft YaHei", sans-serif';
    ctx.fillText('中学化学分组实验指南', 58, 152);
    ctx.fillStyle = '#475569';
    ctx.font = '22px "Microsoft YaHei", sans-serif';
    ctx.fillText('九年级全一册 · 实验室专用本', 76, 206);

    ctx.fillStyle = '#f1f4f7';
    ctx.fillRect(0, 256, 512, 256);
    ctx.strokeStyle = '#334155';
    ctx.lineWidth = 6;
    ctx.strokeRect(18, 274, 476, 220);
    ctx.fillStyle = '#0f3d7a';
    ctx.fillRect(21, 277, 470, 56);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 28px "Microsoft YaHei", sans-serif';
    ctx.fillText('标准分组实验仪器箱', 112, 315);
    ctx.fillStyle = '#1e293b';
    ctx.font = 'bold 28px "Microsoft YaHei", sans-serif';
    ctx.fillText('规格：J2301-中学化学基础套', 58, 390);
    ctx.fillStyle = '#475569';
    ctx.font = '22px "Microsoft YaHei", sans-serif';
    ctx.fillText('清单：烧杯 / 试管 / 漏斗 / 玻棒 / 镊子', 56, 444);
    out['lab_manual_cover.png'] = c.toDataURL('image/png');
  }

  return out;
};
</script></body></html>`;

async function main() {
  const srv = http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(HTML_PAGE);
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const port = srv.address().port;

  const chromePath = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
  const userDataDir = path.resolve(process.env.TEMP || 'C:\\Temp', 'chrome-tex-gen-' + Date.now());
  const cdpPort = 9344;
  const chrome = spawn(chromePath, [
    '--headless=new',
    '--disable-gpu',
    `--remote-debugging-port=${cdpPort}`,
    `--user-data-dir=${userDataDir}`,
    '--no-first-run',
    '--no-default-browser-check',
    `http://127.0.0.1:${port}/`,
  ], { stdio: 'ignore' });

  let wsUrl = null;
  for (let i = 0; i < 40; i++) {
    await new Promise((r) => setTimeout(r, 200));
    try {
      const list = await (await fetch(`http://127.0.0.1:${cdpPort}/json`)).json();
      const page = list.find((t) => t.type === 'page');
      if (page && page.webSocketDebuggerUrl) { wsUrl = page.webSocketDebuggerUrl; break; }
    } catch (_) {}
  }
  if (!wsUrl) throw new Error('Chrome CDP failed to start');

  const ws = new WebSocket(wsUrl);
  await new Promise((r) => ws.addEventListener('open', r, { once: true }));
  let seq = 1;
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = seq++;
    const onMsg = (ev) => {
      const m = JSON.parse(ev.data);
      if (m.id === id) {
        ws.removeEventListener('message', onMsg);
        if (m.error) reject(new Error(m.error.message));
        else resolve(m.result);
      }
    };
    ws.addEventListener('message', onMsg);
    ws.send(JSON.stringify({ id, method, params }));
  });

  await send('Page.enable');
  await send('Runtime.enable');
  await new Promise((r) => setTimeout(r, 400));

  const res = await send('Runtime.evaluate', {
    expression: 'JSON.stringify(window.renderAll())',
    returnByValue: true,
  });
  const dataMap = JSON.parse(res.result.value);
  for (const [fname, dataUrl] of Object.entries(dataMap)) {
    const b64 = dataUrl.replace(/^data:image\/png;base64,/, '');
    const buf = Buffer.from(b64, 'base64');
    const dst = path.join(OUT_DIR, fname);
    fs.writeFileSync(dst, buf);
    console.log(`Saved ${fname} (${(buf.length / 1024).toFixed(1)} KB)`);
  }

  ws.close();
  chrome.kill();
  srv.close();
  try { fs.rmSync(userDataDir, { recursive: true, force: true }); } catch (_) {}
}

main().catch((e) => { console.error(e); process.exit(1); });
