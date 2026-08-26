// Mirrors EMAIL_RE in auth.py, which is the authoritative check.
const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/;

function isValidEmail(email) {
  return EMAIL_PATTERN.test(email);
}

// In-flight writes, so a double-click reuses the pending request instead of
// sending a duplicate. Only string bodies are keyed; FormData is never reused.
const inFlightWrites = new Map();

async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const key =
    method !== "GET" && typeof options.body === "string"
      ? `${method} ${path} ${options.body}`
      : null;

  if (key && inFlightWrites.has(key)) return inFlightWrites.get(key);

  const pending = sendRequest(path, options);

  if (key) {
    inFlightWrites.set(key, pending);
    const release = () => inFlightWrites.delete(key);
    // Both handlers, so a rejection is observed and never surfaces as an
    // unhandled promise rejection.
    pending.then(release, release);
  }

  return pending;
}

// Locks a button while an async action runs. The label is only restored if the
// action didn't change it itself.
async function withButtonLock(button, action) {
  if (button && button.disabled) return;
  const label = button ? button.textContent : null;
  if (button) {
    button.disabled = true;
    button.textContent = "Working…";
  }
  try {
    return await action();
  } finally {
    if (button) {
      button.disabled = false;
      if (button.textContent === "Working…") button.textContent = label;
    }
  }
}

async function sendRequest(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch (err) {
    data = null;
  }

  if (!response.ok) {
    const message = (data && data.error) || `Request failed (${response.status})`;
    throw new Error(message);
  }

  return data;
}
