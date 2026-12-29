/**
 * Smooth 2D Pointer-Event Dragging for Floating Cards & Modals.
 * Compatible with mouse and touch; strictly prevents event leakage to underlying Three.js canvas.
 */

export function makeDraggable(cardEl, handleEl, options = {}) {
  const {
    margin = 12,
    getDefaultPos = null,
    onDragStart = null,
    onDragEnd = null,
  } = options;

  let activePid = null;
  let startPointerX = 0;
  let startPointerY = 0;
  let startLeft = 0;
  let startTop = 0;
  let hasCustomPos = false;

  function clampPosition(left, top) {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const rect = cardEl.getBoundingClientRect();
    const w = rect.width || cardEl.offsetWidth || 320;
    const h = rect.height || cardEl.offsetHeight || 240;

    // Keep card horizontally accessible (at least 120px or full card if smaller inside viewport)
    const minLeft = Math.min(margin, vw - Math.min(w, 140) - margin);
    const maxLeft = Math.max(margin, vw - w - margin);
    // Keep top handle strictly inside viewport so user can never lose the card!
    const minTop = margin;
    const maxTop = Math.max(margin, vh - Math.min(h, 64) - margin);

    return {
      left: Math.round(Math.max(Math.min(left, maxLeft), Math.min(margin, minLeft))),
      top: Math.round(Math.max(minTop, Math.min(top, maxTop))),
    };
  }

  function applyFixedPos(left, top) {
    const clamped = clampPosition(left, top);
    cardEl.style.position = 'fixed';
    cardEl.style.left = `${clamped.left}px`;
    cardEl.style.top = `${clamped.top}px`;
    cardEl.style.right = 'auto';
    cardEl.style.bottom = 'auto';
    cardEl.style.margin = '0';
    cardEl.style.transform = 'none';
    return clamped;
  }

  function dockDefault() {
    hasCustomPos = false;
    if (typeof getDefaultPos === 'function') {
      const pos = getDefaultPos(cardEl);
      if (pos) {
        applyFixedPos(pos.left, pos.top);
        return;
      }
    }
    // Reset to CSS-centered default
    cardEl.style.position = '';
    cardEl.style.left = '';
    cardEl.style.top = '';
    cardEl.style.right = '';
    cardEl.style.bottom = '';
    cardEl.style.margin = '';
    cardEl.style.transform = '';
  }

  function clampToViewport() {
    if (cardEl.offsetParent === null) return;
    if (!hasCustomPos && typeof getDefaultPos === 'function') {
      dockDefault();
      return;
    }
    if (hasCustomPos) {
      const rect = cardEl.getBoundingClientRect();
      applyFixedPos(rect.left, rect.top);
    }
  }

  // Stop wheel/pointer events on the card itself from bleeding into Three.js canvas
  for (const evName of ['pointerdown', 'pointermove', 'pointerup', 'wheel']) {
    cardEl.addEventListener(evName, (e) => {
      e.stopPropagation();
    });
  }

  handleEl.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    // Never hijack clicks on close buttons or interactive controls inside header
    if (e.target.closest('button, a, input, select, textarea, [data-no-drag]')) return;

    e.preventDefault();
    e.stopPropagation();

    const rect = cardEl.getBoundingClientRect();
    activePid = e.pointerId;
    startPointerX = e.clientX;
    startPointerY = e.clientY;
    startLeft = rect.left;
    startTop = rect.top;

    // Anchor card to exact current screen coordinates before moving
    applyFixedPos(startLeft, startTop);
    hasCustomPos = true;

    cardEl.classList.add('is-dragging');
    handleEl.classList.add('is-dragging');
    handleEl.setPointerCapture?.(e.pointerId);
    onDragStart?.();
  });

  handleEl.addEventListener('pointermove', (e) => {
    if (e.pointerId !== activePid) return;
    e.preventDefault();
    e.stopPropagation();
    const dx = e.clientX - startPointerX;
    const dy = e.clientY - startPointerY;
    applyFixedPos(startLeft + dx, startTop + dy);
  });

  function finishDrag(e) {
    if (e.pointerId !== activePid) return;
    e.stopPropagation();
    activePid = null;
    cardEl.classList.remove('is-dragging');
    handleEl.classList.remove('is-dragging');
    onDragEnd?.();
  }

  handleEl.addEventListener('pointerup', finishDrag);
  handleEl.addEventListener('pointercancel', finishDrag);
  handleEl.addEventListener('lostpointercapture', () => {
    if (activePid !== null) {
      activePid = null;
      cardEl.classList.remove('is-dragging');
      handleEl.classList.remove('is-dragging');
      onDragEnd?.();
    }
  });

  window.addEventListener('resize', clampToViewport);

  return {
    dockDefault,
    clampToViewport,
    isCustomPositioned: () => hasCustomPos,
  };
}
