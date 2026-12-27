// Food donation form with optional camera/gallery photo upload.
const form = $('#food-form');
const newKey = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now() + '-' + Math.random());
let idemKey = newKey();
const photo = $('#food-photo'), preview = $('#photo-preview');
if (photo) photo.addEventListener('change', () => {
  const file = photo.files[0];
  if (!file) { preview.hidden = true; return; }
  preview.src = URL.createObjectURL(file); preview.hidden = false;
});
$('#geo').onclick = () => navigator.geolocation.getCurrentPosition(pos => {
  form.elements.lat.value = pos.coords.latitude; form.elements.lng.value = pos.coords.longitude; say('Location saved.');
}, () => say('Location permission was not available. Add the pickup address manually.', true));
form.onsubmit = async e => {
  e.preventDefault();
  const btn = form.querySelector('button[type="submit"],button:not([type])');
  if (btn) btn.disabled = true;
  try {
    const fd = new FormData(form);
    const response = await fetch('/api/listings', {method:'POST', body:fd, headers:{'Idempotency-Key':idemKey}});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not post food');
    idemKey = newKey(); say('Posted. Agencies can see it now.');
    const codeCard = $('#pickup-code-card');
    if (codeCard) { codeCard.hidden = false; codeCard.innerHTML = `<strong>One-time pickup code: ${esc(data.pickup_code)}</strong><p>Show this code to the collecting agency at handover. Do not post it publicly.</p>`; }
    form.reset();
    if (preview) preview.hidden = true;
    renderList('provider');
  } catch (err) { say(err.message, true); }
  finally { if (btn) btn.disabled = false; }
};
renderList('provider'); setInterval(() => renderList('provider'), 30000);
