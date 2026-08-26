let currentUser = null;
let allTickets = [];
let currentPage = 1;
const PAGE_SIZE = 16;

function alertInline(message) {
  const errorBox = document.getElementById("error-box");
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function serviceLabel(ticket) {
  return [ticket.needs_mechanical && "Mechanical", ticket.needs_cleaning && "Cleaning"]
    .filter(Boolean)
    .join(" + ");
}

function compactTicketCard(ticket) {
  const header = el("div", { className: "ticket-card-header" }, [
    el("h3", { text: `#${ticket.id} — ${ticket.vehicle.plate}` }),
    el("span", { className: `status-badge ${statusClass(ticket.overall_status)}`, text: statusLabel(ticket.overall_status) }),
  ]);

  const summaryItems = [
    el("span", { text: `${ticket.vehicle.manufacturer} ${ticket.vehicle.model}` }),
    el("span", { text: serviceLabel(ticket) }),
    el("span", { text: `Location: ${ticket.current_location}` }),
  ];
  if (ticket.customer) {
    summaryItems.push(el("span", { text: `Customer: ${ticket.customer.email}` }));
  }
  const summary = el("div", { className: "ticket-card-summary" }, summaryItems);

  const viewLink = el("a", { className: "button-link", text: "View Details", attrs: { href: `/tickets/${ticket.id}` } });
  return el("div", { className: "ticket-card" }, [header, summary, viewLink]);
}

function renderPagination(totalItems) {
  const container = document.getElementById("pagination");
  if (!container) return;
  clear(container);

  const totalPages = Math.ceil(totalItems / PAGE_SIZE);
  if (totalPages <= 1) {
    container.hidden = true;
    return;
  }

  container.hidden = false;

  const prevBtn = el("button", {
    className: "pagination-btn",
    text: "‹ Prev",
    onClick: () => { if (currentPage > 1) { currentPage--; renderPage(); } },
  });
  if (currentPage === 1) prevBtn.disabled = true;
  container.appendChild(prevBtn);

  for (let i = 1; i <= totalPages; i++) {
    const btn = el("button", {
      className: `pagination-btn${i === currentPage ? " active" : ""}`,
      text: String(i),
      onClick: () => { currentPage = i; renderPage(); },
    });
    container.appendChild(btn);
  }

  const nextBtn = el("button", {
    className: "pagination-btn",
    text: "Next ›",
    onClick: () => { if (currentPage < totalPages) { currentPage++; renderPage(); } },
  });
  if (currentPage === totalPages) nextBtn.disabled = true;
  container.appendChild(nextBtn);
}

function renderPage() {
  const list = document.getElementById("ticket-list");
  clear(list);
  list.className = "ticket-grid";

  const start = (currentPage - 1) * PAGE_SIZE;
  const page = allTickets.slice(start, start + PAGE_SIZE);
  page.forEach((t) => list.appendChild(compactTicketCard(t)));

  renderPagination(allTickets.length);
}

async function loadTickets() {
  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;

  const list = document.getElementById("ticket-list");
  const emptyState = document.getElementById("empty-state");
  clear(list);

  const includeArchived = document.getElementById("include-archived").checked;
  try {
    allTickets = await apiRequest(`/api/tickets${includeArchived ? "?include_archived=1" : ""}`);
    if (allTickets.length === 0) {
      emptyState.hidden = false;
      const pagination = document.getElementById("pagination");
      if (pagination) { clear(pagination); pagination.hidden = true; }
      return;
    }
    emptyState.hidden = true;
    currentPage = 1;
    renderPage();
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }
}

document.getElementById("include-archived").addEventListener("change", loadTickets);

requireUser().then(async (user) => {
  if (!user) return;
  currentUser = user;
  document.getElementById("page-title").textContent =
    user.role === "Admin" || user.role === "Super Admin" ? "Dispatch Board" : "My Tickets";
  await loadTickets();
});
