/* ─── Portfolio Manager Frontend ──────────────────────────────────────────── */

const API = '';  // same origin — FastAPI serves this

const BROKER_COLORS = {
  robinhood:   '#22c55e',
  etrade:      '#4f7cf7',
  fidelity_csv:'#f59e0b',
  manual:      '#8b93ad',
};

const BROKER_LABELS = {
  robinhood:   'Robinhood',
  etrade:      'E*TRADE',
  fidelity_csv:'Fidelity',
  manual:      'Manual',
};

// ─── State ────────────────────────────────────────────────────────────────────
const state = {
  accounts: [],
  summary: null,
  currentView: 'dashboard',
  selectedAccountId: null,
  portfolioChart: null,
  etradeAuthData: {},
  fidFiles: { positions: null, transactions: null },
  fidActiveTab: 'positions',
};

// ─── API Helpers ──────────────────────────────────────────────────────────────
async function apiFetch(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

// ─── App Object (referenced inline from HTML) ─────────────────────────────────
const app = {

  // ── Init ──────────────────────────────────────────────────────────────────
  async init() {
    this.updateMarketStatus();
    await this.loadAccounts();
    await this.loadSummary();
    this.renderDashboard();
    setInterval(() => this.updateMarketStatus(), 60_000);
  },

  async loadAccounts() {
    try {
      state.accounts = await apiFetch('/api/accounts/');
      this.renderAccountNav();
    } catch (e) {
      toast('Failed to load accounts: ' + e.message, 'error');
    }
  },

  async loadSummary() {
    try {
      state.summary = await apiFetch('/api/portfolio/summary');
    } catch (e) {
      toast('Failed to load portfolio: ' + e.message, 'error');
    }
  },

  async refresh() {
    const btn = document.getElementById('refresh-btn');
    btn.classList.add('loading');
    try {
      await this.loadAccounts();
      await this.loadSummary();
      this.renderCurrentView();
      toast('Portfolio refreshed', 'success');
    } catch (e) {
      toast('Refresh failed: ' + e.message, 'error');
    } finally {
      btn.classList.remove('loading');
    }
  },

  // ── Views ─────────────────────────────────────────────────────────────────
  showView(view, navEl) {
    state.currentView = view;
    document.querySelectorAll('#view-dashboard,#view-transactions,#view-settings')
      .forEach(el => el.style.display = 'none');
    document.getElementById('view-' + view).style.display = '';
    document.querySelectorAll('.nav-item[data-view]').forEach(el => el.classList.remove('active'));
    if (navEl) navEl.classList.add('active');

    const titles = {
      dashboard: ['Portfolio Dashboard', 'All accounts · Live prices via Yahoo Finance'],
      transactions: ['Transactions', 'Recent buy/sell history'],
      settings: ['Broker Connections', 'Connect and sync your brokerage accounts'],
    };
    document.getElementById('view-title').textContent = titles[view][0];
    document.getElementById('view-subtitle').textContent = titles[view][1];

    this.renderCurrentView();
  },

  renderCurrentView() {
    const v = state.currentView;
    if (v === 'dashboard') this.renderDashboard();
    else if (v === 'transactions') this.renderTransactions();
    else if (v === 'settings') this.renderSettings();
  },

  // ── Dashboard ─────────────────────────────────────────────────────────────
  renderDashboard() {
    const s = state.summary;
    const el = document.getElementById('view-dashboard');

    if (!s || !state.accounts.length) {
      el.innerHTML = `
        <div class="empty-state">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" style="margin-bottom:12px;opacity:0.3"><path d="M3 3h18v18H3z"/><path d="M3 9h18M9 21V9"/></svg>
          <div style="font-size:15px;font-weight:600;margin-bottom:6px;color:var(--text-secondary)">No accounts yet</div>
          <div style="margin-bottom:16px">Add your first account to get started</div>
          <button class="btn btn-primary" onclick="app.openAddAccountModal()">+ Add Account</button>
        </div>`;
      return;
    }

    const totalVal  = s.total_value;
    const totalPnL  = s.total_unrealized_pnl;
    const totalPnLp = s.total_unrealized_pnl_pct;
    const dailyPnL  = s.total_daily_pnl;
    const dailyPnLp = s.total_daily_pnl_pct;

    el.innerHTML = `
      <!-- Summary Cards -->
      <div class="summary-grid">
        <div class="total-card">
          <div class="total-label">Total Portfolio Value</div>
          <div class="total-value">${fmt$(totalVal)}</div>
          <div class="total-change">
            <span class="${pnlClass(dailyPnL)}">
              ${fmtChange$(dailyPnL)} (${fmtChangePct(dailyPnLp)}) today
            </span>
          </div>
          <div class="total-meta">${state.accounts.length} account${state.accounts.length !== 1 ? 's' : ''} · Updated ${fmtTime(s.last_updated)}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Total P&L</div>
          <div class="metric-value ${pnlClass(totalPnL)}">${fmtChange$(totalPnL)}</div>
          <div class="metric-sub ${pnlClass(totalPnLp)}">${fmtChangePct(totalPnLp)}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Today</div>
          <div class="metric-value ${pnlClass(dailyPnL)}">${fmtChange$(dailyPnL)}</div>
          <div class="metric-sub ${pnlClass(dailyPnLp)}">${fmtChangePct(dailyPnLp)}</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Invested</div>
          <div class="metric-value">${fmt$(s.total_cost)}</div>
          <div class="metric-sub">Cost basis</div>
        </div>
        <div class="metric-card">
          <div class="metric-label">Positions</div>
          <div class="metric-value">${s.accounts.reduce((n, a) => n + a.position_count, 0)}</div>
          <div class="metric-sub">across all accounts</div>
        </div>
      </div>

      <!-- Portfolio Chart -->
      <div class="chart-card">
        <div class="chart-header">
          <div class="chart-title">Portfolio Value</div>
          <div class="chart-periods">
            <button class="chart-period-btn active" onclick="app.loadChart('1mo',this)">1M</button>
            <button class="chart-period-btn" onclick="app.loadChart('3mo',this)">3M</button>
            <button class="chart-period-btn" onclick="app.loadChart('6mo',this)">6M</button>
            <button class="chart-period-btn" onclick="app.loadChart('1y',this)">1Y</button>
            <button class="chart-period-btn" onclick="app.loadChart('2y',this)">2Y</button>
          </div>
        </div>
        <canvas id="portfolio-chart"></canvas>
      </div>

      <!-- Per-account sections -->
      ${s.accounts.map(acct => this._renderAccountSection(acct)).join('')}
    `;

    this.loadChart('1mo', document.querySelector('.chart-period-btn'));
  },

  _renderAccountSection(acct) {
    const positions = acct.positions || [];
    const color = BROKER_COLORS[acct.broker] || '#8b93ad';
    return `
      <div class="account-section">
        <div class="account-header">
          <div class="account-header-left">
            <div class="account-dot" style="background:${color}"></div>
            <div class="account-name">${esc(acct.account_name)}</div>
            <div class="broker-badge">${BROKER_LABELS[acct.broker] || acct.broker}</div>
          </div>
          <div class="account-header-stats">
            <div class="stat-item">
              <div class="stat-label">Value</div>
              <div class="stat-value">${fmt$(acct.total_value)}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">Total P&L</div>
              <div class="stat-value ${pnlClass(acct.total_unrealized_pnl)}">${fmtChange$(acct.total_unrealized_pnl)}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">Today</div>
              <div class="stat-value ${pnlClass(acct.total_daily_pnl)}">${fmtChange$(acct.total_daily_pnl)}</div>
            </div>
            <div class="stat-item">
              <div class="stat-label">Return</div>
              <div class="stat-value ${pnlClass(acct.total_unrealized_pnl_pct)}">${fmtChangePct(acct.total_unrealized_pnl_pct)}</div>
            </div>
          </div>
          <div style="display:flex;gap:6px;margin-left:10px">
            <button class="btn btn-secondary btn-sm" onclick="app.openSyncModal(${acct.account_id})">Sync</button>
            <button class="btn btn-secondary btn-sm" onclick="app.openAddPositionModal(${acct.account_id})">+ Position</button>
          </div>
        </div>

        ${positions.length === 0
          ? `<div class="table-wrapper"><div class="empty-state" style="padding:24px">No positions. Add one manually or sync from broker.</div></div>`
          : `<div class="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Symbol</th>
                  <th>Shares</th>
                  <th>Avg Cost</th>
                  <th>Current Price</th>
                  <th>Market Value</th>
                  <th>Daily P&L $</th>
                  <th>Daily %</th>
                  <th>Total P&L $</th>
                  <th>Total %</th>
                </tr>
              </thead>
              <tbody>
                ${positions.map(p => this._renderPositionRow(p)).join('')}
              </tbody>
            </table>
          </div>`
        }
      </div>`;
  },

  _renderPositionRow(p) {
    const initials = p.symbol.slice(0, 2);
    return `
      <tr>
        <td>
          <div class="symbol-cell">
            <div class="symbol-icon">${initials}</div>
            <div>
              <div class="symbol-name">${esc(p.symbol)}</div>
              ${p.name ? `<div class="symbol-fullname">${esc(p.name.slice(0,30))}</div>` : ''}
            </div>
          </div>
        </td>
        <td>${fmtNum(p.shares)}</td>
        <td>${fmt$(p.avg_cost)}</td>
        <td>${p.current_price ? fmt$(p.current_price) : '<span style="color:var(--text-muted)">—</span>'}</td>
        <td>${fmt$(p.market_value)}</td>
        <td class="${pnlClass(p.daily_pnl)}">${fmtChange$(p.daily_pnl)}</td>
        <td class="${pnlClass(p.daily_pnl_pct)}"><span class="badge ${p.daily_pnl_pct >= 0 ? 'pos-bg' : 'neg-bg'}">${fmtChangePct(p.daily_pnl_pct)}</span></td>
        <td class="${pnlClass(p.unrealized_pnl)}">${fmtChange$(p.unrealized_pnl)}</td>
        <td class="${pnlClass(p.unrealized_pnl_pct)}"><span class="badge ${p.unrealized_pnl_pct >= 0 ? 'pos-bg' : 'neg-bg'}">${fmtChangePct(p.unrealized_pnl_pct)}</span></td>
      </tr>`;
  },

  // ── Chart ──────────────────────────────────────────────────────────────────
  async loadChart(period, btnEl) {
    document.querySelectorAll('.chart-period-btn').forEach(b => b.classList.remove('active'));
    if (btnEl) btnEl.classList.add('active');

    try {
      const data = await apiFetch(`/api/portfolio/history?days=${periodToDays(period)}`);
      const canvas = document.getElementById('portfolio-chart');
      if (!canvas) return;

      if (state.portfolioChart) {
        state.portfolioChart.destroy();
        state.portfolioChart = null;
      }

      if (!data.length) {
        canvas.getContext('2d').clearRect(0,0,canvas.width,canvas.height);
        return;
      }

      const labels = data.map(d => d.date);
      const values = data.map(d => d.value);
      const isPositive = values[values.length-1] >= values[0];
      const color = isPositive ? '#22c55e' : '#ef4444';

      state.portfolioChart = new Chart(canvas, {
        type: 'line',
        data: {
          labels,
          datasets: [{
            data: values,
            borderColor: color,
            borderWidth: 2,
            pointRadius: 0,
            pointHoverRadius: 4,
            fill: true,
            backgroundColor: (ctx) => {
              const gradient = ctx.chart.ctx.createLinearGradient(0, 0, 0, 200);
              gradient.addColorStop(0, color + '33');
              gradient.addColorStop(1, color + '00');
              return gradient;
            },
            tension: 0.3,
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: '#1a1e2a',
              borderColor: '#252a3a',
              borderWidth: 1,
              titleColor: '#8b93ad',
              bodyColor: '#e8ecf4',
              callbacks: {
                label: ctx => ' ' + fmt$(ctx.parsed.y)
              }
            }
          },
          scales: {
            x: { grid: { color: '#252a3a', drawBorder: false }, ticks: { color: '#555e7a', maxTicksLimit: 6, font: { size: 10 } } },
            y: { grid: { color: '#252a3a', drawBorder: false }, ticks: { color: '#555e7a', font: { size: 10 }, callback: v => '$' + fmtK(v) }, position: 'right' }
          }
        }
      });
    } catch (e) {
      console.warn('Chart load failed:', e.message);
    }
  },

  // ── Transactions ──────────────────────────────────────────────────────────
  async renderTransactions() {
    const el = document.getElementById('view-transactions');
    el.innerHTML = '<div class="loading-pulse" style="padding:20px;color:var(--text-muted)">Loading transactions…</div>';

    if (!state.accounts.length) {
      el.innerHTML = '<div class="empty-state">No accounts. Add one first.</div>';
      return;
    }

    try {
      const all = [];
      for (const acct of state.accounts) {
        const txns = await apiFetch(`/api/accounts/${acct.id}/transactions/?limit=100`);
        txns.forEach(t => { t._account = acct; });
        all.push(...txns);
      }
      all.sort((a, b) => new Date(b.transaction_date) - new Date(a.transaction_date));

      if (!all.length) {
        el.innerHTML = '<div class="empty-state">No transactions yet.</div>';
        return;
      }

      el.innerHTML = `
        <div class="table-wrapper transactions-table">
          <table>
            <thead><tr>
              <th>Date</th><th>Account</th><th>Type</th>
              <th>Symbol</th><th>Shares</th><th>Price</th>
              <th>Total</th><th>Realized P&L</th><th>Notes</th>
            </tr></thead>
            <tbody>
              ${all.map(t => `
                <tr>
                  <td>${fmtDate(t.transaction_date)}</td>
                  <td style="text-align:left">${esc(t._account.name)}</td>
                  <td style="text-align:left"><span class="badge tx-type-${t.transaction_type}">${t.transaction_type.toUpperCase()}</span></td>
                  <td style="text-align:left;font-weight:600">${esc(t.symbol)}</td>
                  <td>${fmtNum(t.shares)}</td>
                  <td>${fmt$(t.price)}</td>
                  <td>${fmt$(t.total_amount)}</td>
                  <td class="${pnlClass(t.realized_pnl)}">${t.realized_pnl != null ? fmtChange$(t.realized_pnl) : '—'}</td>
                  <td style="text-align:left;color:var(--text-muted)">${t.notes ? esc(t.notes.slice(0,40)) : '—'}</td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>`;
    } catch (e) {
      el.innerHTML = `<div class="empty-state">Error loading transactions: ${esc(e.message)}</div>`;
    }
  },

  // ── Settings / Connections ────────────────────────────────────────────────
  renderSettings() {
    const el = document.getElementById('view-settings');
    el.innerHTML = `
      <div style="max-width:700px">
        <h2 style="font-size:16px;font-weight:600;margin-bottom:16px">Connected Accounts</h2>
        ${state.accounts.length === 0
          ? `<div class="empty-state" style="background:var(--bg-card);border:1px solid var(--border);border-radius:var(--radius)">
               No accounts connected. <button class="btn btn-primary btn-sm" style="margin-left:8px" onclick="app.openAddAccountModal()">+ Add Account</button>
             </div>`
          : state.accounts.map(a => this._renderAccountSettingCard(a)).join('')
        }
        <button class="btn btn-primary" style="margin-top:16px" onclick="app.openAddAccountModal()">+ Add Account</button>

        <h2 style="font-size:16px;font-weight:600;margin:28px 0 12px">Supported Brokers</h2>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
          ${this._brokerInfoCard('Robinhood', 'robin_stocks library (unofficial but widely used). Enter username/password to sync positions and order history.', '#22c55e')}
          ${this._brokerInfoCard('E*TRADE', 'Official OAuth API via developer.etrade.com. Requires API key registration (free).', '#4f7cf7')}
          ${this._brokerInfoCard('Fidelity', 'No public API. Export portfolio CSV from Fidelity and import here. Positions + transaction history.', '#f59e0b')}
          ${this._brokerInfoCard('Manual', 'Add positions and transactions manually for any broker not listed above.', '#8b93ad')}
        </div>
      </div>`;
  },

  _renderAccountSettingCard(a) {
    const color = BROKER_COLORS[a.broker] || '#8b93ad';
    const syncedAt = a.last_synced_at ? `Last synced ${fmtDate(a.last_synced_at)}` : 'Never synced';
    return `
      <div style="background:var(--bg-card);border:1px solid var(--border);border-radius:var(--radius);padding:14px 16px;margin-bottom:10px;display:flex;align-items:center;gap:12px">
        <div class="account-dot" style="background:${color};width:10px;height:10px"></div>
        <div style="flex:1">
          <div style="font-weight:600">${esc(a.name)}</div>
          <div style="font-size:11px;color:var(--text-muted)">${BROKER_LABELS[a.broker] || a.broker} · ${syncedAt}</div>
        </div>
        <button class="btn btn-secondary btn-sm" onclick="app.openSyncModal(${a.id})">Sync</button>
        <button class="btn btn-danger btn-sm" onclick="app.deleteAccount(${a.id})">Remove</button>
      </div>`;
  },

  _brokerInfoCard(name, desc, color) {
    return `
      <div style="background:var(--bg-card);border:1px solid var(--border);border-radius:var(--radius);padding:14px">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
          <div style="width:10px;height:10px;border-radius:50%;background:${color}"></div>
          <div style="font-weight:600;font-size:13px">${name}</div>
        </div>
        <div style="font-size:12px;color:var(--text-muted)">${desc}</div>
      </div>`;
  },

  // ── Account Nav ───────────────────────────────────────────────────────────
  renderAccountNav() {
    const el = document.getElementById('account-nav-list');
    el.innerHTML = state.accounts.map(a => {
      const color = BROKER_COLORS[a.broker] || '#8b93ad';
      return `
        <div class="account-item" onclick="app.focusAccount(${a.id})">
          <div class="account-dot" style="background:${color}"></div>
          ${esc(a.name)}
        </div>`;
    }).join('');
  },

  focusAccount(id) {
    state.selectedAccountId = id;
    app.showView('dashboard', document.querySelector('.nav-item[data-view="dashboard"]'));
    setTimeout(() => {
      const el = document.querySelector(`[data-account-id="${id}"]`);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 100);
  },

  // ── Account CRUD ──────────────────────────────────────────────────────────
  openAddAccountModal() {
    this.openModal('modal-add-account');
  },

  async createAccount() {
    const name = document.getElementById('new-account-name').value.trim();
    const broker = document.getElementById('new-account-broker').value;
    if (!name) { toast('Account name is required', 'error'); return; }
    try {
      await apiFetch('/api/accounts/', { method: 'POST', body: JSON.stringify({ name, broker }) });
      this.closeModal('modal-add-account');
      toast('Account created', 'success');
      await this.loadAccounts();
      await this.loadSummary();
      this.renderCurrentView();
    } catch (e) {
      toast('Failed: ' + e.message, 'error');
    }
  },

  async deleteAccount(id) {
    if (!confirm('Remove this account and all its data?')) return;
    try {
      await apiFetch(`/api/accounts/${id}`, { method: 'DELETE' });
      toast('Account removed', 'success');
      await this.loadAccounts();
      await this.loadSummary();
      this.renderCurrentView();
    } catch (e) {
      toast('Failed: ' + e.message, 'error');
    }
  },

  // ── Position CRUD ─────────────────────────────────────────────────────────
  openAddPositionModal(accountId) {
    const sel = document.getElementById('pos-account-id');
    sel.innerHTML = state.accounts.map(a => `<option value="${a.id}" ${a.id === accountId ? 'selected' : ''}>${esc(a.name)}</option>`).join('');
    if (!state.accounts.length) { toast('Add an account first', 'error'); return; }
    this.openModal('modal-add-position');
  },

  async addPosition() {
    const accountId = +document.getElementById('pos-account-id').value;
    const symbol    = document.getElementById('pos-symbol').value.trim().toUpperCase();
    const shares    = parseFloat(document.getElementById('pos-shares').value);
    const avgCost   = parseFloat(document.getElementById('pos-avg-cost').value);
    const assetType = document.getElementById('pos-type').value;
    if (!symbol || !shares || !avgCost) { toast('Fill in all fields', 'error'); return; }
    try {
      await apiFetch(`/api/accounts/${accountId}/positions/`, {
        method: 'POST',
        body: JSON.stringify({ symbol, shares, avg_cost: avgCost, asset_type: assetType }),
      });
      this.closeModal('modal-add-position');
      toast(`${symbol} added`, 'success');
      await this.loadSummary();
      this.renderCurrentView();
    } catch (e) {
      toast('Failed: ' + e.message, 'error');
    }
  },

  // ── Broker Sync Dispatch ──────────────────────────────────────────────────
  openSyncModal(accountId) {
    const acct = state.accounts.find(a => a.id === accountId);
    if (!acct) return;
    if (acct.broker === 'robinhood') {
      document.getElementById('rh-account-id').value = accountId;
      this.openModal('modal-rh-sync');
    } else if (acct.broker === 'etrade') {
      document.getElementById('et-account-id').value = accountId;
      document.getElementById('et-step-1').style.display = '';
      document.getElementById('et-step-2').style.display = 'none';
      this.openModal('modal-etrade-auth');
    } else if (acct.broker === 'fidelity_csv') {
      document.getElementById('fid-account-id').value = accountId;
      state.fidFiles = { positions: null, transactions: null };
      this.openModal('modal-fidelity-import');
    } else {
      toast('Manual accounts: use "+ Position" to add positions directly', 'info');
    }
  },

  // ── Robinhood Sync ────────────────────────────────────────────────────────
  async syncRobinhood() {
    const accountId = +document.getElementById('rh-account-id').value;
    const username  = document.getElementById('rh-username').value.trim();
    const password  = document.getElementById('rh-password').value;
    const mfa_code  = document.getElementById('rh-mfa').value.trim() || null;
    if (!username || !password) { toast('Enter credentials', 'error'); return; }
    try {
      const r = await apiFetch(`/api/brokers/robinhood/sync/${accountId}`, {
        method: 'POST',
        body: JSON.stringify({ username, password, mfa_code }),
      });
      this.closeModal('modal-rh-sync');
      toast(`Synced ${r.positions} positions, ${r.transactions} transactions`, 'success');
      await this.loadSummary();
      this.renderCurrentView();
    } catch (e) {
      toast('Robinhood sync failed: ' + e.message, 'error');
    }
  },

  // ── E*TRADE Auth ──────────────────────────────────────────────────────────
  async etradeStep1() {
    const key    = document.getElementById('et-consumer-key').value.trim();
    const secret = document.getElementById('et-consumer-secret').value.trim();
    if (!key || !secret) { toast('Enter API credentials', 'error'); return; }
    try {
      const r = await apiFetch('/api/brokers/etrade/auth-init', {
        method: 'POST', body: JSON.stringify({ consumer_key: key, consumer_secret: secret }),
      });
      state.etradeAuthData = { consumer_key: key, consumer_secret: secret, ...r };
      document.getElementById('et-auth-url').href = r.authorization_url;
      document.getElementById('et-auth-url').textContent = r.authorization_url;
      document.getElementById('et-step-1').style.display = 'none';
      document.getElementById('et-step-2').style.display = '';
    } catch (e) {
      toast('E*TRADE auth failed: ' + e.message, 'error');
    }
  },

  async etradeStep2() {
    const accountId = +document.getElementById('et-account-id').value;
    const verifier  = document.getElementById('et-verifier').value.trim();
    if (!verifier) { toast('Enter the verifier code', 'error'); return; }
    const d = state.etradeAuthData;
    try {
      const form = new FormData();
      form.append('consumer_key', d.consumer_key);
      form.append('consumer_secret', d.consumer_secret);
      form.append('oauth_token', d.oauth_token);
      form.append('oauth_token_secret', d.oauth_token_secret);
      form.append('verifier', verifier);
      const res = await fetch(`${API}/api/brokers/etrade/auth-complete/${accountId}`, { method: 'POST', body: form });
      if (!res.ok) throw new Error((await res.json()).detail);
      this.closeModal('modal-etrade-auth');
      toast('E*TRADE connected! Use Sync to import positions.', 'success');
      await this.loadAccounts();
    } catch (e) {
      toast('E*TRADE auth failed: ' + e.message, 'error');
    }
  },

  // ── Fidelity CSV ──────────────────────────────────────────────────────────
  switchFidTab(tab, el) {
    state.fidActiveTab = tab;
    document.querySelectorAll('#modal-fidelity-import .tab').forEach(t => t.classList.remove('active'));
    el.classList.add('active');
    document.getElementById('fid-positions-tab').style.display = tab === 'positions' ? '' : 'none';
    document.getElementById('fid-transactions-tab').style.display = tab === 'transactions' ? '' : 'none';
  },

  handleFileSelect(type, input) {
    if (input.files[0]) {
      state.fidFiles[type] = input.files[0];
      document.getElementById(`fid-${type}-name`).textContent = input.files[0].name;
    }
  },

  async importFidelity() {
    const accountId = +document.getElementById('fid-account-id').value;
    let imported = false;
    try {
      if (state.fidFiles.positions) {
        const form = new FormData();
        form.append('file', state.fidFiles.positions);
        const res = await fetch(`${API}/api/brokers/fidelity/import-positions/${accountId}`, { method: 'POST', body: form });
        if (!res.ok) throw new Error((await res.json()).detail);
        const r = await res.json();
        toast(`Imported ${r.positions} positions`, 'success');
        imported = true;
      }
      if (state.fidFiles.transactions) {
        const form = new FormData();
        form.append('file', state.fidFiles.transactions);
        const res = await fetch(`${API}/api/brokers/fidelity/import-transactions/${accountId}`, { method: 'POST', body: form });
        if (!res.ok) throw new Error((await res.json()).detail);
        const r = await res.json();
        toast(`Imported ${r.transactions} transactions`, 'success');
        imported = true;
      }
      if (!imported) { toast('Select at least one CSV file', 'error'); return; }
      this.closeModal('modal-fidelity-import');
      await this.loadSummary();
      this.renderCurrentView();
    } catch (e) {
      toast('Import failed: ' + e.message, 'error');
    }
  },

  // ── Modal helpers ─────────────────────────────────────────────────────────
  openModal(id) {
    document.getElementById(id).classList.add('visible');
  },
  closeModal(id) {
    document.getElementById(id).classList.remove('visible');
  },

  // ── Market status ─────────────────────────────────────────────────────────
  updateMarketStatus() {
    const now = new Date();
    // NYSE hours: Mon-Fri 9:30am–4:00pm ET
    const ET = new Date(now.toLocaleString('en-US', { timeZone: 'America/New_York' }));
    const day = ET.getDay(); // 0=Sun, 6=Sat
    const h = ET.getHours(), m = ET.getMinutes();
    const mins = h * 60 + m;
    const isOpen = day >= 1 && day <= 5 && mins >= 570 && mins < 960; // 9:30=570, 16:00=960
    const dot = document.getElementById('market-dot');
    const txt = document.getElementById('market-status-text');
    if (dot && txt) {
      dot.className = 'market-dot ' + (isOpen ? 'open' : 'closed');
      txt.textContent = isOpen ? 'Market Open' : 'Market Closed';
    }
  },
};

// ─── Formatting Utilities ──────────────────────────────────────────────────────
function fmt$(n) {
  if (n == null) return '—';
  return '$' + Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtChange$(n) {
  if (n == null) return '—';
  const sign = n >= 0 ? '+' : '-';
  return sign + '$' + Math.abs(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtChangePct(n) {
  if (n == null) return '—';
  const sign = n >= 0 ? '+' : '';
  return sign + n.toFixed(2) + '%';
}
function fmtNum(n) {
  if (n == null) return '—';
  return n % 1 === 0 ? n.toLocaleString() : n.toFixed(4);
}
function fmtK(n) {
  if (Math.abs(n) >= 1_000_000) return (n/1_000_000).toFixed(1) + 'M';
  if (Math.abs(n) >= 1_000) return (n/1_000).toFixed(0) + 'K';
  return n.toFixed(0);
}
function fmtDate(d) {
  if (!d) return '—';
  return new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}
function fmtTime(d) {
  if (!d) return '—';
  return new Date(d).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
}
function pnlClass(n) {
  if (n == null || n === 0) return 'neu';
  return n > 0 ? 'pos' : 'neg';
}
function periodToDays(p) {
  return { '1mo': 30, '3mo': 90, '6mo': 180, '1y': 365, '2y': 730 }[p] || 365;
}
function esc(s) {
  return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ─── Toast ─────────────────────────────────────────────────────────────────────
function toast(msg, type = 'info', duration = 3500) {
  const container = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), duration);
}

// ─── Close modals on overlay click ────────────────────────────────────────────
document.querySelectorAll('.modal-overlay').forEach(overlay => {
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) overlay.classList.remove('visible');
  });
});

// ─── Boot ──────────────────────────────────────────────────────────────────────
app.init();
