// Smart Parking — Slot toggle animation & stats sync (skip for readonly dashboard)

document.querySelectorAll('.slots:not(.slots-readonly) .slot').forEach(slot => {
  slot.addEventListener('click', () => {
    if (slot.classList.contains('free')) {
      slot.classList.remove('free');
      slot.classList.add('busy');
    } else {
      slot.classList.remove('busy');
      slot.classList.add('free');
    }
    updateStats();
  });
});

function updateStats() {
  const slots = document.querySelectorAll('.slot');
  const total = slots.length;
  const available = document.querySelectorAll('.slot.free').length;
  const occupied = total - available;

  const totalEl = document.getElementById('total');
  const availEl = document.getElementById('available');
  const occEl = document.getElementById('occupied');
  if (totalEl) totalEl.textContent = total;
  if (availEl) availEl.textContent = available;
  if (occEl) occEl.textContent = occupied;
}
