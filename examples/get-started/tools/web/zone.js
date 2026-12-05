'use strict';

// Audience-facing view: which side of the fan is disturbed right now, with a
// fan diagram, a 60 s trace of each link's score and that link's current
// subcarrier pattern.  All of it is drawn from the zone part of /api/stream;
// nothing here decides anything.

const badge = document.getElementById('badge');
const linksBadge = document.getElementById('links-badge');
const stateEl = document.getElementById('state');
const subEl = document.getElementById('sub');
const zonesEl = document.getElementById('zones');
const fanEl = document.getElementById('fan');
const thresholdEl = document.getElementById('threshold');
const uptimeEl = document.getElementById('uptime');
const thresholdInput = document.getElementById('threshold-input');
const applyButton = document.getElementById('threshold-apply');
const applyNote = document.getElementById('apply-note');

const params = new URLSearchParams(location.search);
const labels = (params.get('labels') || '')
  .split(',').map((s) => s.trim()).filter(Boolean);
const centerLabel = params.get('center') || '中央';

const HISTORY_POINTS = 300;      // 60 s at 5 fps
const LINK_COLORS = ['--c1', '--c2', '--c3', '--c4'];
const combinedCanvas = document.getElementById('combined');
const combinedCtx = combinedCanvas.getContext('2d');
const legendEl = document.getElementById('legend');
let legendKey = '';
const RENDER_MS = 200;

const cards = new Map();          // link name -> {card, trace, wave, history}
const wedges = new Map();         // link name -> <path>
let latest = null;
let fanCount = -1;

function labelFor(name, index) {
  return labels[index] || name;
}

// --- fan diagram ---------------------------------------------------------

function buildFan(names) {
  const width = 300;
  const height = 200;
  const cx = width / 2;
  const cy = height - 8;
  const r = 168;
  const inner = 26;
  fanEl.innerHTML = '';
  wedges.clear();

  // The receiver sits at the centre of the arc; each transmitter owns one
  // wedge of the half circle, in the same order as the link names.
  const step = Math.PI / Math.max(names.length, 1);
  names.forEach((name, index) => {
    const a0 = Math.PI + index * step;
    const a1 = a0 + step;
    const p0 = [cx + r * Math.cos(a0), cy + r * Math.sin(a0)];
    const p1 = [cx + r * Math.cos(a1), cy + r * Math.sin(a1)];
    const i0 = [cx + inner * Math.cos(a0), cy + inner * Math.sin(a0)];
    const i1 = [cx + inner * Math.cos(a1), cy + inner * Math.sin(a1)];
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', `M ${i0[0]} ${i0[1]} L ${p0[0]} ${p0[1]} ` +
      `A ${r} ${r} 0 0 1 ${p1[0]} ${p1[1]} L ${i1[0]} ${i1[1]} ` +
      `A ${inner} ${inner} 0 0 0 ${i0[0]} ${i0[1]} Z`);
    path.setAttribute('stroke', 'currentColor');
    path.setAttribute('stroke-width', '1');
    fanEl.appendChild(path);
    wedges.set(name, path);

    const mid = (a0 + a1) / 2;
    const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
    text.setAttribute('x', cx + (r * 0.66) * Math.cos(mid));
    text.setAttribute('y', cy + (r * 0.66) * Math.sin(mid));
    text.setAttribute('text-anchor', 'middle');
    text.setAttribute('dominant-baseline', 'middle');
    text.setAttribute('font-size', '15');
    text.setAttribute('fill', 'currentColor');
    text.textContent = labelFor(name, index);
    fanEl.appendChild(text);
  });

  const rx = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  rx.setAttribute('cx', cx);
  rx.setAttribute('cy', cy);
  rx.setAttribute('r', 7);
  rx.setAttribute('fill', 'currentColor');
  fanEl.appendChild(rx);

  const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
  label.setAttribute('x', cx);
  label.setAttribute('y', cy + 22);
  label.setAttribute('text-anchor', 'middle');
  label.setAttribute('font-size', '11');
  label.setAttribute('fill', 'currentColor');
  label.setAttribute('opacity', '0.6');
  label.textContent = 'RX';
  fanEl.appendChild(label);
}

function paintFan(links, sector, threshold) {
  links.forEach((link) => {
    const path = wedges.get(link.name);
    if (!path) return;
    const active = sector === link.name;
    const strong = Math.min(1, (link.z || 0) / (threshold * 2));
    // Through style, not the presentation attribute: var() is a CSS value and
    // SVG attributes do not resolve it.
    path.style.fill = active ? 'var(--accent)' : 'var(--line)';
    path.style.fillOpacity = active ? '0.75' : String(0.15 + 0.35 * strong);
    path.style.opacity = link.alive === false ? '0.35' : '1';
    path.style.strokeDasharray = link.alive === false ? '4 3' : '';
  });
}

// --- per-link cards ------------------------------------------------------

function ensureCard(name, index) {
  if (cards.has(name)) return cards.get(name);
  const card = document.createElement('article');
  card.className = 'zone';
  card.innerHTML =
    '<h2><span class="label"></span><span class="tag"></span></h2>' +
    '<div class="meta"></div>' +
    '<div class="bar"><span></span></div>' +
    '<canvas class="trace" width="320" height="96"></canvas>' +
    '<canvas class="wf" width="320" height="68"></canvas>';
  card.querySelector('.label').textContent = labelFor(name, index);
  card.querySelector('.tag').textContent = name;
  zonesEl.appendChild(card);
  const entry = {
    card,
    label: card.querySelector('.label'),
    meta: card.querySelector('.meta'),
    bar: card.querySelector('.bar span'),
    trace: card.querySelector('.trace').getContext('2d'),
    wave: card.querySelector('.wf').getContext('2d'),
    history: [],
  };
  cards.set(name, entry);
  return entry;
}

function css(name) {
  return getComputedStyle(document.documentElement)
    .getPropertyValue(name).trim();
}

function fitCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const width = Math.max(1, Math.round(canvas.clientWidth * dpr));
  const height = Math.max(1, Math.round(canvas.clientHeight * dpr));
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
  }
  return dpr;
}

function drawTrace(ctx, history, threshold) {
  fitCanvas(ctx.canvas);
  const { width, height } = ctx.canvas;
  ctx.clearRect(0, 0, width, height);
  const max = Math.max(threshold * 2, ...history, 1);
  // threshold line
  ctx.strokeStyle = css('--line') || '#ccc';
  ctx.lineWidth = 1;
  const yT = height - (threshold / max) * height;
  ctx.beginPath();
  ctx.moveTo(0, yT);
  ctx.lineTo(width, yT);
  ctx.stroke();
  if (history.length < 2) return;
  ctx.strokeStyle = css('--accent') || '#2f6df6';
  ctx.lineWidth = 2;
  ctx.beginPath();
  history.forEach((value, index) => {
    const x = (index / (HISTORY_POINTS - 1)) * width;
    const y = height - Math.min(1, value / max) * height;
    if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

function drawWave(ctx, wave) {
  fitCanvas(ctx.canvas);
  const { width, height } = ctx.canvas;
  ctx.clearRect(0, 0, width, height);
  if (!wave || wave.length < 2) return;
  const min = Math.min(...wave);
  const max = Math.max(...wave);
  const span = Math.max(max - min, 1e-6);
  ctx.strokeStyle = css('--warm') || '#e08b2f';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  wave.forEach((value, index) => {
    const x = (index / (wave.length - 1)) * width;
    const y = height - ((value - min) / span) * (height - 4) - 2;
    if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

function drawCombined(names, threshold) {
  fitCanvas(combinedCanvas);
  const { width, height } = combinedCanvas;
  const ctx = combinedCtx;
  ctx.clearRect(0, 0, width, height);

  const series = names.map((name) => cards.get(name)?.history || []);
  const peak = Math.max(threshold * 2, ...series.flat(), 1);

  ctx.strokeStyle = css('--line') || '#ccc';
  ctx.lineWidth = 1;
  ctx.setLineDash([6, 6]);
  const yT = height - (threshold / peak) * height;
  ctx.beginPath();
  ctx.moveTo(0, yT);
  ctx.lineTo(width, yT);
  ctx.stroke();
  ctx.setLineDash([]);

  names.forEach((name, index) => {
    const history = series[index];
    if (history.length < 2) return;
    ctx.strokeStyle = css(LINK_COLORS[index % LINK_COLORS.length]) || '#888';
    ctx.lineWidth = 2;
    ctx.beginPath();
    history.forEach((value, i) => {
      const x = (i / (HISTORY_POINTS - 1)) * width;
      const y = height - Math.min(1, value / peak) * height;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
}

function drawLegend(names, labelsFor) {
  const key = names.join(',');
  if (key === legendKey) return;
  legendKey = key;
  legendEl.innerHTML = '';
  names.forEach((name, index) => {
    const item = document.createElement('span');
    item.innerHTML = '<i style="background:var(' +
      LINK_COLORS[index % LINK_COLORS.length] + ')"></i>' +
      labelsFor(name, index) + '（' + name + '）';
    legendEl.appendChild(item);
  });
}

function render(zone) {
  const links = zone.links || [];
  if (!links.length) {
    stateEl.textContent = '—';
    stateEl.className = 'state idle';
    subEl.textContent = 'リンクがまだ見つかりません（TX の電源と MAC 接頭辞を確認してください）';
    return;
  }

  linksBadge.textContent = links.length + ' 本のリンク';
  if (links.length !== fanCount) {
    buildFan(links.map((link) => link.name));
    fanCount = links.length;
  }
  paintFan(links, zone.sector, zone.threshold || 3);

  links.forEach((link, index) => {
    const entry = ensureCard(link.name, index);
    entry.history.push(link.z || 0);
    if (entry.history.length > HISTORY_POINTS) entry.history.shift();

    entry.card.classList.toggle('hot', zone.sector === link.name);
    entry.card.classList.toggle('down', link.alive === false);
    entry.meta.textContent = link.alive === false
      ? '受信が止まっています（TX の電源を確認）'
      : `${(link.z || 0).toFixed(1)} σ ・ motion ${(link.motion || 0).toFixed(3)} ・ RSSI ${link.rssi}`;
    entry.bar.style.width = Math.min(100, Math.max(0,
      ((link.z || 0) / Math.max((zone.threshold || 3) * 2, 1)) * 100)).toFixed(1) + '%';
    drawTrace(entry.trace, entry.history, zone.threshold || 3);
    drawWave(entry.wave, link.wave);
  });

  if (zone.sector === 'CENTER') {
    stateEl.textContent = centerLabel;
    stateEl.className = 'state active';
    subEl.textContent = '両方のリンクが同じくらい乱れています（中央）';
  } else if (zone.sector) {
    const index = links.findIndex((link) => link.name === zone.sector);
    stateEl.textContent = labelFor(zone.sector, index);
    stateEl.className = 'state active';
    subEl.textContent = `${Math.round((zone.confidence || 0) * 100)}% の確からしさ（${zone.since} 秒）`;
  } else {
    stateEl.textContent = 'だれもいない';
    stateEl.className = 'state idle';
    subEl.textContent = 'どのリンクも基準から動いていません';
  }
  drawCombined(links.map((link) => link.name), zone.threshold || 3);
  drawLegend(links.map((link) => link.name), labelFor);
  thresholdEl.textContent = 'しきい値 ' + (zone.threshold || 3).toFixed(1) + ' σ';
  if (thresholdInput && document.activeElement !== thresholdInput) {
    thresholdInput.value = (zone.threshold || 3).toFixed(1);
  }
}

// --- wiring --------------------------------------------------------------

async function applyThreshold() {
  const value = Number(thresholdInput.value);
  if (!Number.isFinite(value) || value <= 0) {
    applyNote.textContent = '数値が不正です';
    return;
  }
  applyNote.textContent = '送信中...';
  try {
    const response = await fetch('/api/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ zone_threshold: value }),
    });
    const body = await response.json().catch(() => ({}));
    applyNote.textContent = response.ok
      ? 'しきい値を ' + value + ' に変更'
      : '失敗: ' + (body.error || response.status);
  } catch (error) {
    applyNote.textContent = '失敗: ' + error;
  }
}

if (applyButton) applyButton.addEventListener('click', applyThreshold);

if (!window.EventSource) {
  badge.textContent = 'EventSource 非対応';
  badge.className = 'badge dead';
} else {
  const source = new EventSource('/api/stream');
  source.addEventListener('open', () => {
    badge.textContent = '接続中';
    badge.className = 'badge live';
  });
  source.onmessage = (event) => {
    try {
      latest = JSON.parse(event.data);
    } catch (error) {
      return;
    }
  };
  source.onerror = () => {
    badge.textContent = '切断（再接続中）';
    badge.className = 'badge dead';
  };
  // Drawing at the packet rate would be pointless work; the display only has
  // to look live.
  setInterval(() => {
    if (!latest) return;
    if (latest.zone) render(latest.zone);
    if (latest.uptime !== undefined) {
      uptimeEl.textContent = '稼働 ' + Math.round(latest.uptime) + ' 秒';
    }
    if (latest.error) {
      badge.textContent = '受信エラー';
      badge.className = 'badge dead';
      subEl.textContent = latest.error;
    }
  }, RENDER_MS);
}
