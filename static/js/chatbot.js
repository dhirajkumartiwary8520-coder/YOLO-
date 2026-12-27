// MEMBER 4 - local FAQ bot (no paid API). Replace answer() with an Ollama call if wanted.
const FAQ = [
  [['post', 'add', 'list', 'donate'], 'Open Post food, enter the food name, portions, pickup address and deadline, then press Post food.'],
  [['accept', 'claim', 'collect'], 'Agencies: open Rescue agencies, choose your agency, and press Accept pickup on a listing.'],
  [['verify', 'verified'], 'Only verified agencies can accept food. An admin verifies organizations.'],
  [['expire', 'deadline', 'late', 'missed'], 'Listings past their pickup deadline expire automatically and cannot be claimed.'],
  [['rescued', 'impact', 'count'], 'Portions count as rescued only after the agency confirms pickup.'],
  [['safe', 'safety', 'hygiene'], 'Only post food that is fresh, covered and safe to eat. Keep it hot or chilled until collection.'],
  [['map', 'near', 'location'], 'The home page map shows available pickups. Use "Use my current location" when posting.']
];
function answer(q) {
  q = q.toLowerCase();
  const hit = FAQ.find(([k]) => k.some(w => q.includes(w)));
  return hit ? hit[1] : 'I can help with posting food, accepting pickups, verification, deadlines and the map.';
}
const log = $('#chat-log'), add = (t, me) => { const p = document.createElement('p'); p.textContent = t; if (me) p.className = 'me'; log.append(p); log.scrollTop = 1e9; };
add('Hi! Ask me how to post food or accept a pickup.');
$('#chat-btn').onclick = e => { const o = $('#chat').classList.toggle('open'); e.target.setAttribute('aria-expanded', o); };
$('#chat-form').onsubmit = async e => {
  e.preventDefault();
  const v = $('#chat-in').value.trim(); if (!v) return;
  add(v, true); $('#chat-in').value = '';
  let reply = null;
  try { reply = (await api('/api/chat', {q: v})).a; } catch (err) { /* offline: use the local bot */ }
  add(reply || answer(v));  // AI answer if the server has a key, else the local FAQ bot
};
