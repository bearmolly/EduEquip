/**
 * Renders crisp Chinese classroom door plaque (`化学实验室 · 302`, Ref 03 style)
 * directly to `frontend/lab-3d-v2/textures/stage04c_r2/door_plaque_302.png`.
 */
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { spawn } from 'node:child_process';

const OUT_DIR = path.resolve('frontend/lab-3d-v2/textures/stage04c_r2');
fs.mkdirSync(OUT_DIR, { recursive: true });

const HTML = `<!doctype html><html><head><meta charset="utf-8"></head><body><canvas id="c" width="512" height="192"></canvas>
<script>
window.renderPlaque = function() {
  const c = document.getElementById('c');
  const ctx = c.getContext('2d');
  // Sleek matte charcoal-black plaque (Ref 03 exact proportion & minimalist signage!)
  ctx.fillStyle = '#181c22';
  ctx.fillRect(0, 0, 512, 192);
  ctx.strokeStyle = '#3b4250';
  ctx.lineWidth = 4;
  ctx.strokeRect(4, 4, 504, 184);
  // Subtle left icon emblem
  ctx.strokeStyle = '#e2e8f0';
  ctx.lineWidth = 5;
  ctx.strokeRect(32, 46, 86, 86);
  ctx.beginPath();
  ctx.moveTo(64, 62); ctx.lineTo(64, 86); ctx.lineTo(48, 118); ctx.lineTo(102, 118); ctx.lineTo(86, 86); ctx.lineTo(86, 62);
  ctx.stroke();
  // Crisp white Chinese lab room title & English subtitle
  ctx.fillStyle = '#f1f5f9';
  ctx.font = 'bold 46px "Microsoft YaHei", sans-serif';
  ctx.fillText('化学实验室 302', 142, 98);
  ctx.fillStyle = '#94a3b8';
  ctx.font = '22px "Segoe UI", Arial, sans-serif';
  ctx.fillText('CHEMISTRY LABORATORY', 144, 138);
  // Subtle warm gold bottom accent line
  ctx.fillStyle = '#c89b4b';
  ctx.fillRect(142, 152, 332, 4);
  return c.toDataURL('image/png');
};
</script></body></html>`;

async function main() {
  const srv = http.createServer((req, res) => { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(HTML); });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const chrome = spawn('C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', [
    '--headless=new', '--disable-gpu', '--remote-debugging-port=9374',
    `--user-data-dir=${path.resolve('C:\\Users\\Administrator\\AppData\\Local\\Temp', 'chrome-plaque-' + Date.now())}`,
    '--no-first-run', '--no-default-browser-check', `http://127.0.0.1:${srv.address().port}/`,
  ], { stdio: 'ignore' });
  let wsUrl = null;
  for (let i = 0; i < 40; i++) {
    await new Promise((r) => setTimeout(r, 200));
    try {
      const list = await (await fetch('http://127.0.0.1:9374/json')).json();
      const page = list.find((t) => t.type === 'page');
      if (page?.webSocketDebuggerUrl) { wsUrl = page.webSocketDebuggerUrl; break; }
    } catch (_) {}
  }
  const ws = new WebSocket(wsUrl);
  await new Promise((r) => ws.addEventListener('open', r, { once: true }));
  let seq = 1;
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = seq++;
    const onMsg = (ev) => { const m = JSON.parse(ev.data); if (m.id === id) { ws.removeEventListener('message', onMsg); m.error ? reject(new Error(m.error.message)) : resolve(m.result); } };
    ws.addEventListener('message', onMsg);
    ws.send(JSON.stringify({ id, method, params }));
  });
  await send('Runtime.enable');
  await new Promise((r) => setTimeout(r, 300));
  const res = await send('Runtime.evaluate', { expression: 'window.renderPlaque()', returnByValue: true });
  const buf = Buffer.from(res.result.value.replace(/^data:image\/png;base64,/, ''), 'base64');
  fs.writeFileSync(path.join(OUT_DIR, 'door_plaque_302.png'), buf);
  console.log('Saved door_plaque_302.png', buf.length, 'bytes');
  ws.close(); chrome.kill(); srv.close();
}

main().catch((e) => { console.error(e); process.exit(1); });
