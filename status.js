'use strict';

const el = (id) => document.getElementById(id);
const put = (id, value) => { el(id).textContent = value; };
const number = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 1 });
const dateTime = new Intl.DateTimeFormat('id-ID', {
  timeZone: 'Asia/Jakarta', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit'
});
let timer;
let loading = false;
let history = [];

const date = (value) => dateTime.format(new Date(value)) + ' WIB';

function bytes(value) {
  if (value >= 1073741824) return number.format(value / 1073741824) + ' GiB';
  return number.format(value / 1048576) + ' MiB';
}

function speed(value) {
  if (value >= 1000000) return number.format(value / 1000000) + ' Mbps';
  if (value >= 1000) return number.format(value / 1000) + ' kbps';
  return number.format(value) + ' bps';
}

function metric(name, value) {
  put(name, number.format(value) + '%');
  el(name + '-bar').value = value;
}

function status(label, tone) {
  el('state').className = 'pill ' + tone;
  put('state-label', label);
}

function chart() {
  const canvas = el('chart');
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const ctx = canvas.getContext('2d');
  ctx.scale(ratio, ratio);
  const peak = Math.max(1000, ...history.flat());
  const scale = Math.pow(10, Math.floor(Math.log10(peak)));
  const top = Math.ceil(peak / scale) * scale;
  const pad = 10;
  ctx.strokeStyle = '#253147';
  for (let i = 0; i <= 4; i += 1) {
    const y = pad + i * (height - 2 * pad) / 4;
    ctx.beginPath();
    ctx.moveTo(pad, y);
    ctx.lineTo(width - pad, y);
    ctx.stroke();
  }
  ['#67e9c2', '#82aefa'].forEach((color, channel) => {
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    history.forEach((pair, index) => {
      const x = width - pad - (history.length - index - 1) * (width - 2 * pad) / 119;
      const y = height - pad - pair[channel] / top * (height - 2 * pad);
      if (history.length === 1) {
        ctx.arc(x, y, 3, 0, Math.PI * 2);
        ctx.fill();
      } else if (index === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
  put('chart-scale', 'Skala 0 – ' + speed(top));
}

function services(rows) {
  if (!rows.length) return;
  const list = el('services');
  list.replaceChildren();
  for (const row of rows) {
    const item = document.createElement('li');
    item.className = 'check';
    const info = document.createElement('div');
    const label = document.createElement('strong');
    label.textContent = row.name;
    const detail = document.createElement('small');
    detail.className = 'mono';
    detail.textContent = row.endpoint;
    info.append(label, detail);
    const result = document.createElement('div');
    result.className = 'check-status';
    const state = document.createElement('strong');
    state.className = row.online ? 'ok' : 'warn';
    state.textContent = row.status === null ? 'Tidak merespons' : 'HTTP ' + row.status;
    const latency = document.createElement('small');
    latency.textContent = row.latency_ms === null ? '—' : number.format(row.latency_ms) + ' ms';
    result.title = 'Terakhir dicek ' + date(row.checked_at);
    result.append(state, latency);
    item.append(info, result);
    list.append(item);
  }
}

async function refresh() {
  if (loading) return;
  loading = true;
  const button = el('refresh');
  button.disabled = true;
  try {
    const response = await fetch('/api/status', { cache: 'no-store', signal: AbortSignal.timeout(6000) });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    const data = await response.json();
    const stamp = new Date(data.time);
    if (!Number.isFinite(stamp.getTime()) || Date.now() - stamp.getTime() > 25000) {
      status('Data VPS terlambat', 'warn');
      return;
    }
    const warning = data.services.some((row) => !row.online);
    status(warning ? 'Periksa aplikasi' : 'VPS aktif', warning ? 'warn' : 'ok');
    put('updated', 'Pembaruan ' + date(stamp));
    metric('cpu', data.cpu);
    put('cpu-info', data.cores + ' vCPU · Load ' + data.load.map((value) => value.toFixed(2)).join(' / '));
    metric('ram', 100 * data.ram_used / data.ram_total);
    put('ram-info', bytes(data.ram_used) + ' / ' + bytes(data.ram_total));
    put('swap-info', 'Swap ' + bytes(data.swap_used) + ' / ' + bytes(data.swap_total));
    metric('disk', data.disk_percent);
    put('disk-info', bytes(data.disk_available) + ' tersedia');
    const minutes = Math.floor(data.uptime / 60);
    const days = Math.floor(minutes / 1440);
    const hours = Math.floor(minutes / 60) % 24;
    put('uptime', (days ? days + ' h ' : '') + hours + ' j ' + minutes % 60 + ' m');
    put('boot', 'Boot ' + date(stamp.getTime() - 1000 * data.uptime));
    put('network-interface', data.interface);
    put('rx', speed(data.rx));
    put('tx', speed(data.tx));
    put('rx-total', bytes(data.rx_bytes) + ' sejak interface aktif');
    put('tx-total', bytes(data.tx_bytes) + ' sejak interface aktif');
    history = data.history;
    chart();
    services(data.services);
  } catch {
    status('Data VPS belum tersedia', 'warn');
  } finally {
    loading = false;
    button.disabled = false;
  }
}

el('refresh').addEventListener('click', refresh);
el('poll').addEventListener('change', () => {
  window.clearInterval(timer);
  const delay = Number(el('poll').value);
  if (delay) {
    refresh();
    timer = window.setInterval(refresh, delay);
  }
});
window.addEventListener('resize', chart);
refresh();
timer = window.setInterval(refresh, 5000);
