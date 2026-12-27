<<<<<<< HEAD
(function () {
  const content = {
    quotes: [
      'Khana pet mein achha lagta hai, dustbin mein nahi! 🍲🚫🗑️',
      'Ek meal bachao, FoodLoops ka hissa ban jao! 🔄💚',
      'Taste wahi, waste nahi! 😋🌍',
      'Jo khana bach gaya hai, use naya ghar do! 🏠🍛',
      'Ek ka extra khana, doosre ki badhiya daawat! 🤝🍽️',
      'Khana bachao, hero ban jao! 🦸‍♂️🌎',
      'Phenkne ke liye nahi, baantne ke liye bana hai! 🥐💛',
      'Har ek niwala keemti hai—waste mat karo! 🫓✅',
      'Pyaar se bana khana, kachre mein nahi jaana chahiye! ❤️♻️',
      'Keep good food in the loop—kyunki ann hi devta hai! 🙏🍲',
      'Ann ko barbaad mat karo, kisi ki bhookh ka khayal rakho. 🙏🌾',
      'Asli sustainability aapki thali se shuru hoti hai! 🌱🍽️',
      'Chhoti si bachat, bada badlaav—aaj hi ek meal rescue karein! 🌊💚',
      'Kisan ki mehnat aur maa ke haath ke swaad ki izzat karein! 🌾🙌',
      'Jab hum extra khana baant-te hain, toh hum khushiyan baant-te hain! ✨🤝',
      'Woh khana sabse tasty hota hai jo dharti par bojh na bane! 🌎🥗',
      'Food waste ko food wealth mein badlo, ek order ke saath! ♻️💎',
      'Duniya bachane ke liye cape ki zaroorat nahi, bas bhookh aur niyat chahiye! 🦸‍♀️💛',
      'Ek-ek rescued lunchbox se banega hamara green India! 🍱🌿',
      'Garma-garam samose aur biryani ka tragic end dustbin mein mat hone do! 😢🍛',
      'Achhe padosi cheeni maangte hain, best padosi FoodLoops par dinner share karte hain! 🏡🍛',
      'Sasta bhi, tasty bhi, aur punya ka kaam bhi! 🤤🌟',
      '“Bahut zyada ban gaya” aur “bhayankar bhookh lagi hai” ke beech ka bridge! 🌉🍲',
      'Aao milkar ek aisa loop banayein jahan koi khana waste na ho! 🔄❤️',
      'Zindagi mein sirf time waste karo, khana kabhi nahi! ⏰🚫🍕',
      'Baant kar khane se barkat hoti hai! 🌱🤗',
      'Bachhe hue khane ko do uski happy ending! 📖✨',
      'Pet bhi full, jeb bhi khush, aur dharti bhi mast! 💸😋♻️',
      'Kitchen ke surplus se seedha aapki thali tak—pyaar ke saath! 🍳💌',
      'Aaj kisi ek tasty meal ko dustbin mein jaane se bachao! 🏆🍽️'
    ],
    cart: [
      'Wah bhai wah! 👀 Yeh dish dustbin mein jaane wali thi, aapne isko naya jeevan de diya! 🌱✨',
      'Pet bhi khush 😋, wallet bhi khush 💸, aur dharti maa bhi khush! 🌍💚',
      'Is meal ko rescue karke aapne environment ko support kiya. Kya baat hai, asli superhero! 🦸‍♂️♻️'
    ],
    confirmation: [
      'Order pakka! 🔒✅ FoodLoops par khana bachane ke liye shukriya! 🔄💚',
      'Aap ab officially Ann-Rakshak (Food Hero) ban chuke hain! 🏅🥡',
      'High five! 🙌 Aapki wajah se aaj raat ka extra khana, kisi ki shandaar daawat ban gaya! 🍛🥳',
      'Confirmed! 🎊 Apna reusable bag 🛍️ uthao aur khana rescue karne niklo! 🤤'
    ],
    pickup: [
      'Aapka rescued khana intezar kar raha hai! ⏰ Jaldi jaake apna inaam le aao! 🍕🏆',
      'Loop complete karne ke liye thank you! 🔄 Har niwale ka maza lo! 😋✨',
      'Mission Poora Hua: Zero waste ♻️, 100% swaad 💯. Maze se khao! 🍽️'
    ],
    stories: [
      'Shaadi mein 20 mehmaan bulaye, par khana 80 logon ka ban gaya! 🥘 FoodLoops ne fridge ko bachaya. 😂',
      'Sunday ka salad Wednesday tak fridge mein intezar karta raha… Cafe ka surplus kisi aur ki dinner plan ban gaya! 🥗✨',
      'Raat ko fridge khola, kuch naya nahi mila. Do gali door fresh surplus FoodLoops par mil gaya! 🌙🍛'
    ],
    memes: [
      'Mummy ka stare: “Ek-ek daane ki keemat puchho! FoodLoops par share kar dete!” 🩴😤',
      'Restaurant owner at closing: “Utha le re baba… mere ko nahi, FoodLoops walon ko bhej de!” 🍛😂',
      'Dost: “Itni sasti pastry kahan se?” Main: “FoodLoops se rescue ki. Yeh bhi theek hai!” 🥐😎',
      'Wedding buffet par extra plate dekhkar: “Control Uday, control…” 😤🍽️',
      'Dekh raha hai Binod… log surplus rescue karke Eco-Friendly Warrior ban rahe hain! 👀🌍',
      'Expectation: 20 logon ka khana. Reality: 80 logon ka! FoodLoops entry like Bollywood hero. 🦸‍♂️❄️'
    ]
  };
  const decks = {};
  function next(key) {
    const source = content[key] || [];
    if (!source.length) return '';
    let deck = decks[key];
    if (!deck || !deck.length) {
      deck = source.slice();
      for (let i = deck.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [deck[i], deck[j]] = [deck[j], deck[i]];
      }
      if (deck.length > 1 && decks[key + '_last'] === deck[deck.length - 1])
        [deck[0], deck[deck.length - 1]] = [deck[deck.length - 1], deck[0]];
    }
    const value = deck.pop();
    decks[key] = deck;
    decks[key + '_last'] = value;
    return value;
  }
  window.FoodLoopsContent = { next, all: content };
  const quote = document.getElementById('foodloops-quote');
  if (quote) {
    quote.textContent = next('quotes');
    quote.setAttribute('aria-live', 'polite');
  }
  document.addEventListener('foodloops:show-message', (e) => {
    const el = document.querySelector(e.detail && e.detail.target);
    if (el) el.textContent = next(e.detail.section);
  });
  if (quote && content.quotes.length > 1)
    setInterval(() => {
      quote.textContent = next('quotes');
    }, 12000);
=======
/* FoodLoops desi content pack. Separate shuffled decks prevent repeats within each section. */
(function(){
  const content = {
  "quotes": [
    "Khana pet mein achha lagta hai, dustbin mein nahi! 🍲🚫🗑️",
    "Ek meal bachao, FoodLoops ka hissa ban jao! 🔄💚",
    "Taste wahi, waste nahi! 😋🌍",
    "Jo khana bach gaya hai, use naya ghar do! 🏠🍛",
    "Ek ka extra khana, doosre ki badhiya daawat! 🤝🍽️",
    "Khana bachao, hero ban jao! 🦸‍♂️🌎",
    "Phenkne ke liye nahi, baantne ke liye bana hai! 🥐💛",
    "Har ek niwala keemti hai—waste mat karo! 🫓✅",
    "Pyaar se bana khana, kachre mein nahi jaana chahiye! ❤️♻️",
    "Keep good food in the loop—kyunki ann hi devta hai! 🙏🍲",
    "Ann ko barbaad mat karo, kisi ki bhookh ka khayal rakho. 🙏🌾",
    "Asli sustainability aapki thali se shuru hoti hai! 🌱🍽️",
    "Chhoti si bachat, bada badlaav—aaj hi ek meal rescue karein! 🌊💚",
    "Kisan ki mehnat aur maa ke haath ke swaad ki izzat karein! 🌾🙌",
    "Jab hum extra khana baant-te hain, toh hum khushiyan baant-te hain! ✨🤝",
    "Woh khana sabse tasty hota hai jo dharti par bojh na bane! 🌎🥗",
    "Food waste ko food wealth mein badlo, ek order ke saath! ♻️💎",
    "Duniya bachane ke liye cape ki zaroorat nahi, bas bhookh aur niyat chahiye! 🦸‍♀️💛",
    "Ek-ek rescued lunchbox se banega hamara green India! 🍱🌿",
    "Garma-garam samose aur biryani ka tragic end dustbin mein mat hone do! 😢🍛",
    "Achhe padosi cheeni maangte hain, best padosi FoodLoops par dinner share karte hain! 🏡🍛",
    "Sasta bhi, tasty bhi, aur punya ka kaam bhi! 🤤🌟",
    "“Bahut zyada ban gaya” aur “bhayankar bhookh lagi hai” ke beech ka bridge! 🌉🍲",
    "Aao milkar ek aisa loop banayein jahan koi khana waste na ho! 🔄❤️",
    "Zindagi mein sirf time waste karo, khana kabhi nahi! ⏰🚫🍕",
    "Baant kar khane se barkat hoti hai! 🌱🤗",
    "Bachhe hue khane ko do uski happy ending! 📖✨",
    "Pet bhi full, jeb bhi khush, aur dharti bhi mast! 💸😋♻️",
    "Kitchen ke surplus se seedha aapki thali tak—pyaar ke saath! 🍳💌",
    "Aaj kisi ek tasty meal ko dustbin mein jaane se bachao! 🏆🍽️"
  ],
  "cart": [
    "Wah bhai wah! 👀 Yeh dish dustbin mein jaane wali thi, aapne isko naya jeevan de diya! 🌱✨",
    "Pet bhi khush 😋, wallet bhi khush 💸, aur dharti maa bhi khush! 🌍💚",
    "Is meal ko rescue karke aapne environment ko support kiya. Kya baat hai, asli superhero! 🦸‍♂️♻️"
  ],
  "confirmation": [
    "Order pakka! 🔒✅ FoodLoops par khana bachane ke liye shukriya! 🔄💚",
    "Aap ab officially Ann-Rakshak (Food Hero) ban chuke hain! 🏅🥡",
    "High five! 🙌 Aapki wajah se aaj raat ka extra khana, kisi ki shandaar daawat ban gaya! 🍛🥳",
    "Confirmed! 🎊 Apna reusable bag 🛍️ uthao aur khana rescue karne niklo! 🤤"
  ],
  "pickup": [
    "Aapka rescued khana intezar kar raha hai! ⏰ Jaldi jaake apna inaam le aao! 🍕🏆",
    "Loop complete karne ke liye thank you! 🔄 Har niwale ka maza lo! 😋✨",
    "Mission Poora Hua: Zero waste ♻️, 100% swaad 💯. Maze se khao! 🍽️"
  ],
  "stories": [
    "Shaadi mein 20 mehmaan bulaye, par khana 80 logon ka ban gaya! 🥘 FoodLoops ne fridge ko bachaya. 😂",
    "Sunday ka salad Wednesday tak fridge mein intezar karta raha… Cafe ka surplus kisi aur ki dinner plan ban gaya! 🥗✨",
    "Raat ko fridge khola, kuch naya nahi mila. Do gali door fresh surplus FoodLoops par mil gaya! 🌙🍛"
  ],
  "memes": [
    "Mummy ka stare: “Ek-ek daane ki keemat puchho! FoodLoops par share kar dete!” 🩴😤",
    "Restaurant owner at closing: “Utha le re baba… mere ko nahi, FoodLoops walon ko bhej de!” 🍛😂",
    "Dost: “Itni sasti pastry kahan se?” Main: “FoodLoops se rescue ki. Yeh bhi theek hai!” 🥐😎",
    "Wedding buffet par extra plate dekhkar: “Control Uday, control…” 😤🍽️",
    "Dekh raha hai Binod… log surplus rescue karke Eco-Friendly Warrior ban rahe hain! 👀🌍",
    "Expectation: 20 logon ka khana. Reality: 80 logon ka! FoodLoops entry like Bollywood hero. 🦸‍♂️❄️"
  ]
};
  const decks = {};
  function next(key){
    const source = content[key] || []; if(!source.length) return '';
    let deck = decks[key];
    if(!deck || !deck.length){ deck = source.slice(); for(let i=deck.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1)); [deck[i],deck[j]]=[deck[j],deck[i]];}
      if(deck.length>1 && decks[key+'_last']===deck[deck.length-1]) [deck[0],deck[deck.length-1]]=[deck[deck.length-1],deck[0]];
    }
    const value=deck.pop(); decks[key]=deck; decks[key+'_last']=value; return value;
  }
  window.FoodLoopsContent={next, all:content};
  const quote=document.getElementById('foodloops-quote');
  if(quote){ quote.textContent=next('quotes'); quote.setAttribute('aria-live','polite'); }
  // Expose section-specific copy for existing/future cart, confirmation and pickup flows.
  document.addEventListener('foodloops:show-message',e=>{const el=document.querySelector(e.detail && e.detail.target); if(el) el.textContent=next(e.detail.section);});
  // Rotate the home banner on a gentle interval without interrupting interaction.
  if(quote && content.quotes.length>1) setInterval(()=>{quote.textContent=next('quotes');},12000);
>>>>>>> origin/main
})();
