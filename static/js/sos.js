/**
 * High-Reliability SOS Emergency Controller
 * Features:
 * - 2-second hold-to-activate / confirmation modal to prevent accidental activation
 * - Fresh GPS fix attempt with 8s timeout
 * - Stale location & manual text fallback
 * - Idempotency key (UUID) to prevent duplicates on retry
 * - Explicit retry UX on network failure
 */

function generateUUID() {
  if (crypto && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0;
    const v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

// Generate client_request_id once per session/form attempt
let clientRequestId = generateUUID();
let holdTimer = null;
let holdProgress = 0;
const HOLD_DURATION_MS = 2000;
const STEP_MS = 50;

document.addEventListener('DOMContentLoaded', () => {
  setupHoldToActivate();
  setupModalControls();
  setupRetryButton();
});

function setupHoldToActivate() {
  const triggerBtn = document.getElementById('sos-trigger-btn');
  const progressBar = document.getElementById('sos-hold-progress');

  if (!triggerBtn) return;

  function startHold(e) {
    e.preventDefault();
    holdProgress = 0;
    if (progressBar) progressBar.style.width = '0%';

    holdTimer = setInterval(() => {
      holdProgress += (STEP_MS / HOLD_DURATION_MS) * 100;
      if (progressBar) progressBar.style.width = Math.min(holdProgress, 100) + '%';

      if (holdProgress >= 100) {
        clearInterval(holdTimer);
        holdTimer = null;
        openSOSModal();
      }
    }, STEP_MS);
  }

  function cancelHold() {
    if (holdTimer) {
      clearInterval(holdTimer);
      holdTimer = null;
    }
    holdProgress = 0;
    if (progressBar) progressBar.style.width = '0%';
  }

  triggerBtn.addEventListener('mousedown', startHold);
  triggerBtn.addEventListener('touchstart', startHold, { passive: false });

  triggerBtn.addEventListener('mouseup', cancelHold);
  triggerBtn.addEventListener('mouseleave', cancelHold);
  triggerBtn.addEventListener('touchend', cancelHold);
  triggerBtn.addEventListener('touchcancel', cancelHold);
}

function openSOSModal() {
  const modal = document.getElementById('sos-confirm-modal');
  if (modal) modal.style.display = 'flex';
}

function closeSOSModal() {
  const modal = document.getElementById('sos-confirm-modal');
  if (modal) modal.style.display = 'none';
}

function setupModalControls() {
  const cancelBtn = document.getElementById('sos-modal-cancel');
  const confirmBtn = document.getElementById('sos-modal-confirm');

  if (cancelBtn) {
    cancelBtn.addEventListener('click', closeSOSModal);
  }

  if (confirmBtn) {
    confirmBtn.addEventListener('click', executeSOSDispatch);
  }
}

async function executeSOSDispatch() {
  const statusBox = document.getElementById('sos-dispatch-status');
  const errorBox = document.getElementById('sos-network-error');
  const confirmBtn = document.getElementById('sos-modal-confirm');

  if (statusBox) {
    statusBox.textContent = 'Acquiring high-accuracy GPS fix (max 8s)...';
    statusBox.style.display = 'block';
  }
  if (errorBox) errorBox.style.display = 'none';
  if (confirmBtn) confirmBtn.disabled = true;

  const category = document.getElementById('sos-category')?.value || 'OTHER_EMERGENCY';
  const message = document.getElementById('sos-message')?.value || 'Emergency SOS distress triggered';
  const manualLocation = document.getElementById('sos-manual-location')?.value || '';

  let coords = null;
  let locRecordedAt = null;

  // Attempt fresh GPS fix with 8s timeout
  try {
    coords = await getFreshGPS(8000);
    locRecordedAt = new Date().toISOString();
    if (statusBox) statusBox.textContent = 'GPS acquired. Sending emergency alert to server...';
  } catch (err) {
    console.warn("Fresh GPS fix could not be acquired within 8s:", err);
    if (statusBox) statusBox.textContent = 'GPS fix timed out. Submitting with manual location...';
  }

  // Submit SOS with client_request_id (idempotent)
  await submitSOSPayload({
    client_request_id: clientRequestId,
    category: category,
    alert_message: message,
    latitude: coords ? coords.latitude : null,
    longitude: coords ? coords.longitude : null,
    location_text: manualLocation,
    location_recorded_at: locRecordedAt,
  });
}

function getFreshGPS(timeoutMs) {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      return reject(new Error("Geolocation unsupported"));
    }

    navigator.geolocation.getCurrentPosition(
      (pos) => resolve(pos.coords),
      (err) => reject(err),
      {
        enableHighAccuracy: true,
        timeout: timeoutMs,
        maximumAge: 0,
      }
    );
  });
}

async function submitSOSPayload(payload) {
  const statusBox = document.getElementById('sos-dispatch-status');
  const errorBox = document.getElementById('sos-network-error');
  const confirmBtn = document.getElementById('sos-modal-confirm');

  try {
    const res = await apiRequest('/api/sos/create/', {
      method: 'POST',
      body: JSON.stringify(payload),
    });

    const data = await res.json();

    if (res.ok && data.alert) {
      if (statusBox) statusBox.textContent = 'Alert successfully recorded! Redirecting to live timeline...';
      // Success confirmed by server!
      setTimeout(() => {
        window.location.href = `/emergency/sos/${data.alert.id}/status/`;
      }, 800);
    } else {
      throw new Error(data.error || "Server could not process SOS alert.");
    }
  } catch (err) {
    console.error("SOS transmission error:", err);
    if (statusBox) statusBox.style.display = 'none';
    if (errorBox) {
      errorBox.innerHTML = `
        <strong>⚠️ Transmission Failed:</strong> ${err.message || 'Network disconnected.'}<br>
        Your entered information has been preserved. Please tap <strong>Retry SOS</strong> immediately.
      `;
      errorBox.style.display = 'block';
    }
    const retryBtn = document.getElementById('sos-retry-btn');
    if (retryBtn) retryBtn.style.display = 'inline-block';
    if (confirmBtn) confirmBtn.disabled = false;
  }
}

function setupRetryButton() {
  const retryBtn = document.getElementById('sos-retry-btn');
  if (retryBtn) {
    retryBtn.addEventListener('click', () => {
      executeSOSDispatch();
    });
  }
}
