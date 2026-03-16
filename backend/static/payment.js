/**
 * Payment — Charge per hour, simulated card payment
 */
(function () {
  const rid = window.RESERVATION_ID;
  const pricePerHr = window.PRICE_PER_HR;
  const $hours = document.getElementById('hours');
  const $total = document.getElementById('total-amount');
  const $payAmount = document.getElementById('pay-amount');
  const $form = document.getElementById('payment-form');
  const $btnPay = document.getElementById('btn-pay');

  function updateTotal() {
    const hrs = Math.max(0.5, parseFloat($hours.value) || 1);
    const amt = Math.round(pricePerHr * hrs);
    $total.textContent = '₹' + amt;
    $payAmount.textContent = amt;
  }

  $hours.addEventListener('input', updateTotal);
  updateTotal();

  $form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const hours = Math.max(0.5, parseFloat($hours.value) || 1);
    $btnPay.disabled = true;
    $btnPay.textContent = 'Processing...';

    try {
      const res = await fetch(`/api/payment/${rid}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ hours })
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        window.location.href = '/booking-confirmed/' + (data.reservation_id || rid);
      } else {
        alert(data.error || 'Payment failed.');
      }
    } catch (err) {
      alert('Payment failed. Please try again.');
    }
    $btnPay.disabled = false;
    $btnPay.innerHTML = 'Pay ₹<span id="pay-amount">' + Math.round(pricePerHr * hours) + '</span>';
  });
})();
