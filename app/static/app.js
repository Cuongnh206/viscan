/* ===================== ViScan — frontend (vanilla JS) ===================== */
'use strict';

const FILTERS = [
  { id: 'original', label: 'Gốc' },
  { id: 'magic_color', label: 'Magic Color' },
  { id: 'enhance', label: 'Tăng cường' },
  { id: 'grayscale', label: 'Xám' },
  { id: 'bw', label: 'Đen trắng' },
];

const ICON_DOC = `<svg viewBox="0 0 24 24" width="46" height="46" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>`;
const ICON_DOWNLOAD = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>`;
const ICON_TRASH = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12"/></svg>`;

/* ---------------------------- DOM refs ---------------------------- */
const $ = (id) => document.getElementById(id);
const els = {
  viewHome: $('view-home'),
  viewEditor: $('view-editor'),
  btnNewScan: $('btn-new-scan'),
  docsGrid: $('docs-grid'),
  docsEmpty: $('docs-empty'),
  docsCount: $('docs-count'),
  btnBack: $('btn-back'),
  docTitle: $('doc-title'),
  btnExport: $('btn-export'),
  workspace: $('workspace'),
  canvas: $('stage'),
  editBar: $('edit-bar'),
  btnEditCancel: $('btn-edit-cancel'),
  btnEditApply: $('btn-edit-apply'),
  stageEmpty: $('stage-empty'),
  btnEmptyAdd: $('btn-empty-add'),
  busy: $('busy'),
  busyText: $('busy-text'),
  viewToolbar: $('view-toolbar'),
  toolbar: $('view-toolbar'),
  btnEditCorners: $('btn-edit-corners'),
  btnRotateLeft: $('btn-rotate-left'),
  btnRotateRight: $('btn-rotate-right'),
  btnMoveLeft: $('btn-move-left'),
  btnMoveRight: $('btn-move-right'),
  btnDeletePage: $('btn-delete-page'),
  filters: $('filters'),
  pagesStrip: $('pages-strip'),
  inputCamera: $('input-camera'),
  inputGallery: $('input-gallery'),
  sheet: $('sheet'),
  optCamera: $('opt-camera'),
  optGallery: $('opt-gallery'),
  optCancel: $('opt-cancel'),
  modal: $('modal'),
  modalTitle: $('modal-title'),
  modalMsg: $('modal-msg'),
  modalOk: $('modal-ok'),
  modalCancel: $('modal-cancel'),
  toasts: $('toasts'),
};
const ctx = els.canvas.getContext('2d');

/* ---------------------------- State ---------------------------- */
const state = {
  view: 'home',
  documents: [],
  doc: null, // { id, title, pages: [...] }
  activePageId: null,
  mode: 'view', // 'view' | 'edit'
  editCorners: null, // [[x,y] x4] toạ độ ảnh gốc
  editFilter: null,
  drag: null,
  busyDepth: 0,
  busyText: '',
};

const stageState = { key: null, img: null, geom: null };
let renderToken = 0;

/* ---------------------------- Utils ---------------------------- */
function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

function cloneCorners(corners) {
  return corners.map((c) => [Number(c[0]), Number(c[1])]);
}

function escapeHtml(str) {
  return String(str ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

function timeAgo(iso) {
  const t = new Date(iso).getTime();
  if (!Number.isFinite(t)) return '';
  const s = Math.max(0, Math.floor((Date.now() - t) / 1000));
  if (s < 60) return 'vừa xong';
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} phút trước`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} giờ trước`;
  const d = Math.floor(h / 24);
  if (d < 7) return `${d} ngày trước`;
  return new Date(t).toLocaleDateString('vi-VN');
}

async function api(path, { method = 'GET', json, body } = {}) {
  const opts = { method, headers: {} };
  if (json !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(json);
  } else if (body instanceof FormData) {
    opts.body = body;
  }
  let res;
  try {
    res = await fetch(path, opts);
  } catch (e) {
    throw new Error('Không kết nối được máy chủ. Kiểm tra ứng dụng đã chạy chưa.');
  }
  let data = null;
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    try { data = await res.json(); } catch (e) { data = null; }
  }
  if (!res.ok) {
    let msg = `Lỗi máy chủ (${res.status})`;
    if (data && data.detail) {
      if (typeof data.detail === 'string') msg = data.detail;
      else if (Array.isArray(data.detail)) msg = 'Dữ liệu gửi lên không hợp lệ.';
    }
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

/* ---------------------------- Toast / busy ---------------------------- */
function toast(message, type = 'info', ms = 3600) {
  while (els.toasts.children.length >= 3) els.toasts.firstElementChild.remove();
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = message;
  els.toasts.appendChild(el);
  setTimeout(() => {
    el.style.transition = 'opacity .25s ease, transform .25s ease';
    el.style.opacity = '0';
    el.style.transform = 'translateY(-6px)';
    setTimeout(() => el.remove(), 260);
  }, ms);
}

function showBusy(text) {
  state.busyDepth += 1;
  if (text) state.busyText = text;
  els.busyText.textContent = state.busyText;
  els.busy.classList.remove('hidden');
}
function hideBusy() {
  state.busyDepth = Math.max(0, state.busyDepth - 1);
  if (state.busyDepth === 0) els.busy.classList.add('hidden');
}

/* ---------------------------- Modal ---------------------------- */
let modalResolve = null;
function confirmDialog({ title, message, okLabel = 'Xóa', cancelLabel = 'Hủy', danger = true }) {
  return new Promise((resolve) => {
    els.modalTitle.textContent = title;
    els.modalMsg.textContent = message;
    els.modalOk.textContent = okLabel;
    els.modalCancel.textContent = cancelLabel;
    els.modalOk.className = 'btn ' + (danger ? 'btn-danger' : 'btn-primary');
    els.modal.classList.remove('hidden');
    modalResolve = resolve;
  });
}
function closeModal(result) {
  els.modal.classList.add('hidden');
  const r = modalResolve;
  modalResolve = null;
  if (r) r(result);
}

/* ---------------------------- Sheet ---------------------------- */
function openSheet() { els.sheet.classList.remove('hidden'); }
function closeSheet() { els.sheet.classList.add('hidden'); }

/* ---------------------------- Views ---------------------------- */
function showView(name) {
  state.view = name;
  els.viewHome.classList.toggle('active', name === 'home');
  els.viewEditor.classList.toggle('active', name === 'editor');
}

/* ============================== HOME ============================== */
async function refreshDocuments() {
  try {
    const data = await api('/api/documents');
    state.documents = data.documents || [];
    renderDocuments();
  } catch (e) {
    toast(e.message, 'error');
  }
}

function renderDocuments() {
  const docs = state.documents;
  els.docsCount.textContent = docs.length ? `${docs.length} tài liệu` : '';
  els.docsEmpty.classList.toggle('hidden', docs.length > 0);
  els.docsGrid.innerHTML = '';
  for (const d of docs) {
    const card = document.createElement('article');
    card.className = 'doc-card';
    card.dataset.id = d.id;
    const thumbInner = d.thumbnail_url
      ? `<img src="${escapeHtml(d.thumbnail_url)}" alt="" loading="lazy">`
      : `<span class="placeholder">${ICON_DOC}</span>`;
    card.innerHTML = `
      <button class="doc-thumb" type="button" data-action="open" aria-label="Mở ${escapeHtml(d.title)}">
        ${thumbInner}
        <span class="badge">${d.page_count} trang</span>
      </button>
      <div class="doc-info">
        <div class="doc-info-text">
          <button class="doc-name" type="button" data-action="open" title="${escapeHtml(d.title)}">${escapeHtml(d.title)}</button>
          <div class="doc-meta">Cập nhật ${escapeHtml(timeAgo(d.updated_at))}</div>
        </div>
        <div class="doc-actions">
          <button class="icon-btn" type="button" data-action="export" title="Xuất PDF" aria-label="Xuất PDF">${ICON_DOWNLOAD}</button>
          <button class="icon-btn danger" type="button" data-action="delete" title="Xóa tài liệu" aria-label="Xóa tài liệu">${ICON_TRASH}</button>
        </div>
      </div>`;
    els.docsGrid.appendChild(card);
  }
}

async function onNewScan() {
  if (els.btnNewScan.disabled) return;
  els.btnNewScan.disabled = true;
  try {
    const doc = await api('/api/documents', { method: 'POST', json: {} });
    await openEditor(doc.id);
    if (state.view === 'editor' && state.doc && state.doc.pages.length === 0) openSheet();
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    els.btnNewScan.disabled = false;
  }
}

async function onDocsGridClick(e) {
  const btn = e.target.closest('[data-action]');
  if (!btn) return;
  const card = btn.closest('.doc-card');
  if (!card) return;
  const id = card.dataset.id;
  const doc = state.documents.find((d) => d.id === id);
  if (!doc) return;
  const action = btn.dataset.action;
  if (action === 'open') {
    openEditor(id);
  } else if (action === 'export') {
    exportPdf(id, doc.title);
  } else if (action === 'delete') {
    const ok = await confirmDialog({
      title: 'Xóa tài liệu?',
      message: `Tài liệu “${doc.title}” cùng toàn bộ ${doc.page_count} trang sẽ bị xóa vĩnh viễn.`,
      okLabel: 'Xóa tài liệu',
    });
    if (!ok) return;
    try {
      await api(`/api/documents/${encodeURIComponent(id)}`, { method: 'DELETE' });
      toast('Đã xóa tài liệu', 'success');
      await refreshDocuments();
    } catch (err) {
      toast(err.message, 'error');
    }
  }
}

/* ============================== EDITOR ============================== */
function activePage() {
  if (!state.doc) return null;
  return state.doc.pages.find((p) => p.id === state.activePageId) || null;
}

function replacePage(updated) {
  if (!state.doc) return;
  const i = state.doc.pages.findIndex((p) => p.id === updated.id);
  if (i >= 0) state.doc.pages[i] = updated;
  else state.doc.pages.push(updated);
  state.doc.pages.sort((a, b) => a.position - b.position);
}

async function openEditor(docId) {
  showView('editor');
  showBusy('Đang mở tài liệu…');
  try {
    const doc = await api(`/api/documents/${encodeURIComponent(docId)}`);
    state.doc = doc;
    state.activePageId = doc.pages[0] ? doc.pages[0].id : null;
    state.mode = 'view';
    state.editCorners = null;
    state.editFilter = null;
    state.drag = null;
    stageState.key = null;
    stageState.img = null;
    stageState.geom = null;
    renderAll();
    await renderStage();
  } catch (e) {
    toast(e.message, 'error');
    state.doc = null;
    showView('home');
    await refreshDocuments();
  } finally {
    hideBusy();
  }
}

async function goHome() {
  if (document.activeElement && typeof document.activeElement.blur === 'function') document.activeElement.blur();
  await saveTitle();
  state.doc = null;
  state.activePageId = null;
  state.mode = 'view';
  state.editCorners = null;
  state.editFilter = null;
  state.drag = null;
  stageState.key = null;
  stageState.img = null;
  stageState.geom = null;
  showView('home');
  await refreshDocuments();
}

async function saveTitle() {
  if (!state.doc) return;
  const value = els.docTitle.value.trim();
  if (!value) {
    els.docTitle.value = state.doc.title;
    toast('Tên tài liệu không được để trống', 'error');
    return;
  }
  if (value === state.doc.title) return;
  const docId = state.doc.id;
  try {
    const updated = await api(`/api/documents/${encodeURIComponent(docId)}`, { method: 'PATCH', json: { title: value } });
    if (state.doc && state.doc.id === docId) {
      state.doc.title = updated.title;
      if (document.activeElement !== els.docTitle) els.docTitle.value = updated.title;
    }
  } catch (e) {
    els.docTitle.value = state.doc.title;
    toast(e.message, 'error');
  }
}

function renderAll() {
  els.docTitle.value = state.doc ? state.doc.title : '';
  renderFilters();
  renderToolbar();
  renderPages();
  updateEmptyState();
}

function updateEmptyState() {
  const empty = state.view === 'editor' && state.doc && state.doc.pages.length === 0;
  els.stageEmpty.classList.toggle('hidden', !empty);
}

function renderFilters() {
  const page = activePage();
  const selected = state.mode === 'edit'
    ? (state.editFilter || (page ? page.filter : null))
    : (page ? page.filter : null);
  els.filters.innerHTML = '';
  for (const f of FILTERS) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'chip' + (f.id === selected ? ' active' : '');
    b.textContent = f.label;
    b.disabled = !page;
    b.dataset.filter = f.id;
    b.addEventListener('click', () => onFilterClick(f.id));
    els.filters.appendChild(b);
  }
}

function renderToolbar() {
  const page = activePage();
  const pages = state.doc ? state.doc.pages : [];
  const idx = page ? pages.findIndex((p) => p.id === page.id) : -1;
  const edit = state.mode === 'edit' && !!page;
  const has = !!page && !edit;

  els.viewToolbar.classList.toggle('hidden', edit);
  els.editBar.classList.toggle('hidden', !edit);
  els.workspace.classList.toggle('editing', edit);

  els.btnEditCorners.disabled = !has;
  els.btnRotateLeft.disabled = !has;
  els.btnRotateRight.disabled = !has;
  els.btnDeletePage.disabled = !has;
  els.btnMoveLeft.disabled = !has || idx <= 0;
  els.btnMoveRight.disabled = !has || idx >= pages.length - 1;
  els.btnExport.disabled = pages.length === 0;
}

function renderPages() {
  const pages = state.doc ? state.doc.pages : [];
  els.pagesStrip.innerHTML = '';
  pages.forEach((p, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'thumb' + (p.id === state.activePageId ? ' active' : '');
    b.dataset.pageId = p.id;
    b.title = `Trang ${i + 1}`;
    b.innerHTML = `<img src="${escapeHtml(p.processed_url)}" alt="Trang ${i + 1}" loading="lazy"><span class="num">${i + 1}</span>`;
    b.addEventListener('click', () => selectPage(p.id));
    els.pagesStrip.appendChild(b);
  });
  const add = document.createElement('button');
  add.type = 'button';
  add.className = 'thumb add';
  add.innerHTML = '<span class="plus">＋</span><span>Thêm trang</span>';
  add.addEventListener('click', openSheet);
  els.pagesStrip.appendChild(add);
  const activeEl = els.pagesStrip.querySelector('.thumb.active');
  if (activeEl) activeEl.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
}

async function selectPage(id) {
  if (!state.doc || id === state.activePageId || state.busyDepth > 0) return;
  state.activePageId = id;
  state.mode = 'view';
  state.editCorners = null;
  state.editFilter = null;
  state.drag = null;
  renderFilters();
  renderToolbar();
  renderPages();
  updateEmptyState();
  await renderStage();
}

/* ---------------------------- Filters / edit / rotate / move / delete ---------------------------- */
async function onFilterClick(filterId) {
  const page = activePage();
  if (!page || state.busyDepth > 0) return;
  if (state.mode === 'edit') {
    state.editFilter = filterId;
    renderFilters();
    return;
  }
  if (page.filter === filterId) return;
  await commitProcess({ filter: filterId });
}

async function commitProcess({ corners = null, filter = null }) {
  const page = activePage();
  if (!page) return;
  const wasEdit = state.mode === 'edit';
  showBusy(wasEdit ? 'Đang làm phẳng trang…' : 'Đang áp dụng bộ lọc…');
  try {
    const body = {};
    if (corners) body.corners = corners;
    if (filter) body.filter = filter;
    const updated = await api(`/api/pages/${encodeURIComponent(page.id)}/process`, { method: 'POST', json: body });
    replacePage(updated);
    state.mode = 'view';
    state.editCorners = null;
    state.editFilter = null;
    state.drag = null;
    renderFilters();
    renderToolbar();
    renderPages();
    updateEmptyState();
    await renderStage();
  } catch (e) {
    toast(e.message, 'error', 4200);
  } finally {
    hideBusy();
  }
}

function enterEditMode() {
  const page = activePage();
  if (!page || state.busyDepth > 0) return;
  state.mode = 'edit';
  state.editCorners = cloneCorners(page.corners);
  state.editFilter = null;
  state.drag = null;
  renderFilters();
  renderToolbar();
  updateEmptyState();
  renderStage();
}

function cancelEditMode() {
  if (state.mode !== 'edit') return;
  state.mode = 'view';
  state.editCorners = null;
  state.editFilter = null;
  state.drag = null;
  renderFilters();
  renderToolbar();
  updateEmptyState();
  renderStage();
}

function validateCorners(pts, w, h) {
  for (let i = 0; i < 4; i++) {
    const a = pts[i];
    const b = pts[(i + 1) % 4];
    const c = pts[(i + 2) % 4];
    const cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]);
    if (cross <= 0.5) return 'Các góc đang bị cắt nhau hoặc thẳng hàng. Hãy kéo lại cho đúng hình tài liệu.';
  }
  let area2 = 0;
  for (let i = 0; i < 4; i++) {
    const p = pts[i];
    const q = pts[(i + 1) % 4];
    area2 += p[0] * q[1] - q[0] * p[1];
  }
  if (Math.abs(area2) / 2 < 0.02 * w * h) return 'Vùng chọn quá nhỏ. Hãy kéo các góc rộng ra.';
  return null;
}

async function applyEdit() {
  const page = activePage();
  if (!page || state.mode !== 'edit' || !state.editCorners || state.busyDepth > 0) return;
  const corners = state.editCorners.map((c) => [c[0], c[1]]);
  const problem = validateCorners(corners, page.width, page.height);
  if (problem) {
    toast(problem, 'error');
    return;
  }
  await commitProcess({ corners, filter: state.editFilter || page.filter });
}

async function rotateActive(direction) {
  const page = activePage();
  if (!page || state.mode === 'edit' || state.busyDepth > 0) return;
  showBusy('Đang xoay trang…');
  try {
    const updated = await api(`/api/pages/${encodeURIComponent(page.id)}/rotate`, { method: 'POST', json: { direction } });
    replacePage(updated);
    renderToolbar();
    renderPages();
    await renderStage();
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    hideBusy();
  }
}

async function moveActive(direction) {
  const page = activePage();
  if (!page || state.mode === 'edit' || state.busyDepth > 0) return;
  try {
    const data = await api(`/api/pages/${encodeURIComponent(page.id)}/move`, { method: 'POST', json: { direction } });
    if (state.doc && Array.isArray(data.pages)) state.doc.pages = data.pages;
    renderToolbar();
    renderPages();
  } catch (e) {
    toast(e.message, 'error');
  }
}

async function deleteActivePage() {
  const page = activePage();
  if (!page || state.mode === 'edit' || state.busyDepth > 0) return;
  const idx = state.doc.pages.findIndex((p) => p.id === page.id);
  const ok = await confirmDialog({
    title: 'Xóa trang?',
    message: `Trang ${idx + 1} sẽ bị xóa khỏi tài liệu.`,
    okLabel: 'Xóa trang',
  });
  if (!ok) return;
  showBusy('Đang xóa trang…');
  try {
    await api(`/api/pages/${encodeURIComponent(page.id)}`, { method: 'DELETE' });
    const pages = state.doc.pages;
    pages.splice(idx, 1);
    pages.forEach((p, i) => { p.position = i; });
    state.activePageId = pages.length ? pages[Math.min(idx, pages.length - 1)].id : null;
    state.mode = 'view';
    state.editCorners = null;
    state.editFilter = null;
    renderAll();
    await renderStage();
    toast('Đã xóa trang', 'success');
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    hideBusy();
  }
}

/* ---------------------------- Upload ảnh ---------------------------- */
async function handleFiles(fileList) {
  closeSheet();
  const files = Array.from(fileList || []).filter(Boolean);
  if (!files.length || !state.doc) return;
  const docId = state.doc.id;
  const added = [];
  const errors = [];
  for (let i = 0; i < files.length; i++) {
    showBusy(files.length > 1 ? `Đang xử lý ảnh ${i + 1}/${files.length}…` : 'Đang phát hiện góc & làm sạch ảnh…');
    try {
      const fd = new FormData();
      fd.append('file', files[i], files[i].name || 'image.jpg');
      const page = await api(`/api/documents/${encodeURIComponent(docId)}/pages`, { method: 'POST', body: fd });
      if (state.doc && state.doc.id === docId) {
        state.doc.pages.push(page);
        added.push(page);
      }
    } catch (e) {
      errors.push(`${files[i].name || 'ảnh'}: ${e.message}`);
    } finally {
      hideBusy();
    }
  }
  if (!state.doc || state.doc.id !== docId) return;
  if (added.length) {
    state.doc.pages.sort((a, b) => a.position - b.position);
    const last = added[added.length - 1];
    state.activePageId = last.id;
    if (added.length === 1) {
      state.mode = 'edit';
      state.editCorners = cloneCorners(last.corners);
      state.editFilter = null;
    } else {
      state.mode = 'view';
      state.editCorners = null;
      state.editFilter = null;
    }
    renderAll();
    await renderStage();
    if (added.length === 1) toast('Đã thêm trang. Kéo 4 góc nếu cần rồi bấm Áp dụng.', 'info', 4200);
    else toast(`Đã thêm ${added.length} trang`, 'success');
  }
  if (errors.length) toast(errors[0], 'error', 5200);
}

/* ---------------------------- Xuất PDF ---------------------------- */
async function exportPdf(docId, title) {
  const inEditor = state.view === 'editor';
  if (inEditor) showBusy('Đang tạo PDF…');
  else toast('Đang tạo PDF…', 'info', 1800);
  try {
    const res = await fetch(`/api/documents/${encodeURIComponent(docId)}/export.pdf`);
    if (!res.ok) {
      let msg = `Không xuất được PDF (${res.status})`;
      try {
        const d = await res.json();
        if (d && typeof d.detail === 'string') msg = d.detail;
      } catch (e) { /* ignore */ }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    const safe = String(title || 'tai-lieu').replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim() || 'tai-lieu';
    a.download = `${safe}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
    toast('Đã xuất PDF', 'success');
  } catch (e) {
    toast(e.message, 'error');
  } finally {
    if (inEditor) hideBusy();
  }
}

/* ============================== CANVAS ============================== */
const imageCache = new Map();
function getImage(url) {
  let entry = imageCache.get(url);
  if (!entry) {
    entry = new Promise((resolve, reject) => {
      const img = new Image();
      img.decoding = 'async';
      img.onload = () => resolve(img);
      img.onerror = () => { imageCache.delete(url); reject(new Error('Không tải được ảnh')); };
      img.src = url;
    });
    imageCache.set(url, entry);
    if (imageCache.size > 48) imageCache.delete(imageCache.keys().next().value);
  }
  return entry;
}

async function renderStage() {
  const token = ++renderToken;
  const page = activePage();
  if (!page) {
    stageState.key = null;
    stageState.img = null;
    stageState.geom = null;
    layoutCanvas();
    drawStage();
    updateEmptyState();
    return;
  }
  const edit = state.mode === 'edit';
  const url = edit ? page.original_url : page.processed_url;
  const key = (edit ? 'orig:' : 'proc:') + url;
  let img;
  try {
    img = await getImage(url);
  } catch (e) {
    if (token === renderToken) toast('Không tải được ảnh trang', 'error');
    return;
  }
  if (token !== renderToken) return; // đã có yêu cầu mới hơn
  stageState.key = key;
  stageState.img = img;
  layoutCanvas();
  drawStage();
}

function layoutCanvas() {
  if (state.view !== 'editor') return null;
  const rect = els.workspace.getBoundingClientRect();
  const cw = Math.max(1, Math.floor(rect.width));
  const ch = Math.max(1, Math.floor(rect.height));
  const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
  const pw = Math.round(cw * dpr);
  const ph = Math.round(ch * dpr);
  if (els.canvas.width !== pw || els.canvas.height !== ph) {
    els.canvas.width = pw;
    els.canvas.height = ph;
  }
  els.canvas.style.width = cw + 'px';
  els.canvas.style.height = ch + 'px';
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  const img = stageState.img;
  let geom = null;
  if (img) {
    const pad = cw < 540 ? 12 : 22;
    const availW = Math.max(10, cw - pad * 2);
    const availH = Math.max(10, ch - pad * 2);
    const scale = Math.min(availW / img.naturalWidth, availH / img.naturalHeight);
    const w = img.naturalWidth * scale;
    const h = img.naturalHeight * scale;
    geom = { cw, ch, dpr, scale, ox: (cw - w) / 2, oy: (ch - h) / 2, w, h };
  }
  stageState.geom = geom;
  return geom;
}

function drawStage() {
  const geom = stageState.geom;
  if (!geom) {
    if (state.view === 'editor') {
      const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, els.canvas.width, els.canvas.height);
    }
    return;
  }
  const img = stageState.img;
  ctx.setTransform(geom.dpr, 0, 0, geom.dpr, 0, 0);
  ctx.clearRect(0, 0, geom.cw, geom.ch);
  if (!img) return;

  // bóng đổ + nền giấy trắng
  ctx.save();
  ctx.shadowColor = 'rgba(0, 0, 0, 0.5)';
  ctx.shadowBlur = 28;
  ctx.shadowOffsetY = 10;
  ctx.fillStyle = '#ffffff';
  ctx.fillRect(geom.ox, geom.oy, geom.w, geom.h);
  ctx.restore();

  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, geom.ox, geom.oy, geom.w, geom.h);

  if (state.mode === 'edit' && state.editCorners) drawEditOverlay(geom, img);
}

function toDisplay(geom, ix, iy) {
  return [geom.ox + ix * geom.scale, geom.oy + iy * geom.scale];
}
function toImage(geom, dx, dy) {
  return [(dx - geom.ox) / geom.scale, (dy - geom.oy) / geom.scale];
}
function pointInPolygon(x, y, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i][0], yi = poly[i][1];
    const xj = poly[j][0], yj = poly[j][1];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
function lerp2(a, b, t) {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

function drawEditOverlay(geom, img) {
  const pts = state.editCorners.map((c) => toDisplay(geom, c[0], c[1]));

  // làm tối vùng ngoài tứ giác
  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, geom.cw, geom.ch);
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < 4; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.closePath();
  ctx.fillStyle = 'rgba(7, 11, 26, 0.62)';
  ctx.fill('evenodd');
  ctx.restore();

  // đường viền đa giác + lưới chia 3
  ctx.save();
  ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < 4; i++) ctx.lineTo(pts[i][0], pts[i][1]);
  ctx.closePath();
  ctx.strokeStyle = 'rgba(7, 11, 26, 0.55)';
  ctx.lineWidth = 5;
  ctx.stroke();
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 2.4;
  ctx.stroke();

  ctx.setLineDash([5, 6]);
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.42)';
  ctx.lineWidth = 1;
  for (const t of [1 / 3, 2 / 3]) {
    const a = lerp2(pts[0], pts[1], t), b = lerp2(pts[3], pts[2], t);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
    const c = lerp2(pts[0], pts[3], t), d = lerp2(pts[1], pts[2], t);
    ctx.beginPath(); ctx.moveTo(c[0], c[1]); ctx.lineTo(d[0], d[1]); ctx.stroke();
  }
  ctx.restore();

  // 4 nút kéo
  pts.forEach((p, i) => {
    const active = state.drag && state.drag.type === 'corner' && state.drag.index === i;
    const r = active ? 12 : 9.5;
    ctx.save();
    ctx.beginPath();
    ctx.arc(p[0], p[1], r + 6, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(56, 189, 248, 0.28)';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(p[0], p[1], r, 0, Math.PI * 2);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = '#0ea5e9';
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(p[0], p[1], 2.8, 0, Math.PI * 2);
    ctx.fillStyle = '#0ea5e9';
    ctx.fill();
    ctx.restore();
  });

  // kính lúp khi kéo góc
  if (state.drag && state.drag.type === 'corner') drawLoupe(geom, img, pts[state.drag.index]);
}

function drawLoupe(geom, img, p) {
  const R = Math.min(64, Math.max(46, Math.min(geom.cw, geom.ch) * 0.16));
  const zoom = 2.6;
  const margin = 10;
  // đặt kính lúp ở góc đối diện với ngón tay
  const lx = p[0] < geom.cw / 2 ? geom.cw - R - margin : R + margin;
  const ly = p[1] < geom.ch / 2 ? geom.ch - R - margin : R + margin;

  ctx.save();
  ctx.beginPath();
  ctx.arc(lx, ly, R, 0, Math.PI * 2);
  ctx.closePath();
  ctx.fillStyle = '#0b1220';
  ctx.fill();
  ctx.clip();
  ctx.imageSmoothingEnabled = false;
  ctx.translate(lx, ly);
  ctx.scale(zoom, zoom);
  ctx.translate(-p[0], -p[1]);
  ctx.drawImage(img, geom.ox, geom.oy, geom.w, geom.h);
  ctx.restore();

  ctx.save();
  ctx.translate(lx, ly);
  ctx.beginPath();
  ctx.arc(0, 0, R + 2.5, 0, Math.PI * 2);
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = 'rgba(14, 165, 233, 0.95)';
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(0, 0, R, 0, Math.PI * 2);
  ctx.lineWidth = 3;
  ctx.strokeStyle = '#ffffff';
  ctx.stroke();
  ctx.strokeStyle = 'rgba(56, 189, 248, 0.95)';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(-15, 0); ctx.lineTo(15, 0);
  ctx.moveTo(0, -15); ctx.lineTo(0, 15);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(0, 0, 2.6, 0, Math.PI * 2);
  ctx.fillStyle = '#38bdf8';
  ctx.fill();
  ctx.restore();
}

/* ---------------------------- Pointer events (kéo góc) ---------------------------- */
function canvasPoint(e) {
  const r = els.canvas.getBoundingClientRect();
  return { x: e.clientX - r.left, y: e.clientY - r.top };
}

function onPointerDown(e) {
  if (state.mode !== 'edit' || !state.editCorners || state.busyDepth > 0) return;
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  const geom = stageState.geom;
  if (!geom) return;
  const page = activePage();
  if (!page) return;
  const pt = canvasPoint(e);
  const ptsD = state.editCorners.map((c) => toDisplay(geom, c[0], c[1]));
  const hitR = e.pointerType === 'mouse' ? 20 : 30;
  let best = -1;
  let bestD = Infinity;
  ptsD.forEach((p, i) => {
    const d = Math.hypot(p[0] - pt.x, p[1] - pt.y);
    if (d < bestD) { bestD = d; best = i; }
  });
  if (best >= 0 && bestD <= hitR) {
    state.drag = { type: 'corner', index: best, pointerId: e.pointerId };
  } else if (pointInPolygon(pt.x, pt.y, ptsD)) {
    state.drag = {
      type: 'move',
      pointerId: e.pointerId,
      startX: pt.x,
      startY: pt.y,
      startCorners: cloneCorners(state.editCorners),
      imgW: page.width,
      imgH: page.height,
    };
  } else {
    return;
  }
  e.preventDefault();
  try { els.canvas.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  drawStage();
}

function onPointerMove(e) {
  const drag = state.drag;
  if (!drag || e.pointerId !== drag.pointerId) return;
  const geom = stageState.geom;
  if (!geom) return;
  const page = activePage();
  if (!page) return;
  const pt = canvasPoint(e);
  if (drag.type === 'corner') {
    let [ix, iy] = toImage(geom, pt.x, pt.y);
    ix = clamp(ix, 0, page.width - 1);
    iy = clamp(iy, 0, page.height - 1);
    state.editCorners[drag.index] = [ix, iy];
  } else if (drag.type === 'move') {
    const xs = drag.startCorners.map((c) => c[0]);
    const ys = drag.startCorners.map((c) => c[1]);
    let dx = (pt.x - drag.startX) / geom.scale;
    let dy = (pt.y - drag.startY) / geom.scale;
    dx = clamp(dx, -Math.min(...xs), (drag.imgW - 1) - Math.max(...xs));
    dy = clamp(dy, -Math.min(...ys), (drag.imgH - 1) - Math.max(...ys));
    state.editCorners = drag.startCorners.map((c) => [c[0] + dx, c[1] + dy]);
  }
  e.preventDefault();
  drawStage();
}

function onPointerUp(e) {
  if (!state.drag || e.pointerId !== state.drag.pointerId) return;
  state.drag = null;
  try { els.canvas.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  drawStage();
}

/* ============================== EVENTS & INIT ============================== */
function bindEvents() {
  els.btnNewScan.addEventListener('click', onNewScan);
  els.docsGrid.addEventListener('click', onDocsGridClick);

  els.btnBack.addEventListener('click', goHome);
  els.docTitle.addEventListener('change', saveTitle);
  els.docTitle.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') els.docTitle.blur();
    else if (e.key === 'Escape') {
      if (state.doc) els.docTitle.value = state.doc.title;
      els.docTitle.blur();
    }
  });
  els.btnExport.addEventListener('click', async () => {
    if (!state.doc || state.busyDepth > 0) return;
    await saveTitle();
    await exportPdf(state.doc.id, state.doc.title);
  });

  els.btnEditCorners.addEventListener('click', enterEditMode);
  els.btnEditCancel.addEventListener('click', cancelEditMode);
  els.btnEditApply.addEventListener('click', applyEdit);
  els.btnRotateLeft.addEventListener('click', () => rotateActive('ccw'));
  els.btnRotateRight.addEventListener('click', () => rotateActive('cw'));
  els.btnMoveLeft.addEventListener('click', () => moveActive('left'));
  els.btnMoveRight.addEventListener('click', () => moveActive('right'));
  els.btnDeletePage.addEventListener('click', deleteActivePage);
  els.btnEmptyAdd.addEventListener('click', openSheet);

  // Canvas: kéo góc / di chuyển cả tứ giác
  els.canvas.addEventListener('pointerdown', onPointerDown);
  els.canvas.addEventListener('pointermove', onPointerMove);
  els.canvas.addEventListener('pointerup', onPointerUp);
  els.canvas.addEventListener('pointercancel', onPointerUp);

  // Sheet chọn nguồn ảnh
  els.optCamera.addEventListener('click', () => { closeSheet(); els.inputCamera.click(); });
  els.optGallery.addEventListener('click', () => { closeSheet(); els.inputGallery.click(); });
  els.optCancel.addEventListener('click', closeSheet);
  els.sheet.addEventListener('click', (e) => { if (e.target === els.sheet) closeSheet(); });

  // Input file
  els.inputCamera.addEventListener('change', async () => {
    const files = Array.from(els.inputCamera.files || []);
    els.inputCamera.value = '';
    await handleFiles(files);
  });
  els.inputGallery.addEventListener('change', async () => {
    const files = Array.from(els.inputGallery.files || []);
    els.inputGallery.value = '';
    await handleFiles(files);
  });

  // Modal
  els.modalOk.addEventListener('click', () => closeModal(true));
  els.modalCancel.addEventListener('click', () => closeModal(false));
  els.modal.addEventListener('click', (e) => { if (e.target === els.modal) closeModal(false); });

  // Phím tắt
  window.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (!els.sheet.classList.contains('hidden')) { closeSheet(); return; }
    if (!els.modal.classList.contains('hidden')) { closeModal(false); return; }
    if (state.view === 'editor' && state.mode === 'edit' && state.busyDepth === 0) cancelEditMode();
  });

  // Vẽ lại khi kích thước vùng làm việc thay đổi (xoay màn hình, resize cửa sổ)
  const ro = new ResizeObserver(() => {
    if (state.view !== 'editor') return;
    layoutCanvas();
    drawStage();
  });
  ro.observe(els.workspace);
}

async function init() {
  bindEvents();
  await refreshDocuments();
}

init();
