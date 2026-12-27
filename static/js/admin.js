async function loadReport() {
  try {
    const token =
      sessionStorage.getItem('foodloop-admin-token') ||
      window.prompt('Enter the admin access token:');
    if (!token) throw new Error('Admin token is required.');
    sessionStorage.setItem('foodloop-admin-token', token);

    const data = await api('/api/admin/report', undefined, { 'X-Admin-Token': token });
    const totals = data.totals;
    const cards = [
      ['Total listings', totals.total],
      ['Portions rescued', totals.portions_rescued],
      ['Available', totals.available],
      ['Accepted', totals.accepted],
      ['Expired listings', totals.expired],
      ['Portions awaiting pickup', totals.portions_pending],
      ['Expired portions', totals.portions_expired]
    ];

    let cardsHtml = '';
    for (const [label, value] of cards) {
      cardsHtml += `<div class="stat"><b>${value}</b><span>${label}</span></div>`;
    }
    $('#report-cards').innerHTML = cardsHtml;

    let listHtml = '';
    for (const listing of data.recent) {
      listHtml += listingCard(listing, 'report');
    }
    $('#report-list').innerHTML = listHtml || '<p>No listings yet.</p>';
    updateCountdowns();
  } catch (error) {
    if (error.status === 401) {
      sessionStorage.removeItem('foodloop-admin-token');
      $('#report-list').textContent = 'Wrong admin token. Reload the page to try again.';
    } else {
      $('#report-list').textContent = error.message;
    }
  }
}

loadReport();
