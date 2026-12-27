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
setInterval(refresh, 30000);
