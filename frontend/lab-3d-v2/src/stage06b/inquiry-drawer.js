import { bringToFront, makeDraggable } from './floating-card.js';

const STORAGE_KEY = 'eduequip_v2_stage06b_local_inquiry_v1';

export function createInquiryDrawer({
  sellableProducts,
  onChanged = () => {},
  onToast = () => {},
}) {
  const drawerEl = document.getElementById('inquiry-drawer');
  const bodyEl = document.getElementById('inquiry-body');
  const toggleBtn = document.getElementById('btn-inquiry');
  const badgeEl = document.getElementById('inquiry-badge');
  const closeBtn = document.getElementById('inq-close');
  const drag = makeDraggable(drawerEl, document.getElementById('inq-drag-handle'));

  const productById = Object.fromEntries(sellableProducts.map((p) => [p.productId, p]));
  let items = [];

  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
    if (Array.isArray(saved)) {
      items = saved
        .filter((x) => productById[x.productId])
        .map((x) => ({
          productId: x.productId,
          quantity: Math.max(1, Number(x.quantity) || 1),
          cmsProductId: null,
          skuCode: null,
          price: null,
        }));
    }
  } catch (_) {}

  function persist() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(items)); } catch (_) {}
    badgeEl.textContent = String(items.reduce((s, x) => s + x.quantity, 0));
    onChanged();
  }

  function isInInquiry(productId) {
    return items.some((x) => x.productId === productId);
  }

  function toggleProduct(productId) {
    if (!productById[productId]) return false;
    const idx = items.findIndex((x) => x.productId === productId);
    if (idx >= 0) {
      items.splice(idx, 1);
      persist();
      render();
      onToast(`已从本地询价单移出：${productById[productId].nameZh}`);
      return false;
    }
    items.push({ productId, quantity: 1, cmsProductId: null, skuCode: null, price: null });
    persist();
    render();
    onToast(`已暂存至本地询价单：${productById[productId].nameZh}`);
    return true;
  }

  function changeQty(productId, delta) {
    const it = items.find((x) => x.productId === productId);
    if (!it) return;
    it.quantity += delta;
    if (it.quantity <= 0) items = items.filter((x) => x.productId !== productId);
    persist();
    render();
  }

  function clearAll() {
    items = [];
    persist();
    render();
    onToast('已清空本地询价单');
  }

  function render() {
    bodyEl.innerHTML = '';

    const notice = document.createElement('div');
    notice.className = 'inq-notice';
    notice.textContent = '当前为本地暂存询价清单（localStorage），暂不向服务器真实提交；商品型号、规格与单价待后台系统配置对接。';
    bodyEl.appendChild(notice);

    if (items.length === 0) {
      const empty = document.createElement('div');
      empty.className = 'inq-empty';
      empty.textContent = '暂未添加独立可售商品。点击教室内希沃平板、仪器柜、学生实验台或教师演示台即可加入本地暂存。';
      bodyEl.appendChild(empty);
      return;
    }

    const list = document.createElement('div');
    list.className = 'inq-list';
    items.forEach((it) => {
      const meta = productById[it.productId];
      const row = document.createElement('div');
      row.className = 'inq-row';
      row.innerHTML = `
        <img src="${meta.thumbnail}" alt="${meta.nameZh}" />
        <div class="inq-row-info">
          <div class="inq-row-name">${meta.nameZh}</div>
          <div class="inq-row-sub">型号/报价：待后台配置</div>
        </div>
        <div class="qty-step">
          <button type="button" data-d="-1" aria-label="减少">−</button>
          <span>${it.quantity}</span>
          <button type="button" data-d="1" aria-label="增加">＋</button>
        </div>`;
      row.querySelector('[data-d="-1"]').addEventListener('click', () => changeQty(it.productId, -1));
      row.querySelector('[data-d="1"]').addEventListener('click', () => changeQty(it.productId, 1));
      list.appendChild(row);
    });
    bodyEl.appendChild(list);

    const foot = document.createElement('div');
    foot.className = 'inq-footer-actions';
    foot.innerHTML = `
      <button type="button" class="btn-outline" id="inq-clear-btn">清空暂存</button>
      <button type="button" class="btn-primary" id="inq-export-btn">复制预留 JSON</button>`;
    foot.querySelector('#inq-clear-btn').addEventListener('click', clearAll);
    foot.querySelector('#inq-export-btn').addEventListener('click', () => {
      const payload = JSON.stringify({
        stage: 'stage06b_local_draft',
        submitted: false,
        items,
      }, null, 2);
      if (navigator.clipboard?.writeText) navigator.clipboard.writeText(payload).catch(() => {});
      onToast('已复制本地询价单结构化预留 JSON（未真实提交）');
    });
    bodyEl.appendChild(foot);
  }

  function setOpen(open) {
    drawerEl.hidden = !open;
    toggleBtn.setAttribute('aria-expanded', String(open));
    if (open) {
      render();
      bringToFront(drawerEl);
    }
  }

  toggleBtn.addEventListener('click', () => setOpen(drawerEl.hidden));
  closeBtn.addEventListener('click', () => setOpen(false));
  persist();

  return {
    setOpen,
    isOpen: () => !drawerEl.hidden,
    toggleProduct,
    isInInquiry,
    clearAll,
    getItems: () => items.map((x) => ({ ...x })),
    drag,
  };
}
