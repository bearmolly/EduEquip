let zCounter = 40;

export function bringToFront(el) {
  zCounter += 1;
  el.style.zIndex = String(zCounter);
}

/**
 * Mouse + Touch free drag with strict viewport clamping and event isolation
 * (dragging header OR scrolling card body NEVER bubbles to 3D scene!)
 */
export function makeDraggable(panelEl, handleEl, margin = 12) {
  let dragging = false;
  let pointerId = null;
  let startX = 0, startY = 0;
  let origLeft = 0, origTop = 0;

  function clamp(left, top) {
    const w = panelEl.offsetWidth || 340;
    const h = panelEl.offsetHeight || 120;
    const maxL = Math.max(margin, window.innerWidth - w - margin);
    const maxT = Math.max(margin, window.innerHeight - h - margin);
    return {
      left: Math.min(Math.max(margin, left), maxL),
      top: Math.min(Math.max(margin, top), maxT),
    };
  }

  function applyCoords(left, top) {
    const c = clamp(left, top);
    panelEl.classList.remove('dock-left', 'dock-right');
    panelEl.style.left = `${Math.round(c.left)}px`;
    panelEl.style.top = `${Math.round(c.top)}px`;
    panelEl.style.right = 'auto';
    panelEl.style.bottom = 'auto';
    return c;
  }

  // Strictly isolate pointer & wheel events inside the floating panel from the 3D scene canvas!
  ['pointerdown', 'wheel', 'touchstart'].forEach((ev) => {
    panelEl.addEventListener(ev, (e) => {
      if (ev === 'pointerdown') bringToFront(panelEl);
      e.stopPropagation();
    }, { passive: ev !== 'wheel' });
  });

  handleEl.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button')) return;
    e.preventDefault();
    e.stopPropagation();
    bringToFront(panelEl);
    const rect = panelEl.getBoundingClientRect();
    origLeft = rect.left;
    origTop = rect.top;
    startX = e.clientX;
    startY = e.clientY;
    applyCoords(origLeft, origTop);
    dragging = true;
    pointerId = e.pointerId;
    panelEl.classList.add('is-dragging');
    try { handleEl.setPointerCapture(e.pointerId); } catch (_) {}
  });

  handleEl.addEventListener('pointermove', (e) => {
    if (!dragging || e.pointerId !== pointerId) return;
    e.preventDefault();
    e.stopPropagation();
    applyCoords(origLeft + (e.clientX - startX), origTop + (e.clientY - startY));
  });

  function finishDrag(e) {
    if (!dragging || (pointerId !== null && e.pointerId !== pointerId)) return;
    e.stopPropagation();
    dragging = false;
    try { handleEl.releasePointerCapture(pointerId); } catch (_) {}
    pointerId = null;
    panelEl.classList.remove('is-dragging');
  }

  handleEl.addEventListener('pointerup', finishDrag);
  handleEl.addEventListener('pointercancel', finishDrag);

  window.addEventListener('resize', () => {
    if (panelEl.hidden) return;
    if (panelEl.style.left && panelEl.style.left !== 'auto') {
      const r = panelEl.getBoundingClientRect();
      applyCoords(r.left, r.top);
    }
  });

  return {
    applyCoords,
    clearInlinePos() {
      panelEl.style.left = '';
      panelEl.style.top = '';
      panelEl.style.right = '';
      panelEl.style.bottom = '';
    },
  };
}

export function createFloatingCard({
  onOpen360,
  onOpenReader,
  onToggleInquiry,
  isInInquiry,
  onClose,
}) {
  const cardEl = document.getElementById('equipment-card');
  const handleEl = document.getElementById('card-drag-handle');
  const tagEl = document.getElementById('card-tag');
  const headTitleEl = document.getElementById('card-head-title');
  const collapseBtn = document.getElementById('card-collapse');
  const relocateBtn = document.getElementById('card-relocate');
  const closeBtn = document.getElementById('card-close');

  const thumbWrap = document.getElementById('card-thumb-wrap');
  const thumbImg = document.getElementById('card-thumb');
  const catChip = document.getElementById('card-cat-chip');
  const titleEl = document.getElementById('card-title');
  const instSubEl = document.getElementById('card-instance-sub');
  const seewoDualBar = document.getElementById('seewo-dual-bar');
  const btnSeewoInfo = document.getElementById('btn-seewo-info');
  const btnSeewoReader = document.getElementById('btn-seewo-reader');
  const summaryEl = document.getElementById('card-summary');

  const sellableSec = document.getElementById('sellable-section');
  const funcListEl = document.getElementById('card-functions');
  const specModel = document.getElementById('spec-model');
  const specDims = document.getElementById('spec-dims');
  const specDetail = document.getElementById('spec-detail');
  const specPrice = document.getElementById('spec-price');
  const moreDetails = document.getElementById('card-more-details');
  const detailsText = document.getElementById('card-details-text');
  const reservedMeta = document.getElementById('card-reserved-meta');
  const btnOpen360 = document.getElementById('btn-open-360');
  const btnAddInquiry = document.getElementById('btn-add-inquiry');

  const supportingSec = document.getElementById('supporting-section');
  const supportFuncText = document.getElementById('support-func-text');
  const supportUsageText = document.getElementById('support-usage-text');

  const drag = makeDraggable(cardEl, handleEl);
  let currentItem = null;
  let preferredDock = 'right'; // 'left' | 'right'

  function applySmartDock(dockSide = preferredDock) {
    preferredDock = dockSide;
    drag.clearInlinePos();
    cardEl.classList.remove('dock-left', 'dock-right');
    if (window.innerWidth > 680) {
      cardEl.classList.add(dockSide === 'left' ? 'dock-left' : 'dock-right');
    }
  }

  function setCollapsed(collapsed) {
    cardEl.classList.toggle('is-collapsed', collapsed);
    collapseBtn.textContent = collapsed ? '展开' : '收起';
  }

  function syncInquiryButton() {
    if (!currentItem || !currentItem.sellable) return;
    const added = isInInquiry(currentItem.productId);
    btnAddInquiry.textContent = added ? '已加入询价单 ✓' : '加入询价单';
    btnAddInquiry.classList.toggle('added', added);
  }

  function open(item, dockSide = 'right') {
    currentItem = item;
    setCollapsed(false);
    applySmartDock(dockSide);

    tagEl.textContent = item.sellable ? '独立可售商品' : '配套设施 · 不单独销售';
    tagEl.className = 'tag ' + (item.sellable ? 'approved' : 'pending');
    headTitleEl.textContent = item.nameZh;
    titleEl.textContent = item.nameZh;
    instSubEl.textContent = item.instanceLabel || '';

    seewoDualBar.hidden = !item.hasCoursewareReader;

    if (item.sellable) {
      thumbWrap.hidden = false;
      thumbImg.src = item.thumbnail;
      thumbImg.alt = item.nameZh;
      catChip.textContent = item.category;
      summaryEl.hidden = false;
      summaryEl.textContent = item.summary;

      sellableSec.hidden = false;
      supportingSec.hidden = true;

      funcListEl.innerHTML = '';
      (item.coreFunctions || []).forEach((fn) => {
        const li = document.createElement('li');
        li.textContent = fn;
        funcListEl.appendChild(li);
      });

      const br = item.backendReserved || {};
      specModel.textContent = br.modelCode || '待后台配置';
      specDims.textContent = item.dimText || '待后台配置';
      specDetail.textContent = br.specDetails || '待后台配置';
      specPrice.textContent = br.price != null ? `¥${br.price}` : '暂未定价';

      moreDetails.open = false;
      detailsText.textContent = item.detailsText || '';
      reservedMeta.textContent = `productId: ${item.productId} | cmsProductId: ${br.cmsProductId ?? 'null'} | skuCode: ${br.skuCode ?? 'null'}`;
      syncInquiryButton();
    } else {
      thumbWrap.hidden = true;
      summaryEl.hidden = true;
      sellableSec.hidden = true;
      supportingSec.hidden = false;

      supportFuncText.textContent = item.functionIntro || '';
      supportUsageText.textContent = item.usageGuide || '';
    }

    cardEl.hidden = false;
    bringToFront(cardEl);
  }

  function close(triggerCallback = true) {
    if (cardEl.hidden) return false;
    cardEl.hidden = true;
    currentItem = null;
    if (triggerCallback && onClose) onClose();
    return true;
  }

  collapseBtn.addEventListener('click', () => setCollapsed(!cardEl.classList.contains('is-collapsed')));
  relocateBtn.addEventListener('click', () => applySmartDock(preferredDock));
  closeBtn.addEventListener('click', () => close(true));

  btnOpen360.addEventListener('click', () => { if (currentItem?.sellable) onOpen360(currentItem.productId); });
  btnAddInquiry.addEventListener('click', () => {
    if (!currentItem?.sellable) return;
    onToggleInquiry(currentItem.productId);
    syncInquiryButton();
  });
  btnSeewoInfo.addEventListener('click', () => {
    btnSeewoInfo.classList.add('active');
    moreDetails.open = true;
  });
  btnSeewoReader.addEventListener('click', () => onOpenReader());

  return {
    open,
    close,
    setCollapsed,
    relocate: () => applySmartDock(preferredDock),
    refreshInquiryState: syncInquiryButton,
    isOpen: () => !cardEl.hidden,
    isCollapsed: () => cardEl.classList.contains('is-collapsed'),
    getCurrentItem: () => currentItem,
    getPreferredDock: () => preferredDock,
    getRect: () => cardEl.getBoundingClientRect(),
    getElement: () => cardEl,
    drag,
  };
}
