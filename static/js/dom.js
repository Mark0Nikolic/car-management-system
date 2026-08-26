// Small helpers so we never build HTML via string interpolation (avoids XSS
// from user-controlled data like plates, locations, or work log text).

function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = options.text;
  if (options.attrs) {
    Object.entries(options.attrs).forEach(([key, value]) => node.setAttribute(key, value));
  }
  if (options.onClick) node.addEventListener("click", options.onClick);
  children.forEach((child) => child && node.appendChild(child));
  return node;
}

function textCell(value) {
  return el("td", { text: value === null || value === undefined || value === "" ? "—" : String(value) });
}

function clear(node) {
  while (node.firstChild) node.removeChild(node.firstChild);
}

function showModal(options) {
  const { title, body, confirmText = "Confirm", cancelText = "Cancel", danger = false, onConfirm } = options;

  // Never stack dialogs -- a double-click would queue a second one behind it.
  if (document.querySelector(".modal-overlay")) return;

  const overlay = el("div", { className: "modal-overlay" });
  const card = el("div", { className: "modal-card" });

  card.appendChild(el("h2", { className: "modal-title", text: title }));

  if (typeof body === "string") {
    card.appendChild(el("p", { className: "modal-body", text: body }));
  } else {
    const wrapper = el("div", { className: "modal-body" });
    wrapper.appendChild(body);
    card.appendChild(wrapper);
  }

  const actions = el("div", { className: "modal-actions" });

  const cancelBtn = el("button", {
    className: "secondary",
    text: cancelText,
    onClick: () => overlay.remove(),
  });

  const confirmBtn = el("button", {
    className: danger ? "btn-danger" : "",
    text: confirmText,
    onClick: () => {
      overlay.remove();
      onConfirm();
    },
  });

  actions.appendChild(cancelBtn);
  actions.appendChild(confirmBtn);
  card.appendChild(actions);
  overlay.appendChild(card);
  document.body.appendChild(overlay);
  confirmBtn.focus();
}

function statusClass(overallStatus) {
  switch (overallStatus) {
    case "Pending":
      return "status-pending";
    case "In Progress":
      return "status-in-progress";
    case "Ready For Pickup":
      return "status-ready";
    case "Archived":
      return "status-archived";
    default:
      return "status-pending";
  }
}

function statusLabel(overallStatus) {
  switch (overallStatus) {
    case "Ready For Pickup":
      return "Ready";
    case "Archived":
      return "Closed";
    default:
      return overallStatus;
  }
}
