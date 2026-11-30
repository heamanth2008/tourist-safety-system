/**
 * Incident Reporting Location Helper & Leaflet Pin Picker
 */

let incidentMap = null;
let incidentMarker = null;

document.addEventListener('DOMContentLoaded', () => {
  initIncidentMap();
  setupCurrentLocationButton();
});

function initIncidentMap() {
  const container = document.getElementById('incident-map-picker');
  if (!container) return;

  const latInput = document.getElementById('id_latitude');
  const lonInput = document.getElementById('id_longitude');

  let defaultLat = 20.5937;
  let defaultLon = 78.9629;
  let zoom = 5;

  if (latInput && latInput.value && lonInput && lonInput.value) {
    defaultLat = parseFloat(latInput.value);
    defaultLon = parseFloat(lonInput.value);
    zoom = 14;
  }

  incidentMap = L.map('incident-map-picker').setView([defaultLat, defaultLon], zoom);

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(incidentMap);

  if (latInput && latInput.value && lonInput && lonInput.value) {
    incidentMarker = L.marker([defaultLat, defaultLon]).addTo(incidentMap);
  }

  incidentMap.on('click', (e) => {
    const lat = e.latlng.lat;
    const lon = e.latlng.lng;
    setIncidentCoordinates(lat, lon);
  });
}

function setIncidentCoordinates(lat, lon) {
  const latInput = document.getElementById('id_latitude');
  const lonInput = document.getElementById('id_longitude');
  const displaySpan = document.getElementById('selected-coords-display');

  if (latInput) latInput.value = lat.toFixed(7);
  if (lonInput) lonInput.value = lon.toFixed(7);

  if (displaySpan) {
    displaySpan.textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
  }

  if (incidentMarker) {
    incidentMarker.setLatLng([lat, lon]);
  } else if (incidentMap) {
    incidentMarker = L.marker([lat, lon]).addTo(incidentMap);
  }
}

function setupCurrentLocationButton() {
  const btn = document.getElementById('btn-use-current-location');
  if (!btn) return;

  btn.addEventListener('click', () => {
    if (!navigator.geolocation) {
      alert("Geolocation is not supported by your browser.");
      return;
    }

    btn.textContent = 'Acquiring GPS...';
    btn.disabled = true;

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        setIncidentCoordinates(lat, lon);
        if (incidentMap) {
          incidentMap.setView([lat, lon], 15);
        }
        btn.textContent = '📍 GPS Located!';
        btn.disabled = false;
      },
      (err) => {
        alert("Could not fetch current GPS position: " + err.message);
        btn.textContent = '📍 Use My Current Location';
        btn.disabled = false;
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  });
}
