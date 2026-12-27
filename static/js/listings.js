// Shared helpers: API client, ticket cards, countdowns, list view, live ticker.
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const LABELS = {accept: 'Accept pickup', pickup: 'Confirm collected', cancel: 'Cancel claim'};
const NEXT = {available: 'accept', accepted: 'pickup'};
const TIMEOUT_MS = 10000;
const PAGE_SIZE = 20;
const view = {q: '', limit: PAGE_SIZE, first: true, mode: null};  // what the list is currently showing

async function api(url, body, headers = {}) {
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  const opt = {signal: ctl.signal};
  if (body !== undefined) {
    Object.assign(opt, {method: 'POST', headers: {'Content-Type': 'application/json', ...headers}, body: JSON.stringify(body)});
  } else if (Object.keys(headers).length) {
    opt.headers = {...headers};
  }
  try {
    const res = await fetch(url, opt), data = await res.json();
    if (!res.ok) { const failure = new Error(data.error || 'Something went wrong'); failure.status = res.status; throw failure; }
    return data;
  } catch (err) {
    if (err.name === 'AbortError') throw new Error('The server is slow. Please try again.');
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

function say(text, isError) {
  const el = $('#form-msg'); if (!el) return;
  el.textContent = text; el.hidden = false; el.className = 'msg' + (isError ? ' err' : '');
}

function timeLeft(deadline) {
  const ms = new Date(deadline) - Date.now();
  if (ms <= 0) return {text: 'Expired', urgent: true};
  const pad = n => String(n).padStart(2, '0');
  return {text: `${pad(ms / 36e5 | 0)}:${pad(ms % 36e5 / 6e4 | 0)}:${pad(ms % 6e4 / 1e3 | 0)}`, urgent: ms < 36e5};
}

function ticket(l, mode) {
  const act = NEXT[l.status];
  const button = mode === 'agency' && act ? `<button data-act="${act}" data-id="${l.id}">${LABELS[act]}</button>${l.status === 'accepted' ? `<button class="dark" data-act="cancel" data-id="${l.id}">Cancel claim</button>` : ''}` : '';
  const side = l.status === 'available'
    ? `<div class="t" data-deadline="${l.deadline}"></div>`
    : `<div class="stamp ${l.status}">${l.status.replace('_', ' ')}</div>`;
  return `<article class="ticket">
    <div class="qty"><b>${l.quantity}</b>portions</div>
    <div class="info">${l.image ? `<img class="food-thumb" src="/static/${esc(l.image)}" alt="Food photo" loading="lazy">` : ''}<h3>${esc(l.food)}</h3><p>${esc(l.provider)} / ${esc(l.location)}</p>
      ${l.agency ? `<p class="by">Taken by ${esc(l.agency)}</p>` : ''}<p class="safety-meta">${esc((l.food_type || 'vegetarian').replace('_',' '))} · Allergens: ${esc(l.allergens || 'Not specified')}</p>${l.storage ? `<p class="safety-meta">Storage: ${esc(l.storage)}</p>` : ''}${button}</div>${side}</article>`;
}

function emptyState(mode) {
  if (view.q) return `<div class="empty-state"><h3>No matches</h3><p>Nothing matches "${esc(view.q)}". Try another word.</p></div>`;
  return mode === 'agency'
    ? `<div class="empty-state"><h3>No food right now</h3><p>New listings appear here the moment a canteen posts them.</p></div>`
    : `<div class="empty-state"><h3>Nothing posted yet</h3><p>Got leftovers? Post them before closing time.</p></div>`;
}

function tick() {
  document.querySelectorAll('.t').forEach(el => {
    const {text, urgent} = timeLeft(el.dataset.deadline);
    el.textContent = text; el.classList.toggle('urgent', urgent);
  });
}
setInterval(tick, 1000);

async function renderList(mode) {
  const box = $('#list'); if (!box) return;
  view.mode = mode;
  if (view.first) box.innerHTML = '<div class="skel"></div>'.repeat(3);  // placeholders on the first load only
  const params = new URLSearchParams({limit: view.limit});
  if (view.q) params.set('q', view.q);
  if (view.nearby && view.coords) { params.set('lat', view.coords.lat); params.set('lng', view.coords.lng); params.set('radius_km', '10'); }
  const page = await api('/api/listings?' + params);
  view.first = false;
  box.innerHTML = page.items.length ? page.items.map(l => ticket(l, mode)).join('') : emptyState(mode);
  if (page.next !== null) box.insertAdjacentHTML('beforeend', '<button class="dark" id="more">Load more</button>');
  tick();
}

document.addEventListener('click', e => {
  if (e.target.id !== 'more') return;
  view.limit += PAGE_SIZE;
  renderList(view.mode);
});

async function loadTicker() {
  const {items} = await api('/api/listings?status=available&limit=20');
  const texts = items.length ? items.map(l => `${l.quantity} portions of ${l.food} at ${l.provider || 'a canteen'}`)
                             : ['No surplus right now', 'Check back near closing time'];
  const line = texts.map(t => `<span>${esc(t)}</span>`).join('&#10022;');
  $('#ticker').innerHTML = line + '&#10022;' + line + '&#10022;';
}
loadTicker().catch(() => {}); setInterval(() => loadTicker().catch(() => {}), 60000);

const themeButton = $('#theme-toggle');
if (localStorage.getItem('foodloop-theme') === 'dark') document.body.classList.add('dark-mode');
if (themeButton) themeButton.addEventListener('click', () => {
  document.body.classList.toggle('dark-mode');
  localStorage.setItem('foodloop-theme', document.body.classList.contains('dark-mode') ? 'dark' : 'light');
});
let knownListingIds = new Set();
async function checkNewListings() {
  try {
    const {items} = await api('/api/listings?status=available&limit=30');
    if (knownListingIds.size && items.some(x => !knownListingIds.has(x.id)) && 'Notification' in window && Notification.permission === 'granted') new Notification('FoodLoop', {body: 'New surplus food is available.'});
    knownListingIds = new Set(items.map(x => x.id));
  } catch (_) {}
}
checkNewListings(); setInterval(checkNewListings, 60000);
