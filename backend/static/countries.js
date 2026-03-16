/**
 * Countries — Browse parking by country
 */
(async function () {
  const $grid = document.getElementById('countries-grid');
  const res = await fetch('/api/countries');
  const data = await res.json();
  const countries = data.countries || [];

  if (countries.length === 0) {
    $grid.innerHTML = '<p class="empty-state">No countries with parking yet.</p>';
    return;
  }

  $grid.innerHTML = countries.map(c => `
    <a href="/find-parking?country=${encodeURIComponent(c.country)}" class="city-card glass">
      <span class="city-name">${c.country}</span>
      <span class="city-stats">${c.lot_count} lots · ${c.available || 0} spots available</span>
    </a>
  `).join('');
})();
