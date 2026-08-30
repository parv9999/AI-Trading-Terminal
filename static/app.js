/* app.js — PrimeTrade Bot Dashboard Logic */

const API = {
  ping:    () => fetch('/api/ping').then(r => r.json()),
  account: () => fetch('/api/account').then(r => r.json()),
  orders:  (symbol) => fetch(`/api/orders${symbol ? '?symbol=' + symbol : ''}`).then(r => r.json()),
  autotraderStatus: () => fetch('/api/autotrader/status').then(r => r.json()),
  autotraderStart: () => fetch('/api/autotrader/start', { method: 'POST' }).then(r => r.json()),
  autotraderStop: () => fetch('/api/autotrader/stop', { method: 'POST' }).then(r => r.json()),
  placeOrder: async (data) => {
    const r = await fetch('/api/order', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    // Safely parse JSON — fall back to raw text if server returns HTML/plain text
    let json;
    try {
      json = await r.json();
    } catch {
      const text = await r.text();
      throw new Error(`Server error ${r.status}: ${text.substring(0, 150)}`);
    }
    if (!r.ok) {
      // FastAPI validation errors return {detail: [...]} array
      const detail = Array.isArray(json.detail)
        ? json.detail.map(d => d.msg).join(', ')
        : (json.detail || `HTTP ${r.status}`);
      throw new Error(detail);
    }
    return json;
  },
};

/* ── DOM refs ──────────────────────────────────────────────────── */
const $ = id => document.getElementById(id);

const els = {
  networkBadge:    $('networkBadge'),
  serverTime:      $('serverTime'),
  walletBalance:   $('walletBalance'),
  availableBalance: $('availableBalance'),
  unrealizedPnl:   $('unrealizedPnl'),
  openOrdersCount: $('openOrdersCount'),
  ordersTableBody: $('ordersTableBody'),
  logTerminal:     $('logTerminal'),
  toast:           $('toast'),
  orderForm:       $('orderForm'),
  orderSide:       $('orderSide'),
  symbolSelect:    $('symbolSelect'),
  typeSelect:      $('typeSelect'),
  quantityInput:   $('quantityInput'),
  priceInput:      $('priceInput'),
  stopPriceInput:  $('stopPriceInput'),
  priceGroup:      $('priceGroup'),
  stopPriceGroup:  $('stopPriceGroup'),
  dryRunCheck:     $('dryRunCheck'),
  reduceOnlyCheck: $('reduceOnlyCheck'),
  submitBtn:       $('submitBtn'),
  submitText:      $('submitText'),
  submitSpinner:   $('submitSpinner'),
  toggleBuy:       $('toggleBuy'),
  toggleSell:      $('toggleSell'),
  refreshBtn:      $('refreshBtn'),
  refreshOrdersBtn: $('refreshOrdersBtn'),
  clearLogBtn:     $('clearLogBtn'),
  btnAiStart:      $('btnAiStart'),
  btnAiStop:       $('btnAiStop'),
  aiStatusText:    $('aiStatusText'),
  aiLastSignal:    $('aiLastSignal'),
  aiPredPrice:     $('aiPredPrice'),
};

/* ── Logging ───────────────────────────────────────────────────── */
function log(message, type = 'info') {
  const entry = document.createElement('div');
  entry.className = `log-entry log-${type}`;
  const now = new Date().toLocaleTimeString('en-US', { hour12: false });
  entry.textContent = `[${now}] ${message}`;
  els.logTerminal.appendChild(entry);
  els.logTerminal.scrollTop = els.logTerminal.scrollHeight;
}

/* ── Toast ─────────────────────────────────────────────────────── */
let toastTimer;
function showToast(message, type = 'info') {
  clearTimeout(toastTimer);
  els.toast.textContent = message;
  els.toast.className = `toast ${type} show`;
  toastTimer = setTimeout(() => { els.toast.className = 'toast'; }, 4000);
}

/* ── Ping / Connection ─────────────────────────────────────────── */
async function checkConnection() {
  try {
    const data = await API.ping();
    els.networkBadge.className = 'network-badge connected';
    els.networkBadge.innerHTML = '<span class="dot"></span> Testnet Connected';
    els.serverTime.textContent = data.server_time;
    log(`Connected to Binance Futures Testnet — ${data.server_time}`, 'success');
  } catch (e) {
    els.networkBadge.className = 'network-badge error';
    els.networkBadge.innerHTML = '<span class="dot"></span> Disconnected';
    log(`Connection failed: ${e.message}`, 'error');
  }
}

/* ── Account ───────────────────────────────────────────────────── */
function setLoading(...elems) {
  elems.forEach(el => el.classList.add('loading'));
}

function clearLoading(...elems) {
  elems.forEach(el => el.classList.remove('loading'));
}

function fmt(val, decimals = 2) {
  const n = parseFloat(val);
  if (isNaN(n)) return '—';
  return n.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
}

async function loadAccount() {
  setLoading(els.walletBalance, els.availableBalance, els.unrealizedPnl);
  try {
    const data = await API.account();
    const pnl = parseFloat(data.totalUnrealizedProfit || 0);

    els.walletBalance.textContent = fmt(data.totalWalletBalance);
    els.availableBalance.textContent = fmt(data.availableBalance);
    els.unrealizedPnl.textContent = (pnl >= 0 ? '+' : '') + fmt(pnl);
    els.unrealizedPnl.style.color = pnl >= 0 ? 'var(--green)' : 'var(--red)';

    clearLoading(els.walletBalance, els.availableBalance, els.unrealizedPnl);
    log(`Account loaded — Wallet: ${fmt(data.totalWalletBalance)} USDT | Available: ${fmt(data.availableBalance)} USDT`, 'info');
  } catch (e) {
    clearLoading(els.walletBalance, els.availableBalance, els.unrealizedPnl);
    els.walletBalance.textContent = 'ERR';
    log(`Account fetch failed: ${e.message}`, 'error');
  }
}

/* ── Open Orders ───────────────────────────────────────────────── */
async function loadOrders() {
  try {
    const data = await API.orders();
    els.openOrdersCount.textContent = data.count;
    renderOrdersTable(data.orders);
  } catch (e) {
    log(`Orders fetch failed: ${e.message}`, 'error');
  }
}

function renderOrdersTable(orders) {
  if (!orders || orders.length === 0) {
    els.ordersTableBody.innerHTML = '<tr class="empty-row"><td colspan="6">No open orders</td></tr>';
    return;
  }
  els.ordersTableBody.innerHTML = orders.map(o => {
    const sideClass = o.side === 'BUY' ? 'badge-buy' : 'badge-sell';
    const price = parseFloat(o.price) > 0 ? fmt(o.price) : 'MARKET';
    return `
      <tr>
        <td>${o.symbol}</td>
        <td><span class="badge ${sideClass}">${o.side}</span></td>
        <td>${o.type}</td>
        <td>${fmt(o.origQty, 4)}</td>
        <td>${price}</td>
        <td><span class="badge badge-new">${o.status}</span></td>
      </tr>`;
  }).join('');
}

/* ── Form: Side Toggle ─────────────────────────────────────────── */
function setSide(side) {
  els.orderSide.value = side;
  els.submitText.textContent = `Place ${side} Order`;

  if (side === 'BUY') {
    els.toggleBuy.classList.add('active');
    els.toggleSell.classList.remove('active');
    els.submitBtn.classList.remove('sell');
  } else {
    els.toggleSell.classList.add('active');
    els.toggleBuy.classList.remove('active');
    els.submitBtn.classList.add('sell');
  }
}

/* ── Form: Order Type visibility ───────────────────────────────── */
function updateFormFields() {
  const type = els.typeSelect.value;
  const needsPrice = ['LIMIT', 'STOP_LIMIT'].includes(type);
  const needsStop  = ['STOP_MARKET', 'STOP_LIMIT'].includes(type);

  els.priceGroup.style.display     = needsPrice ? '' : 'none';
  els.stopPriceGroup.style.display = needsStop  ? '' : 'none';

  if (!needsPrice) els.priceInput.value = '';
  if (!needsStop)  els.stopPriceInput.value = '';
}

/* ── Form: Submit ──────────────────────────────────────────────── */
async function submitOrder(e) {
  e.preventDefault();

  const symbol   = els.symbolSelect.value;
  const side     = els.orderSide.value;
  const type     = els.typeSelect.value;
  const quantity = parseFloat(els.quantityInput.value);
  const price    = els.priceInput.value    ? parseFloat(els.priceInput.value)    : null;
  const stopPrice = els.stopPriceInput.value ? parseFloat(els.stopPriceInput.value) : null;
  const dryRun   = els.dryRunCheck.checked;
  const reduceOnly = els.reduceOnlyCheck.checked;

  if (!quantity || quantity <= 0) {
    showToast('Please enter a valid quantity', 'error');
    return;
  }

  // Set loading state
  els.submitBtn.disabled = true;
  els.submitText.style.display = 'none';
  els.submitSpinner.style.display = 'block';

  const payload = { symbol, side, type, quantity, price, stop_price: stopPrice, dry_run: dryRun, reduce_only: reduceOnly };
  log(`Submitting ${dryRun ? '[DRY RUN] ' : ''}${side} ${type} ${symbol} qty=${quantity}${price ? ' @'+price : ''}`, 'order');

  try {
    const result = await API.placeOrder(payload);
    const r = result.response;

    if (dryRun) {
      showToast(`✓ Dry run: ${side} ${type} ${symbol} validated`, 'info');
      log(`Dry run validated — ${symbol} ${side} ${type} qty=${quantity}`, 'success');
    } else if (r) {
      showToast(`✓ Order placed! ID: ${r.orderId} | Status: ${r.status}`, 'success');
      log(`Order filled ✓ — ID=${r.orderId} status=${r.status} execQty=${r.executedQty} avgPrice=${r.avgPrice || 'pending'}`, 'success');
      // Refresh account and orders after a short delay
      setTimeout(() => { loadAccount(); loadOrders(); }, 1200);
    }
  } catch (err) {
    showToast(`✗ ${err.message}`, 'error');
    log(`Order failed: ${err.message}`, 'error');
  } finally {
    els.submitBtn.disabled = false;
    els.submitText.style.display = 'block';
    els.submitSpinner.style.display = 'none';
  }
}

/* ── Event Listeners ───────────────────────────────────────────── */
els.toggleBuy.addEventListener('click',  () => setSide('BUY'));
els.toggleSell.addEventListener('click', () => setSide('SELL'));
els.typeSelect.addEventListener('change', updateFormFields);
els.orderForm.addEventListener('submit', submitOrder);

els.refreshBtn.addEventListener('click', async () => {
  await checkConnection();
  await loadAccount();
});

els.refreshOrdersBtn.addEventListener('click', loadOrders);

els.clearLogBtn.addEventListener('click', () => {
  els.logTerminal.innerHTML = '';
  log('Log cleared.', 'info');
});

/* ── Chart & Theme Globals ─────────────────────────────────────── */
let chart = null;
let candleSeries = null;
let chartWs = null;
let currentInterval = '1m';
let currentChartSymbol = 'BTCUSDT';
let dayOpenPrice = null;

/* ── Theme Toggle ──────────────────────────────────────────────── */
const themeToggleBtn = $('themeToggle');

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  themeToggleBtn.textContent = theme === 'dark' ? '☀️' : '🌙';
  themeToggleBtn.title = theme === 'dark' ? 'Switch to Light Mode' : 'Switch to Dark Mode';
  localStorage.setItem('pt-theme', theme);

  // Update chart colors if chart exists
  if (chart) {
    const isDark = theme === 'dark';
    chart.applyOptions({
      layout: {
        background: { color: isDark ? '#111110' : '#ffffff' },
        textColor:  isDark ? '#706e66' : '#908e86',
      },
      grid: {
        vertLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.05)' },
        horzLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.05)' },
      },
      rightPriceScale: { borderColor: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)' },
      timeScale:       { borderColor: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)' },
    });
  }
}

// Load saved theme or default to light
const savedTheme = localStorage.getItem('pt-theme') || 'light';
applyTheme(savedTheme);

themeToggleBtn.addEventListener('click', () => {
  const current = document.documentElement.getAttribute('data-theme');
  applyTheme(current === 'dark' ? 'light' : 'dark');
});

/* ── Live Chart ────────────────────────────────────────────────── */

/**
 * Fetch historical klines from Binance public Futures API.
 * No API key needed — this is public market data.
 */
async function fetchKlines(symbol, interval, limit = 200) {
  const url = `https://fapi.binance.com/fapi/v1/klines?symbol=${symbol}&interval=${interval}&limit=${limit}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Klines fetch failed: ${res.status}`);
  return res.json();
}

/** Convert Binance kline array to Lightweight Charts format */
function parseKlines(raw) {
  return raw.map(k => ({
    time:  Math.floor(k[0] / 1000), // ms → seconds
    open:  parseFloat(k[1]),
    high:  parseFloat(k[2]),
    low:   parseFloat(k[3]),
    close: parseFloat(k[4]),
  }));
}

/** Initialize or re-initialize the candlestick chart */
async function initChart(symbol, interval) {
  currentChartSymbol = symbol;
  currentInterval    = interval;

  // Update title
  $('chartTitle').textContent = symbol;
  $('priceSymbol').textContent = symbol;
  $('chartPrice').textContent  = '—';
  $('chartChange').textContent = '';

  // Create chart if not yet created
  if (!chart) {
    const container = $('chartContainer');
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    chart = LightweightCharts.createChart(container, {
      width:  container.clientWidth,
      height: 360,
      layout: {
        background: { color: isDark ? '#111110' : '#ffffff' },
        textColor:  isDark ? '#706e66' : '#908e86',
      },
      grid: {
        vertLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.05)' },
        horzLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.05)' },
      },
      crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
      rightPriceScale: { borderColor: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)', textColor: isDark ? '#706e66' : '#908e86' },
      timeScale: { borderColor: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.08)', textColor: isDark ? '#706e66' : '#908e86', timeVisible: true, secondsVisible: false },
      handleScroll: true,
      handleScale:  true,
    });

    candleSeries = chart.addCandlestickSeries({
      upColor:       '#22c55e',
      downColor:     '#ef4444',
      borderUpColor:   '#22c55e',
      borderDownColor: '#ef4444',
      wickUpColor:   '#22c55e',
      wickDownColor: '#ef4444',
    });

    // Resize chart when window resizes
    window.addEventListener('resize', () => {
      if (chart) chart.applyOptions({ width: $('chartContainer').clientWidth });
    });
  } else {
    // Clear existing data
    candleSeries.setData([]);
  }

  // Fetch & render historical data
  try {
    const raw  = await fetchKlines(symbol, interval);
    const bars = parseKlines(raw);
    candleSeries.setData(bars);
    chart.timeScale().fitContent();

    // Set day-open for % change calculation
    dayOpenPrice = bars.length > 0 ? bars[0].open : null;

    // Update price display from last bar
    if (bars.length > 0) updatePriceDisplay(bars[bars.length - 1].close);
    log(`Chart loaded — ${symbol} ${interval} (${bars.length} candles)`, 'info');
  } catch (err) {
    log(`Chart data error: ${err.message}`, 'error');
  }

  // Connect WebSocket for live updates
  connectChartWs(symbol, interval);
}

/** Update all price display elements */
function updatePriceDisplay(price) {
  const p = parseFloat(price);
  const fmtPrice = p.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  $('livePrice').textContent  = fmtPrice;
  $('chartPrice').textContent = fmtPrice;

  if (dayOpenPrice) {
    const pct = ((p - dayOpenPrice) / dayOpenPrice) * 100;
    const sign = pct >= 0 ? '+' : '';
    const cls  = pct >= 0 ? 'up' : 'down';
    const txt  = `${sign}${pct.toFixed(2)}%`;

    $('priceChange').textContent  = txt;
    $('priceChange').className    = `price-change ${cls}`;
    $('chartChange').textContent  = txt;
    $('chartChange').className    = `chart-change ${cls}`;
  }
}

/** Open Binance public Futures WebSocket for real-time kline updates */
function connectChartWs(symbol, interval) {
  if (chartWs) { chartWs.close(); chartWs = null; }

  const wsSymbol = symbol.toLowerCase();
  const wsUrl    = `wss://fstream.binance.com/ws/${wsSymbol}@kline_${interval}`;

  chartWs = new WebSocket(wsUrl);

  chartWs.onopen = () => {
    log(`WebSocket connected — ${symbol} live stream`, 'success');
  };

  chartWs.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    const k   = msg.k; // kline object

    const bar = {
      time:  Math.floor(k.t / 1000),
      open:  parseFloat(k.o),
      high:  parseFloat(k.h),
      low:   parseFloat(k.l),
      close: parseFloat(k.c),
    };

    if (candleSeries) candleSeries.update(bar);
    updatePriceDisplay(k.c);
  };

  chartWs.onerror = () => log(`WebSocket error for ${symbol}`, 'error');

  chartWs.onclose = () => {
    // Auto-reconnect after 3 seconds if not intentional
    if (currentChartSymbol === symbol && currentInterval === interval) {
      setTimeout(() => connectChartWs(symbol, interval), 3000);
    }
  };
}

/* ── Interval button clicks ────────────────────────────────────── */
document.querySelectorAll('.interval-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.interval-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    initChart(currentChartSymbol, btn.dataset.interval);
  });
});

/* ── Re-load chart when symbol changes ────────────────────────── */
els.symbolSelect.addEventListener('change', () => {
  initChart(els.symbolSelect.value, currentInterval);
});

/* ── Live Positions P&L ────────────────────────────────────────── */
let positionsPollTimer = null;
let entryPriceLines   = {}; // symbol -> priceLine reference
let prevPnlMap        = {}; // symbol -> last pnl value for flash detection

async function loadPositions() {
  try {
    const data = await fetch('/api/positions').then(r => r.json());
    renderPositions(data.positions || []);
    updateEntryLines(data.positions || []);
  } catch (e) {
    // Silently fail — positions are non-critical
  }
}

function renderPositions(positions) {
  const container = $('positionsContainer');
  const countEl   = $('positionsCount');

  countEl.textContent = positions.length > 0 ? positions.length : '';
  countEl.style.display = positions.length > 0 ? 'inline-flex' : 'none';

  if (positions.length === 0) {
    container.innerHTML = '<div class="empty-positions">No open positions</div>';
    return;
  }

  container.innerHTML = positions.map(p => {
    const pnl        = parseFloat(p.unrealizedPnl);
    const pct        = parseFloat(p.pnlPct);
    const isProfit   = pnl >= 0;
    const pnlClass   = isProfit ? 'profit' : 'loss';
    const cardClass  = isProfit ? 'in-profit' : 'in-loss';
    const sideClass  = p.side === 'LONG' ? 'badge-buy' : 'badge-sell';
    const sign       = pnl >= 0 ? '+' : '';
    const pctSign    = pct >= 0 ? '+' : '';

    // Liquidation proximity warning (within 10% of mark price)
    const liqDiff  = Math.abs(p.markPrice - p.liquidationPrice) / p.markPrice;
    const liqClass = liqDiff < 0.10 ? 'liq-warning' : '';

    // Flash effect if PnL changed direction
    const prevPnl    = prevPnlMap[p.symbol];
    let flashClass   = '';
    if (prevPnl !== undefined) {
      if (pnl > prevPnl) flashClass = 'flash-green';
      else if (pnl < prevPnl) flashClass = 'flash-red';
    }
    prevPnlMap[p.symbol] = pnl;

    return `
      <div class="position-card ${cardClass} ${flashClass}">
        <div class="pos-top">
          <div class="pos-symbol-group">
            <span class="pos-symbol">${p.symbol}</span>
            <span class="badge ${sideClass}">${p.side}</span>
            <span class="pos-leverage">${p.leverage}x</span>
          </div>
          <div class="pos-pnl">
            <span class="pos-pnl-value ${pnlClass}">${sign}${fmt(pnl)} USDT</span>
            <span class="pos-pnl-pct ${pnlClass}">${pctSign}${pct.toFixed(3)}%</span>
          </div>
        </div>
        <div class="pos-grid">
          <div class="pos-stat">
            <span class="pos-stat-label">Size</span>
            <span class="pos-stat-value">${fmt(p.size, 4)}</span>
          </div>
          <div class="pos-stat">
            <span class="pos-stat-label">Entry Price</span>
            <span class="pos-stat-value">${fmt(p.entryPrice)}</span>
          </div>
          <div class="pos-stat">
            <span class="pos-stat-label">Mark Price</span>
            <span class="pos-stat-value">${fmt(p.markPrice)}</span>
          </div>
          <div class="pos-stat">
            <span class="pos-stat-label">Liquidation</span>
            <span class="pos-stat-value ${liqClass}">${fmt(p.liquidationPrice)}</span>
          </div>
          <div class="pos-stat">
            <span class="pos-stat-label">Unrealized</span>
            <span class="pos-stat-value ${pnlClass}">${sign}${fmt(pnl)}</span>
          </div>
          <div class="pos-stat">
            <span class="pos-stat-label">Leverage</span>
            <span class="pos-stat-value">${p.leverage}x</span>
          </div>
        </div>
      </div>`;
  }).join('');
}

/** Draw/update entry price horizontal lines on the chart */
function updateEntryLines(positions) {
  if (!candleSeries) return;

  // Remove lines for symbols no longer in positions
  Object.keys(entryPriceLines).forEach(sym => {
    if (!positions.find(p => p.symbol === sym)) {
      try { candleSeries.removePriceLine(entryPriceLines[sym]); } catch (_) {}
      delete entryPriceLines[sym];
    }
  });

  // Add/update lines for current chart symbol
  positions.forEach(p => {
    if (p.symbol !== currentChartSymbol) return;

    const color = p.side === 'LONG' ? '#22c55e' : '#ef4444';
    const label = `${p.side} Entry @ ${fmt(p.entryPrice)}`;

    // Remove old line before redrawing (price may have changed due to averaging)
    if (entryPriceLines[p.symbol]) {
      try { candleSeries.removePriceLine(entryPriceLines[p.symbol]); } catch (_) {}
    }

    entryPriceLines[p.symbol] = candleSeries.createPriceLine({
      price:             p.entryPrice,
      color:             color,
      lineWidth:         2,
      lineStyle:         LightweightCharts.LineStyle.Dashed,
      axisLabelVisible:  true,
      title:             label,
    });
  });
}

/** Start auto-polling positions every 2 seconds */
function startPositionPolling() {
  if (positionsPollTimer) clearInterval(positionsPollTimer);
  loadPositions(); // immediate first load
  positionsPollTimer = setInterval(loadPositions, 2000);
}

/* ── AI Autotrading ────────────────────────────────────────────── */
let aiPollTimer = null;
async function loadAiStatus() {
  try {
    const data = await API.autotraderStatus();
    if (data.running) {
      els.aiStatusText.textContent = 'Running';
      els.aiStatusText.style.color = 'var(--green)';
      els.btnAiStart.classList.add('active');
      els.btnAiStop.classList.remove('active');
    } else {
      els.aiStatusText.textContent = 'Stopped';
      els.aiStatusText.style.color = 'var(--red)';
      els.btnAiStart.classList.remove('active');
      els.btnAiStop.classList.add('active');
    }

    if (data.last_prediction) {
      const sig = data.last_prediction.signal;
      els.aiLastSignal.textContent = sig;
      els.aiLastSignal.style.color = sig === 'BUY' ? 'var(--green)' : (sig === 'SELL' ? 'var(--red)' : '');
      els.aiPredPrice.textContent = fmt(data.last_prediction.predicted_price);
      
      const conf = data.last_prediction.confidence;
      if (conf !== undefined && $('aiConfidence')) {
        $('aiConfidence').textContent = conf.toFixed(2) + '%';
        $('aiConfidence').style.color = conf > 80 ? 'var(--green)' : 'var(--yellow)';
      }
      
      if (data.last_prediction.xgb_prediction !== undefined && $('aiDiagnostics')) {
        $('aiDiagnostics').style.display = 'block';
        $('diagXgb').innerHTML = `${fmt(data.last_prediction.xgb_prediction)} <span style="color:var(--green); font-size:0.9em; margin-left:5px;">(🟢 Online)</span>`;
        $('diagRf').innerHTML = `${fmt(data.last_prediction.rf_prediction)} <span style="color:var(--green); font-size:0.9em; margin-left:5px;">(🟢 Online)</span>`;
        const variance = Math.abs(data.last_prediction.xgb_prediction - data.last_prediction.rf_prediction);
        $('diagVariance').textContent = `$${fmt(variance)} variance`;
      }
    }
    
    // Draw markers
    if (data.signal_history && candleSeries) {
      // deduplicate markers by time just in case
      const unique = data.signal_history.filter((v,i,a)=>a.findIndex(t=>(t.time === v.time))===i);
      try { candleSeries.setMarkers(unique); } catch (e) {}
    }
    
    // Draw PnL Chart
    if (data.pnl_history && data.pnl_history.length > 0 && typeof Plotly !== 'undefined' && $('pnlChartContainer')) {
      const x = data.pnl_history.map(d => new Date(d.time * 1000));
      const y = data.pnl_history.map(d => d.value);
      
      const trace = {
        x: x,
        y: y,
        type: 'scatter',
        mode: 'lines',
        line: { color: '#2962ff', width: 2 },
        fill: 'tozeroy',
        fillcolor: 'rgba(41, 98, 255, 0.1)'
      };
      
      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      const layout = {
        margin: { t: 10, b: 20, l: 40, r: 10 },
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
        xaxis: { gridcolor: isDark ? '#30363d' : '#e0e3eb', tickfont: {color: isDark ? '#8b949e' : '#787b86'} },
        yaxis: { gridcolor: isDark ? '#30363d' : '#e0e3eb', tickfont: {color: isDark ? '#8b949e' : '#787b86'} },
      };
      
      Plotly.react('pnlChartContainer', [trace], layout, {displayModeBar: false});
    }
  } catch (e) {
    // Silent fail
  }
}

function startAiPolling() {
  if (aiPollTimer) clearInterval(aiPollTimer);
  loadAiStatus();
  aiPollTimer = setInterval(loadAiStatus, 3000);
}

els.btnAiStart.addEventListener('click', async () => {
  try {
    await API.autotraderStart();
    showToast('AI Autotrading started', 'success');
    log('AI Autotrading started', 'success');
    loadAiStatus();
  } catch (e) {
    showToast('Failed to start AI', 'error');
  }
});

els.btnAiStop.addEventListener('click', async () => {
  try {
    await API.autotraderStop();
    showToast('AI Autotrading stopped', 'info');
    log('AI Autotrading stopped', 'info');
    loadAiStatus();
  } catch (e) {
    showToast('Failed to stop AI', 'error');
  }
});

/* ── New Institutional Features Polling ────────────────────────────────────────────── */
async function pollOrderbook() {
  try {
    const data = await fetch('/api/orderbook?symbol=' + currentChartSymbol).then(r => r.json());
    const asksBody = $('orderbookAsks');
    const bidsBody = $('orderbookBids');
    if (!asksBody || !bidsBody || !data.asks || !data.bids) return;
    
    const asks = data.asks.slice(0, 15).reverse();
    const bids = data.bids.slice(0, 15);
    
    let asksHtml = ''; let asksTotal = 0;
    asks.forEach(a => {
      const p = parseFloat(a[0]); const q = parseFloat(a[1]); asksTotal += q;
      asksHtml += `<tr><td>${p.toFixed(2)}</td><td>${q.toFixed(4)}</td><td>${asksTotal.toFixed(4)}</td></tr>`;
    });
    asksBody.innerHTML = asksHtml;

    let bidsHtml = ''; let bidsTotal = 0;
    bids.forEach(b => {
      const p = parseFloat(b[0]); const q = parseFloat(b[1]); bidsTotal += q;
      bidsHtml += `<tr><td>${p.toFixed(2)}</td><td>${q.toFixed(4)}</td><td>${bidsTotal.toFixed(4)}</td></tr>`;
    });
    bidsBody.innerHTML = bidsHtml;
  } catch (e) {}
}

async function pollNews() {
  try {
    const data = await fetch('/api/news').then(r => r.json());
    const container = $('newsTickerContainer');
    if (!container || !data.headlines || data.headlines.length === 0) return;
    
    const sentiment = data.average_score >= 0 ? 'BULLISH' : 'BEARISH';
    const color = data.average_score >= 0 ? 'var(--green)' : 'var(--red)';
    
    let html = `<span style="color:${color}; font-weight:bold; margin-right:20px;">[Avg Score: ${data.average_score.toFixed(2)} ${sentiment}]</span>`;
    
    if ($('diagBert')) {
      $('diagBert').innerHTML = `${sentiment} (${data.average_score.toFixed(2)}) <span style="color:var(--green); font-size:0.9em; margin-left:5px;">(🟢 Online)</span>`;
    }
    
    data.headlines.forEach(h => {
      const hColor = h.score >= 0 ? 'var(--green)' : 'var(--red)';
      html += `<span style="color:${hColor}; margin-right:5px;">[${h.score > 0 ? '+' : ''}${h.score.toFixed(2)}]</span><span style="margin-right: 30px;">${h.text}</span>`;
    });
    
    container.innerHTML = `<marquee scrollamount="4">${html}</marquee>`;
  } catch (e) {}
}

/* ── Init ──────────────────────────────────────────────────────── */
(async function init() {
  updateFormFields();
  await checkConnection();
  await loadAccount();
  await loadOrders();
  await initChart('BTCUSDT', '1m');
  startPositionPolling();
  startAiPolling();
  setInterval(pollOrderbook, 2000);
  setInterval(pollNews, 30000);
  pollOrderbook();
  pollNews();
  setupChatbot();
})();

/* ── LangChain Chatbot ─────────────────────────────────────────── */
function setupChatbot() {
  const btn = $('chatSendBtn');
  const input = $('chatInput');
  if (!btn || !input) return;
  
  btn.addEventListener('click', sendChatMessage);
  input.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendChatMessage();
  });
}

async function sendChatMessage() {
  const input = $('chatInput');
  const history = $('chatHistory');
  const msg = input.value.trim();
  if (!msg) return;
  
  // Append user msg
  history.innerHTML += `<div style="align-self: flex-end; background: var(--blue); color: white; padding: 8px 12px; border-radius: 4px; max-width: 80%;"><strong>You:</strong> ${msg}</div>`;
  input.value = '';
  history.scrollTop = history.scrollHeight;
  
  // Append loading
  const loaderId = 'loader_' + Date.now();
  history.innerHTML += `<div id="${loaderId}" style="align-self: flex-start; background: var(--bg2); padding: 8px 12px; border-radius: 4px; border: 1px solid var(--border-color);"><em>AI is thinking...</em></div>`;
  history.scrollTop = history.scrollHeight;
  
  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg })
    });
    const data = await res.json();
    
    $(loaderId).remove();
    // Convert newlines to <br> for HTML rendering
    const formattedRes = data.response.replace(/\n/g, '<br>');
    history.innerHTML += `<div style="align-self: flex-start; background: var(--bg2); padding: 8px 12px; border-radius: 4px; max-width: 90%; border: 1px solid var(--border-color); line-height: 1.4;"><strong>AI Analyst:</strong><br>${formattedRes}</div>`;
  } catch (e) {
    $(loaderId).remove();
    history.innerHTML += `<div style="align-self: flex-start; color: var(--red); padding: 8px 12px;">Error connecting to AI Analyst.</div>`;
  }
  history.scrollTop = history.scrollHeight;
}


