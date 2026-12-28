const FAQ = [
  {
    words: ['post', 'add', 'list', 'donate'],
    answer:
      'Open Post food, enter the food name, portions, pickup address and expiry time, then press Post it.'
  },
  {
    words: ['accept', 'claim', 'collect', 'order'],
    answer:
      'Agencies: open For agencies, choose your agency, press Order portions on a listing and complete the CAPTCHA.'
  },
  {
    words: ['verify', 'verified'],
    answer: 'Only verified agencies can order food. An admin verifies organizations.'
  },
  {
    words: ['expire', 'deadline', 'late', 'missed'],
    answer: 'Listings past their pickup deadline expire automatically and cannot be ordered.'
  },
  {
    words: ['rescued', 'impact', 'count'],
    answer: 'Portions count as rescued only after the agency confirms pickup.'
  },
  {
    words: ['safe', 'safety', 'hygiene'],
    answer:
      'Only post food that is fresh, covered and safe to eat. Keep it hot or chilled until collection.'
  },
  {
    words: ['map', 'near', 'location'],
    answer:
      'Press Show map on the home page to see available pickups. Use "Use my location" when posting.'
  }
];

const chatLog = $('#chat-log');
const chatInput = $('#chat-in');

function localAnswer(question) {
  const text = question.toLowerCase();
  for (const item of FAQ) {
    for (const word of item.words) {
      if (text.includes(word)) return item.answer;
    }
  }
  return 'I can help with posting food, ordering pickups, verification, deadlines and the map.';
}

function addChatMessage(text, fromUser) {
  const message = document.createElement('p');
  message.textContent = text;
  if (fromUser) message.className = 'me';
  chatLog.append(message);
  chatLog.scrollTop = chatLog.scrollHeight;
}

$('#chat-btn').addEventListener('click', function (event) {
  const isOpen = $('#chat').classList.toggle('open');
  event.target.setAttribute('aria-expanded', isOpen);
});

$('#chat-form').addEventListener('submit', async function (event) {
  event.preventDefault();
  const question = chatInput.value.trim();
  if (!question) return;

  addChatMessage(question, true);
  chatInput.value = '';

  let reply = null;
  try {
    const data = await api('/api/chat', { q: question });
    reply = data.a;
  } catch (error) {
    console.warn('AI is not available');
  }
  addChatMessage(reply || localAnswer(question));
});

addChatMessage('Hi! Ask me how to post food or order a pickup.');
