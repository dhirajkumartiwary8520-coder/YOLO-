const foodForm = $('#food-form');
const photoInput = $('#food-photo');
const photoPreview = $('#photo-preview');

function newKey() {
  if (crypto.randomUUID) return crypto.randomUUID();
  return Date.now() + '-' + Math.random();
}

let submitKey = newKey();

photoInput.addEventListener('change', function () {
  const file = photoInput.files[0];
  if (!file) {
    photoPreview.hidden = true;
    return;
  }
  photoPreview.src = URL.createObjectURL(file);
  photoPreview.hidden = false;
});

$('#geo').addEventListener('click', function () {
  navigator.geolocation.getCurrentPosition(
    function (position) {
      foodForm.elements.lat.value = position.coords.latitude;
      foodForm.elements.lng.value = position.coords.longitude;
      showMessage('Location saved.');
    },
    function () {
      showMessage('Location permission was not available. Add the pickup address manually.', true);
    }
  );
});

foodForm.addEventListener('submit', async function (event) {
  event.preventDefault();
  const button = foodForm.querySelector('button:not([type])');
  button.disabled = true;

  try {
    const response = await fetch('/api/listings', {
      method: 'POST',
      body: new FormData(foodForm),
      headers: { 'Idempotency-Key': submitKey }
    });

    let data;
    try {
      data = await response.json();
    } catch (error) {
      data = { error: 'The server sent an unexpected reply.' };
      if (response.status === 413) data.error = 'Photo must be 5 MB or smaller.';
    }
    if (!response.ok) throw new Error(data.error || 'Could not post food');

    submitKey = newKey();
    showMessage('Posted. Agencies can see it now.');

    const card = $('#listing-ref-card');
    card.hidden = false;
    card.innerHTML = `<p>Listing ID: <strong>${escapeHtml(data.ref_id)}</strong></p><p>Keep this reference for your records.</p>`;

    foodForm.reset();
    photoPreview.hidden = true;
    renderList('provider');
  } catch (error) {
    showMessage(error.message, true);
  }
  button.disabled = false;
});

renderList('provider');
setInterval(function () {
  renderList('provider');
}, 30000);
