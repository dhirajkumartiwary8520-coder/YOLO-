<<<<<<< HEAD
const orderDialog = $('#order-dialog');
const orderForm = $('#order-form');
const orderMessage = $('#order-msg');
const siteKey = window.FOODLOOP.turnstileSiteKey;
let selectedListing = null;
let captchaId = '';
let turnstileWidget = null;
let searchTimer = null;

function refresh() {
  renderList('agency');
}

function showOrderError(text) {
  orderMessage.textContent = text;
  orderMessage.hidden = text === '';
}

async function loadImageCaptcha() {
  captchaId = '';
  orderForm.elements.captcha_answer.value = '';
  $('#captcha-img').removeAttribute('src');
  try {
    const captcha = await api('/api/captcha');
    captchaId = captcha.id;
    $('#captcha-img').src = captcha.image;
  } catch (error) {
    showOrderError('CAPTCHA did not load: ' + error.message);
  }
}

function loadTurnstile() {
  if (window.turnstile) {
    if (turnstileWidget === null) {
      turnstileWidget = window.turnstile.render('#turnstile-box', { sitekey: siteKey });
    } else {
      window.turnstile.reset(turnstileWidget);
    }
    return;
  }
  if ($('#turnstile-script')) return;

  const script = document.createElement('script');
  script.id = 'turnstile-script';
  script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
  script.onload = loadTurnstile;
  script.onerror = function () {
    script.remove();
    showOrderError('CAPTCHA could not load. Check your connection, close and try again.');
  };
  document.head.append(script);
}

function newCaptcha() {
  if (siteKey) {
    loadTurnstile();
  } else {
    loadImageCaptcha();
  }
}

function openOrderForm(button) {
  selectedListing = {
    id: button.dataset.id,
    food: button.dataset.food,
    left: Number(button.dataset.left)
  };
  orderForm.reset();
  showOrderError('');
  orderForm.elements.portions.max = selectedListing.left;
  orderForm.elements.pin.value = sessionStorage.getItem('foodloop-agency-pin') || '';
  $('#order-summary').textContent =
    selectedListing.food + ' · ' + selectedListing.left + ' portions left';
  orderDialog.showModal();
  newCaptcha();
}

function showConfirmation(order) {
  const card = $('#order-confirm');
  card.hidden = false;
  card.innerHTML = `
    <h3>Order confirmed</h3>
    <p>Order ID: <strong>${escapeHtml(order.ref_id)}</strong></p>
    <p>${order.portions} portions of ${escapeHtml(order.food)} (${escapeHtml(order.listing_ref)})</p>
    <p>Agency: ${escapeHtml(order.agency)} (${escapeHtml(order.agency_ref)})</p>
    <p>${escapeHtml(window.FoodLoopsContent.next('confirmation'))}</p>`;
  card.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

orderForm.addEventListener('submit', async function (event) {
  event.preventDefault();
  const submitButton = orderForm.querySelector('[type="submit"]');
  const fields = Object.fromEntries(new FormData(orderForm));
  const pin = fields.pin;

  const body = {
    agency_id: Number($('#agency').value),
    portions: fields.portions,
    contact_name: fields.contact_name,
    contact_phone: fields.contact_phone,
    notes: fields.notes,
    captcha_id: captchaId,
    captcha_answer: fields.captcha_answer,
    captcha_token: fields['cf-turnstile-response'] || ''
  };

  submitButton.disabled = true;
  showOrderError('');
  try {
    const order = await api('/api/listings/' + selectedListing.id + '/orders', body, {
      'X-Agency-Pin': pin
    });
    sessionStorage.setItem('foodloop-agency-pin', pin);
    orderDialog.close();
    showConfirmation(order);
    refresh();
  } catch (error) {
    if (error.status === 401) {
      sessionStorage.removeItem('foodloop-agency-pin');
      showOrderError('Wrong agency PIN.');
    } else {
      showOrderError(error.message);
    }
    newCaptcha();
  } finally {
    submitButton.disabled = false;
  }
});

async function updateOrder(button) {
  const action = button.dataset.act;
  button.disabled = true;
  try {
    const pin =
      sessionStorage.getItem('foodloop-agency-pin') ||
      window.prompt('Enter the agency access PIN:');
    if (!pin) throw new Error('Agency PIN is required.');

    const body = { agency_id: Number($('#agency').value) };
    const result = await api('/api/orders/' + button.dataset.id + '/' + action, body, {
      'X-Agency-Pin': pin
    });
    sessionStorage.setItem('foodloop-agency-pin', pin);

    if (action === 'cancel') {
      showMessage('Order cancelled. The portions are available again.');
    } else {
      showMessage('Pickup confirmed. Pickup ID: ' + result.pickup_ref);
    }
  } catch (error) {
    button.disabled = false;
    if (error.status === 401) {
      sessionStorage.removeItem('foodloop-agency-pin');
      showMessage('Wrong agency PIN. Press the button to try again.', true);
    } else {
      showMessage(error.message, true);
    }
  }
  refresh();
}

$('#list').addEventListener('click', function (event) {
  const button = event.target.closest('button[data-act]');
  if (!button) return;
  if (button.dataset.act === 'order') {
    openOrderForm(button);
  } else {
    updateOrder(button);
  }
});

$('#order-close').addEventListener('click', function () {
  orderDialog.close();
});

if ($('#captcha-new')) {
  $('#captcha-new').addEventListener('click', newCaptcha);
}

$('#agency').addEventListener('change', refresh);

$('#search').addEventListener('input', function (event) {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(function () {
    view.search = event.target.value.trim();
    view.limit = PAGE_SIZE;
    refresh();
  }, 300);
});

$('#nearby').addEventListener('click', function () {
  navigator.geolocation.getCurrentPosition(
    function (position) {
      view.nearby = true;
      view.coords = { lat: position.coords.latitude, lng: position.coords.longitude };
      view.limit = PAGE_SIZE;
      refresh();
    },
    function () {
      showMessage('Allow location access to filter within 10 km.', true);
    }
  );
});

$('#all-area').addEventListener('click', function () {
  view.nearby = false;
  view.coords = null;
  view.limit = PAGE_SIZE;
  refresh();
});

if ('Notification' in window && Notification.permission === 'default') {
  const notifyButton = document.createElement('button');
  notifyButton.type = 'button';
  notifyButton.className = 'alt';
  notifyButton.textContent = 'Enable notifications';
  notifyButton.addEventListener('click', function () {
    Notification.requestPermission();
  });
  $('.filters').append(notifyButton);
}

async function loadAgencies() {
  try {
    const agencies = await api('/api/agencies');
    let options = '';
    for (const agency of agencies) {
      const note = agency.verified ? '' : ' (not verified)';
      options += `<option value="${agency.id}">${escapeHtml(agency.name)}${note}</option>`;
    }
    $('#agency').innerHTML = options;
    refresh();
  } catch (error) {
    showMessage(error.message, true);
  }
}

loadAgencies();
=======
// Agency dashboard: search (debounced), optimistic accept / confirm buttons.
const refresh = () => renderList('agency');
const nearbyBtn = $('#nearby'), allBtn = $('#all-area');
if (nearbyBtn) nearbyBtn.onclick = () => navigator.geolocation.getCurrentPosition(pos => {
  view.nearby = true; view.coords = {lat:pos.coords.latitude,lng:pos.coords.longitude}; view.limit = PAGE_SIZE; refresh();
}, () => say('Allow location access to filter within 10 km.', true));
if (allBtn) allBtn.onclick = () => { view.nearby = false; view.coords = null; view.limit = PAGE_SIZE; refresh(); };
if ('Notification' in window && Notification.permission === 'default') {
  const note = document.createElement('button'); note.type='button'; note.className='dark'; note.textContent='Enable notifications';
  note.onclick=()=>Notification.requestPermission(); document.querySelector('.filters')?.append(note);
}
const debounce = (fn, ms = 300) => { let t; return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); }; };

(async () => {
  const agencies = await api('/api/agencies');
  $('#agency').innerHTML = agencies.map(a => `<option value="${a.id}">${esc(a.name)}${a.verified ? '' : ' (not verified)'}</option>`).join('');
  refresh();
})();

$('#search').addEventListener('input', debounce(e => {
  view.q = e.target.value.trim(); view.limit = PAGE_SIZE; refresh();
}));

$('#list').onclick = async e => {
  const btn = e.target.closest('button[data-act]'); if (!btn) return;
  const card = btn.closest('.ticket'), before = card.innerHTML, accepting = btn.dataset.act === 'accept';
  btn.disabled = true; btn.textContent = accepting ? 'Accepted' : 'Collected';  // 1. update the screen now
  try {
    const body = {agency_id: +$('#agency').value};
    const pin = sessionStorage.getItem('foodloop-agency-pin') || window.prompt('Enter the agency access PIN:');
    if (!pin) throw new Error('Agency PIN is required.');
    sessionStorage.setItem('foodloop-agency-pin', pin);
    if (btn.dataset.act === 'pickup') {
      body.pickup_code = window.prompt('Enter the one-time code shown by the food provider:') || '';
      if (!body.pickup_code) throw new Error('Pickup code is required to verify collection.');
    }
    await api(`/api/listings/${btn.dataset.id}/${btn.dataset.act}`, body, {'X-Agency-Pin': pin});
    say(accepting ? 'Accepted. The canteen knows you are coming.' : (btn.dataset.act === 'cancel' ? 'Claim cancelled. The listing is available again.' : 'Marked as collected.'));
  } catch (err) {
    card.innerHTML = before;  // 2. server said no: undo
    if (err.status === 401) sessionStorage.removeItem('foodloop-agency-pin');  // wrong PIN: ask again next time
    say(err.status === 401 ? 'Wrong agency PIN. Press the button to try again.' : err.message, true);
  }
  refresh();  // 3. sync with the real data
};
>>>>>>> origin/main
setInterval(refresh, 30000);
