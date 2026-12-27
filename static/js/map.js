<<<<<<< HEAD
const mapOpenButton = $('#map-open');
const mapSection = $('#map-section');
const mapShell = $('.map-shell');
const activateButton = $('#map-activate');
const doneButton = $('#map-done');
const mapStatus = $('#map-status');
const retryButton = $('#map-retry');

const LEAFLET_URL = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet';
const INDIA = [20.5937, 78.9629];
const MAP_CONTROLS = [
  'scrollWheelZoom',
  'dragging',
  'touchZoom',
  'doubleClickZoom',
  'boxZoom',
  'keyboard'
];

let map = null;
let mapType = '';
let markers = null;
let isLoading = false;

function setMapStatus(text, showRetry) {
  mapStatus.textContent = text;
  mapStatus.hidden = text === '';
  retryButton.hidden = !showRetry;
}

async function loadStats() {
  try {
    const stats = await api('/api/stats');
    $('#st-rescued').textContent = stats.rescued;
    $('#st-open').textContent = stats.open;
  } catch (error) {
    console.warn('Could not load stats');
  }
}

function loadScript(url) {
  return new Promise(function (resolve, reject) {
    const script = document.createElement('script');
    script.src = url;

    function failed() {
      script.remove();
      reject(new Error('Could not load map files.'));
    }

    const timer = setTimeout(failed, 12000);
    script.onload = function () {
      clearTimeout(timer);
      resolve();
    };
    script.onerror = function () {
      clearTimeout(timer);
      failed();
    };
    document.head.append(script);
  });
}

async function createGoogleMap(key) {
  window.gm_authFailure = function () {
    setMapStatus(
      'Google Maps rejected the API key. Remove GOOGLE_MAPS_API_KEY to use OpenStreetMap.'
    );
  };
  await loadScript('https://maps.googleapis.com/maps/api/js?key=' + encodeURIComponent(key));
  map = new google.maps.Map($('#map'), {
    center: { lat: INDIA[0], lng: INDIA[1] },
    zoom: 5,
    gestureHandling: 'none'
  });
  mapType = 'google';
  markers = [];
}

async function createLeafletMap() {
  if (!window.L) {
    const style = document.createElement('link');
    style.rel = 'stylesheet';
    style.href = LEAFLET_URL + '.css';
    document.head.append(style);
    await loadScript(LEAFLET_URL + '.js');
  }

  map = L.map('map', {
    scrollWheelZoom: false,
    dragging: false,
    touchZoom: false,
    doubleClickZoom: false,
    boxZoom: false,
    keyboard: false
  }).setView(INDIA, 5);

  const tiles = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors'
  });
  tiles.on('tileerror', function () {
    setMapStatus('Some map tiles did not load. Check your internet connection.');
  });
  tiles.addTo(map);

  markers = L.layerGroup().addTo(map);
  mapType = 'leaflet';
}

function popupText(listing) {
  return `<div class="map-popup"><b>${escapeHtml(listing.food)}</b><br>${escapeHtml(listing.provider)}<br>${escapeHtml(listing.location)}</div>`;
}

function showGoogleMarkers(listings, fitMap) {
  for (const marker of markers) {
    marker.setMap(null);
  }
  markers = [];
  const bounds = new google.maps.LatLngBounds();

  for (const listing of listings) {
    const position = { lat: listing.lat, lng: listing.lng };
    const marker = new google.maps.Marker({ position: position, map: map, title: listing.food });
    const info = new google.maps.InfoWindow({ content: popupText(listing) });
    marker.addListener('click', function () {
      info.open({ anchor: marker, map: map });
    });
    markers.push(marker);
    bounds.extend(position);
  }

  if (fitMap && listings.length) map.fitBounds(bounds);
}

function showLeafletMarkers(listings, fitMap) {
  markers.clearLayers();
  const points = [];

  for (const listing of listings) {
    const point = [listing.lat, listing.lng];
    L.marker(point).addTo(markers).bindPopup(popupText(listing));
    points.push(point);
  }

  if (fitMap && points.length) {
    map.fitBounds(points, { padding: [30, 30], maxZoom: 15 });
  }
}

async function loadMarkers(fitMap) {
  try {
    const data = await api('/api/listings?status=available&limit=100');
    const listings = data.items.filter(function (item) {
      return item.lat && item.lng;
    });

    if (mapType === 'google') {
      showGoogleMarkers(listings, fitMap);
    } else {
      showLeafletMarkers(listings, fitMap);
    }

    if (listings.length === 0) {
      setMapStatus('No pickups with a saved location yet.');
    } else {
      setMapStatus('');
    }
  } catch (error) {
    setMapStatus('Could not load pickup locations.', true);
  }
}

async function startMap() {
  if (map) {
    if (mapType === 'leaflet') map.invalidateSize();
    loadMarkers(false);
    return;
  }
  if (isLoading) return;

  isLoading = true;
  setMapStatus('Loading map…');
  try {
    const key = window.FOODLOOP.mapsKey;
    if (key) {
      try {
        await createGoogleMap(key);
      } catch (error) {
        console.warn('Google Maps unavailable, using OpenStreetMap.');
        $('#map').replaceChildren();
      }
    }
    if (!map) await createLeafletMap();
    activateButton.hidden = false;
    await loadMarkers(true);
  } catch (error) {
    setMapStatus('The map could not load. Check your internet connection and retry.', true);
  }
  isLoading = false;
}

function setMapActive(active) {
  if (!map) return;

  if (mapType === 'google') {
    map.setOptions({ gestureHandling: active ? 'greedy' : 'none' });
  } else {
    for (const control of MAP_CONTROLS) {
      if (active) {
        map[control].enable();
      } else {
        map[control].disable();
      }
    }
  }

  mapShell.classList.toggle('active', active);
  activateButton.hidden = active;
  doneButton.hidden = !active;
}

mapOpenButton.addEventListener('click', function () {
  const opening = mapSection.hidden;
  if (!opening) setMapActive(false);

  mapSection.hidden = !opening;
  mapOpenButton.textContent = opening ? 'Hide map' : 'Show map';
  mapOpenButton.setAttribute('aria-expanded', opening);
  if (opening) startMap();
});

retryButton.addEventListener('click', startMap);

activateButton.addEventListener('click', function () {
  setMapActive(true);
});

doneButton.addEventListener('click', function () {
  setMapActive(false);
});

document.addEventListener('pointerdown', function (event) {
  if (!mapShell.contains(event.target)) setMapActive(false);
});

document.addEventListener('keydown', function (event) {
  if (event.key === 'Escape') setMapActive(false);
});

loadStats();
setInterval(function () {
  loadStats();
  if (map && !mapSection.hidden) loadMarkers(false);
}, 30000);
=======
// Google Maps when GOOGLE_MAPS_API_KEY is configured; otherwise OpenStreetMap/Leaflet fallback.
(async function initFoodMap() {
  const key = window.FOODLOOP_GOOGLE_MAPS_KEY;
  if (key) {
    try {
      await new Promise((resolve,reject) => {
        const script=document.createElement('script');
        script.src=`https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&callback=initFoodLoopGoogleMap`;
        script.async=true; script.onerror=reject; window.initFoodLoopGoogleMap=resolve; document.head.append(script);
      });
      const map = new google.maps.Map($('#map'), {center:{lat:20.5937,lng:78.9629},zoom:5});
      const bounds = new google.maps.LatLngBounds();
      const {items}=await api('/api/listings?status=available&limit=100');
      const {rescued,open}=await api('/api/stats');
      $('#st-rescued').textContent=rescued; $('#st-open').textContent=open;
      items.filter(x=>x.lat&&x.lng).forEach(x=>{
        const marker=new google.maps.Marker({position:{lat:x.lat,lng:x.lng},map,title:x.food});
        const info=new google.maps.InfoWindow({content:`<b>${esc(x.food)}</b><br>${esc(x.provider||'')}`});
        marker.addListener('click',()=>info.open({anchor:marker,map}));
        bounds.extend(marker.position);
      });
      if(items.some(x=>x.lat&&x.lng)) map.fitBounds(bounds);
      return;
    } catch(e) { console.warn('Google Maps unavailable; using OpenStreetMap.',e); }
  }
  const map=L.map('map').setView([20.5937,78.9629],5);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'&copy; OpenStreetMap contributors'}).addTo(map);
  const pins=L.layerGroup().addTo(map);
  async function refresh(){
    const [page,stats]=await Promise.all([api('/api/listings?status=available&limit=100'),api('/api/stats')]);
    $('#st-rescued').textContent=stats.rescued; $('#st-open').textContent=stats.open; pins.clearLayers();
    const located=page.items.filter(l=>l.lat&&l.lng);
    located.forEach(l=>L.marker([l.lat,l.lng]).addTo(pins).bindPopup(`<b>${esc(l.food)}</b><br>${esc(l.provider||'')}<br>${esc(l.location||'')}`));
    if(located.length) map.fitBounds(located.map(l=>[l.lat,l.lng]),{padding:[30,30]});
  }
  refresh(); setInterval(refresh,30000);
})();
>>>>>>> origin/main
