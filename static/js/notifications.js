/**
 * Central Notifications Client Poller
 */

document.addEventListener('DOMContentLoaded', () => {
  fetchUnreadNotificationCount();
  // Poll every 10 seconds per Section 2
  setInterval(fetchUnreadNotificationCount, 10000);
});

async function fetchUnreadNotificationCount() {
  const badge = document.getElementById('nav-notification-badge');
  if (!badge) return;

  try {
    const res = await apiRequest('/api/notifications/unread-count/');
    if (res.ok) {
      const data = await res.json();
      const count = data.unread_count || 0;
      if (count > 0) {
        badge.textContent = count;
        badge.style.display = 'inline-flex';
      } else {
        badge.style.display = 'none';
      }
    }
  } catch (err) {
    // Non-blocking background poll failure
  }
}
