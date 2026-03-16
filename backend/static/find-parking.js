/**
 * Smart Parking Finder — Google "near me parking" style
 */
(function () {
  const RADIUS_KM = 150;
  const SYNC_INTERVAL_MS = 30000;

  let map = null;
  let markers = [];
  let currentLots = [];
  let userLat = null;
  let userLng = null;
  let activeFilters = new Set();
  let sortBy = 'distance';

  const $searchInput = document.getElementById('search-input');
  const $btnLocation = document.getElementById('btn-location');
  const $btnSync = document.getElementById('btn-sync');
  const $resultsList = document.getElementById('results-list');
  const $sortSelect = document.getElementById('sort-select');

  function initMap(lat = 16.5062, lng = 80.648) {
    if (map) map.remove();
    map = L.map('map').setView([lat, lng], 13);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap, &copy; CARTO'
    }).addTo(map);
  }

  function getPinColor(lot) {
    const avail = lot.available || 0;
    if (avail >= 10) return '#10B981';
    if (avail >= 2) return '#F59E0B';
    return '#EF4444';
  }

  function clearMarkers() {
    markers.forEach(m => m.remove());
    markers = [];
  }

  function addMarkers(lots) {
    clearMarkers();
    lots.forEach(lot => {
      const color = getPinColor(lot);
      const icon = L.divIcon({
        className: 'custom-marker',
        html: `<span style="background:${color};width:20px;height:20px;border-radius:50%;display:inline-block;border:3px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.3)"></span>`,
        iconSize: [26, 26]
      });
      const m = L.marker([lot.lat, lot.lng], { icon }).addTo(map);
      m.bindPopup(`
        <div class="popup-content">
          <strong>${lot.name}</strong><br>
          ${lot.address || ''}<br>
          ₹${lot.price_per_hr}/hr · ${lot.available}/${lot.total_spots} spots<br>
          <a href="/parking-slots/${lot.id}" class="popup-reserve">View slots & Reserve</a>
        </div>
      `);
      markers.push(m);
    });
  }

  function directionsUrl(lat, lng) {
    return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(lat + ',' + lng)}`;
  }

  function starRating(r) {
    const full = Math.floor(r || 4);
    const half = (r || 4) % 1 >= 0.5;
    let s = '★'.repeat(full) + (half ? '½' : '') + '☆'.repeat(5 - full - (half ? 1 : 0));
    return s.substring(0, 5);
  }

  async function geocode(q) {
    const res = await fetch(`/api/geocode?q=${encodeURIComponent(q)}`);
    const data = await res.json();
    if (data.lat && data.lng) return { lat: data.lat, lng: data.lng };
    return null;
  }

  async function fetchNearby(lat, lng, city) {
    let url = `/api/parking/nearby?lat=${lat}&lng=${lng}&radius_km=${RADIUS_KM}`;
    if (city) url += `&city=${encodeURIComponent(city)}`;
    const res = await fetch(url);
    const data = await res.json();
    return data.lots || [];
  }

  async function fetchByCity(city) {
    const res = await fetch(`/api/parking/by-city/${encodeURIComponent(city)}`);
    const data = await res.json();
    return data.lots || [];
  }

  async function fetchByCountry(country) {
    const res = await fetch(`/api/parking/by-country/${encodeURIComponent(country)}`);
    const data = await res.json();
    return data.lots || [];
  }

  async function fetchAllLots() {
    const res = await fetch('/api/parking/all');
    const data = await res.json();
    return data.lots || [];
  }

  async function loadAllLotsOnInit() {
    const lots = await fetchAllLots();
    currentLots = lots;
    applyFiltersAndRender();
    if (lots.length > 0) {
      const lats = lots.map(l => l.lat);
      const lngs = lots.map(l => l.lng);
      const bounds = L.latLngBounds([[Math.min(...lats), Math.min(...lngs)], [Math.max(...lats), Math.max(...lngs)]]);
      map.fitBounds(bounds, { padding: [30, 30] });
    } else {
      map.setView([20, 0], 2);
    }
  }

  async function search() {
    const q = $searchInput.value.trim();
    if (!q) return;
    const coords = await geocode(q);
    if (!coords) {
      alert('Location not found. Try a different address or city.');
      return;
    }
    userLat = coords.lat;
    userLng = coords.lng;
    map.setView([userLat, userLng], 14);
    const lots = await fetchNearby(userLat, userLng, q);
    currentLots = lots;
    applyFiltersAndRender();
  }

  async function loadByCity(city) {
    const lots = await fetchByCity(city);
    userLat = lots[0]?.lat || 37.7749;
    userLng = lots[0]?.lng || -122.4194;
    map.setView([userLat, userLng], 12);
    currentLots = lots;
    applyFiltersAndRender();
  }

  async function loadLots() {
    if (userLat == null || userLng == null) return;
    const city = $searchInput.value.trim();
    const lots = city ? await fetchNearby(userLat, userLng, city) : await fetchNearby(userLat, userLng);
    currentLots = lots;
    applyFiltersAndRender();
  }

  function applyFilters(lots) {
    let out = [...lots];
    if (activeFilters.has('available')) out = out.filter(l => (l.available || 0) >= 1);
    if (activeFilters.has('electric')) out = out.filter(l => l.electric);
    if (activeFilters.has('covered')) out = out.filter(l => l.covered);
    if (activeFilters.has('cheapest')) out.sort((a, b) => (a.price_per_hr || 0) - (b.price_per_hr || 0));
    else {
      switch (sortBy) {
        case 'price': out.sort((a, b) => (a.price_per_hr || 0) - (b.price_per_hr || 0)); break;
        case 'availability': out.sort((a, b) => (b.available || 0) - (a.available || 0)); break;
        case 'rating': out.sort((a, b) => (b.rating || 0) - (a.rating || 0)); break;
        default: out.sort((a, b) => (a.distance || 0) - (b.distance || 0));
      }
    }
    return out;
  }

  function renderResults(lots) {
    if (lots.length === 0) {
      $resultsList.innerHTML = '<p class="empty-state">No parking lots found. Try a different location or filters.</p>';
      addMarkers([]);
      return;
    }
    $resultsList.innerHTML = lots.map(lot => {
      const color = getPinColor(lot);
      const dist = lot.distance_km != null ? lot.distance_km.toFixed(1) + ' km' : (lot.distance != null ? lot.distance.toFixed(1) + ' km' : '');
      const img = lot.image_url || 'https://placehold.co/400x200/1E293B/64748B?text=Parking';
      const dirUrl = directionsUrl(lot.lat, lot.lng);
      return `
        <div class="lot-card google-style" data-id="${lot.id}">
          <div class="lot-card-left">
            <img src="${img}" alt="" class="lot-thumb">
            <div class="lot-badge-small" style="background:${color}">${lot.available}/${lot.total_spots}</div>
          </div>
          <div class="lot-card-right">
            <h3 class="lot-name">${lot.name}</h3>
            <p class="lot-address">${lot.address || ''}${lot.city ? ', ' + lot.city : ''}</p>
            <div class="lot-meta">
              <span class="lot-rating">⭐ ${lot.rating || 4.0}</span>
              ${lot.hours ? `<span class="lot-hours">🕐 ${lot.hours}</span>` : ''}
            </div>
            ${dist ? `<p class="lot-distance">${dist}</p>` : ''}
            <p class="lot-price">₹${lot.price_per_hr}/hr</p>
            <div class="lot-actions">
              <a href="${dirUrl}" target="_blank" rel="noopener" class="btn-directions">📍 Directions</a>
              <a href="/parking-slots/${lot.id}" class="btn-reserve">Reserve</a>
              <a href="/select-lot/${lot.id}" class="btn-select-dash">Add to Dashboard</a>
            </div>
          </div>
        </div>
      `;
    }).join('');

    addMarkers(lots);
  }

  function applyFiltersAndRender() {
    const filtered = applyFilters(currentLots);
    renderResults(filtered);
  }

  function enableLocation() {
    if (!navigator.geolocation) {
      alert('Geolocation not supported.');
      return;
    }
    $btnLocation.textContent = 'Locating...';
    navigator.geolocation.getCurrentPosition(
      pos => {
        userLat = pos.coords.latitude;
        userLng = pos.coords.longitude;
        map.setView([userLat, userLng], 14);
        $btnLocation.textContent = '📍 Location On';
        loadLots();
      },
      () => {
        $btnLocation.textContent = '📍 Enable Location';
        alert('Could not get your location.');
      }
    );
  }

  async function sync() {
    $btnSync.textContent = 'Syncing...';
    await fetch('/api/parking/sync', { method: 'POST' });
    await loadLots();
    $btnSync.textContent = '🔄 Refresh';
  }

  function toggleFilter(filter) {
    if (activeFilters.has(filter)) activeFilters.delete(filter);
    else activeFilters.add(filter);
    document.querySelectorAll('.chip').forEach(c => {
      c.classList.toggle('active', activeFilters.has(c.dataset.filter));
    });
    applyFiltersAndRender();
  }

  async function loadByCountry(country) {
    const lots = await fetchByCountry(country);
    if (lots.length > 0) {
      const lats = lots.map(l => l.lat);
      const lngs = lots.map(l => l.lng);
      const bounds = L.latLngBounds([[Math.min(...lats), Math.min(...lngs)], [Math.max(...lats), Math.max(...lngs)]]);
      map.fitBounds(bounds, { padding: [30, 30] });
    }
    currentLots = lots;
    applyFiltersAndRender();
  }

  // Init — always show parking on load
  initMap();
  const initialCity = (window.INITIAL_CITY || '').trim();
  const initialCountry = (window.INITIAL_COUNTRY || '').trim();
  if (initialCountry) {
    $searchInput.value = initialCountry;
    loadByCountry(initialCountry);
  } else if (initialCity) {
    $searchInput.value = initialCity;
    loadByCity(initialCity);
  } else {
    loadAllLotsOnInit();
  }

  document.querySelectorAll('.chip').forEach(c => {
    c.addEventListener('click', () => toggleFilter(c.dataset.filter));
  });
  $sortSelect?.addEventListener('change', () => {
    sortBy = $sortSelect.value;
    applyFiltersAndRender();
  });
  $searchInput.addEventListener('keydown', e => { if (e.key === 'Enter') search(); });
  $btnLocation.addEventListener('click', enableLocation);
  $btnSync.addEventListener('click', sync);

  let searchDebounce;
  $searchInput.addEventListener('input', () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(search, 600);
  });

  setInterval(sync, SYNC_INTERVAL_MS);
})();
