(async () => {
  try {
    const token = sessionStorage.getItem('foodloop-admin-token') || window.prompt('Enter the admin access token:');
    if (!token) throw new Error('Admin token is required.');
    sessionStorage.setItem('foodloop-admin-token', token);
    const data = await api('/api/admin/report', undefined, {'X-Admin-Token': token}), t = data.totals;
    $('#report-cards').innerHTML = [['Total listings',t.total],['Portions rescued',t.portions_rescued],['Available',t.available],['Accepted',t.accepted],['Expired listings',t.expired],['Portions awaiting pickup',t.portions_pending],['Expired portions',t.portions_expired]].map(([k,v]) => `<div class="stat"><b>${v || 0}</b><span>${k}</span></div>`).join('');
    $('#report-list').innerHTML = data.recent.length ? data.recent.map(x => ticket(x,'report')).join('') : '<p>No listings yet.</p>';
  } catch(e) {
    if (e.status === 401) sessionStorage.removeItem('foodloop-admin-token');  // wrong token: ask again on reload
    $('#report-list').textContent = e.status === 401 ? 'Wrong admin token. Reload the page to try again.' : e.message;
  }
})();
