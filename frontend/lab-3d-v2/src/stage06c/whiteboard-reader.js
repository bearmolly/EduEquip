const SLIDES = [
  {
    title: '九年级化学（上册）· 第二单元 课题3 氧气的实验室制取与性质',
    type: 'img',
    src: './textures/stage04c/seewo_lesson_screen.png',
  },
  {
    title: '中学化学实验室安全操作规程（标准挂图高清版）',
    type: 'img',
    src: './textures/stage04c/safety_poster_hd.png',
  },
  {
    title: '智慧化学实验室 · 万向排风与玻璃台面使用要点',
    type: 'svg',
    svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540" style="background:#f5f7fb">
      <rect width="960" height="70" fill="#215de5"/>
      <text x="36" y="44" fill="#ffffff" font-family="Microsoft YaHei,sans-serif" font-size="22" font-weight="700">智慧化学实验室 · 课堂实验与排风操作规范</text>
      <rect x="34" y="96" width="430" height="408" rx="14" fill="#ffffff" stroke="#e1e7f1" stroke-width="2"/>
      <text x="58" y="138" fill="#14233e" font-family="Microsoft YaHei,sans-serif" font-size="19" font-weight="700">一、万向吸气臂与集气罩规范</text>
      <text x="58" y="182" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">1. 加热反应前下拉透明集气罩至器皿上方 15–20 cm。</text>
      <text x="58" y="224" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">2. 核查吊装风箱绿色 LED 数显风速处于 0.45–0.60 m/s。</text>
      <text x="58" y="266" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">3. 严禁明火直接灼烤透明聚碳酸酯罩口。</text>
      <text x="58" y="308" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">4. 实验完毕抽尽残气后再将吸气臂复位于安全悬停高度。</text>
      <rect x="496" y="96" width="430" height="408" rx="14" fill="#ffffff" stroke="#e1e7f1" stroke-width="2"/>
      <text x="520" y="138" fill="#087754" font-family="Microsoft YaHei,sans-serif" font-size="19" font-weight="700">二、钢化玻璃台面与给排水规范</text>
      <text x="520" y="182" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">1. 炽热仪器须垫放陶土网，铁架台轻拿轻放防磕碰。</text>
      <text x="520" y="224" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">2. 酸碱废液统一倒入专用回收桶，禁止直排实验水槽。</text>
      <text x="520" y="266" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">3. 清洗器皿旋开三联鹅颈龙头轻缓冲淋，避免飞溅。</text>
      <text x="520" y="308" fill="#51647f" font-family="Microsoft YaHei,sans-serif" font-size="15.5">4. 课后将圆凳推入台下并将仪器按 5S 标签归位至仪器柜。</text>
    </svg>`,
  },
];

export function createWhiteboardReader({ onClose } = {}) {
  const overlayEl = document.getElementById('reader-overlay');
  const titleEl = document.getElementById('reader-title');
  const pageEl = document.getElementById('reader-page');
  const zoomValEl = document.getElementById('reader-zoom-val');
  const stageEl = document.getElementById('reader-stage');

  const btnPrev = document.getElementById('reader-prev');
  const btnNext = document.getElementById('reader-next');
  const btnZoomIn = document.getElementById('reader-zoom-in');
  const btnZoomOut = document.getElementById('reader-zoom-out');
  const btnZoomReset = document.getElementById('reader-zoom-reset');
  const btnClose = document.getElementById('reader-close');

  let idx = 0;
  let zoom = 1.0;

  function applyZoom(z) {
    zoom = Math.min(2.4, Math.max(0.8, Math.round(z * 100) / 100));
    stageEl.style.transform = `scale(${zoom})`;
    zoomValEl.textContent = `${Math.round(zoom * 100)}%`;
  }

  function renderSlide() {
    const s = SLIDES[idx];
    titleEl.textContent = s.title;
    pageEl.textContent = `${idx + 1} / ${SLIDES.length}`;
    if (s.type === 'img') {
      stageEl.innerHTML = `<img src="${s.src}" alt="${s.title}" draggable="false" />`;
    } else {
      stageEl.innerHTML = s.svg;
    }
    applyZoom(zoom);
  }

  btnPrev.addEventListener('click', () => { idx = (idx - 1 + SLIDES.length) % SLIDES.length; renderSlide(); });
  btnNext.addEventListener('click', () => { idx = (idx + 1) % SLIDES.length; renderSlide(); });
  btnZoomIn.addEventListener('click', () => applyZoom(zoom + 0.25));
  btnZoomOut.addEventListener('click', () => applyZoom(zoom - 0.25));
  btnZoomReset.addEventListener('click', () => applyZoom(1.0));
  btnClose.addEventListener('click', () => close());

  function open(slideIndex = 0) {
    idx = Math.max(0, Math.min(SLIDES.length - 1, slideIndex));
    zoom = 1.0;
    renderSlide();
    overlayEl.hidden = false;
  }

  function close() {
    if (overlayEl.hidden) return false;
    overlayEl.hidden = true;
    if (onClose) onClose();
    return true;
  }

  return {
    open,
    close,
    setZoom: applyZoom,
    getZoom: () => zoom,
    getSlideIndex: () => idx,
    isOpen: () => !overlayEl.hidden,
  };
}
