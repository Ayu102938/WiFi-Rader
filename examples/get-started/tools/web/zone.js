'use strict';

// Audience-facing view: which side of the fan is disturbed right now.
// The server publishes one entry per transmitter MAC plus the sector it
// decided on; this page only renders that.

const badge = document.getElementById('badge');
const linksBadge = document.getElementById('links-badge');
const stateEl = document.getElementById('state');
const subEl = document.getElementById('sub');
const zonesEl = document.getElementById('zones');
const thresholdEl = document.getElementById('threshold');
const uptimeEl = document.getElementById('uptime');

const labels = (() => {
  const raw = new URLSearchParams(location.search).get('labels');
  return raw ? raw.split(',').map((s) => s.trim()).filter(Boolean) : [];
})();
const centerLabel =
  new URLSearchParams(location.search).get('center') || '中央';

const cards = new Map();

function labelFor(name, index) {
  return labels[index] || name;
}

function ensureCard(name, index) {
  if (cards.has(name)) return cards.get(name);
  const card = document.createElement('article');
  card.className = 'zone';
  card.innerHTML = '<h2></h2><div class="tag"></div><div class="meta"></div>' +
    '<div class="bar"><span></span></div>';
  card.querySelector('h2').textContent = labelFor(name, index);
  // The raw link name stays visible: it is what the operator needs to pair a
  // card with a physical board (unplug one transmitter and the card goes).
  card.querySelector('.tag').textContent = name;
  zonesEl.appendChild(card);
  cards.set(name, card);
  return card;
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
  const max = Math.max(...links.map((link) => link.z), (zone.threshold || 3) * 1.5);
  const byName = new Map(links.map((link) => [link.name, link]));

  links.forEach((link, index) => {
    const card = ensureCard(link.name, index);
    card.classList.toggle('hot', zone.sector === link.name);
    card.classList.toggle('down', link.alive === false);
    card.querySelector('.meta').textContent = link.alive === false
      ? '受信が止まっています（TX の電源を確認）'
      : link.z.toFixed(1) + ' σ  /  乱れ ' + link.level.toFixed(4) +
        '  /  RSSI ' + link.rssi + ' dBm';
    card.querySelector('.bar span').style.width =
      Math.min(100, Math.max(0, (link.z / max) * 100)).toFixed(1) + '%';
  });

  if (zone.sector === 'CENTER') {
    stateEl.textContent = centerLabel;
    stateEl.className = 'state active';
    subEl.textContent = '両方のリンクが同じくらい乱れています（中央）';
  } else if (zone.sector) {
    const index = links.findIndex((link) => link.name === zone.sector);
    stateEl.textContent = labelFor(zone.sector, index);
    stateEl.className = 'state active';
    subEl.textContent = Math.round((zone.confidence || 0) * 100) +
      '% の確からしさで、この方向が最も乱れています（' + zone.since + ' 秒）';
  } else {
    stateEl.textContent = 'だれもいない';
    stateEl.className = 'state idle';
    subEl.textContent = 'どのリンクも基準から動いていません';
  }
  thresholdEl.textContent = 'しきい値 ' + (zone.threshold || 3).toFixed(1) + ' σ';
}

const thresholdInput = document.getElementById('threshold-input');
const applyButton = document.getElementById('threshold-apply');
const applyNote = document.getElementById('apply-note');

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
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch (error) {
      return;
    }
    if (payload.zone) {
      render(payload.zone);
      if (thresholdInput && document.activeElement !== thresholdInput &&
          payload.zone.threshold !== undefined) {
        thresholdInput.value = payload.zone.threshold.toFixed(1);
      }
    }
    if (payload.uptime !== undefined) {
      uptimeEl.textContent = '稼働 ' + Math.round(payload.uptime) + ' 秒';
    }
    if (payload.error) {
      badge.textContent = '受信エラー';
      badge.className = 'badge dead';
      subEl.textContent = payload.error;
    }
  };
  source.onerror = () => {
    badge.textContent = '切断（再接続中）';
    badge.className = 'badge dead';
  };
}
