/* ===================== ViScan — frontend (vanilla JS) ===================== */
'use strict';

/* Bộ lọc: id phải khớp backend (app/cv/enhance.py). `css` chỉ dùng để vẽ ảnh thu nhỏ xem trước. */
const FILTERS = [
  { id: 'original', label: 'Gốc', css: 'none' },
  { id: 'magic_color', label: 'Magic Color', css: 'contrast(1.22) saturate(1.22) brightness(1.06)' },
  { id: 'enhance', label: 'Tăng cường', css: 'contrast(1.1) brightness(1.04) saturate(1.06)' },
  { id: 'lighten', label: 'Làm sáng', css: 'brightness(1.26) contrast(1.04) saturate(1.05)' },
  { id: 'print', label: 'In sắc nét', css: 'contrast(1.5) saturate(1.35) brightness(1.06)' },
  { id: 'grayscale', label: 'Xám', css: 'grayscale(1) contrast(1.15) brightness(1.06)' },
  { id: 'bw', label: 'Đen trắng', css: 'grayscale(1) contrast(2.4) brightness(1.18)' },
];

const ICON_DOC = `<svg viewBox="0 0 24 24" width="46" height="46" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>`;
const ICON_DOWNLOAD = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>`;
const ICON_TRASH = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12"/></svg>`;

/* ---------------------------- DOM refs ---------------------------- */
const $ = (id) => document.getElementById(id);
const els = {
  viewHome: $('view-home'),
  viewEditor: $('view-editor'),
  viewCamera: $('view-camera'),
  // home
  btnNewScan: $('btn-new-scan'),
  btnNewScanMobile: $('btn-new-scan-mobile'),
  docsEmptyScan: $('docs-empty-scan'),
  docsEmptyTitle: $('docs-empty-title'),
  docsEmptyText: $('docs-empty-text'),
  qaGallery: $('qa-gallery'),
  qaIdcard: $('qa-idcard'),
  searchInput: $('search-input'),
  searchClear: $('search-clear'),
  sortSelect: $('sort-select'),
  docsGrid: $('docs-grid'),
  docsEmpty: $('docs-empty'),
  docsCount: $('docs-count'),
  // camera
  camVideo: $('cam-video'),
  camClose: $('cam-close'),
  camTorch: $('cam-torch'),
  camCaptured: $('cam-captured'),
  camShutter: $('cam-shutter'),
  camGallery: $('cam-gallery'),
  camDone: $('cam-done'),
  camCount: $('cam-count'),
  camFallback: $('cam-fallback'),
  camFallbackText: $('cam-fallback-text'),
  camFallbackNative: $('cam-fallback-native'),
  camFallbackGallery: $('cam-fallback-gallery'),
  // editor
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
  btnEditCorners: $('btn-edit-corners'),
  btnRotateLeft: $('btn-rotate-left'),
  btnRotateRight: $('btn-rotate-right'),
  btnMoveLeft: $('btn-move-left'),
  btnMoveRight: $('btn-move-right'),
  btnOcr: $('btn-ocr'),
  btnDeletePage: $('btn-delete-page'),
  filters: $('filters'),
  btnApplyAll: $('btn-apply-all'),
  pagesStrip: $('pages-strip'),
  // inputs
  inputCamera: $('input-camera'),
  inputGallery: $('input-gallery'),
  idFrontInput: $('id-front-input'),
  idBackInput: $('id-back-input'),
  // add-page sheet
  sheet: $('sheet'),
  optCamera: $('opt-camera'),
  optGallery: $('opt-gallery'),
  optIdcard: $('opt-idcard'),
  optCancel: $('opt-cancel'),
  // id card sheet
  idcardSheet: $('idcard-sheet'),
  idSlotFront: $('id-slot-front'),
  idSlotBack: $('id-slot-back'),
  idFrontPreview: $('id-front-preview'),
  idBackPreview: $('id-back-preview'),
  idcardSubmit: $('idcard-submit'),
  idcardCancel: $('idcard-cancel'),
  // export sheet
  exportSheet: $('export-sheet'),
  exportTitle: $('export-title'),
  exportSubtitle: $('export-subtitle'),
  exportPassword: $('export-password'),
  exportWatermark: $('export-watermark'),
  exportSearchable: $('export-searchable'),
  exportPdfBtn: $('export-pdf-btn'),
  exportZipBtn: $('export-zip-btn'),
  exportLongBtn: $('export-long-btn'),
  exportCancel: $('export-cancel'),
  // ocr sheet
  ocrSheet: $('ocr-sheet'),
  ocrTitle: $('ocr-title'),
  ocrStatus: $('ocr-status'),
  ocrText: $('ocr-text'),
  ocrCopy: $('ocr-copy'),
  ocrRecognize: $('ocr-recognize'),
  ocrRecognizeAll: $('ocr-recognize-all'),
  ocrClose: $('ocr-close'),
  // modal & toast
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
  scanTarget: 'new', // 'new' | 'current' — camera / thư viện ảnh thêm vào đâu
};

const stageState = { key: null, img: null, geom: null };
let renderToken = 0;

const camState = { stream: null, torchOn: false, torchSupported: false, shots: [], busy: false, startToken: 0, watchdog: null };
const idState = { target: 'new', front: null, back: null, frontUrl: null, backUrl: null };
const exportState = { docId: null, title: '', quality: 'high', running: false };
const ocrState = { pageId: null, text: '', status: null, busy: false };
const reorder = { cand: null, drag: null, timer: null };
let suppressThumbClick = false;
let searchTimer = null;

/* ---------------------------- Utils ---------------------------- */
function clamp(v, lo, hi) { return Math.min(hi, Math.max(lo, v)); }

function cloneCorners(corners) {
  return corners.map((c) => [Number(c[0]), Number(c[1])]);
}

function escapeHtml(str) {
  return String(str ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
}

function safeFileName(title) {
  return String(title || 'tai-lieu').replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'tai-lieu';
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

/* ---------------------------- Sheets ---------------------------- */
function openSheet() { els.sheet.classList.remove('hidden'); }
function closeSheet() { els.sheet.classList.add('hidden'); }
function closeExportSheet() { els.exportSheet.classList.add('hidden'); }
function closeOcrSheet() { els.ocrSheet.classList.add('hidden'); ocrState.pageId = null; }
function closeIdSheet() { els.idcardSheet.classList.add('hidden'); }

/* ---------------------------- Views ---------------------------- */
function showView(name) {
  if (name !== 'camera') stopCamera();
  state.view = name;
  els.viewHome.classList.toggle('active', name === 'home');
  els.viewEditor.classList.toggle('active', name === 'editor');
  els.viewCamera.classList.toggle('active', name === 'camera');
  document.body.classList.toggle('in-camera', name === 'camera');
}

/* ============================== HOME ============================== */
async function refreshDocuments() {
  try {
    const params = new URLSearchParams();
    const q = (els.searchInput.value || '').trim();
    if (q) params.set('q', q);
    params.set('sort', els.sortSelect.value || 'updated');
    const data = await api(`/api/documents?${params.toString()}`);
    state.documents = data.documents || [];
    renderDocuments();
  } catch (e) {
    toast(e.message, 'error');
  }
}

function renderDocuments() {
  const docs = state.documents;
  const q = (els.searchInput.value || '').trim();
  els.docsCount.textContent = docs.length ? `${docs.length} ${q ? 'kết quả' : 'tài liệu'}` : '';
  els.docsEmpty.classList.toggle('hidden', docs.length > 0);
  els.docsEmptyTitle.textContent = q ? `Không tìm thấy “${q}”` : 'Chưa có tài liệu nào';
  els.docsEmptyText.innerHTML = q
    ? 'Thử từ khoá khác, hoặc dùng <strong>Nhận dạng chữ (OCR)</strong> cho tài liệu để tìm được theo nội dung bên trong trang.'
    : 'Bấm <strong>Chụp tài liệu</strong> để quét trang đầu tiên, hoặc <strong>Nhập ảnh</strong> có sẵn trong máy.';
  els.docsEmptyScan.classList.toggle('hidden', !!q);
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
        ${d.has_text ? '<span class="badge badge-ocr">OCR</span>' : ''}
      </button>
      <div class="doc-info">
        <div class="doc-info-text">
          <button class="doc-name" type="button" data-action="open" title="${escapeHtml(d.title)}">${escapeHtml(d.title)}</button>
          <div class="doc-meta">${escapeHtml(timeAgo(d.updated_at))}</div>
        </div>
        <div class="doc-actions">
          <button class="icon-btn" type="button" data-action="export" title="Xuất tài liệu" aria-label="Xuất tài liệu">${ICON_DOWNLOAD}</button>
          <button class="icon-btn danger" type="button" data-action="delete" title="Xóa tài liệu" aria-label="Xóa tài liệu">${ICON_TRASH}</button>
        </div>
      </div>`;
    els.docsGrid.appendChild(card);
  }
}

function onSearchInput() {
  els.searchClear.classList.toggle('hidden', !els.searchInput.value);
  clearTimeout(searchTimer);
  searchTimer = setTimeout(refreshDocuments, 280);
}

function clearSearch() {
  els.searchInput.value = '';
  els.searchClear.classList.add('hidden');
  clearTimeout(searchTimer);
  refreshDocuments();
}

function onNewScan() {
  if (state.busyDepth > 0) return;
  openScanner('new');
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
    openExportSheet(id, doc.title);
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

/* ============================== CAMERA SCANNER ============================== */
async function openScanner(target) {
  state.scanTarget = target;
  closeSheet();
  camState.shots.forEach((s) => URL.revokeObjectURL(s.url));
  camState.shots = [];
  renderCaptured();
  els.camFallback.classList.add('hidden');
  showView('camera');
  await startCamera();
}

function showCameraFallback(message) {
  els.camFallbackText.textContent = message;
  els.camFallback.classList.remove('hidden');
  stopCamera();
}

function cameraErrorMessage(err) {
  const name = err && err.name;
  if (name === 'NotAllowedError' || name === 'SecurityError') {
    return 'Bạn chưa cho phép dùng camera. Hãy bật quyền camera cho trang này rồi thử lại, hoặc chụp bằng ứng dụng camera của máy.';
  }
  if (name === 'TimeoutError') {
    return 'Camera không phản hồi. Hãy kiểm tra quyền camera của trình duyệt rồi thử lại, hoặc chụp bằng ứng dụng camera của máy.';
  }
  return 'Không tìm thấy camera khả dụng. Bạn có thể chụp bằng ứng dụng camera của máy hoặc chọn ảnh có sẵn.';
}

async function startCamera() {
  camState.torchOn = false;
  camState.torchSupported = false;
  els.camTorch.classList.add('hidden');
  els.camTorch.classList.remove('on');
  if (camState.watchdog) { clearTimeout(camState.watchdog); camState.watchdog = null; }
  const token = ++camState.startToken;
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showCameraFallback('Trình duyệt hoặc địa chỉ này không cho phép mở camera trực tiếp (cần HTTPS hoặc localhost). Bạn vẫn có thể chụp bằng ứng dụng camera của máy hoặc chọn ảnh có sẵn.');
    return;
  }
  let stream = null;
  try {
    // Một số trình duyệt "treo" lời gọi getUserMedia (không báo lỗi, không mở camera) → chờ tối đa 12 giây.
    stream = await Promise.race([
      navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } },
        audio: false,
      }),
      new Promise((_, reject) => {
        setTimeout(() => {
          const err = new Error('Camera timeout');
          err.name = 'TimeoutError';
          reject(err);
        }, 12000);
      }),
    ]);
  } catch (err) {
    if (token !== camState.startToken) return;
    showCameraFallback(cameraErrorMessage(err));
    return;
  }
  if (token !== camState.startToken || state.view !== 'camera') {
    stream.getTracks().forEach((t) => { try { t.stop(); } catch (e) { /* ignore */ } });
    return;
  }
  camState.stream = stream;
  els.camVideo.srcObject = stream;
  try { await els.camVideo.play(); } catch (e) { /* một số trình duyệt cần người dùng chạm lần đầu */ }
  const track = stream.getVideoTracks()[0];
  let caps = null;
  try { caps = track && track.getCapabilities ? track.getCapabilities() : null; } catch (e) { caps = null; }
  if (caps && caps.torch) {
    camState.torchSupported = true;
    els.camTorch.classList.remove('hidden');
  }
  // Nếu có luồng camera nhưng không hiển thị được hình ảnh (trình duyệt chặn/không có thiết bị thật) → gợi ý cách khác.
  camState.watchdog = setTimeout(() => {
    camState.watchdog = null;
    if (state.view !== 'camera' || camState.stream !== stream) return;
    if (!els.camVideo.videoWidth) {
      showCameraFallback('Không hiển thị được hình ảnh từ camera trên trình duyệt này. Bạn vẫn có thể dùng camera của máy hoặc chọn ảnh có sẵn.');
    }
  }, 3500);
}

function stopCamera() {
  camState.startToken += 1;
  if (camState.watchdog) { clearTimeout(camState.watchdog); camState.watchdog = null; }
  if (camState.stream) {
    camState.stream.getTracks().forEach((t) => { try { t.stop(); } catch (e) { /* ignore */ } });
    camState.stream = null;
  }
  try { els.camVideo.pause(); } catch (e) { /* ignore */ }
  if (els.camVideo.srcObject) els.camVideo.srcObject = null;
  camState.torchOn = false;
  if (els.camTorch) els.camTorch.classList.remove('on');
}

function clearShots() {
  camState.shots.forEach((s) => URL.revokeObjectURL(s.url));
  camState.shots = [];
  renderCaptured();
}

function closeCamera() {
  stopCamera();
  clearShots();
  if (state.scanTarget === 'current' && state.doc) showView('editor');
  else showView('home');
}

function renderCaptured() {
  const shots = camState.shots;
  els.camCount.textContent = shots.length ? String(shots.length) : '';
  els.camCount.classList.toggle('hidden', !shots.length);
  els.camDone.disabled = shots.length === 0;
  els.camDone.textContent = shots.length ? `Xong (${shots.length})` : 'Xong';
  els.camCaptured.innerHTML = '';
  shots.forEach((shot, i) => {
    const item = document.createElement('div');
    item.className = 'cam-shot';
    item.innerHTML = `<img src="${shot.url}" alt="Trang ${i + 1}"><span class="cam-shot-num">${i + 1}</span><button type="button" class="cam-shot-del" aria-label="Xoá ảnh vừa chụp">×</button>`;
    item.querySelector('.cam-shot-del').addEventListener('click', () => {
      URL.revokeObjectURL(shot.url);
      camState.shots.splice(i, 1);
      renderCaptured();
    });
    els.camCaptured.appendChild(item);
  });
}

function captureFrame() {
  if (state.view !== 'camera' || camState.busy) return;
  const video = els.camVideo;
  const vw = video.videoWidth;
  const vh = video.videoHeight;
  if (!vw || !vh) {
    toast('Camera đang khởi động, thử lại sau 1 giây', 'info', 1800);
    return;
  }
  camState.busy = true;
  const maxSide = 2600;
  const scale = Math.min(1, maxSide / Math.max(vw, vh));
  const canvas = document.createElement('canvas');
  canvas.width = Math.round(vw * scale);
  canvas.height = Math.round(vh * scale);
  canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
  canvas.toBlob((blob) => {
    camState.busy = false;
    if (!blob) {
      toast('Không chụp được ảnh, thử lại', 'error');
      return;
    }
    camState.shots.push({ blob, url: URL.createObjectURL(blob) });
    renderCaptured();
    els.camShutter.classList.remove('flash');
    void els.camShutter.offsetWidth;
    els.camShutter.classList.add('flash');
    if (navigator.vibrate) { try { navigator.vibrate(12); } catch (e) { /* ignore */ } }
    els.camCaptured.scrollTo({ left: els.camCaptured.scrollWidth, behavior: 'smooth' });
  }, 'image/jpeg', 0.92);
}

async function finishCapture() {
  if (!camState.shots.length || camState.busy) return;
  const shots = camState.shots.slice();
  camState.shots = [];
  const files = shots.map((s, i) => new File([s.blob], `scan-${String(i + 1).padStart(2, '0')}.jpg`, { type: 'image/jpeg' }));
  shots.forEach((s) => URL.revokeObjectURL(s.url));
  renderCaptured();
  const target = state.scanTarget;
  stopCamera();
  if (target === 'current' && state.doc) {
    showView('editor');
    await handleFiles(files);
  } else {
    await startNewDocWithFiles(files);
  }
}

async function toggleTorch() {
  if (!camState.stream) return;
  const track = camState.stream.getVideoTracks()[0];
  if (!track) return;
  const next = !camState.torchOn;
  try {
    await track.applyConstraints({ advanced: [{ torch: next }] });
    camState.torchOn = next;
    els.camTorch.classList.toggle('on', next);
  } catch (e) {
    toast('Thiết bị này không hỗ trợ bật đèn khi quay video', 'info');
  }
}

/* ============================== FILES → TÀI LIỆU ============================== */
async function startNewDocWithFiles(files) {
  closeSheet();
  if (!files || !files.length) return;
  showView('home');
  try {
    const doc = await api('/api/documents', { method: 'POST', json: {} });
    await openEditor(doc.id);
    if (state.doc && state.doc.id === doc.id) await handleFiles(files);
  } catch (e) {
    toast(e.message, 'error');
  }
}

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

function resetScanStates() {
  state.scanTarget = 'new';
}

async function onNativeCameraPicked(files) {
  const target = state.scanTarget;
  if (!files.length) {
    if (state.view === 'camera') closeCamera();
    resetScanStates();
    return;
  }
  stopCamera();
  clearShots();
  if (target === 'current' && state.doc) {
    showView('editor');
    await handleFiles(files);
  } else {
    showView('home');
    await startNewDocWithFiles(files);
  }
  resetScanStates();
}

async function onGalleryPicked(files) {
  const target = state.scanTarget;
  if (!files.length) {
    if (state.view === 'camera') closeCamera();
    resetScanStates();
    return;
  }
  stopCamera();
  clearShots();
  if (target === 'current' && state.doc) {
    showView('editor');
    await handleFiles(files);
  } else {
    showView('home');
    await startNewDocWithFiles(files);
  }
  resetScanStates();
}

/* ============================== GHÉP CCCD / CMND ============================== */
function openIdSheet(target) {
  closeSheet();
  idState.target = target;
  idState.front = null;
  idState.back = null;
  if (idState.frontUrl) URL.revokeObjectURL(idState.frontUrl);
  if (idState.backUrl) URL.revokeObjectURL(idState.backUrl);
  idState.frontUrl = null;
  idState.backUrl = null;
  if (els.idFrontInput) els.idFrontInput.value = '';
  if (els.idBackInput) els.idBackInput.value = '';
  updateIdSlot('front');
  updateIdSlot('back');
  els.idcardSheet.classList.remove('hidden');
}

function updateIdSlot(side) {
  const file = side === 'front' ? idState.front : idState.back;
  const img = side === 'front' ? els.idFrontPreview : els.idBackPreview;
  const slot = side === 'front' ? els.idSlotFront : els.idSlotBack;
  if (file) {
    img.src = side === 'front' ? idState.frontUrl : idState.backUrl;
    img.classList.remove('hidden');
    slot.classList.add('has-image');
  } else {
    img.removeAttribute('src');
    img.classList.add('hidden');
    slot.classList.remove('has-image');
  }
  els.idcardSubmit.disabled = !(idState.front && idState.back);
}

function onIdFilePicked(side, file) {
  if (!file) return;
  if (side === 'front') {
    if (idState.frontUrl) URL.revokeObjectURL(idState.frontUrl);
    idState.front = file;
    idState.frontUrl = URL.createObjectURL(file);
  } else {
    if (idState.backUrl) URL.revokeObjectURL(idState.backUrl);
    idState.back = file;
    idState.backUrl = URL.createObjectURL(file);
  }
  updateIdSlot(side);
}

async function composeIdCard() {
  if (!idState.front || !idState.back) return;
  const target = idState.target;
  const front = idState.front;
  const back = idState.back;
  let createdDocId = null;
  showBusy('Đang ghép 2 mặt giấy tờ…');
  try {
    let docId;
    if (target === 'current' && state.doc) {
      docId = state.doc.id;
    } else {
      const doc = await api('/api/documents', { method: 'POST', json: {} });
      docId = doc.id;
      createdDocId = docId;
    }
    const fd = new FormData();
    fd.append('front', front, front.name || 'mat-truoc.jpg');
    fd.append('back', back, back.name || 'mat-sau.jpg');
    fd.append('filter', 'magic_color');
    const page = await api(`/api/documents/${encodeURIComponent(docId)}/id-card`, { method: 'POST', body: fd });
    createdDocId = null;
    closeIdSheet();
    if (!state.doc || state.doc.id !== docId) {
      await openEditor(docId);
    }
    if (state.doc && state.doc.id === docId) {
      const detail = await api(`/api/documents/${encodeURIComponent(docId)}`);
      state.doc = detail;
      state.activePageId = page.id;
      state.mode = 'view';
      state.editCorners = null;
      state.editFilter = null;
      renderAll();
      await renderStage();
    }
    toast('Đã ghép 2 mặt thành trang A4', 'success');
  } catch (e) {
    if (createdDocId) {
      try { await api(`/api/documents/${encodeURIComponent(createdDocId)}`, { method: 'DELETE' }); } catch (err) { /* ignore */ }
    }
    toast(e.message, 'error', 5200);
  } finally {
    hideBusy();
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
  stopCamera();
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
  closeSheet();
  closeOcrSheet();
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
  const previewSrc = page ? page.original_url : null;
  els.filters.innerHTML = '';
  for (const f of FILTERS) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'filter-item' + (f.id === selected ? ' active' : '');
    b.dataset.filter = f.id;
    b.disabled = !page;
    b.title = f.label;
    const thumb = document.createElement('span');
    thumb.className = 'filter-thumb';
    if (previewSrc) {
      const img = document.createElement('img');
      img.src = previewSrc;
      img.alt = '';
      img.loading = 'lazy';
      img.draggable = false;
      img.style.filter = f.css || 'none';
      thumb.appendChild(img);
    }
    const label = document.createElement('span');
    label.className = 'filter-label';
    label.textContent = f.label;
    b.append(thumb, label);
    b.addEventListener('click', () => onFilterClick(f.id));
    els.filters.appendChild(b);
  }
  const activeEl = els.filters.querySelector('.filter-item.active');
  if (activeEl) activeEl.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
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
  els.btnOcr.disabled = !has;
  els.btnMoveLeft.disabled = !has || idx <= 0;
  els.btnMoveRight.disabled = !has || idx >= pages.length - 1;
  els.btnApplyAll.disabled = !has || pages.length < 2;
  els.btnExport.disabled = pages.length === 0;
  els.btnEmptyAdd.disabled = edit;
}

function renderPages() {
  if (!state.doc) {
    els.pagesStrip.innerHTML = '';
    return;
  }
  const pages = state.doc.pages;
  els.pagesStrip.innerHTML = '';
  els.pagesStrip.classList.remove('reordering');
  pages.forEach((p, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'thumb' + (p.id === state.activePageId ? ' active' : '');
    b.dataset.pageId = p.id;
    b.title = `Trang ${i + 1} — giữ & kéo để đổi thứ tự`;
    b.innerHTML = `<img src="${escapeHtml(p.processed_url)}" alt="Trang ${i + 1}" loading="lazy" draggable="false"><span class="num">${i + 1}</span>${p.has_text ? '<span class="thumb-ocr">OCR</span>' : ''}`;
    b.addEventListener('click', () => {
      if (suppressThumbClick) return;
      selectPage(p.id);
    });
    b.addEventListener('pointerdown', (e) => onThumbPointerDown(e, p.id));
    b.addEventListener('dragstart', (e) => e.preventDefault());
    els.pagesStrip.appendChild(b);
  });
  const add = document.createElement('button');
  add.type = 'button';
  add.className = 'thumb add';
  add.innerHTML = '<span class="plus">＋</span><span>Thêm trang</span>';
  add.addEventListener('click', () => { if (!suppressThumbClick) openSheet(); });
  els.pagesStrip.appendChild(add);
  const activeEl = els.pagesStrip.querySelector('.thumb.active');
  if (activeEl && !reorder.drag) activeEl.scrollIntoView({ block: 'nearest', inline: 'nearest', behavior: 'smooth' });
}

async function selectPage(id) {
  if (!state.doc || id === state.activePageId || state.busyDepth > 0) return;
  if (state.view !== 'editor') return;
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

async function applyFilterToAll() {
  const page = activePage();
  if (!page || !state.doc || state.busyDepth > 0 || state.mode === 'edit') return;
  const pages = state.doc.pages;
  if (pages.length < 2) return;
  const filterId = page.filter;
  const meta = FILTERS.find((x) => x.id === filterId);
  const label = meta ? meta.label : filterId;
  const ok = await confirmDialog({
    title: `Áp dụng “${label}” cho tất cả trang?`,
    message: `Cả ${pages.length} trang sẽ được xử lý lại với bộ lọc này (giữ nguyên góc cắt từng trang). Trang nhiều có thể mất vài giây.`,
    okLabel: 'Áp dụng cho tất cả',
    danger: false,
  });
  if (!ok) return;
  const docId = state.doc.id;
  showBusy(`Đang áp dụng cho ${pages.length} trang…`);
  try {
    const detail = await api(`/api/documents/${encodeURIComponent(docId)}/process-all`, { method: 'POST', json: { filter: filterId } });
    if (!state.doc || state.doc.id !== docId) return;
    state.doc = detail;
    if (!state.doc.pages.some((p) => p.id === state.activePageId)) {
      state.activePageId = state.doc.pages[0] ? state.doc.pages[0].id : null;
    }
    renderAll();
    await renderStage();
    toast(`Đã áp dụng “${label}” cho ${pages.length} trang`, 'success');
  } catch (e) {
    toast(e.message, 'error', 5200);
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
  renderPages();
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
  renderPages();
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

/* ---------------------------- Kéo-thả đổi thứ tự trang ---------------------------- */
function onThumbPointerDown(e, pageId) {
  if (e.pointerType === 'mouse' && e.button !== 0) return;
  if (state.busyDepth > 0 || state.mode === 'edit') return;
  const el = e.currentTarget;
  if (!el) return;
  clearTimeout(reorder.timer);
  reorder.cand = {
    el,
    pageId,
    pointerId: e.pointerId,
    startX: e.clientX,
    startY: e.clientY,
    touch: e.pointerType !== 'mouse',
    startIndex: state.doc ? state.doc.pages.findIndex((p) => p.id === pageId) : -1,
  };
  if (e.pointerType !== 'mouse') {
    reorder.timer = setTimeout(() => {
      if (reorder.cand) beginThumbDrag();
    }, 320);
  }
}

function beginThumbDrag() {
  const cand = reorder.cand;
  if (!cand || reorder.drag) return;
  clearTimeout(reorder.timer);
  reorder.drag = { ...cand };
  cand.el.classList.add('dragging');
  els.pagesStrip.classList.add('reordering');
  try { cand.el.setPointerCapture(cand.pointerId); } catch (err) { /* ignore */ }
  if (navigator.vibrate) { try { navigator.vibrate(10); } catch (err) { /* ignore */ } }
}

function cancelThumbDrag() {
  clearTimeout(reorder.timer);
  reorder.cand = null;
}

function onThumbPointerMove(e) {
  const cand = reorder.cand;
  if (!cand || e.pointerId !== cand.pointerId) return;
  if (!reorder.drag) {
    const dx = e.clientX - cand.startX;
    const dy = e.clientY - cand.startY;
    if (cand.touch) {
      // Vuốt ngang → nhường cho dải trang tự cuộn; giữ lâu hoặc kéo dọc nhẹ mới bắt đầu đổi thứ tự.
      if (Math.abs(dx) > 10 && Math.abs(dx) >= Math.abs(dy)) { cancelThumbDrag(); return; }
      if (Math.abs(dy) > 16) beginThumbDrag();
    } else if (Math.hypot(dx, dy) > 6) {
      beginThumbDrag();
    }
    if (!reorder.drag) return;
  }
  e.preventDefault();
  const drag = reorder.drag;
  const el = drag.el;
  const stripRect = els.pagesStrip.getBoundingClientRect();
  const thumbs = Array.from(els.pagesStrip.querySelectorAll('.thumb[data-page-id]')).filter((t) => t !== el);
  const pointerX = e.clientX;
  let placed = false;
  for (const t of thumbs) {
    const r = t.getBoundingClientRect();
    if (pointerX < r.left + r.width / 2) {
      if (el.nextElementSibling !== t) els.pagesStrip.insertBefore(el, t);
      placed = true;
      break;
    }
  }
  if (!placed) {
    const addBtn = els.pagesStrip.querySelector('.thumb.add');
    if (addBtn) {
      if (el.nextElementSibling !== addBtn) els.pagesStrip.insertBefore(el, addBtn);
    } else if (els.pagesStrip.lastElementChild !== el) {
      els.pagesStrip.appendChild(el);
    }
  }
  if (pointerX - stripRect.left < 36) els.pagesStrip.scrollLeft -= 12;
  else if (stripRect.right - pointerX < 36) els.pagesStrip.scrollLeft += 12;
}

async function onThumbPointerUp(e) {
  const cand = reorder.cand;
  if (!cand || e.pointerId !== cand.pointerId) return;
  clearTimeout(reorder.timer);
  const drag = reorder.drag;
  reorder.cand = null;
  reorder.drag = null;
  if (!drag) return;
  const el = drag.el;
  el.classList.remove('dragging');
  els.pagesStrip.classList.remove('reordering');
  try { el.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
  const order = Array.from(els.pagesStrip.querySelectorAll('.thumb[data-page-id]')).map((t) => t.dataset.pageId);
  const newIndex = order.indexOf(drag.pageId);
  suppressThumbClick = true;
  setTimeout(() => { suppressThumbClick = false; }, 260);
  if (!state.doc || newIndex < 0 || newIndex === drag.startIndex) return;
  const map = new Map(state.doc.pages.map((p) => [p.id, p]));
  state.doc.pages = order.map((id, i) => {
    const p = map.get(id);
    if (p) p.position = i;
    return p;
  }).filter(Boolean);
  renderPages();
  renderToolbar();
  try {
    const data = await api(`/api/pages/${encodeURIComponent(drag.pageId)}/reorder`, { method: 'POST', json: { position: newIndex } });
    if (state.doc && Array.isArray(data.pages)) state.doc.pages = data.pages;
    renderPages();
    renderToolbar();
  } catch (err) {
    toast(err.message, 'error');
    if (state.doc) {
      try {
        const detail = await api(`/api/documents/${encodeURIComponent(state.doc.id)}`);
        state.doc = detail;
      } catch (e2) { /* ignore */ }
    }
    renderAll();
    await renderStage();
  }
}

/* ============================== OCR ============================== */
async function fetchOcrStatus(force = false) {
  if (ocrState.status && !force) return ocrState.status;
  try {
    ocrState.status = await api('/api/ocr/status');
  } catch (e) {
    ocrState.status = { available: false, message: e.message, active: '', languages: [] };
  }
  return ocrState.status;
}

function setOcrStatus(text, kind = '') {
  els.ocrStatus.textContent = text || '';
  els.ocrStatus.className = 'ocr-status' + (kind ? ' ' + kind : '') + (text ? '' : ' hidden');
}

function showOcrText(text) {
  ocrState.text = text || '';
  els.ocrText.textContent = text || 'Chưa có văn bản. Bấm “Nhận dạng lại trang” để trích xuất chữ từ trang này.';
  els.ocrCopy.disabled = !text;
}

async function openOcrSheet() {
  const page = activePage();
  if (!page || state.busyDepth > 0 || state.mode === 'edit') return;
  ocrState.pageId = page.id;
  ocrState.text = '';
  const idx = state.doc.pages.findIndex((p) => p.id === page.id) + 1;
  els.ocrTitle.textContent = `Văn bản OCR — Trang ${idx}`;
  showOcrText('');
  els.ocrSheet.classList.remove('hidden');
  setOcrStatus('Đang tải văn bản…');
  try {
    const data = await api(`/api/pages/${encodeURIComponent(page.id)}/text`);
    if (ocrState.pageId !== page.id) return;
    if (data.has_text) {
      showOcrText(data.text);
      setOcrStatus(`Đã nhận dạng • ${data.text.length} ký tự`, 'ok');
      return;
    }
    const st = await fetchOcrStatus();
    if (ocrState.pageId !== page.id) return;
    if (!st.available) {
      showOcrText('');
      setOcrStatus(st.message, 'warn');
      return;
    }
    await recognizeCurrentPage(false);
  } catch (e) {
    if (ocrState.pageId === page.id) setOcrStatus(e.message, 'warn');
  }
}

async function recognizeCurrentPage(force = true) {
  const page = activePage();
  if (!page || ocrState.busy) return;
  const st = await fetchOcrStatus(force);
  if (!st.available) {
    setOcrStatus(st.message, 'warn');
    return;
  }
  ocrState.busy = true;
  setOcrStatus('Đang nhận dạng chữ…');
  showBusy('Đang nhận dạng chữ trên trang…');
  try {
    const data = await api(`/api/pages/${encodeURIComponent(page.id)}/ocr?force=${force ? 'true' : 'false'}`, { method: 'POST' });
    replacePage(data.page);
    renderPages();
    if (ocrState.pageId === page.id) {
      showOcrText(data.text);
      setOcrStatus(data.has_text ? `Đã nhận dạng • ${data.text.length} ký tự` : 'Không tìm thấy chữ trên trang này', data.has_text ? 'ok' : 'warn');
    }
    if (data.has_text) toast('Đã nhận dạng chữ', 'success');
    else toast('Không tìm thấy chữ trên trang này', 'info');
  } catch (e) {
    setOcrStatus(e.message, 'warn');
    toast(e.message, 'error', 5200);
  } finally {
    ocrState.busy = false;
    hideBusy();
  }
}

async function recognizeAllPages() {
  if (!state.doc || ocrState.busy) return;
  const st = await fetchOcrStatus();
  if (!st.available) {
    setOcrStatus(st.message, 'warn');
    return;
  }
  const total = state.doc.pages.length;
  if (!total) return;
  const docId = state.doc.id;
  const ok = await confirmDialog({
    title: 'Nhận dạng chữ tất cả trang?',
    message: `ViScan sẽ trích xuất văn bản từ ${total} trang (bỏ qua trang đã có chữ). Trang nhiều chữ có thể mất vài giây đến vài chục giây.`,
    okLabel: 'Bắt đầu',
    danger: false,
  });
  if (!ok) return;
  ocrState.busy = true;
  setOcrStatus(`Đang nhận dạng cho ${total} trang…`);
  showBusy('Đang nhận dạng chữ cho tất cả trang…');
  try {
    const res = await api(`/api/documents/${encodeURIComponent(docId)}/ocr`, { method: 'POST' });
    if (!state.doc || state.doc.id !== docId) return;
    if (res.document) state.doc = res.document;
    if (!state.doc.pages.some((p) => p.id === state.activePageId)) {
      state.activePageId = state.doc.pages[0] ? state.doc.pages[0].id : null;
    }
    renderAll();
    await renderStage();
    if (ocrState.pageId) {
      try {
        const data = await api(`/api/pages/${encodeURIComponent(ocrState.pageId)}/text`);
        if (ocrState.pageId && data) showOcrText(data.text);
      } catch (e) { /* ignore */ }
    }
    const parts = [];
    if (res.recognized) parts.push(`${res.recognized} trang mới`);
    if (res.skipped) parts.push(`${res.skipped} trang đã có chữ`);
    if (res.failed) parts.push(`${res.failed} trang lỗi`);
    setOcrStatus(`Hoàn tất: ${parts.join(', ') || 'không có thay đổi'}`, res.failed ? 'warn' : 'ok');
    if (res.error) toast(res.error, 'error', 5200);
    else toast('Đã nhận dạng chữ xong', 'success');
  } catch (e) {
    setOcrStatus(e.message, 'warn');
    toast(e.message, 'error', 5200);
  } finally {
    ocrState.busy = false;
    hideBusy();
  }
}

async function copyOcrText() {
  const text = ocrState.text || '';
  if (!text) {
    toast('Chưa có văn bản để sao chép', 'info');
    return;
  }
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      ta.remove();
    }
    toast('Đã sao chép văn bản', 'success');
  } catch (e) {
    toast('Không sao chép được. Hãy chọn văn bản trong khung rồi copy thủ công.', 'error');
  }
}

/* ============================== XUẤT TÀI LIỆU ============================== */
function openExportSheet(docId, title) {
  exportState.docId = docId;
  exportState.title = title || 'Tài liệu';
  exportState.quality = 'high';
  els.exportTitle.textContent = 'Xuất tài liệu';
  els.exportSubtitle.textContent = `“${exportState.title}”`;
  els.exportPassword.value = '';
  els.exportWatermark.value = '';
  els.exportSearchable.checked = true;
  els.exportSheet.querySelectorAll('.seg').forEach((b) => b.classList.toggle('active', b.dataset.quality === 'high'));
  els.exportSheet.classList.remove('hidden');
}

async function runExport(kind) {
  if (exportState.running || !exportState.docId) return;
  const { docId, title, quality } = exportState;
  const safe = safeFileName(title);
  let url = '';
  let filename = '';
  let label = '';
  if (kind === 'pdf') {
    const password = els.exportPassword.value.trim();
    const watermark = els.exportWatermark.value.trim();
    if (password && (password.length < 4 || password.length > 64)) {
      toast('Mật khẩu PDF cần từ 4 đến 64 ký tự', 'error');
      els.exportPassword.focus();
      return;
    }
    const params = new URLSearchParams({
      quality,
      password,
      watermark,
      searchable: els.exportSearchable.checked ? '1' : '0',
    });
    url = `/api/documents/${encodeURIComponent(docId)}/export.pdf?${params.toString()}`;
    filename = `${safe}.pdf`;
    label = 'Đang tạo PDF…';
  } else if (kind === 'zip') {
    url = `/api/documents/${encodeURIComponent(docId)}/export.zip`;
    filename = `${safe}-anh.zip`;
    label = 'Đang đóng gói ảnh…';
  } else {
    url = `/api/documents/${encodeURIComponent(docId)}/export.long.jpg?width=1080`;
    filename = `${safe}-anh-dai.jpg`;
    label = 'Đang ghép ảnh dài…';
  }
  exportState.running = true;
  closeExportSheet();
  const inEditor = state.view === 'editor' && state.doc && state.doc.id === docId;
  if (inEditor) showBusy(label);
  else toast(label, 'info', 2200);
  try {
    const res = await fetch(url);
    if (!res.ok) {
      let msg = `Không xuất được tài liệu (${res.status})`;
      try {
        const d = await res.json();
        if (d && typeof d.detail === 'string') msg = d.detail;
      } catch (e) { /* ignore */ }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = objUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(objUrl), 30000);
    toast(kind === 'pdf' ? 'Đã xuất PDF' : kind === 'zip' ? 'Đã xuất ảnh ZIP' : 'Đã tạo ảnh dài', 'success');
  } catch (e) {
    toast(e.message, 'error', 5200);
  } finally {
    exportState.running = false;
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
    if (imageCache.size > 60) imageCache.delete(imageCache.keys().next().value);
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
  // Home
  els.btnNewScan.addEventListener('click', onNewScan);
  els.btnNewScanMobile.addEventListener('click', onNewScan);
  els.docsEmptyScan.addEventListener('click', onNewScan);
  els.docsGrid.addEventListener('click', onDocsGridClick);
  els.searchInput.addEventListener('input', onSearchInput);
  els.searchClear.addEventListener('click', clearSearch);
  els.sortSelect.addEventListener('change', () => refreshDocuments());
  els.qaGallery.addEventListener('click', () => {
    state.scanTarget = 'new';
    els.inputGallery.click();
  });
  els.qaIdcard.addEventListener('click', () => openIdSheet('new'));

  // Camera
  els.camClose.addEventListener('click', closeCamera);
  els.camShutter.addEventListener('click', captureFrame);
  els.camDone.addEventListener('click', finishCapture);
  els.camTorch.addEventListener('click', toggleTorch);
  els.camGallery.addEventListener('click', () => {
    // Không tắt camera ngay: nếu người dùng bỏ chọn tệp thì camera vẫn chạy tiếp
    els.inputGallery.click();
  });
  els.camFallbackNative.addEventListener('click', () => els.inputCamera.click());
  els.camFallbackGallery.addEventListener('click', () => els.inputGallery.click());

  // Editor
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
    if (!state.doc.pages.length) return;
    await saveTitle();
    openExportSheet(state.doc.id, state.doc.title);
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
  els.btnApplyAll.addEventListener('click', applyFilterToAll);
  els.btnOcr.addEventListener('click', openOcrSheet);

  // Canvas: kéo góc / di chuyển cả tứ giác
  els.canvas.addEventListener('pointerdown', onPointerDown);
  els.canvas.addEventListener('pointermove', onPointerMove);
  els.canvas.addEventListener('pointerup', onPointerUp);
  els.canvas.addEventListener('pointercancel', onPointerUp);

  // Kéo-thả đổi thứ tự trang (dùng listener toàn cục để không mất sự kiện khi con trỏ rời thumb)
  window.addEventListener('pointermove', onThumbPointerMove, { passive: false });
  window.addEventListener('pointerup', onThumbPointerUp);
  window.addEventListener('pointercancel', () => { cancelThumbDrag(); if (reorder.drag) { const el = reorder.drag.el; el.classList.remove('dragging'); els.pagesStrip.classList.remove('reordering'); reorder.drag = null; renderPages(); } });

  // Sheet thêm trang
  els.optCamera.addEventListener('click', () => openScanner('current'));
  els.optGallery.addEventListener('click', () => {
    closeSheet();
    state.scanTarget = 'current';
    els.inputGallery.click();
  });
  els.optIdcard.addEventListener('click', () => openIdSheet('current'));
  els.optCancel.addEventListener('click', closeSheet);
  els.sheet.addEventListener('click', (e) => { if (e.target === els.sheet) closeSheet(); });

  // Ghép CCCD
  els.idSlotFront.addEventListener('click', () => els.idFrontInput.click());
  els.idSlotBack.addEventListener('click', () => els.idBackInput.click());
  els.idFrontInput.addEventListener('change', () => {
    const f = els.idFrontInput.files && els.idFrontInput.files[0];
    els.idFrontInput.value = '';
    onIdFilePicked('front', f);
  });
  els.idBackInput.addEventListener('change', () => {
    const f = els.idBackInput.files && els.idBackInput.files[0];
    els.idBackInput.value = '';
    onIdFilePicked('back', f);
  });
  els.idcardSubmit.addEventListener('click', composeIdCard);
  els.idcardCancel.addEventListener('click', closeIdSheet);
  els.idcardSheet.addEventListener('click', (e) => { if (e.target === els.idcardSheet) closeIdSheet(); });

  // Xuất tài liệu
  els.exportSheet.addEventListener('click', (e) => {
    const seg = e.target.closest('.seg');
    if (seg) {
      exportState.quality = seg.dataset.quality;
      els.exportSheet.querySelectorAll('.seg').forEach((b) => b.classList.toggle('active', b === seg));
      return;
    }
    if (e.target === els.exportSheet) closeExportSheet();
  });
  els.exportPdfBtn.addEventListener('click', () => runExport('pdf'));
  els.exportZipBtn.addEventListener('click', () => runExport('zip'));
  els.exportLongBtn.addEventListener('click', () => runExport('long'));
  els.exportCancel.addEventListener('click', closeExportSheet);
  els.exportPassword.addEventListener('keydown', (e) => { if (e.key === 'Enter') runExport('pdf'); });
  els.exportWatermark.addEventListener('keydown', (e) => { if (e.key === 'Enter') runExport('pdf'); });

  // OCR
  els.ocrCopy.addEventListener('click', copyOcrText);
  els.ocrRecognize.addEventListener('click', () => recognizeCurrentPage(true));
  els.ocrRecognizeAll.addEventListener('click', recognizeAllPages);
  els.ocrClose.addEventListener('click', closeOcrSheet);
  els.ocrSheet.addEventListener('click', (e) => { if (e.target === els.ocrSheet) closeOcrSheet(); });

  // Input file
  els.inputCamera.addEventListener('change', async () => {
    const files = Array.from(els.inputCamera.files || []);
    els.inputCamera.value = '';
    await onNativeCameraPicked(files);
  });
  els.inputGallery.addEventListener('change', async () => {
    const files = Array.from(els.inputGallery.files || []);
    els.inputGallery.value = '';
    await onGalleryPicked(files);
  });

  // Modal
  els.modalOk.addEventListener('click', () => closeModal(true));
  els.modalCancel.addEventListener('click', () => closeModal(false));
  els.modal.addEventListener('click', (e) => { if (e.target === els.modal) closeModal(false); });

  // Phím tắt
  window.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (!els.modal.classList.contains('hidden')) { closeModal(false); return; }
    if (!els.exportSheet.classList.contains('hidden')) { closeExportSheet(); return; }
    if (!els.ocrSheet.classList.contains('hidden')) { closeOcrSheet(); return; }
    if (!els.idcardSheet.classList.contains('hidden')) { closeIdSheet(); return; }
    if (!els.sheet.classList.contains('hidden')) { closeSheet(); return; }
    if (state.view === 'camera') { closeCamera(); return; }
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
