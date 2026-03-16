/**
 * Cities — Browse parking by city (Google "near me" style)
 */
(async function () {
  const $grid = document.getElementById('cities-grid');

  const res = await fetch('/api/cities');
  const data = await res.json();
  const cities = data.cities || [];

  if (cities.length === 0) {
    $grid.innerHTML = '<p class="empty-state">No cities with parking yet.</p>';
    return;
  }

  $grid.innerHTML = cities.map(c => `
    <a href="/find-parking?city=${encodeURIComponent(c.city)}" class="city-card glass">
      <span class="city-name">${c.city}${c.country ? ', ' + c.country : ''}</span>
      <span class="city-stats">${c.lot_count} lots · ${c.available || 0} spots available</span>
    </a>
  `).join('');
})();
