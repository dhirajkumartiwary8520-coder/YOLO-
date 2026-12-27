const PAGE_SIZE = 20;
const view = {
  search: '',
  limit: PAGE_SIZE,
  firstLoad: true,
  mode: null,
  nearby: false,
  coords: null
};
const EXPIRED_TEXT = 'EXPIRED – This food listing is no longer available.';
let timeDifference = 0;

function $(selector) {
  return document.querySelector(selector);
}

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value || '';
  return div.innerHTML.replace(/"/g, '&quot;');
}

async function api(url, body, headers) {
  const controller = new AbortController();
  const timer = setTimeout(function () {
    controller.abort();
  }, 10000);

  const options = { signal: controller.signal, headers: headers || {} };
  if (body !== undefined) {
    options.method = 'POST';
    options.headers = Object.assign({ 'Content-Type': 'application/json' }, headers);
    options.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(url, options);
    let data;
    try {
      data = await response.json();
    } catch (error) {
      data = { error: 'The server sent an unexpected reply.' };
    }
    if (!response.ok) {
      const failure = new Error(data.error || 'Something went wrong');
      failure.status = response.status;
      throw failure;
    }
    return data;
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('The server is slow. Please try again.');
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function showMessage(text, isError) {
  const box = $('#form-msg');
  if (!box) return;
  box.textContent = text;
  box.hidden = false;
  box.className = isError ? 'msg err' : 'msg';
}

function twoDigits(number) {
  return String(number).padStart(2, '0');
}

function getTimeLeft(deadline) {
  const milliseconds = new Date(deadline) - (Date.now() + timeDifference);
  if (!(milliseconds > 0)) {
    return { text: 'EXPIRED', expired: true, urgent: true };
  }

  const totalSeconds = Math.floor(milliseconds / 1000);
  const days = Math.floor(totalSeconds / 86400);
  const hours = Math.floor(totalSeconds / 3600) % 24;
  const minutes = Math.floor(totalSeconds / 60) % 60;
  const seconds = totalSeconds % 60;

  let text = twoDigits(hours) + ':' + twoDigits(minutes) + ':' + twoDigits(seconds);
  if (days > 0) {
    text = days + 'd ' + text;
  }
  return { text: text, expired: false, urgent: milliseconds < 60 * 60 * 1000 };
}

function formatDate(isoText) {
  const date = new Date(isoText);
  const timeZone = window.FOODLOOP.tz;
  const day = date.toLocaleDateString('en-GB', {
    timeZone: timeZone,
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });
  const time = date.toLocaleTimeString('en-US', {
    timeZone: timeZone,
    hour: 'numeric',
    minute: '2-digit'
  });
  return day + ', ' + time + ' ' + window.FOODLOOP.tzLabel;
}

function orderRow(order, mode, agencyId) {
  let status = 'Collected';
  if (order.status === 'placed') status = 'Order accepted';

  let pickupText = '';
  if (order.pickup_ref) pickupText = ` · <b>${escapeHtml(order.pickup_ref)}</b>`;

  let buttons = '';
  if (mode === 'agency' && order.agency_id === agencyId && order.status === 'placed') {
    buttons = `<span class="actions">
      <button type="button" data-act="pickup" data-id="${order.id}">Confirm collected</button>
      <button type="button" class="alt" data-act="cancel" data-id="${order.id}">Cancel order</button>
    </span>`;
  }

  return `<li>
    <span><b>${escapeHtml(order.ref_id)}</b> · ${order.portions} portions · ${escapeHtml(order.agency)} · ${status}${pickupText}</span>
    ${buttons}
  </li>`;
}

function listingCard(listing, mode, agencyId) {
  const isOpen = listing.status === 'available';

  let quantity = listing.quantity;
  let quantityLabel = 'portions';
  let totalText = '';
  if (isOpen) {
    quantity = listing.remaining;
    quantityLabel = 'portions left';
    if (listing.remaining !== listing.quantity) {
      totalText = `<span>of ${listing.quantity}</span>`;
    }
  }

  let image = '';
  if (listing.image) {
    image = `<img class="food-thumb" src="/static/${escapeHtml(listing.image)}" alt="Photo of ${escapeHtml(listing.food)}" loading="lazy" onerror="this.remove()">`;
  }

  let storage = '';
  if (listing.storage) {
    storage = `<p class="safety-meta">Storage: ${escapeHtml(listing.storage)}</p>`;
  }

  let expiredNote = '';
  if (listing.status === 'expired') {
    expiredNote = `<p class="expired-note">${EXPIRED_TEXT}</p>`;
  }

  let orderButton = '';
  if (mode === 'agency' && isOpen) {
    orderButton = `<button type="button" data-act="order" data-id="${listing.id}" data-food="${escapeHtml(listing.food)}" data-left="${listing.remaining}">Order portions</button>`;
  }

  let orders = '';
  for (const order of listing.orders || []) {
    orders += orderRow(order, mode, agencyId);
  }
  if (orders) {
    orders = `<ul class="orders">${orders}</ul>`;
  }

  let side;
  if (isOpen) {
    side = `<small>Time remaining</small><div class="t" data-deadline="${listing.deadline}"></div>`;
  } else {
    let label = listing.status;
    if (label === 'picked_up') label = 'collected';
    side = `<div class="stamp ${listing.status}">${label}</div>`;
  }

  const foodType = (listing.food_type || 'vegetarian').replace('_', ' ');

  return `<article class="ticket">
    <div class="qty" data-digits="${String(quantity).length}">
      <b>${quantity}</b><span>${quantityLabel}</span>${totalText}
    </div>
    <div class="info">
      ${image}
      <h3>${escapeHtml(listing.food)}</h3>
      <p>${escapeHtml(listing.provider)} / ${escapeHtml(listing.location)}</p>
      <p class="ref">Ref: ${escapeHtml(listing.ref_id)}</p>
      <p class="expiry">Expiry: <time datetime="${listing.deadline}">${formatDate(listing.deadline)}</time></p>
      <p class="safety-meta">${escapeHtml(foodType)} · Allergens: ${escapeHtml(listing.allergens || 'Not specified')}</p>
      ${storage}
      ${expiredNote}
      ${orderButton}
      ${orders}
    </div>
    <div class="side">${side}</div>
  </article>`;
}

function emptyState(mode) {
  let title = 'Nothing posted yet';
  let text = 'Got leftovers? Post them before closing time.';
  if (view.search) {
    title = 'No matches';
    text = 'Nothing matches "' + escapeHtml(view.search) + '". Try another word.';
  } else if (mode === 'agency') {
    title = 'No food right now';
    text = 'New listings appear here the moment a canteen posts them.';
  }
  return `<div class="empty-state"><h3>${title}</h3><p>${text}</p></div>`;
}

function updateCountdowns() {
  const timers = document.querySelectorAll('.t');
  for (const timer of timers) {
    const timeLeft = getTimeLeft(timer.dataset.deadline);
    timer.textContent = timeLeft.text;
    timer.classList.toggle('urgent', timeLeft.urgent);

    if (timeLeft.expired) {
      const card = timer.closest('.ticket');
      const orderButton = card.querySelector('[data-act="order"]');
      if (orderButton) orderButton.remove();
      if (!card.querySelector('.expired-note')) {
        card
          .querySelector('.info')
          .insertAdjacentHTML('beforeend', `<p class="expired-note">${EXPIRED_TEXT}</p>`);
      }
    }
  }
}

async function renderList(mode) {
  const box = $('#list');
  if (!box) return;
  view.mode = mode;
  if (view.firstLoad) {
    box.innerHTML = '<div class="skel"></div><div class="skel"></div><div class="skel"></div>';
  }

  const params = new URLSearchParams({ limit: view.limit });
  if (view.search) params.set('q', view.search);
  if (view.nearby && view.coords) {
    params.set('lat', view.coords.lat);
    params.set('lng', view.coords.lng);
    params.set('radius_km', '10');
  }

  let page;
  try {
    page = await api('/api/listings?' + params);
  } catch (error) {
    if (view.firstLoad) {
      box.innerHTML =
        '<div class="empty-state"><p>Could not load listings. Retrying shortly.</p></div>';
    }
    return;
  }

  view.firstLoad = false;
  timeDifference = new Date(page.server_now) - Date.now();

  const agencySelect = $('#agency');
  const agencyId = agencySelect ? Number(agencySelect.value) : 0;

  let html = '';
  for (const listing of page.items) {
    html += listingCard(listing, mode, agencyId);
  }
  if (html === '') html = emptyState(mode);
  if (page.next !== null) {
    html += '<button type="button" class="alt" id="more">Load more</button>';
  }
  box.innerHTML = html;
  updateCountdowns();
}

async function loadTicker() {
  try {
    const data = await api('/api/listings?status=available&limit=20');
    let texts = data.items.map(function (listing) {
      return (
        listing.remaining +
        ' portions of ' +
        listing.food +
        ' at ' +
        (listing.provider || 'a canteen')
      );
    });
    if (texts.length === 0) {
      texts = ['No surplus right now', 'Check back near closing time'];
    }
    let line = '';
    for (const text of texts) {
      line += '<span>' + escapeHtml(text) + '</span>&#10022;';
    }
    $('#ticker').innerHTML = line + line;
  } catch (error) {
    console.warn('Could not load the ticker');
  }
}

let knownIds = [];

async function checkNewListings() {
  try {
    const data = await api('/api/listings?status=available&limit=30');
    const ids = data.items.map(function (item) {
      return item.id;
    });
    const hasNew = ids.some(function (id) {
      return !knownIds.includes(id);
    });
    if (
      knownIds.length &&
      hasNew &&
      'Notification' in window &&
      Notification.permission === 'granted'
    ) {
      new Notification('FoodLoop', { body: 'New surplus food is available.' });
    }
    knownIds = ids;
  } catch (error) {
    console.warn('Could not check for new listings');
  }
}

const themeButton = $('#theme-toggle');

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  themeButton.setAttribute('aria-checked', theme === 'dark');
  themeButton.title = theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode';
}

setTheme(document.documentElement.dataset.theme);

themeButton.addEventListener('click', function () {
  let theme = 'dark';
  if (document.documentElement.dataset.theme === 'dark') theme = 'light';
  setTheme(theme);
  try {
    localStorage.setItem('foodloop-theme', theme);
  } catch (error) {
    console.warn('Could not save the theme');
  }
});

document.addEventListener('click', function (event) {
  if (event.target.id === 'more') {
    view.limit += PAGE_SIZE;
    renderList(view.mode);
  }
});

setInterval(updateCountdowns, 1000);
loadTicker();
setInterval(loadTicker, 60000);
checkNewListings();
setInterval(checkNewListings, 60000);
