/**
 * Consented Location Sharing - Leaflet & Geolocation API Controller
 */

let map = null;
let currentMarker = null;
let accuracyCircle = null;
let watchId = null;
let lastUploadTime = 0;
let lastUploadedCoords = null;
const UPLOAD_THROTTLE_MS = 30000; // 30 seconds

document.addEventListener('DOMContentLoaded', () => {
  initMap();
  setupEventListeners();
});

function initMap() {
  const mapElement = document.getElementById('location-map');
  if (!mapElement) return;

  const defaultLat = 20.5937;
  const defaultLon = 78.9629;
  const initialZoom = 5;

  map = L.map('location-map').setView([defaultLat, defaultLon], initialZoom);

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);

  // If latest coordinates exist on data attributes, center on them
  const initialLat = mapElement.dataset.lat;
  const initialLon = mapElement.dataset.lon;
  if (initialLat && initialLon) {
    updateMapMarker(parseFloat(initialLat), parseFloat(initialLon), null);
    map.setView([parseFloat(initialLat), parseFloat(initialLon)], 14);
  }
}

function setupEventListeners() {
  const startBtn = document.getElementById('btn-start-sharing');
  const stopBtn = document.getElementById('btn-stop-sharing');

  if (startBtn) {
    startBtn.addEventListener('click', startSharing);
  }

  if (stopBtn) {
    stopBtn.addEventListener('click', stopSharing);
  }

  window.addEventListener('beforeunload', () => {
    if (watchId !== null) {
      navigator.geolocation.clearWatch(watchId);
    }
  });
}

async function startSharing() {
  const statusBadge = document.getElementById('sharing-status-badge');
  const errorBox = document.getElementById('location-error-box');
  const manualBox = document.getElementById('manual-location-box');

  if (errorBox) errorBox.style.display = 'none';

  if (!navigator.geolocation) {
    showError("Geolocation is not supported by your browser. Please enter your location manually.");
    if (manualBox) manualBox.style.display = 'block';
    return;
  }

  try {
    const res = await apiRequest('/api/location/start/', { method: 'POST' });
    if (!res.ok) {
      showError("Failed to initiate sharing session. Please try again.");
      return;
    }

    // Toggle UI buttons
    document.getElementById('btn-start-sharing').style.display = 'none';
    document.getElementById('btn-stop-sharing').style.display = 'inline-flex';
    statusBadge.textContent = 'Active (Broadcasting)';
    statusBadge.style.backgroundColor = '#DCFCE7';
    statusBadge.style.color = '#166534';

    // Start watching position
    watchId = navigator.geolocation.watchPosition(
      handlePositionUpdate,
      handlePositionError,
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 10000,
      }
    );
  } catch (err) {
    showError("Connection error while activating session.");
  }
}

async function stopSharing() {
  if (watchId !== null) {
    navigator.geolocation.clearWatch(watchId);
    watchId = null;
  }

  try {
    await apiRequest('/api/location/stop-sharing/', { method: 'POST' });
  } catch (err) {
    console.error("Stop sharing API call failed:", err);
  }

  // Toggle UI buttons
  const startBtn = document.getElementById('btn-start-sharing');
  const stopBtn = document.getElementById('btn-stop-sharing');
  const statusBadge = document.getElementById('sharing-status-badge');

  if (startBtn) startBtn.style.display = 'inline-flex';
  if (stopBtn) stopBtn.style.display = 'none';
  if (statusBadge) {
    statusBadge.textContent = 'Inactive (Stopped)';
    statusBadge.style.backgroundColor = '#F1F5F9';
    statusBadge.style.color = '#475569';
  }
}

function handlePositionUpdate(position) {
  const lat = position.coords.latitude;
  const lon = position.coords.longitude;
  const accuracy = position.coords.accuracy;
  const now = Date.now();

  updateMapMarker(lat, lon, accuracy);
  updateCoordinateDisplay(lat, lon, accuracy, new Date());

  // Throttled upload to server (every 30 seconds or significant movement)
  if (now - lastUploadTime >= UPLOAD_THROTTLE_MS || hasMovedSignificantly(lat, lon)) {
    uploadCoordinates(lat, lon, accuracy);
    lastUploadTime = now;
    lastUploadedCoords = { lat, lon };
  }
}

function hasMovedSignificantly(lat, lon) {
  if (!lastUploadedCoords) return true;
  const dist = Math.hypot(lat - lastUploadedCoords.lat, lon - lastUploadedCoords.lon);
  return dist > 0.0003; // ~30 meters change
}

async function uploadCoordinates(latitude, longitude, accuracy) {
  try {
    await apiRequest('/api/location/share/', {
      method: 'POST',
      body: JSON.stringify({
        latitude: latitude,
        longitude: longitude,
        accuracy: accuracy,
        recorded_at: new Date().toISOString(),
      }),
    });
  } catch (err) {
    console.error("Coordinate upload failed:", err);
  }
}

function updateMapMarker(lat, lon, accuracy) {
  if (!map) return;

  if (currentMarker) {
    currentMarker.setLatLng([lat, lon]);
  } else {
    currentMarker = L.marker([lat, lon]).addTo(map);
    currentMarker.bindPopup("<b>Your Current Position</b>").openPopup();
  }

  if (accuracy) {
    if (accuracyCircle) {
      accuracyCircle.setLatLng([lat, lon]);
      accuracyCircle.setRadius(accuracy);
    } else {
      accuracyCircle = L.circle([lat, lon], {
        radius: accuracy,
        color: '#1565C0',
        fillColor: '#60A5FA',
        fillOpacity: 0.2,
      }).addTo(map);
    }
  }

  map.setView([lat, lon], 15);
}

function updateCoordinateDisplay(lat, lon, accuracy, dateObj) {
  const latSpan = document.getElementById('disp-latitude');
  const lonSpan = document.getElementById('disp-longitude');
  const accSpan = document.getElementById('disp-accuracy');
  const timeSpan = document.getElementById('disp-updated');

  if (latSpan) latSpan.textContent = lat.toFixed(6);
  if (lonSpan) lonSpan.textContent = lon.toFixed(6);
  if (accSpan) accSpan.textContent = accuracy ? `${Math.round(accuracy)} m` : 'N/A';
  if (timeSpan) timeSpan.textContent = dateObj.toLocaleTimeString();
}

function handlePositionError(error) {
  let msg = "Unable to retrieve GPS coordinates.";
  if (error.code === error.PERMISSION_DENIED) {
    msg = "Location permission denied. Please allow location access in your browser or use the manual location fallback below.";
  } else if (error.code === error.TIMEOUT) {
    msg = "GPS request timed out. Please check device location settings.";
  }
  showError(msg);

  const manualBox = document.getElementById('manual-location-box');
  if (manualBox) manualBox.style.display = 'block';
}

function showError(msg) {
  const box = document.getElementById('location-error-box');
  if (box) {
    box.textContent = msg;
    box.style.display = 'block';
  }
}
