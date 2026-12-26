/* DB Sentinel 前端控制台
 * 纯原生 JavaScript SPA：无构建依赖，全部通过 DRF Token API 交互。
 * 所有来自 API 的动态文本都经过 HTML 转义后再插入 DOM。
 */
'use strict';

const TOKEN_KEY = 'db_sentinel_token';
const USER_KEY = 'db_sentinel_user';

const ROLE_LABELS = {
  admin: '超级管理员',
  department_admin: '部门管理员',
  operator: '运维人员',
};

const FIELD_LABELS = {
  name: '名称',
  code: '编码',
  description: '描述',
  department: '部门',
  db_type: '数据库类型',
  host: '主机地址',
  port: '端口',
  cluster: '集群',
  environment: '环境',
  status: '状态',
  username: '账号',
  password: '密码',
  account_host: '账号主机',
  instance: '实例',
  date: '日期',
  old_password: '原密码',
  new_password: '新密码',
};

const STATUS_LABELS = {
  active: '运行中',
  maintenance: '维护中',
  offline: '已下线',
  pending: '等待中',
  success: '成功',
  failed: '失败',
  changing: '修改密码中',
  verifying: '验证中',
  reconciliation_required: '待人工核对',
  disabled: '已停用',
  reconciled: '已恢复',
  dev: '开发环境',
  test: '测试环境',
  staging: '预发布环境',
  prod: '生产环境',
  manual: '手动触发',
  scheduled: '定时触发',
};

const ENV_LABELS = { dev: '开发', test: '测试', staging: '预发布', prod: '生产' };
const ENV_TONES = { dev: 'blue', test: 'amber', staging: 'violet', prod: 'green' };
const TRIGGER_TONES = { manual: 'blue', scheduled: 'violet' };
const METHOD_TONES = { GET: 'blue', POST: 'violet', PUT: 'amber', PATCH: 'amber', DELETE: 'red' };

const TONE_BY_STATUS = {
  active: 'green',
  success: 'green',
  reconciled: 'teal',
  pending: 'amber',
  running: 'amber',
  not_configured: 'amber',
  not_required: 'gray',
  sent: 'green',
  maintenance: 'amber',
  changing: 'amber',
  verifying: 'amber',
  staging: 'violet',
  failed: 'red',
  error: 'red',
  reconciliation_required: 'red',
  offline: 'gray',
  disabled: 'gray',
  dev: 'blue',
  test: 'amber',
  prod: 'green',
  manual: 'blue',
  scheduled: 'violet',
};

const BAR_TONE = {
  green: 'bar-fill--green',
  teal: 'bar-fill--teal',
  amber: 'bar-fill--amber',
  red: 'bar-fill--red',
  blue: 'bar-fill--blue',
  violet: 'bar-fill--violet',
  gray: '',
};

const ACTION_LABELS = {
  login: '登录',
  logout: '退出登录',
  create_department: '创建部门',
  update_department: '更新部门',
  delete_department: '删除部门',
  create_cluster: '创建集群',
  update_cluster: '更新集群',
  delete_cluster: '删除集群',
  create_instance: '创建实例',
  update_instance: '更新实例',
  soft_delete_instance: '软删除实例',
  restore_instance: '恢复实例',
  create_credential: '登记凭证',
  delete_credential: '删除凭证',
  submit_rotation: '提交轮换任务',
  rotate_credential: '执行密码轮换',
  reconcile_credential: '人工核对凭证',
  connectivity_check: '同步 TCP 探测',
  trigger_connectivity_check: '提交异步探测',
  recalculate_statistics: '重算资产统计',
  run_evaluation: '手动执行系统评测',
};

const OBJECT_LABELS = {
  user: '用户',
  department: '部门',
  cluster: '集群',
  databaseinstance: '数据库实例',
  instancecredential: '实例凭证',
  dailyinstancestatistic: '统计数据',
  evaluationrun: '系统评测',
};

const ICONS = {
  building: '<svg viewBox="0 0 24 24"><path d="M4 21V7l8-4 8 4v14M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01M8 13h.01M12 13h.01M16 13h.01"/></svg>',
  layers: '<svg viewBox="0 0 24 24"><path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5"/></svg>',
  database: '<svg viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7"/></svg>',
  key: '<svg viewBox="0 0 24 24"><circle cx="8" cy="15" r="4"/><path d="m11 12 8-8M16 7l2 2M13 10l2 2"/></svg>',
  activity: '<svg viewBox="0 0 24 24"><path d="M3 12h4l2-7 4 14 2-7h6"/></svg>',
  clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
  inbox: '<svg viewBox="0 0 24 24"><path d="M4 5h16v14H4z"/><path d="M4 13h4l1.5 3h5L16 13h4"/></svg>',
  alert: '<svg viewBox="0 0 24 24"><path d="M12 9v4M12 17h.01"/><path d="M10.3 4.3 2.8 17a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0Z"/></svg>',
  search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="m5 12 4 4L19 6"/></svg>',
  x: '<svg viewBox="0 0 24 24"><path d="m6 6 12 12M18 6 6 18"/></svg>',
  info: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6"/></svg>',
  shield: '<svg viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 5 3.4 8.2 8 9 4.6-.8 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-5"/></svg>',
  arrow: '<svg viewBox="0 0 24 24"><path d="m13 5 7 7-7 7M4 12h15"/></svg>',
};

const ROUTES = {
  dashboard: {
    title: '首页',
    subtitle: '资产与任务概览',
    render: renderDashboard,
  },
  departments: {
    title: '部门',
    subtitle: '部门信息维护',
    render: renderDepartments,
  },
  clusters: {
    title: '集群',
    subtitle: '集群信息维护',
    render: renderClusters,
  },
  instances: {
    title: '数据库实例',
    subtitle: '实例台账与连通性探测',
    render: renderInstances,
  },
  credentials: {
    title: '凭证与轮换',
    subtitle: '凭证登记、密码轮换与核对',
    render: renderCredentials,
    manageOnly: true,
  },
  statistics: {
    title: '每日统计',
    subtitle: '按日统计实例数量',
    render: renderStatistics,
  },
  connectivity: {
    title: '探测记录',
    subtitle: 'TCP 探测记录',
    render: renderConnectivity,
  },
  rotations: {
    title: '轮换记录',
    subtitle: '密码轮换记录',
    render: renderRotations,
    manageOnly: true,
  },
  requests: {
    title: '请求监控',
    subtitle: '接口请求耗时记录',
    render: renderRequests,
  },
  evaluations: {
    title: '系统评测',
    subtitle: '每小时巡检与邮件告警',
    render: renderEvaluations,
    adminOnly: true,
  },
  audits: {
    title: '操作审计',
    subtitle: '操作审计记录',
    render: renderAudits,
    manageOnly: true,
  },
};

const state = {
  token: localStorage.getItem(TOKEN_KEY) || '',
  user: readSavedUser(),
  route: 'dashboard',
  renderSeq: 0,
  statsDate: null,
};

let els = null;
const modalState = {
  submitHandler: null,
  onCancel: null,
};

/* ------------------------------------------------------------------ */
/* 基础工具                                                            */
/* ------------------------------------------------------------------ */

function readSavedUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  } catch (error) {
    return null;
  }
}

function $(selector, root = document) {
  return root.querySelector(selector);
}

function $$(selector, root = document) {
  return Array.from(root.querySelectorAll(selector));
}

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[char]));
}

function truncate(value, max = 40) {
  const text = String(value ?? '');
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
}

function isAdmin() {
  return Boolean(state.user && (state.user.role === 'admin' || state.user.is_superuser));
}

function canManage() {
  return Boolean(state.user && (isAdmin() || state.user.role === 'department_admin'));
}

function roleLabel(user) {
  return user.role_display || ROLE_LABELS[user.role] || user.role || '';
}

function localDateISO(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function fmtDateTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  const text = new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date);
  return text.replaceAll('/', '-');
}

function fmtDate(value) {
  if (!value) return '—';
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return esc(String(value));
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(date).replaceAll('/', '-');
}

function fmtMs(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const number = Number(value);
  if (number < 1) return '<1 ms';
  if (number >= 1000) return `${(number / 1000).toFixed(2)} s`;
  return `${number.toFixed(1)} ms`;
}

function fmtPercent(value) {
  if (value === null || value === undefined) return '—';
  return `${Number(value).toFixed(1)}%`;
}

function spacing(value) {
  return String(value ?? '').replace(/\s+/g, ' ').trim();
}

function lower(value) {
  return String(value ?? '').toLowerCase();
}

function badge(text, tone = 'gray', plain = false) {
  return `<span class="badge badge--${tone}${plain ? ' badge--plain' : ''}">${esc(text)}</span>`;
}

function statusBadge(status, label) {
  return badge(label || STATUS_LABELS[status] || status || '—', TONE_BY_STATUS[status] || 'gray');
}

function envBadge(env, label) {
  return badge(label || ENV_LABELS[env] || env || '—', ENV_TONES[env] || 'gray');
}

function typeTag(type, label) {
  return `<span class="type-tag type-tag--${esc(type)}">${esc(label || type || '—')}</span>`;
}

function methodBadge(method) {
  return badge(method || '—', METHOD_TONES[method] || 'gray', true);
}

function httpStatusBadge(code) {
  const number = Number(code);
  const tone = number >= 500 ? 'red' : number >= 400 ? 'amber' : number >= 300 ? 'blue' : 'green';
  return badge(String(code), tone, true);
}

function emptyTableRow(colspan, text) {
  return `<tr><td colspan="${colspan}" class="table-empty">${esc(text)}</td></tr>`;
}

function emptyState(title, description, actionHtml = '') {
  return `
    <div class="empty-state">
      <div class="empty-icon">${ICONS.inbox}</div>
      <strong>${esc(title)}</strong>
      <span>${esc(description)}</span>
      ${actionHtml}
    </div>`;
}

function loadingPage() {
  return '<div class="loading-page"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>';
}

function pageError(message) {
  return `
    <div class="card">
      ${emptyState('页面加载失败', message, '<button type="button" class="btn btn-primary" id="retry-page" style="margin-top:16px">重新加载</button>')}
    </div>`;
}

function selectOptions(items, selected, valueKey, labelFn) {
  return items.map((item) => {
    const value = item[valueKey];
    const label = labelFn(item);
    return `<option value="${esc(value)}"${String(value) === String(selected) ? ' selected' : ''}>${esc(label)}</option>`;
  }).join('');
}

/* ------------------------------------------------------------------ */
/* API 与登录态                                                         */
/* ------------------------------------------------------------------ */

class ApiError extends Error {
  constructor(message, status = 0, data = null) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

function extractError(data) {
  if (!data) return '请求失败，请稍后重试。';
  if (typeof data === 'string') return data;
  const parts = [];
  const walk = (value, key = '') => {
    if (value === null || value === undefined) return;
    if (Array.isArray(value)) {
      value.forEach((item) => walk(item, key));
      return;
    }
    if (typeof value === 'object') {
      Object.entries(value).forEach(([childKey, childValue]) => {
        if (childKey === 'detail' || childKey === 'non_field_errors') {
          walk(childValue, '');
        } else {
          walk(childValue, childKey);
        }
      });
      return;
    }
    const label = key && FIELD_LABELS[key] ? `${FIELD_LABELS[key]}：` : '';
    parts.push(`${label}${String(value)}`);
  };
  walk(data);
  return Array.from(new Set(parts)).join('\n') || '请求失败，请稍后重试。';
}

async function api(path, options = {}) {
  const headers = { Accept: 'application/json' };
  const method = options.method || 'GET';
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (state.token) headers.Authorization = `Token ${state.token}`;

  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      cache: 'no-store',
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch (error) {
    throw new ApiError('网络连接失败，请确认服务正在运行。', 0);
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch (error) {
      data = text;
    }
  }

  if (response.status === 401 && !path.startsWith('/auth/login/')) {
    clearSession();
    showLogin();
    throw new ApiError('登录已失效，请重新登录。', 401, data);
  }
  if (!response.ok) {
    throw new ApiError(extractError(data), response.status, data);
  }
  return data;
}

function clearSession() {
  state.token = '';
  state.user = null;
  state.route = 'dashboard';
  state.renderSeq += 1;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function saveSession(token, user) {
  state.token = token;
  state.user = user;
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

function showLoginError(message) {
  els.loginError.textContent = message || '登录失败，请稍后重试。';
  els.loginError.hidden = false;
}

function hideLoginError() {
  els.loginError.hidden = true;
  els.loginError.textContent = '';
}

function showLogin(message = '') {
  closeModal({ cancelled: true });
  els.appShell.hidden = true;
  els.loginScreen.hidden = false;
  els.loginPassword.value = '';
  closeSidebar();
  if (message) showLoginError(message);
  else hideLoginError();
}

async function performLogin(username, password) {
  hideLoginError();
  const original = els.loginSubmit.innerHTML;
  els.loginSubmit.disabled = true;
  els.loginSubmit.innerHTML = '<span class="spinner"></span><span>正在登录…</span>';
  try {
    const data = await api('/auth/login/', {
      method: 'POST',
      body: { username, password },
    });
    saveSession(data.token, data.user);
    els.loginForm.reset();
    enterApp();
  } catch (error) {
    showLoginError(error.message || '登录失败，请稍后重试。');
  } finally {
    els.loginSubmit.disabled = false;
    els.loginSubmit.innerHTML = original;
  }
}

function applyRoleVisibility() {
  $$('.nav-link[data-permission="manage"]').forEach((link) => {
    link.hidden = !canManage();
  });
  $$('.nav-link[data-permission="admin"]').forEach((link) => {
    link.hidden = !isAdmin();
  });
}

function updateUserChrome() {
  if (!state.user) return;
  const username = state.user.username || 'user';
  els.userName.textContent = username;
  els.userRole.textContent = roleLabel(state.user);
  els.userAvatar.textContent = username.slice(0, 1).toUpperCase();
}

function canAccessRoute(route) {
  const meta = ROUTES[route];
  if (!meta) return false;
  if (meta.adminOnly && !isAdmin()) return false;
  return !(meta.manageOnly && !canManage());
}

function getRouteFromHash() {
  const cleaned = window.location.hash.replace(/^#\/?/, '').split('?')[0].trim();
  return cleaned || 'dashboard';
}

function updateShellForRoute() {
  const meta = ROUTES[state.route] || ROUTES.dashboard;
  els.pageTitle.textContent = meta.title;
  els.pageSubtitle.textContent = meta.subtitle;
  $$('.nav-link').forEach((link) => {
    link.classList.toggle('active', link.dataset.route === state.route);
  });
}

function enterApp() {
  els.loginScreen.hidden = true;
  els.appShell.hidden = false;
  hideLoginError();
  updateUserChrome();
  applyRoleVisibility();

  let route = getRouteFromHash();
  if (!canAccessRoute(route)) {
    route = 'dashboard';
    window.history.replaceState(null, '', '#/dashboard');
  } else if (!window.location.hash) {
    window.history.replaceState(null, '', '#/dashboard');
  }
  state.route = route;
  closeSidebar();
  updateShellForRoute();
  renderCurrentPage();
}

function handleHashChange() {
  if (!state.token || !state.user) return;
  let route = getRouteFromHash();
  if (!canAccessRoute(route)) {
    route = 'dashboard';
    window.history.replaceState(null, '', '#/dashboard');
  }
  state.route = route;
  closeSidebar();
  updateShellForRoute();
  renderCurrentPage();
}

async function handleLogout() {
  try {
    await api('/auth/logout/', { method: 'POST' });
  } catch (error) {
    /* 即使服务端注销失败，也必须清理本地登录态 */
  }
  clearSession();
  closeModal({ cancelled: true });
  showLogin();
  window.history.replaceState(null, '', '/');
}

/* ------------------------------------------------------------------ */
/* 页面路由                                                            */
/* ------------------------------------------------------------------ */

async function renderCurrentPage(showSkeleton = true) {
  if (!state.token) return;
  const route = state.route;
  const sequence = ++state.renderSeq;
  if (showSkeleton) els.view.innerHTML = loadingPage();
  try {
    await ROUTES[route].render(sequence);
  } catch (error) {
    if (sequence !== state.renderSeq) return;
    if (error.status === 401) return;
    els.view.innerHTML = pageError(error.message || '加载失败，请稍后重试。');
    $('#retry-page')?.addEventListener('click', () => renderCurrentPage());
  }
}

/* ------------------------------------------------------------------ */
/* 模态框与提示                                                         */
/* ------------------------------------------------------------------ */

function initModal() {
  els.modalRoot = $('#modal-root');
  els.modalForm = $('#modal-form');
  els.modalTitle = $('#modal-title');
  els.modalSubtitle = $('#modal-subtitle');
  els.modalBody = $('#modal-body');
  els.modalError = $('#modal-error');
  els.modalSubmit = $('#modal-submit');

  els.modalForm.addEventListener('submit', handleModalSubmit);
  $$('[data-modal-close]', els.modalRoot).forEach((element) => {
    element.addEventListener('click', () => closeModal({ cancelled: true }));
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !els.modalRoot.hidden) {
      closeModal({ cancelled: true });
    }
  });
}

function openModal(options) {
  modalState.submitHandler = options.onSubmit || null;
  modalState.onCancel = options.onCancel || null;
  els.modalTitle.textContent = options.title || '';
  els.modalSubtitle.textContent = options.subtitle || '';
  els.modalBody.innerHTML = options.body || '';
  els.modalError.hidden = true;
  els.modalError.textContent = '';
  els.modalSubmit.hidden = options.hideSubmit === true;
  els.modalSubmit.disabled = false;
  els.modalSubmit.className = `btn ${options.submitClass || 'btn-primary'}`;
  els.modalSubmit.textContent = options.submitText || '保存';
  const cancelButton = $('.modal-foot [data-modal-close]', els.modalRoot);
  if (cancelButton) cancelButton.textContent = options.cancelText || '取消';
  els.modalRoot.hidden = false;
  document.body.style.overflow = 'hidden';
  window.requestAnimationFrame(() => {
    const focusable = els.modalBody.querySelector('input:not([type="hidden"]), select, textarea');
    focusable?.focus();
  });
}

function closeModal({ cancelled = false } = {}) {
  if (!els.modalRoot || els.modalRoot.hidden) return;
  els.modalRoot.hidden = true;
  document.body.style.overflow = '';
  const onCancel = modalState.onCancel;
  modalState.submitHandler = null;
  modalState.onCancel = null;
  if (cancelled && onCancel) onCancel();
}

async function handleModalSubmit(event) {
  event.preventDefault();
  if (!modalState.submitHandler) return;
  const button = els.modalSubmit;
  const label = button.textContent;
  els.modalError.hidden = true;
  button.disabled = true;
  button.textContent = '处理中…';
  try {
    const data = new FormData(els.modalForm);
    const result = await modalState.submitHandler(data, els.modalForm);
    if (result !== false) closeModal();
  } catch (error) {
    if (error && error.status === 401) {
      closeModal({ cancelled: true });
      return;
    }
    els.modalError.textContent = (error && error.message) || '操作失败，请稍后重试。';
    els.modalError.hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

function confirmDialog({ title, message, confirmText = '确认', danger = false, subtitle = '' }) {
  return new Promise((resolveDown) => {
    let settled = false;
    openModal({
      title,
      subtitle,
      body: `<p class="modal-description">${esc(message)}</p>`,
      submitText: confirmText,
      submitClass: danger ? 'btn-danger' : 'btn-primary',
      onSubmit: async () => {
        settled = true;
        resolveDown(true);
      },
      onCancel: () => {
        if (!settled) {
          settled = true;
          resolveDown(false);
        }
      },
    });
  });
}

function notify(message, type = 'success', title = '') {
  const titles = { success: '操作成功', error: '操作失败', info: '提示' };
  const icon = type === 'success' ? ICONS.check : type === 'error' ? ICONS.x : ICONS.info;
  const element = document.createElement('div');
  element.className = `toast toast--${type}`;
  element.setAttribute('role', 'status');
  element.innerHTML = `${icon}<div><strong>${esc(title || titles[type] || '提示')}</strong><span>${esc(message)}</span></div>`;
  els.toastRoot.appendChild(element);
  const remove = () => {
    element.classList.add('leaving');
    window.setTimeout(() => element.remove(), 220);
  };
  element.addEventListener('click', remove);
  window.setTimeout(remove, 5600);
}

async function withBusy(button, action) {
  if (!button) return action();
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = '<span class="spinner spinner--dark"></span>';
  try {
    return await action();
  } finally {
    if (button.isConnected) {
      button.disabled = false;
      button.innerHTML = original;
    }
  }
}

function closeSidebar() {
  els.sidebar?.classList.remove('open');
  if (els.sidebarOverlay) els.sidebarOverlay.hidden = true;
}

function openSidebar() {
  els.sidebar?.classList.add('open');
  if (els.sidebarOverlay) els.sidebarOverlay.hidden = false;
}

/* ------------------------------------------------------------------ */
/* 富文本辅助：状态条、表格筛选                                          */
/* ------------------------------------------------------------------ */

function barList(items, maxValue, emptyText, valueFormatter = (value) => value) {
  if (!items.length) return `<div class="empty-state" style="padding:22px 0"><span>${esc(emptyText)}</span></div>`;
  const maximum = Math.max(maxValue || 0, ...items.map((item) => item.count), 1);
  return `<div class="bar-list">${items.map((item) => {
    const width = item.count ? Math.max(4, (item.count / maximum) * 100) : 0;
    const tone = item.tone ? BAR_TONE[item.tone] || '' : '';
    return `
      <div class="bar-row">
        <span class="bar-label" title="${esc(item.label)}">${esc(item.label)}</span>
        <div class="bar-track"><div class="bar-fill ${tone}" style="width:${width.toFixed(1)}%"></div></div>
        <span class="bar-value">${esc(valueFormatter(item.count))}</span>
      </div>`;
  }).join('')}</div>`;
}

function bindClientFilter({
  searchId = null,
  filters = [],
  countId = null,
  emptyId = null,
  rowSelector = 'tr[data-row]',
  emptyText = '没有符合筛选条件的数据',
}) {
  const searchEl = searchId ? document.getElementById(searchId) : null;
  const countEl = countId ? document.getElementById(countId) : null;
  const emptyEl = emptyId ? document.getElementById(emptyId) : null;
  const filterEls = filters.map((filter) => ({
    el: document.getElementById(filter.id),
    attr: filter.attr,
  })).filter((filter) => filter.el);
  const rows = Array.from(els.view.querySelectorAll(rowSelector));

  const apply = () => {
    const query = lower(searchEl ? searchEl.value.trim() : '');
    const activeFilters = filterEls
      .map((filter) => ({ attr: filter.attr, value: filter.el.value }))
      .filter((filter) => filter.value !== '');
    let shown = 0;

    rows.forEach((row) => {
      let matches = !query || (row.dataset.search || '').includes(query);
      if (matches) {
        for (const filter of activeFilters) {
          if ((row.dataset[filter.attr] || '') !== filter.value) {
            matches = false;
            break;
          }
        }
      }
      row.hidden = !matches;
      if (matches) shown += 1;
    });

    if (emptyEl) {
      emptyEl.hidden = shown !== 0;
      const cell = emptyEl.querySelector('td');
      if (cell && shown === 0) cell.textContent = emptyText;
    }
    if (countEl) countEl.textContent = `显示 ${shown} / ${rows.length} 条`;
  };

  searchEl?.addEventListener('input', apply);
  filterEls.forEach((filter) => filter.el.addEventListener('change', apply));
  apply();
}

/* ------------------------------------------------------------------ */
/* 总览                                                                */
/* ------------------------------------------------------------------ */

async function renderDashboard(sequence) {
  const overview = await api('/dashboard/overview/');
  const latestDate = overview.latest_statistics.date;
  const [statsPage, probesPage] = await Promise.all([
    latestDate
      ? api(`/statistics/?page_size=100&date=${encodeURIComponent(latestDate)}`)
      : Promise.resolve({ results: [] }),
    api('/connectivity-checks/?page_size=6'),
  ]);
  if (sequence !== state.renderSeq) return;

  const counts = overview.counts;
  const stats = overview.latest_statistics;
  const requests = overview.requests_24h;
  const probes = overview.connectivity_24h;

  const envItems = (overview.environment_breakdown || []).map((item) => ({
    label: item.label,
    count: item.count,
    tone: ENV_TONES[item.environment] || 'gray',
  }));
  const credentialItems = (overview.credential_breakdown || []).map((item) => ({
    label: item.label,
    count: item.count,
    tone: TONE_BY_STATUS[item.status] || 'gray',
  }));

  const statCards = [
    {
      label: '部门总数', value: counts.departments, suffix: '个', sub: '组织范围', tone: '',
      icon: ICONS.building,
    },
    {
      label: '集群总数', value: counts.clusters, suffix: '个', sub: '部门下的集群资产', tone: 'teal',
      icon: ICONS.layers,
    },
    {
      label: '实例总数', value: counts.instances, suffix: '台',
      sub: `启用 ${counts.active_instances} 台 · 未软删除`, tone: 'violet', icon: ICONS.database,
    },
    {
      label: '已登记凭证', value: counts.credentials, suffix: '套',
      sub: `状态正常 ${counts.credentials_active} 套`, tone: 'green', icon: ICONS.key,
    },
  ];

  const statHtml = statCards.map((card) => `
    <article class="stat-card ${card.tone ? `stat-card--${card.tone}` : ''}">
      <div>
        <div class="stat-label">${esc(card.label)}</div>
        <div class="stat-value">${esc(card.value)}<small>${esc(card.suffix)}</small></div>
        <p class="stat-sub">${esc(card.sub)}</p>
      </div>
      <span class="stat-icon">${card.icon}</span>
    </article>`).join('');

  const latestStatsRows = (statsPage.results || []).slice(0, 6).map((row) => `
    <tr>
      <td><span class="cell-strong">${esc(row.department_name)}</span><span class="cell-sub">${esc(row.cluster_name)}</span></td>
      <td>${typeTag(row.db_type, row.db_type_display)}</td>
      <td class="align-right"><span class="cell-strong">${esc(row.instance_count)}</span></td>
      <td class="align-right"><span class="cell-muted">${esc(row.active_instance_count)}</span></td>
    </tr>`).join('');

  const probeRows = (probesPage.results || []).slice(0, 6).map((row) => `
    <tr>
      <td><span class="cell-strong">${esc(row.instance_name)}</span><span class="cell-sub cell-mono">${esc(row.host)}:${esc(row.port)}</span></td>
      <td>${statusBadge(row.status, row.status_display)}</td>
      <td><span class="cell-mono">${row.status === 'success' ? fmtMs(row.latency_ms) : '—'}</span></td>
      <td><span class="cell-muted">${esc(row.trigger_type_display)}</span></td>
      <td><span class="cell-muted">${esc(fmtDateTime(row.started_at))}</span></td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="stat-grid">${statHtml}</div>

    <div class="dashboard-grid">
      <section class="card">
        <div class="panel-title-row">
          <div><h2>实例环境分布</h2><p>未软删除实例，按 environment 维度统计</p></div>
          ${badge(overview.scope === 'all' ? '全部部门' : '本部门', overview.scope === 'all' ? 'blue' : 'teal', true)}
        </div>
        <div class="panel-body">
          ${barList(envItems, 0, '暂无实例数据，先去登记一个数据库实例。')}
        </div>
      </section>

      <section class="card">
        <div class="panel-title-row">
          <div><h2>接口请求耗时</h2><p>近 24 小时统计</p></div>
          <span class="badge badge--gray badge--plain">${esc(requests.total)} 次请求</span>
        </div>
        <div class="panel-body">
          <div class="metric-row">
            <div class="metric-box"><span>平均耗时</span><strong>${esc(requests.average_ms)}<small>ms</small></strong></div>
            <div class="metric-box"><span>P95 耗时</span><strong>${requests.p95_ms === null ? '—' : esc(requests.p95_ms)}<small>${requests.p95_ms === null ? '' : 'ms'}</small></strong></div>
            <div class="metric-box"><span>最大耗时</span><strong>${esc(requests.max_ms)}<small>ms</small></strong></div>
          </div>
          <div class="badges">
            ${badge(`近 24h 探测成功率 ${probes.success_rate === null ? '暂无数据' : fmtPercent(probes.success_rate)}`, probes.success_rate === null ? 'gray' : (probes.success_rate >= 90 ? 'green' : 'amber'), true)}
            ${badge(`探测成功 ${probes.success} / 失败 ${probes.failed}`, 'gray', true)}
          </div>
        </div>
      </section>
    </div>

    <div class="dashboard-grid dashboard-grid--wide">
      <section class="card table-card">
        <div class="panel-title-row">
          <div><h2>最新资产快照${latestDate ? ` · ${esc(latestDate)}` : ''}</h2><p>按部门 × 集群维度汇总</p></div>
          <a href="#/statistics" class="btn btn-soft btn-small">查看每日统计 ${ICONS.arrow}</a>
        </div>
        <div class="table-wrap" style="margin-top:14px">
          <table class="data-table compact">
            <thead><tr><th>部门 / 集群</th><th>类型</th><th class="align-right">实例总数</th><th class="align-right">启用</th></tr></thead>
            <tbody>${latestStatsRows || emptyTableRow(4, '暂无统计快照，可在每日统计页手动重算。')}</tbody>
          </table>
        </div>
      </section>

      <section class="card">
        <div class="panel-title-row">
          <div><h2>凭证状态</h2><p>只统计未软删除实例的凭证</p></div>
          ${canManage() ? '<a href="#/credentials" class="btn btn-soft btn-small">管理凭证</a>' : ''}
        </div>
        <div class="panel-body">
          ${barList(credentialItems, 0, '尚未登记任何实例凭证。')}
        </div>
      </section>
    </div>

    <section class="card table-card">
      <div class="panel-title-row">
        <div><h2>近期 TCP 探测</h2><p>仅代表 TCP 端口可达，不等同于数据库登录成功</p></div>
        <a href="#/connectivity" class="btn btn-soft btn-small">全部记录 ${ICONS.arrow}</a>
      </div>
      <div class="table-wrap" style="margin-top:14px">
        <table class="data-table compact">
          <thead><tr><th>实例 / 地址</th><th>结果</th><th>握手耗时</th><th>触发方式</th><th>探测时间</th></tr></thead>
          <tbody>${probeRows || emptyTableRow(5, '暂无探测记录，可在实例列表点击“探测”。')}</tbody>
        </table>
      </div>
    </section>`;
}

/* ------------------------------------------------------------------ */
/* 部门                                                                */
/* ------------------------------------------------------------------ */

function departmentModal(department = null) {
  const editing = Boolean(department);
  openModal({
    title: editing ? '编辑部门' : '新建部门',
    subtitle: '部门是集群与实例的顶层归属；存在集群时不允许删除。',
    submitText: editing ? '保存修改' : '创建部门',
    body: `
      <div class="form-grid">
        <div class="field">
          <label for="dept-name">部门名称</label>
          <input id="dept-name" name="name" type="text" maxlength="100" value="${esc(department?.name || '')}" placeholder="例如：研发部" />
        </div>
        <div class="field">
          <label for="dept-code">部门编码</label>
          <input id="dept-code" name="code" type="text" maxlength="32" value="${esc(department?.code || '')}" placeholder="小写字母开头，如 rd" />
          <small class="hint">与部门名称一同唯一，长度 2-32 位。</small>
        </div>
        <div class="field span-2">
          <label for="dept-description">部门描述</label>
          <textarea id="dept-description" name="description" placeholder="可选">${esc(department?.description || '')}</textarea>
        </div>
      </div>`,
    onSubmit: async (formData) => {
      const payload = {
        name: String(formData.get('name') || '').trim(),
        code: String(formData.get('code') || '').trim().toLowerCase(),
        description: String(formData.get('description') || '').trim(),
      };
      if (!payload.name) throw new Error('请输入部门名称。');
      if (!payload.code) throw new Error('请输入部门编码。');
      if (editing) {
        await api(`/departments/${department.id}/`, { method: 'PATCH', body: payload });
        notify(`部门「${payload.name}」已更新`);
      } else {
        await api('/departments/', { method: 'POST', body: payload });
        notify(`部门「${payload.name}」已创建`);
      }
      await renderCurrentPage();
    },
  });
}

async function deleteDepartment(department, button) {
  const ok = await confirmDialog({
    title: '删除部门',
    subtitle: department.name,
    message: '删除后不可恢复。如果该部门下仍有集群、实例或历史统计数据，后端会通过 PROTECT 外键拒绝删除。',
    confirmText: '确认删除',
    danger: true,
  });
  if (!ok) return;
  try {
    await withBusy(button, async () => {
      await api(`/departments/${department.id}/`, { method: 'DELETE' });
      notify(`部门「${department.name}」已删除`);
      await renderCurrentPage();
    });
  } catch (error) {
    notify(error.message, 'error');
  }
}

async function renderDepartments(sequence) {
  const data = await api('/departments/?page_size=100');
  if (sequence !== state.renderSeq) return;
  const rows = data.results || [];
  const editable = canManage();
  const admin = isAdmin();

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-search="${esc(lower(`${row.name} ${row.code} ${row.description || ''}`))}">
      <td><span class="cell-strong">${esc(row.name)}</span><span class="cell-sub">${esc(row.description || '—')}</span></td>
      <td><span class="type-tag">${esc(row.code)}</span></td>
      <td><span class="cell-strong">${esc(row.cluster_count)}</span></td>
      <td><span class="cell-strong">${esc(row.instance_count)}</span></td>
      <td><span class="cell-muted">${esc(fmtDateTime(row.created_at))}</span></td>
      <td class="align-right">
        <div class="actions">
          ${editable ? `<button type="button" class="btn btn-ghost btn-small" data-action="edit-department" data-id="${esc(row.id)}">编辑</button>` : ''}
          ${admin ? `<button type="button" class="btn-link danger" data-action="delete-department" data-id="${esc(row.id)}">删除</button>` : ''}
        </div>
      </td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="dept-search" type="search" placeholder="搜索部门名称或编码" /></div>
      </div>
      <div class="toolbar-right">
        <span class="toolbar-note">${esc(rows.length)} 个部门</span>
        ${admin ? '<button type="button" class="btn btn-primary" id="add-department"><span>+ 新建部门</span></button>' : ''}
      </div>
    </div>
    <div class="alert">
      <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>
      <div>部门管理员只能查看和维护自己所属的部门；超级管理员可以创建、编辑和删除部门。删除前请确认部门下没有集群与实例。</div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>部门</th><th>编码</th><th>集群数</th><th>实例数</th><th>创建时间</th><th class="align-right">操作</th></tr>
          </thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="6" class="table-empty">没有符合筛选条件的部门。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="dept-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  const byId = new Map(rows.map((row) => [String(row.id), row]));
  $('#add-department')?.addEventListener('click', () => departmentModal());
  $$('[data-action="edit-department"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) departmentModal(row);
    });
  });
  $$('[data-action="delete-department"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) deleteDepartment(row, button);
    });
  });

  bindClientFilter({
    searchId: 'dept-search',
    countId: 'dept-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的部门。',
  });
}

/* ------------------------------------------------------------------ */
/* 集群                                                                */
/* ------------------------------------------------------------------ */

function clusterModal(cluster, departments) {
  const editing = Boolean(cluster);
  openModal({
    title: editing ? '编辑集群' : '新建集群',
    subtitle: '实例的数据库类型必须与所属集群一致；已有实例时不允许切换集群的数据库类型。',
    submitText: editing ? '保存修改' : '创建集群',
    body: `
      <div class="form-grid">
        <div class="field">
          <label for="cluster-name">集群名称</label>
          <input id="cluster-name" name="name" type="text" maxlength="100" value="${esc(cluster?.name || '')}" placeholder="例如：用户数据库集群" />
        </div>
        <div class="field">
          <label for="cluster-code">集群编码</label>
          <input id="cluster-code" name="code" type="text" maxlength="32" value="${esc(cluster?.code || '')}" placeholder="如 user-cluster" />
          <small class="hint">全局唯一，小写字母开头。</small>
        </div>
        <div class="field">
          <label for="cluster-department">所属部门</label>
          <select id="cluster-department" name="department">
            ${selectOptions(departments, cluster?.department, 'id', (item) => `${item.name}（${item.code}）`)}
          </select>
        </div>
        <div class="field">
          <label for="cluster-dbtype">数据库类型</label>
          <select id="cluster-dbtype" name="db_type">
            <option value="mysql"${(cluster?.db_type || 'mysql') === 'mysql' ? ' selected' : ''}>MySQL</option>
            <option value="postgresql"${cluster?.db_type === 'postgresql' ? ' selected' : ''}>PostgreSQL</option>
          </select>
          ${editing && cluster.instance_count > 0 ? '<small class="hint">该集群已有实例，切换数据库类型会被后端拒绝。</small>' : ''}
        </div>
        <div class="field span-2">
          <label for="cluster-description">集群描述</label>
          <textarea id="cluster-description" name="description" placeholder="可选">${esc(cluster?.description || '')}</textarea>
        </div>
      </div>`,
    onSubmit: async (formData) => {
      if (!departments.length) throw new Error('当前没有可选的部门，请先创建部门。');
      const payload = {
        name: String(formData.get('name') || '').trim(),
        code: String(formData.get('code') || '').trim().toLowerCase(),
        department: Number(formData.get('department')),
        db_type: String(formData.get('db_type') || 'mysql'),
        description: String(formData.get('description') || '').trim(),
      };
      if (!payload.name) throw new Error('请输入集群名称。');
      if (!payload.code) throw new Error('请输入集群编码。');
      if (!payload.department) throw new Error('请选择所属部门。');
      if (editing) {
        await api(`/clusters/${cluster.id}/`, { method: 'PATCH', body: payload });
        notify(`集群「${payload.name}」已更新`);
      } else {
        await api('/clusters/', { method: 'POST', body: payload });
        notify(`集群「${payload.name}」已创建`);
      }
      await renderCurrentPage();
    },
  });
}

async function deleteCluster(cluster, button) {
  const ok = await confirmDialog({
    title: '删除集群',
    subtitle: cluster.name,
    message: '只允许删除没有任何实例和统计快照的空集群。若仍有实例或历史统计，后端会拒绝删除。',
    confirmText: '确认删除',
    danger: true,
  });
  if (!ok) return;
  try {
    await withBusy(button, async () => {
      await api(`/clusters/${cluster.id}/`, { method: 'DELETE' });
      notify(`集群「${cluster.name}」已删除`);
      await renderCurrentPage();
    });
  } catch (error) {
    notify(error.message, 'error');
  }
}

async function renderClusters(sequence) {
  const [clustersPage, departmentsPage] = await Promise.all([
    api('/clusters/?page_size=100'),
    api('/departments/?page_size=100'),
  ]);
  if (sequence !== state.renderSeq) return;

  const rows = clustersPage.results || [];
  const departments = departmentsPage.results || [];
  const editable = canManage();

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-department="${esc(row.department)}"
        data-dbtype="${esc(row.db_type)}"
        data-search="${esc(lower(`${row.name} ${row.code} ${row.department_name} ${row.description || ''}`))}">
      <td><span class="cell-strong">${esc(row.name)}</span><span class="cell-sub">${esc(row.description || '—')}</span></td>
      <td><span class="type-tag">${esc(row.code)}</span></td>
      <td>${esc(row.department_name)}</td>
      <td>${typeTag(row.db_type, row.db_type_display)}</td>
      <td><span class="cell-strong">${esc(row.instance_count)}</span></td>
      <td><span class="cell-muted">${esc(fmtDateTime(row.created_at))}</span></td>
      <td class="align-right">
        <div class="actions">
          ${editable ? `<button type="button" class="btn btn-ghost btn-small" data-action="edit-cluster" data-id="${esc(row.id)}">编辑</button>` : ''}
          ${editable ? `<button type="button" class="btn-link danger" data-action="delete-cluster" data-id="${esc(row.id)}">删除</button>` : ''}
        </div>
      </td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="cluster-search" type="search" placeholder="搜索集群名称、编码或描述" /></div>
        <select id="cluster-dept-filter" class="filter-select" aria-label="按部门筛选">
          <option value="">全部部门</option>
          ${selectOptions(departments, '', 'id', (item) => item.name)}
        </select>
        <select id="cluster-type-filter" class="filter-select" aria-label="按数据库类型筛选">
          <option value="">全部类型</option>
          <option value="mysql">MySQL</option>
          <option value="postgresql">PostgreSQL</option>
        </select>
      </div>
      <div class="toolbar-right">
        ${editable ? '<button type="button" class="btn btn-primary" id="add-cluster"><span>+ 新建集群</span></button>' : ''}
      </div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>集群</th><th>编码</th><th>部门</th><th>数据库类型</th><th>实例数</th><th>创建时间</th><th class="align-right">操作</th></tr>
          </thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="7" class="table-empty">没有符合筛选条件的集群。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="cluster-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  const byId = new Map(rows.map((row) => [String(row.id), row]));
  $('#add-cluster')?.addEventListener('click', () => {
    if (!departments.length) {
      notify('请先创建至少一个部门。', 'info');
      return;
    }
    clusterModal(null, departments);
  });
  $$('[data-action="edit-cluster"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) clusterModal(row, departments);
    });
  });
  $$('[data-action="delete-cluster"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) deleteCluster(row, button);
    });
  });

  bindClientFilter({
    searchId: 'cluster-search',
    filters: [
      { id: 'cluster-dept-filter', attr: 'department' },
      { id: 'cluster-type-filter', attr: 'dbtype' },
    ],
    countId: 'cluster-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的集群。',
  });
}

/* ------------------------------------------------------------------ */
/* 实例                                                                */
/* ------------------------------------------------------------------ */

function instanceModal(instance, clusters, departments) {
  const editing = Boolean(instance);
  const selectedClusterId = instance?.cluster || clusters[0]?.id || '';
  const environment = instance?.environment || 'dev';
  const status = instance?.status || 'active';

  openModal({
    title: editing ? '编辑数据库实例' : '新建数据库实例',
    subtitle: '实例通过集群归属部门；数据库类型由所属集群自动决定。',
    submitText: editing ? '保存修改' : '创建实例',
    body: `
      <div class="form-grid">
        <div class="field">
          <label for="inst-name">实例名称</label>
          <input id="inst-name" name="name" type="text" maxlength="100" value="${esc(instance?.name || '')}" placeholder="例如：user-db-01" />
        </div>
        <div class="field">
          <label for="inst-port">TCP 端口</label>
          <input id="inst-port" name="port" type="number" min="1" max="65535" value="${esc(instance?.port || '')}" placeholder="3306" />
        </div>
        <div class="field">
          <label for="inst-host">主机地址</label>
          <input id="inst-host" name="host" type="text" maxlength="253" value="${esc(instance?.host || '')}" placeholder="IP 或主机名，如 10.0.0.12" />
          <small class="hint">支持 IPv4、IPv6 或可解析主机名；不允许 URL。</small>
        </div>
        <div class="field">
          <label for="inst-cluster">所属集群</label>
          <select id="inst-cluster" name="cluster">
            ${clusters.length
              ? selectOptions(clusters, selectedClusterId, 'id', (item) => `${item.name} · ${item.department_name} · ${item.db_type_display}`)
              : '<option value="">暂无集群</option>'}
          </select>
        </div>
        <div class="field">
          <label for="inst-env">环境</label>
          <select id="inst-env" name="environment">
            ${['dev', 'test', 'staging', 'prod'].map((value) => `<option value="${value}"${value === environment ? ' selected' : ''}>${esc(STATUS_LABELS[value] || value)}</option>`).join('')}
          </select>
        </div>
        <div class="field">
          <label for="inst-status">状态</label>
          <select id="inst-status" name="status">
            ${['active', 'maintenance', 'offline'].map((value) => `<option value="${value}"${value === status ? ' selected' : ''}>${esc(STATUS_LABELS[value] || value)}</option>`).join('')}
          </select>
        </div>
        <div class="field span-2">
          <label for="inst-description">描述</label>
          <textarea id="inst-description" name="description" placeholder="可选：用途、负责人等">${esc(instance?.description || '')}</textarea>
        </div>
      </div>
      <div class="checkbox-hint" id="inst-type-hint"></div>
      <label class="field-row"><input id="inst-active" name="is_active" type="checkbox"${instance?.is_active === false ? '' : ' checked'}><span>启用实例（停用后不参与定时探测与自动轮换）</span></label>
      <label class="field-row"><input id="inst-rotation" name="rotation_enabled" type="checkbox"${instance && instance.rotation_enabled === false ? '' : ' checked'}><span>启用每 12 小时自动密码轮换</span></label>`,
    onSubmit: async (formData) => {
      const clusterId = Number(formData.get('cluster'));
      const cluster = clusters.find((item) => Number(item.id) === clusterId);
      if (!cluster) throw new Error('请选择所属集群。');
      const payload = {
        name: String(formData.get('name') || '').trim(),
        host: String(formData.get('host') || '').trim(),
        port: Number(formData.get('port')),
        cluster: clusterId,
        db_type: cluster.db_type,
        environment: String(formData.get('environment') || 'dev'),
        status: String(formData.get('status') || 'active'),
        description: String(formData.get('description') || '').trim(),
        is_active: formData.get('is_active') === 'on',
        rotation_enabled: formData.get('rotation_enabled') === 'on',
      };
      if (!payload.name) throw new Error('请输入实例名称。');
      if (!payload.host) throw new Error('请输入主机地址。');
      if (!payload.port || payload.port < 1 || payload.port > 65535) throw new Error('端口必须在 1-65535 之间。');
      if (editing) {
        await api(`/instances/${instance.id}/`, { method: 'PATCH', body: payload });
        notify(`实例「${payload.name}」已更新`);
      } else {
        await api('/instances/', { method: 'POST', body: payload });
        notify(`实例「${payload.name}」已创建`);
      }
      await renderCurrentPage();
    },
  });

  const updateHint = () => {
    const select = $('#inst-cluster');
    const cluster = clusters.find((item) => Number(item.id) === Number(select?.value));
    const hint = $('#inst-type-hint');
    if (hint && cluster) {
      hint.innerHTML = `该实例将继承集群类型 ${typeTag(cluster.db_type, cluster.db_type_display)}，并归入 ${esc(cluster.department_name)}。`;
    }
  };
  $('#inst-cluster')?.addEventListener('change', updateHint);
  updateHint();
}

async function probeInstance(instance, button) {
  try {
    await withBusy(button, async () => {
      const result = await api(`/instances/${instance.id}/connectivity-check/`, { method: 'POST' });
      if (result.status === 'success') {
        notify(`TCP 连接成功，握手耗时 ${fmtMs(result.latency_ms)}（解析 IP：${result.resolved_ip || '—'}）。`, 'success', '探测成功');
      } else {
        notify(result.error_message || 'TCP 端口不可达。', 'error', '探测失败');
      }
      await renderCurrentPage();
    });
  } catch (error) {
    notify(error.message, 'error');
  }
}

async function deleteInstance(instance, button) {
  const ok = await confirmDialog({
    title: '软删除实例',
    subtitle: `${instance.name} · ${instance.host}:${instance.port}`,
    message: '实例会被标记为已删除并停用，保留历史探测、轮换记录与统计追溯。超级管理员可通过 API 执行恢复。',
    confirmText: '确认删除',
    danger: true,
  });
  if (!ok) return;
  try {
    await withBusy(button, async () => {
      await api(`/instances/${instance.id}/`, { method: 'DELETE' });
      notify(`实例「${instance.name}」已软删除`);
      await renderCurrentPage();
    });
  } catch (error) {
    notify(error.message, 'error');
  }
}

async function renderInstances(sequence) {
  const [instancesPage, clustersPage, departmentsPage] = await Promise.all([
    api('/instances/?page_size=100'),
    api('/clusters/?page_size=100'),
    api('/departments/?page_size=100'),
  ]);
  if (sequence !== state.renderSeq) return;

  const rows = instancesPage.results || [];
  const clusters = clustersPage.results || [];
  const departments = departmentsPage.results || [];
  const editable = canManage();

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-department="${esc(row.department_id)}"
        data-cluster="${esc(row.cluster)}"
        data-environment="${esc(row.environment)}"
        data-search="${esc(lower(`${row.name} ${row.host} ${row.port} ${row.cluster_name} ${row.department_name} ${row.description || ''}`))}">
      <td>
        <span class="cell-strong">${esc(row.name)}</span>
        <span class="cell-sub">${esc(row.description || '—')}</span>
      </td>
      <td><span class="cell-mono">${esc(row.host)}:${esc(row.port)}</span></td>
      <td class="cell-nowrap">${esc(row.department_name)}<span class="cell-sub">${esc(row.cluster_name)}</span></td>
      <td>${typeTag(row.db_type, row.db_type_display)}</td>
      <td>${envBadge(row.environment, row.environment_display)}</td>
      <td>
        ${statusBadge(row.status, row.status_display)}
        <div class="badges" style="margin-top:5px">
          ${row.is_active ? '' : badge('已停用', 'gray', true)}
          ${row.rotation_enabled ? badge('自动轮换', 'teal', true) : badge('不轮换', 'gray', true)}
        </div>
      </td>
      <td>${row.has_credential ? badge('已登记', 'teal', true) : badge('未登记', 'gray', true)}</td>
      <td class="align-right">
        <div class="actions">
          <button type="button" class="btn btn-soft btn-small" data-action="probe-instance" data-id="${esc(row.id)}">TCP 探测</button>
          ${editable ? `<button type="button" class="btn btn-ghost btn-small" data-action="edit-instance" data-id="${esc(row.id)}">编辑</button>` : ''}
          ${editable ? `<button type="button" class="btn-link danger" data-action="delete-instance" data-id="${esc(row.id)}">删除</button>` : ''}
        </div>
      </td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="inst-search" type="search" placeholder="搜索实例名称、主机或集群" /></div>
        <select id="inst-dept-filter" class="filter-select" aria-label="按部门筛选">
          <option value="">全部部门</option>
          ${selectOptions(departments, '', 'id', (item) => item.name)}
        </select>
        <select id="inst-cluster-filter" class="filter-select" aria-label="按集群筛选">
          <option value="">全部集群</option>
          ${selectOptions(clusters, '', 'id', (item) => item.name)}
        </select>
        <select id="inst-env-filter" class="filter-select" aria-label="按环境筛选">
          <option value="">全部环境</option>
          <option value="dev">开发环境</option>
          <option value="test">测试环境</option>
          <option value="staging">预发布环境</option>
          <option value="prod">生产环境</option>
        </select>
      </div>
      <div class="toolbar-right">
        ${editable ? '<button type="button" class="btn btn-primary" id="add-instance"><span>+ 新建实例</span></button>' : ''}
      </div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>实例</th><th>地址</th><th>组织</th><th>类型</th><th>环境</th><th>状态</th><th>凭证</th><th class="align-right">操作</th></tr>
          </thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="8" class="table-empty">没有符合筛选条件的实例。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="inst-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  const byId = new Map(rows.map((row) => [String(row.id), row]));
  $('#add-instance')?.addEventListener('click', () => {
    if (!clusters.length) {
      notify('请先创建至少一个集群。', 'info');
      return;
    }
    instanceModal(null, clusters, departments);
  });
  $$('[data-action="probe-instance"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) probeInstance(row, button);
    });
  });
  $$('[data-action="edit-instance"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) instanceModal(row, clusters, departments);
    });
  });
  $$('[data-action="delete-instance"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) deleteInstance(row, button);
    });
  });

  bindClientFilter({
    searchId: 'inst-search',
    filters: [
      { id: 'inst-dept-filter', attr: 'department' },
      { id: 'inst-cluster-filter', attr: 'cluster' },
      { id: 'inst-env-filter', attr: 'environment' },
    ],
    countId: 'inst-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的实例。',
  });
}

/* ------------------------------------------------------------------ */
/* 凭证与轮换                                                          */
/* ------------------------------------------------------------------ */

function credentialCreateModal(instanceOptions) {
  if (!instanceOptions.length) {
    notify('所有可用实例都已登记凭证，或尚未创建实例。', 'info');
    return;
  }
  openModal({
    title: '登记实例凭证',
    subtitle: '请填写目标数据库账号的当前真实密码。平台只保存 Fernet 密文，提交后无法再次查看密码。',
    submitText: '加密保存',
    body: `
      <div class="alert alert--warning">
        <svg viewBox="0 0 24 24"><path d="M12 9v4M12 17h.01"/><path d="M10.3 4.3 2.8 17a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0Z"/></svg>
        <div>登记不会修改目标库密码；请确保填写的就是目标库账号当前密码。后续“轮换”会由高权限管理账号真实修改目标库密码，并同步更新平台密文。</div>
      </div>
      <div class="form-grid">
        <div class="field span-2">
          <label for="cred-instance">实例</label>
          <select id="cred-instance" name="instance">
            ${selectOptions(instanceOptions, '', 'id', (item) => `${item.name} · ${item.host}:${item.port} · ${item.cluster_name} · ${item.db_type_display}`)}
          </select>
        </div>
        <div class="field">
          <label for="cred-username">数据库账号</label>
          <input id="cred-username" name="username" type="text" maxlength="64" placeholder="例如：app_user" autocomplete="off" />
        </div>
        <div class="field">
          <label for="cred-password">当前真实密码</label>
          <input id="cred-password" name="password" type="password" maxlength="256" placeholder="至少 8 位" autocomplete="new-password" />
          <small class="hint">只提交一次，任何 API 都不会返回明文或密文。</small>
        </div>
        <div class="field">
          <label for="cred-account-host">MySQL 账号主机</label>
          <input id="cred-account-host" name="account_host" type="text" maxlength="255" value="%" />
          <small class="hint">仅 MySQL 使用；PostgreSQL 忽略该字段。</small>
        </div>
      </div>`,
    onSubmit: async (formData) => {
      const payload = {
        instance: Number(formData.get('instance')),
        username: String(formData.get('username') || '').trim(),
        password: String(formData.get('password') || ''),
        account_host: String(formData.get('account_host') || '%').trim() || '%',
      };
      if (!payload.instance) throw new Error('请选择实例。');
      if (!payload.username) throw new Error('请输入数据库账号。');
      if (payload.password.length < 8) throw new Error('密码长度至少 8 位。');
      const credential = await api('/credentials/', { method: 'POST', body: payload });
      notify(`实例「${credential.instance_name}」的凭证已加密登记`);
      await renderCurrentPage();
    },
  });
}

async function rotateCredential(credential, button) {
  const ok = await confirmDialog({
    title: '立即轮换密码',
    subtitle: `${credential.instance_name} · ${credential.username}`,
    message: '将生成 32 位随机新密码，先使用高权限管理账号修改目标数据库密码，再用新密码真实连接验证；验证通过后加密写回平台凭证并递增版本。\n\n若验证或写回失败，凭证会进入“待人工核对”，不会盲目重试覆盖。',
    confirmText: '开始轮换',
  });
  if (!ok) return;
  try {
    await withBusy(button, async () => {
      const data = await api(`/credentials/${credential.id}/rotate/?sync=1`, { method: 'POST' });
      const result = data.result || {};
      if (result.status === 'success') {
        notify(`密码轮换成功：v${result.old_version} → v${result.new_version}，已写入加密凭证。`);
      } else {
        notify(result.error || result.reason || '轮换未完成，请查看轮换记录。', 'error');
      }
      await renderCurrentPage();
    });
  } catch (error) {
    notify(error.message, 'error');
  }
}

function reconcileCredentialModal(credential) {
  openModal({
    title: '人工核对凭证',
    subtitle: `${credential.instance_name} · ${credential.username} · 当前状态：${credential.status_display}`,
    submitText: '验证并恢复',
    body: `
      <div class="alert alert--warning">
        <svg viewBox="0 0 24 24"><path d="M12 9v4M12 17h.01"/><path d="M10.3 4.3 2.8 17a2 2 0 0 0 1.7 3h15a2 2 0 0 0 1.7-3L13.7 4.3a2 2 0 0 0-3.4 0Z"/></svg>
        <div>当轮换在“目标库已改密”之后失败时，平台密文可能与目标库真实密码不一致。请先从目标数据库确认当前真实密码并填入下方，平台会真实连接验证；验证通过后才会更新密文、递增版本并恢复为正常状态。</div>
      </div>
      <div class="field">
        <label for="reconcile-password">目标数据库当前真实密码</label>
        <input id="reconcile-password" name="password" type="password" maxlength="256" placeholder="请输入当前可连接目标库的密码" autocomplete="current-password" />
        <small class="hint">密码仅用于本次校验并加密保存，不会回显、不会写入日志，也不会出现在轮换记录中。</small>
      </div>`,
    onSubmit: async (formData) => {
      const password = String(formData.get('password') || '');
      if (!password) throw new Error('请输入目标数据库当前真实密码。');
      const data = await api(`/credentials/${credential.id}/reconcile/`, {
        method: 'POST',
        body: { password },
      });
      notify(`凭证已恢复为正常状态，版本 v${data.result.version}`);
      await renderCurrentPage();
    },
  });
}

async function renderCredentials(sequence) {
  const [credentialsPage, instancesPage] = await Promise.all([
    api('/credentials/?page_size=100'),
    api('/instances/?page_size=100'),
  ]);
  if (sequence !== state.renderSeq) return;

  const rows = credentialsPage.results || [];
  const instances = instancesPage.results || [];
  const availableInstances = instances.filter((item) => !item.has_credential);

  const rowHtml = rows.map((row) => {
    const manageable = row.rotation_enabled && row.rotation_admin_configured;
    const blocked = ['reconciliation_required', 'changing', 'verifying'].includes(row.status);
    const canRotate = ['active', 'pending', 'failed'].includes(row.status) && manageable;
    const needsReconcile = ['reconciliation_required', 'changing', 'verifying'].includes(row.status);
    return `
      <tr data-row
          data-status="${esc(row.status)}"
          data-search="${esc(lower(`${row.instance_name} ${row.host} ${row.username} ${row.department_name} ${row.status_display}`))}">
        <td>
          <span class="cell-strong">${esc(row.instance_name)}</span>
          <span class="cell-sub cell-mono">${esc(row.host)}:${esc(row.port)}</span>
          <span class="cell-sub">${esc(row.department_name)}</span>
        </td>
        <td>
          <span class="cell-strong">${esc(row.username)}</span>
          <span class="cell-sub">${esc(row.account_host)}</span>
        </td>
        <td>${typeTag(row.db_type, row.db_type_display)}</td>
        <td>
          <span class="cell-strong">v${esc(row.version)}</span>
          <span class="cell-sub">${row.rotation_enabled ? '自动轮换开启' : '自动轮换关闭'}</span>
        </td>
        <td>
          ${statusBadge(row.status, row.status_display)}
          ${!row.rotation_admin_configured ? `<span class="cell-sub">${badge('管理账号未配置', 'amber', true)}</span>` : ''}
          ${row.last_error ? `<span class="cell-sub" title="${esc(row.last_error)}">${esc(truncate(row.last_error, 34))}</span>` : ''}
        </td>
        <td>
          <span class="cell-muted">最近：${esc(fmtDateTime(row.rotated_at))}</span>
          <span class="cell-sub">下次：${esc(fmtDateTime(row.next_rotation_at))}</span>
        </td>
        <td class="align-right">
          <div class="actions">
            ${canRotate ? `<button type="button" class="btn btn-soft btn-small" data-action="rotate-credential" data-id="${esc(row.id)}">立即轮换</button>` : ''}
            ${needsReconcile ? `<button type="button" class="btn btn-ghost btn-small" data-action="reconcile-credential" data-id="${esc(row.id)}">核对恢复</button>` : ''}
            ${!canRotate && !needsReconcile ? `<span class="cell-muted">${blocked ? '待人工核对' : '不可轮换'}</span>` : ''}
          </div>
        </td>
      </tr>`;
  }).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="cred-search" type="search" placeholder="搜索实例、主机或账号" /></div>
        <select id="cred-status-filter" class="filter-select" aria-label="按凭证状态筛选">
          <option value="">全部状态</option>
          <option value="active">正常</option>
          <option value="pending">待轮换</option>
          <option value="failed">轮换失败</option>
          <option value="reconciliation_required">待人工核对</option>
          <option value="changing">修改密码中</option>
          <option value="verifying">验证中</option>
        </select>
      </div>
      <div class="toolbar-right">
        <span class="toolbar-note">${esc(rows.length)} 套已登记凭证</span>
        ${canManage() ? `<button type="button" class="btn btn-primary" id="add-credential"${availableInstances.length ? '' : ' disabled title="没有可登记凭证的实例"'}><span>+ 登记凭证</span></button>` : ''}
      </div>
    </div>
    <div class="alert">
      <svg viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 5 3.4 8.2 8 9 4.6-.8 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-5"/></svg>
      <div><strong>密码永不回显。</strong>平台使用 Fernet 对称加密保存凭证，API 不返回明文或密文；每 12 小时（00:00 / 12:00）由 Celery Beat 调度轮换。真实改密需要环境变量中的高权限管理账号，且与平台登记的账号分离。</div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>实例 / 地址</th><th>账号</th><th>类型</th><th>版本</th><th>状态</th><th>最近 / 下次轮换</th><th class="align-right">操作</th></tr>
          </thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="7" class="table-empty">没有符合筛选条件的凭证。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="cred-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  $('#add-credential')?.addEventListener('click', () => credentialCreateModal(availableInstances));
  const byId = new Map(rows.map((row) => [String(row.id), row]));
  $$('[data-action="rotate-credential"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) rotateCredential(row, button);
    });
  });
  $$('[data-action="reconcile-credential"]', els.view).forEach((button) => {
    button.addEventListener('click', () => {
      const row = byId.get(button.dataset.id);
      if (row) reconcileCredentialModal(row);
    });
  });

  bindClientFilter({
    searchId: 'cred-search',
    filters: [{ id: 'cred-status-filter', attr: 'status' }],
    countId: 'cred-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的凭证。',
  });
}

/* ------------------------------------------------------------------ */
/* 每日统计                                                            */
/* ------------------------------------------------------------------ */

function statsTableHtml(rows) {
  if (!rows.length) return emptyTableRow(5, '所选日期暂无统计快照。当天 00:00 会自动生成，也可以由超级管理员手动重算。');
  return rows.map((row) => `
    <tr>
      <td><span class="cell-strong">${esc(row.department_name)}</span><span class="cell-sub">${esc(row.department_code)}</span></td>
      <td><span class="cell-strong">${esc(row.cluster_name)}</span><span class="cell-sub">${esc(row.cluster_code)}</span></td>
      <td>${typeTag(row.db_type, row.db_type_display)}</td>
      <td class="align-right"><span class="cell-strong">${esc(row.instance_count)}</span></td>
      <td class="align-right"><span class="cell-muted">${esc(row.active_instance_count)}</span></td>
    </tr>`).join('');
}

function statsDepartmentBars(rows) {
  const map = new Map();
  rows.forEach((row) => {
    map.set(row.department_name, (map.get(row.department_name) || 0) + Number(row.instance_count || 0));
  });
  const items = Array.from(map.entries()).map(([label, count]) => ({ label, count, tone: 'blue' }));
  return barList(items, 0, '所选日期暂无部门维度数据。');
}

function paintStatistics(rows, selectedDate) {
  const todays = rows.filter((row) => row.statistic_date === selectedDate);
  const total = todays.reduce((sum, row) => sum + Number(row.instance_count || 0), 0);
  const active = todays.reduce((sum, row) => sum + Number(row.active_instance_count || 0), 0);
  const departments = new Set(todays.map((row) => row.department)).size;
  const summaryEl = $('#stats-summary');
  const barsEl = $('#stats-bars');
  const tableEl = $('#stats-table-body');
  const metaEl = $('#stats-meta');
  if (summaryEl) {
    summaryEl.innerHTML = `
      <div class="metric-box"><span>实例总数</span><strong>${esc(total)}<small>台</small></strong></div>
      <div class="metric-box"><span>启用实例</span><strong>${esc(active)}<small>台</small></strong></div>
      <div class="metric-box"><span>覆盖集群 / 部门</span><strong>${esc(todays.length)}<small>个</small> / ${esc(departments)}<small>个</small></strong></div>`;
  }
  if (barsEl) barsEl.innerHTML = statsDepartmentBars(todays);
  if (tableEl) tableEl.innerHTML = statsTableHtml(todays);
  if (metaEl) metaEl.textContent = todays.length ? `已加载 ${todays.length} 条快照` : '所选日期暂无记录';
}

async function renderStatistics(sequence) {
  const data = await api('/statistics/?page_size=100&ordering=-statistic_date');
  if (sequence !== state.renderSeq) return;
  const rows = data.results || [];
  const dates = Array.from(new Set(rows.map((row) => row.statistic_date))).sort().reverse();
  let selectedDate = state.statsDate && dates.includes(state.statsDate)
    ? state.statsDate
    : (dates[0] || localDateISO());
  const admin = isAdmin();

  els.view.innerHTML = `
    <div class="alert">
      <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>
      <div><strong>统计口径：</strong>每天 00:00 由 Celery Beat 触发，按部门 × 集群写入每日快照；实例总数包含停用但未软删除的实例，启用实例单独统计；空集群也会生成 0 值记录。手动重算会幂等覆盖所选日期。</div>
    </div>
    <div class="card">
      <div class="panel-title-row">
        <div><h2>资产统计快照</h2><p>选择日期查看；历史重算需要超级管理员权限</p></div>
        <div class="toolbar-right">
          <input id="stats-date" type="date" value="${esc(selectedDate)}" style="width:160px;height:38px;min-height:38px" aria-label="统计日期" />
          ${admin ? '<button type="button" class="btn btn-primary btn-small" id="stats-recalc">重算该日统计</button>' : ''}
        </div>
      </div>
      <div class="panel-body">
        <div class="metric-row" id="stats-summary"></div>
        <div id="stats-bars"></div>
      </div>
    </div>
    <div class="card table-card" style="margin-top:18px">
      <div class="panel-title-row">
        <div><h2>部门 × 集群明细</h2><p id="stats-meta"></p></div>
      </div>
      <div class="table-wrap" style="margin-top:14px">
        <table class="data-table">
          <thead><tr><th>部门</th><th>集群</th><th>数据库类型</th><th class="align-right">实例总数</th><th class="align-right">启用实例数</th></tr></thead>
          <tbody id="stats-table-body"></tbody>
        </table>
      </div>
    </div>`;

  paintStatistics(rows, selectedDate);
  const dateInput = $('#stats-date');
  dateInput?.addEventListener('change', () => {
    selectedDate = dateInput.value || localDateISO();
    state.statsDate = selectedDate;
    paintStatistics(rows, selectedDate);
  });

  $('#stats-recalc')?.addEventListener('click', async () => {
    const button = $('#stats-recalc');
    const targetDate = dateInput?.value || localDateISO();
    try {
      await withBusy(button, async () => {
        const result = await api('/statistics/calculate/', { method: 'POST', body: { date: targetDate } });
        state.statsDate = targetDate;
        notify(`已重算 ${result.statistic_date}：${result.records} 个集群，共 ${result.instance_count} 台实例。`);
        await renderCurrentPage();
      });
    } catch (error) {
      notify(error.message, 'error');
    }
  });
}

/* ------------------------------------------------------------------ */
/* 探测记录                                                            */
/* ------------------------------------------------------------------ */

async function renderConnectivity(sequence) {
  const data = await api('/connectivity-checks/?page_size=100');
  if (sequence !== state.renderSeq) return;
  const rows = data.results || [];

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-status="${esc(row.status)}"
        data-trigger="${esc(row.trigger_type)}"
        data-search="${esc(lower(`${row.instance_name} ${row.host} ${row.port} ${row.department_name} ${row.status_display} ${row.error_message || ''}`))}">
      <td><span class="cell-muted">${esc(fmtDateTime(row.started_at))}</span></td>
      <td><span class="cell-strong">${esc(row.instance_name)}</span><span class="cell-sub">${esc(row.department_name)} · ${esc(row.cluster_name)}</span></td>
      <td><span class="cell-mono">${esc(row.host)}:${esc(row.port)}</span>${row.resolved_ip ? `<span class="cell-sub cell-mono">→ ${esc(row.resolved_ip)}</span>` : ''}</td>
      <td>${badge(row.trigger_type_display, TRIGGER_TONES[row.trigger_type] || 'gray')}</td>
      <td>${statusBadge(row.status, row.status_display)}</td>
      <td><span class="cell-mono">${row.status === 'success' ? fmtMs(row.latency_ms) : '—'}</span></td>
      <td><span class="cell-sub" title="${esc(row.error_message || '')}">${esc(row.error_message ? truncate(row.error_message, 44) : '—')}</span></td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="probe-search" type="search" placeholder="搜索实例、地址或失败原因" /></div>
        <select id="probe-status-filter" class="filter-select" aria-label="按探测结果筛选">
          <option value="">全部结果</option>
          <option value="success">连接成功</option>
          <option value="failed">连接失败</option>
          <option value="pending">等待探测</option>
        </select>
        <select id="probe-trigger-filter" class="filter-select" aria-label="按触发方式筛选">
          <option value="">全部触发方式</option>
          <option value="manual">手动触发</option>
          <option value="scheduled">定时触发</option>
        </select>
      </div>
      <div class="toolbar-right"><span class="toolbar-note">TCP 握手成功 ≠ 数据库可登录</span></div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>开始时间</th><th>实例</th><th>地址</th><th>触发</th><th>结果</th><th>握手耗时</th><th>说明</th></tr></thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="7" class="table-empty">没有符合筛选条件的探测记录。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="probe-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  bindClientFilter({
    searchId: 'probe-search',
    filters: [
      { id: 'probe-status-filter', attr: 'status' },
      { id: 'probe-trigger-filter', attr: 'trigger' },
    ],
    countId: 'probe-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的探测记录。',
  });
}

/* ------------------------------------------------------------------ */
/* 轮换记录                                                            */
/* ------------------------------------------------------------------ */

async function renderRotations(sequence) {
  const data = await api('/rotation-logs/?page_size=100');
  if (sequence !== state.renderSeq) return;
  const rows = data.results || [];

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-status="${esc(row.status)}"
        data-trigger="${esc(row.trigger_type)}"
        data-search="${esc(lower(`${row.instance_name} ${row.host} ${row.triggered_by_username || ''} ${row.error_message || ''} ${row.status_display}`))}">
      <td><span class="cell-muted">${esc(fmtDateTime(row.started_at))}</span></td>
      <td><span class="cell-strong">${esc(row.instance_name)}</span><span class="cell-sub cell-mono">${esc(row.host)}:${esc(row.port)}</span></td>
      <td>
        ${badge(row.trigger_type_display, TRIGGER_TONES[row.trigger_type] || 'gray')}
        <span class="cell-sub">${esc(row.triggered_by_username || '系统调度')}</span>
      </td>
      <td><span class="cell-mono">v${esc(row.old_version)} → v${esc(row.new_version)}</span></td>
      <td>${statusBadge(row.status, row.status_display)}</td>
      <td><span class="cell-mono">${fmtMs(row.duration_ms)}</span></td>
      <td><span class="cell-sub" title="${esc(row.error_message || '')}">${esc(row.error_message ? truncate(row.error_message, 48) : '—')}</span></td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="alert">
      <svg viewBox="0 0 24 24"><path d="M12 3 4 6v6c0 5 3.4 8.2 8 9 4.6-.8 8-4 8-9V6l-8-3Z"/><path d="m9 12 2 2 4-5"/></svg>
      <div><strong>状态机：</strong>CHANGING → VERIFYING → ACTIVE；可确认目标库未修改的失败标记为 FAILED，可在下一窗口重试；目标库已改密但验证或平台写回失败标记为 RECONCILIATION_REQUIRED，必须通过“核对恢复”验证真实密码。轮换记录永不保存新旧密码。</div>
    </div>
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="rotation-search" type="search" placeholder="搜索实例、地址或失败原因" /></div>
        <select id="rotation-status-filter" class="filter-select" aria-label="按结果筛选">
          <option value="">全部结果</option>
          <option value="success">成功</option>
          <option value="failed">失败</option>
          <option value="reconciliation_required">待人工核对</option>
          <option value="reconciled">人工核对恢复</option>
        </select>
        <select id="rotation-trigger-filter" class="filter-select" aria-label="按触发方式筛选">
          <option value="">全部触发方式</option>
          <option value="manual">手动触发</option>
          <option value="scheduled">定时触发</option>
        </select>
      </div>
      <div class="toolbar-right"><span class="toolbar-note">每 12 小时自动轮换窗口：00:00 / 12:00</span></div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>开始时间</th><th>实例</th><th>触发</th><th>版本</th><th>结果</th><th>耗时</th><th>失败原因（已脱敏）</th></tr></thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="7" class="table-empty">暂无轮换记录，可在“凭证与轮换”中手动触发。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="rotation-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  bindClientFilter({
    searchId: 'rotation-search',
    filters: [
      { id: 'rotation-status-filter', attr: 'status' },
      { id: 'rotation-trigger-filter', attr: 'trigger' },
    ],
    countId: 'rotation-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的轮换记录。',
  });
}

/* ------------------------------------------------------------------ */
/* 请求监控                                                            */
/* ------------------------------------------------------------------ */

async function renderRequests(sequence) {
  const [logsPage, overview] = await Promise.all([
    api('/request-logs/?page_size=100'),
    api('/dashboard/overview/'),
  ]);
  if (sequence !== state.renderSeq) return;
  const rows = logsPage.results || [];
  const metrics = overview.requests_24h;

  const rowHtml = rows.map((row) => {
    const statusClass = `${Math.floor(Number(row.status_code) / 100)}xx`;
    return `
      <tr data-row
          data-method="${esc(row.method)}"
          data-class="${esc(statusClass)}"
          data-search="${esc(lower(`${row.method} ${row.path} ${row.status_code} ${row.request_id} ${row.client_ip}`))}">
        <td><span class="cell-muted">${esc(fmtDateTime(row.created_at))}</span></td>
        <td>${methodBadge(row.method)}</td>
        <td><span class="cell-mono">${esc(row.path)}</span></td>
        <td>${httpStatusBadge(row.status_code)}</td>
        <td><span class="cell-mono">${fmtMs(row.duration_ms)}</span></td>
        <td><span class="cell-mono" title="${esc(row.request_id || '')}">${esc(row.request_id ? row.request_id.slice(0, 10) : '—')}</span></td>
        <td><span class="cell-muted">${esc(row.client_ip || '—')}</span></td>
      </tr>`;
  }).join('');

  els.view.innerHTML = `
    <div class="stat-grid">
      <article class="stat-card stat-card--teal">
        <div><div class="stat-label">近 24h 请求总数</div><div class="stat-value">${esc(metrics.total)}<small>次</small></div><p class="stat-sub">全部已记录请求</p></div>
        <span class="stat-icon">${ICONS.activity}</span>
      </article>
      <article class="stat-card">
        <div><div class="stat-label">平均处理耗时</div><div class="stat-value">${esc(metrics.average_ms)}<small>ms</small></div><p class="stat-sub">Django 处理到响应返回</p></div>
        <span class="stat-icon">${ICONS.clock}</span>
      </article>
      <article class="stat-card stat-card--violet">
        <div><div class="stat-label">P95 处理耗时</div><div class="stat-value">${metrics.p95_ms === null ? '—' : esc(metrics.p95_ms)}<small>${metrics.p95_ms === null ? '' : 'ms'}</small></div><p class="stat-sub">取最近 5000 条样本</p></div>
        <span class="stat-icon">${ICONS.activity}</span>
      </article>
      <article class="stat-card stat-card--amber">
        <div><div class="stat-label">最大处理耗时</div><div class="stat-value">${esc(metrics.max_ms)}<small>ms</small></div><p class="stat-sub">用于发现慢请求</p></div>
        <span class="stat-icon">${ICONS.alert}</span>
      </article>
    </div>
    <div class="alert">
      <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>
      <div><strong>测量边界：</strong>RequestTimingMiddleware 使用 time.perf_counter() 统计 Django 处理耗时（不是客户端完整网络传输时间），并在响应头返回 X-Request-Duration-Ms 与 X-Request-ID。请求体、Authorization、密码等敏感信息不会被记录。</div>
    </div>
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="request-search" type="search" placeholder="搜索路径、请求 ID 或 IP" /></div>
        <select id="request-method-filter" class="filter-select" aria-label="按请求方法筛选">
          <option value="">全部方法</option>
          <option value="GET">GET</option>
          <option value="POST">POST</option>
          <option value="PATCH">PATCH</option>
          <option value="PUT">PUT</option>
          <option value="DELETE">DELETE</option>
        </select>
        <select id="request-class-filter" class="filter-select" aria-label="按状态码分组筛选">
          <option value="">全部状态码</option>
          <option value="2xx">2xx 成功</option>
          <option value="3xx">3xx 重定向</option>
          <option value="4xx">4xx 客户端错误</option>
          <option value="5xx">5xx 服务端错误</option>
        </select>
      </div>
      <div class="toolbar-right"><span class="toolbar-note">最近 100 条请求</span></div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>时间</th><th>方法</th><th>路径</th><th>状态码</th><th>耗时</th><th>Request ID</th><th>客户端 IP</th></tr></thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="7" class="table-empty">暂无请求日志。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="request-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  bindClientFilter({
    searchId: 'request-search',
    filters: [
      { id: 'request-method-filter', attr: 'method' },
      { id: 'request-class-filter', attr: 'class' },
    ],
    countId: 'request-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的请求日志。',
  });
}

/* ------------------------------------------------------------------ */
/* 系统评测                                                            */
/* ------------------------------------------------------------------ */

async function renderEvaluations(sequence) {
  const data = await api('/evaluations/?page_size=20');
  if (sequence !== state.renderSeq) return;
  const runs = data.results || [];
  const latest = runs[0] || null;
  const latestResults = latest?.results || [];

  const resultRows = latestResults.map((row) => `
    <tr>
      <td>
        <span class="cell-strong">${esc(row.name)}</span>
        <span class="cell-sub cell-mono">${esc(row.check_key)}</span>
      </td>
      <td>${row.passed ? badge('通过', 'green') : badge('异常', 'red')}</td>
      <td><span class="cell-sub" style="margin-top:0;color:${row.passed ? '#4b5563' : '#b91c1c'}">${esc(row.message || '—')}</span></td>
      <td><span class="cell-mono">${fmtMs(row.duration_ms)}</span></td>
    </tr>`).join('');

  const historyRows = runs.map((run) => `
    <tr>
      <td><span class="cell-muted">${esc(fmtDateTime(run.started_at))}</span></td>
      <td>
        ${badge(run.trigger_type_display, TRIGGER_TONES[run.trigger_type] || 'gray')}
        <span class="cell-sub">${esc(run.triggered_by_username || '系统调度')}</span>
      </td>
      <td><span class="cell-mono">${esc(run.total_checks - run.failed_checks)} / ${esc(run.total_checks)}</span></td>
      <td>${statusBadge(run.status, run.status_display)}</td>
      <td>
        ${badge(run.email_status_display, TONE_BY_STATUS[run.email_status] || 'gray')}
        ${run.email_error ? `<span class="cell-sub" title="${esc(run.email_error)}">${esc(truncate(run.email_error, 34))}</span>` : ''}
      </td>
      <td><span class="cell-muted">${esc(run.failed_checks ? `${run.failed_checks} 项异常` : '未发现异常')}</span></td>
    </tr>`).join('');

  const latestPanel = latest
    ? `
      <div class="metric-row evaluation-metrics" style="margin-bottom:16px">
        <div class="metric-box"><span>检查总数</span><strong>${esc(latest.total_checks)}<small>项</small></strong></div>
        <div class="metric-box"><span>异常项</span><strong>${esc(latest.failed_checks)}<small>项</small></strong></div>
        <div class="metric-box"><span>执行耗时</span><strong>${fmtMs(latest.duration_ms)}</strong></div>
        <div class="metric-box"><span>邮件状态</span><strong style="font-size:14px">${esc(latest.email_status_display)}</strong></div>
      </div>
      ${latest.email_error ? `<div class="alert alert--warning" style="margin-bottom:14px"><div>告警邮件未发送：${esc(latest.email_error)}</div></div>` : ''}
      <div class="table-wrap">
        <table class="data-table compact">
          <thead><tr><th>检查项</th><th>结果</th><th>说明</th><th>耗时</th></tr></thead>
          <tbody>${resultRows || emptyTableRow(4, '该次评测没有检查记录。')}</tbody>
        </table>
      </div>`
    : emptyState('还没有评测记录', '每小时第 15 分钟会自动执行一次评测；也可以点击右上角“立即执行评测”。');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <span class="toolbar-note">自动执行：每小时第 15 分钟 · 异常时发送邮件告警</span>
      </div>
      <div class="toolbar-right">
        <button type="button" class="btn btn-primary" id="run-evaluation">立即执行评测</button>
      </div>
    </div>
    <div class="card">
      <div class="panel-title-row">
        <div>
          <h2>最近一次评测${latest ? ` · ${esc(fmtDateTime(latest.started_at))}` : ''}</h2>
          <p>检查平台数据库、Redis、迁移、统计、受管实例连通性和凭证状态</p>
        </div>
        ${latest ? statusBadge(latest.status, latest.status_display) : ''}
      </div>
      <div class="panel-body">${latestPanel}</div>
    </div>
    <div class="card table-card" style="margin-top:18px">
      <div class="panel-title-row">
        <div><h2>评测历史</h2><p>最近 20 次评测记录</p></div>
      </div>
      <div class="table-wrap" style="margin-top:14px">
        <table class="data-table">
          <thead><tr><th>时间</th><th>触发方式</th><th>通过 / 总数</th><th>状态</th><th>邮件</th><th>说明</th></tr></thead>
          <tbody>
            ${historyRows || emptyTableRow(6, '暂无评测历史。')}
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" style="padding:11px 18px;border-top:1px solid var(--line)">
        ${esc(runs.length)} 条评测记录
      </div>
    </div>`;

  $('#run-evaluation')?.addEventListener('click', async () => {
    const button = $('#run-evaluation');
    try {
      await withBusy(button, async () => {
        const run = await api('/evaluations/run/', { method: 'POST' });
        let suffix = '';
        if (run.failed_checks > 0) {
          suffix = run.email_status === 'sent'
            ? '，告警邮件已发送。'
            : `，告警邮件未发送（${run.email_status_display}）。`;
        } else {
          suffix = '，未发现异常。';
        }
        notify(
          `评测完成：共 ${run.total_checks} 项检查，${run.failed_checks} 项异常${suffix}`,
          run.failed_checks > 0 ? 'error' : 'success',
          '系统评测',
        );
        await renderCurrentPage();
      });
    } catch (error) {
      notify(error.message, 'error');
    }
  });
}

/* ------------------------------------------------------------------ */
/* 操作审计                                                            */
/* ------------------------------------------------------------------ */

async function renderAudits(sequence) {
  const data = await api('/audit-logs/?page_size=100');
  if (sequence !== state.renderSeq) return;
  const rows = data.results || [];
  const actions = Array.from(new Set(rows.map((row) => row.action))).sort();

  const rowHtml = rows.map((row) => `
    <tr data-row
        data-action="${esc(row.action)}"
        data-search="${esc(lower(`${row.actor_username} ${row.action} ${ACTION_LABELS[row.action] || ''} ${row.summary} ${row.object_type} ${row.object_id} ${row.department_name || ''}`))}">
      <td><span class="cell-muted">${esc(fmtDateTime(row.created_at))}</span></td>
      <td>
        <span class="cell-strong">${esc(row.actor_username || '系统')}</span>
        <span class="cell-sub">${esc(row.ip_address || '—')}</span>
      </td>
      <td>${esc(ACTION_LABELS[row.action] || row.action)}<span class="cell-sub">${esc(row.action)}</span></td>
      <td>${esc(OBJECT_LABELS[row.object_type] || row.object_type)}<span class="cell-sub">#${esc(row.object_id || '—')}</span></td>
      <td>${esc(row.department_name || '—')}</td>
      <td><span class="cell-sub" style="margin-top:0;color:#4b5872">${esc(row.summary || '—')}</span></td>
    </tr>`).join('');

  els.view.innerHTML = `
    <div class="page-toolbar">
      <div class="toolbar-left">
        <div class="search-box">${ICONS.search}<input id="audit-search" type="search" placeholder="搜索操作人、动作或摘要" /></div>
        <select id="audit-action-filter" class="filter-select" aria-label="按动作筛选">
          <option value="">全部动作</option>
          ${actions.map((action) => `<option value="${esc(action)}">${esc(ACTION_LABELS[action] || action)}</option>`).join('')}
        </select>
      </div>
      <div class="toolbar-right"><span class="toolbar-note">审计日志只读；密码与 Token 不会写入 metadata</span></div>
    </div>
    <div class="card table-card">
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>时间</th><th>操作人</th><th>动作</th><th>对象</th><th>部门</th><th>摘要</th></tr></thead>
          <tbody>
            ${rowHtml}
            <tr data-empty-row hidden><td colspan="6" class="table-empty">暂无审计记录。</td></tr>
          </tbody>
        </table>
      </div>
      <div class="toolbar-note" id="audit-count" style="padding:11px 18px;border-top:1px solid var(--line)"></div>
    </div>`;

  bindClientFilter({
    searchId: 'audit-search',
    filters: [{ id: 'audit-action-filter', attr: 'action' }],
    countId: 'audit-count',
    emptyId: 'data-empty-row',
    emptyText: '没有符合筛选条件的审计记录。',
  });
}

/* ------------------------------------------------------------------ */
/* 启动与全局事件                                                       */
/* ------------------------------------------------------------------ */

function cacheElements() {
  els = {
    loginScreen: $('#login-screen'),
    loginForm: $('#login-form'),
    loginUsername: $('#login-username'),
    loginPassword: $('#login-password'),
    loginSubmit: $('#login-submit'),
    loginError: $('#login-error'),
    appShell: $('#app-shell'),
    view: $('#view'),
    sidebar: $('#sidebar'),
    sidebarOverlay: $('#sidebar-overlay'),
    menuToggle: $('#menu-toggle'),
    pageTitle: $('#page-title'),
    pageSubtitle: $('#page-subtitle'),
    refreshPage: $('#refresh-page'),
    userName: $('#user-name'),
    userRole: $('#user-role'),
    userAvatar: $('#user-avatar'),
    logoutButton: $('#logout-button'),
    toastRoot: $('#toast-root'),
    modalRoot: $('#modal-root'),
    modalForm: $('#modal-form'),
    modalTitle: $('#modal-title'),
    modalSubtitle: $('#modal-subtitle'),
    modalBody: $('#modal-body'),
    modalError: $('#modal-error'),
    modalSubmit: $('#modal-submit'),
  };
}

function bindGlobalEvents() {
  els.loginForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (els.loginSubmit.disabled) return;
    await performLogin(els.loginUsername.value.trim(), els.loginPassword.value);
  });

  els.logoutButton.addEventListener('click', handleLogout);
  els.refreshPage.addEventListener('click', () => renderCurrentPage());
  els.menuToggle.addEventListener('click', () => {
    if (els.sidebar?.classList.contains('open')) closeSidebar();
    else openSidebar();
  });
  els.sidebarOverlay.addEventListener('click', closeSidebar);
  $$('.nav-link').forEach((link) => {
    link.addEventListener('click', closeSidebar);
  });
  window.addEventListener('hashchange', handleHashChange);
}

async function boot() {
  cacheElements();
  initModal();
  bindGlobalEvents();

  if (!state.token) {
    showLogin();
    return;
  }

  try {
    const user = await api('/auth/me/');
    saveSession(state.token, user);
    enterApp();
  } catch (error) {
    clearSession();
    showLogin();
  }
}

window.addEventListener('DOMContentLoaded', boot);
