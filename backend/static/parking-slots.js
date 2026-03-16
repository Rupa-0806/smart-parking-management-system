/**
 * Parking Slots — View and reserve individual slots in a lot
 */
(function () {
  const lot = window.LOT;
  const $grid = document.getElementById('slots-grid');
  const $directions = document.getElementById('btn-directions');

  $directions.href = `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(lot.lat + ',' + lot.lng)}`;

  async function loadSlots() {
    const res = await fetch(`/api/parking/${lot.id}/slots`);
    const data = await res.json();
    const slots = data.slots || [];

    if (slots.length === 0) {
      $grid.innerHTML = '<p class="empty-state">No slots found.</p>';
      return;
    }

    $grid.innerHTML = slots.map(s => `
      <div class="slot-item ${s.status}" data-id="${s.id}" data-status="${s.status}">
        ${s.slot_label}
      </div>
    `).join('');

    $grid.querySelectorAll('.slot-item.free').forEach(el => {
      el.style.cursor = 'pointer';
      el.addEventListener('click', () => reserve(parseInt(el.dataset.id, 10)));
    });
  }

  async function reserve(slotId) {
    const res = await fetch(`/api/parking/${lot.id}/reserve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ slot_id: slotId })
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok && data.reservation_id) {
      window.location.href = `/payment/${data.reservation_id}`;
    } else {
      alert(data.error || 'Reservation failed.');
    }
  }

  loadSlots();
})();
