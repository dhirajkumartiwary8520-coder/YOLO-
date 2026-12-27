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
