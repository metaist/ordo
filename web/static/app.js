/**
 * ordo - client-side JavaScript
 */

// Utility functions
const api = {
  async get(path) {
    const response = await fetch(`/api${path}`);
    if (!response.ok) throw new Error(`API error: ${response.status}`);
    return response.json();
  },

  async post(path, data) {
    const response = await fetch(`/api${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error(`API error: ${response.status}`);
    return response.json();
  },

  async patch(path) {
    const response = await fetch(`/api${path}`, { method: 'PATCH' });
    if (!response.ok) throw new Error(`API error: ${response.status}`);
    return response.json();
  },
};

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function formatDate(iso) {
  const date = new Date(iso);
  const now = new Date();
  const diff = now - date;

  // Less than 24 hours: show time
  if (diff < 86400000) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }
  // Less than 7 days: show day
  if (diff < 604800000) {
    return date.toLocaleDateString([], { weekday: 'short' });
  }
  // Otherwise: show date
  return date.toLocaleDateString();
}

// Service worker registration for push notifications (future)
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/static/sw.js').catch(err => {
    console.log('Service worker registration failed:', err);
  });
}
