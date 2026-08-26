const STAFF_CREATABLE_ROLES = {
  Admin: ["Mechanic", "Detailer"],
  "Super Admin": ["Mechanic", "Detailer", "Admin", "Super Admin"],
};

function setupStaffForm(role) {
  const section = document.getElementById("staff-section");
  const options = STAFF_CREATABLE_ROLES[role];

  if (!options) {
    section.hidden = true;
    return;
  }

  section.hidden = false;
  const roleSelect = document.getElementById("staff-role");
  clear(roleSelect);
  options.forEach((roleName) => {
    roleSelect.appendChild(el("option", { text: roleName, attrs: { value: roleName } }));
  });
}

document.getElementById("staff-form").addEventListener("submit", async (event) => {
  event.preventDefault();

  const msgBox = document.getElementById("staff-message");
  msgBox.hidden = true;

  const email = document.getElementById("staff-email").value.trim();
  const password = document.getElementById("staff-password").value;
  const role = document.getElementById("staff-role").value;

  try {
    await apiRequest("/api/auth/staff", {
      method: "POST",
      body: JSON.stringify({ email, password, role }),
    });
    msgBox.className = "alert alert-success";
    msgBox.textContent = `${role} account created for ${email}.`;
    msgBox.hidden = false;
    event.target.reset();
  } catch (err) {
    msgBox.className = "alert alert-error";
    msgBox.textContent = err.message;
    msgBox.hidden = false;
  }
});

function statCard(label, value, tone) {
  return el("div", { className: `stat-card ${tone}` }, [
    el("div", { className: "stat-value", text: String(value) }),
    el("div", { className: "stat-label", text: label }),
  ]);
}

async function loadStats(user) {
  const grid = document.getElementById("stat-grid");
  if (!grid) return;

  let tickets = [];
  try {
    tickets = await apiRequest("/api/tickets");
  } catch (err) {
    return;
  }
  const countByStatus = (status) => tickets.filter((t) => t.overall_status === status).length;

  const cards = [];

  // Mechanics/Detailers can't list vehicles, so only show that tile where it's meaningful.
  if (["Customer", "Admin", "Super Admin"].includes(user.role)) {
    let vehicles = [];
    try {
      vehicles = await apiRequest("/api/vehicles");
    } catch (err) {
      vehicles = [];
    }
    cards.push(statCard(user.role === "Customer" ? "My Vehicles" : "Vehicles", vehicles.length, "neutral"));
  }

  cards.push(statCard("Pending", countByStatus("Pending"), "pending"));
  cards.push(statCard("In Progress", countByStatus("In Progress"), "progress"));
  cards.push(statCard("Ready for Pickup", countByStatus("Ready For Pickup"), "ready"));

  clear(grid);
  cards.forEach((card) => grid.appendChild(card));
}

function formatDuration(minutes) {
  if (minutes === 0) return "—";
  if (minutes < 60) return `${Math.round(minutes)}m`;
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return m > 0 ? `${h}h ${m}m` : `${h}h`;
}

function formatHours(h) {
  if (h === 0) return "0h";
  if (h < 1) return `${Math.round(h * 60)}m`;
  return `${h}h`;
}

async function loadMyStats(user) {
  const section = document.getElementById("my-stats-section");
  if (!section) return;

  const showFor = ["Mechanic", "Detailer", "Customer"];
  if (!showFor.includes(user.role)) {
    section.hidden = true;
    return;
  }

  try {
    const stats = await apiRequest("/api/tickets/my-stats");
    const grid = document.getElementById("my-stats-grid");
    clear(grid);

    const cards = [
      statCard("Done This Week", stats.completed_this_week, "ready"),
      statCard("Done This Month", stats.completed_this_month, "neutral"),
    ];

    if (user.role === "Mechanic" || user.role === "Detailer") {
      cards.push(statCard("Avg. Per Job", formatDuration(stats.avg_time_per_job), "neutral"));
      cards.push(statCard("Hours Today", formatHours(stats.hours_today), "progress"));
    }

    cards.forEach((c) => grid.appendChild(c));
    section.hidden = false;
  } catch (_) {}
}

function timeAgo(isoString) {
  const diff = (Date.now() - new Date(isoString).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

async function loadRecentActivity(user) {
  const section = document.getElementById("recent-activity-section");
  if (!section) return;

  const showFor = ["Mechanic", "Detailer", "Customer"];
  if (!showFor.includes(user.role)) {
    section.hidden = true;
    return;
  }

  try {
    const items = await apiRequest("/api/tickets/recent-activity");
    const feed = document.getElementById("activity-feed");
    const noActivity = document.getElementById("no-activity");
    clear(feed);

    if (items.length === 0) {
      noActivity.hidden = false;
      section.hidden = false;
      return;
    }

    noActivity.hidden = true;
    items.forEach((item) => {
      const row = el("div", { className: "activity-row" });
      const time = el("span", { className: "activity-time", text: timeAgo(item.created_at) });

      if (item.type === "work_log") {
        const link = el("a", {
          attrs: { href: `/tickets/${item.ticket_id}` },
          text: `${item.vehicle_plate}`,
        });
        const desc = el("span", { className: "activity-desc" });
        const badge = el("span", { className: "activity-badge", text: item.log_type });
        desc.appendChild(badge);
        desc.appendChild(document.createTextNode(" "));
        desc.appendChild(link);
        desc.appendChild(document.createTextNode(` — ${item.text}`));
        row.appendChild(desc);
      } else {
        const desc = el("span", { className: "activity-desc" });
        if (item.link) {
          const link = el("a", { attrs: { href: item.link }, text: item.message });
          desc.appendChild(link);
        } else {
          desc.textContent = item.message;
        }
        row.appendChild(desc);
      }

      row.appendChild(time);
      feed.appendChild(row);
    });

    section.hidden = false;
  } catch (_) {}
}

requireUser().then((user) => {
  if (!user) return;
  const displayName = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.email;
  document.getElementById("user-name").textContent = displayName;
  setupStaffForm(user.role);
  loadStats(user);
  loadMyStats(user);
  loadRecentActivity(user);
});
