const NAV_LINKS = {
  Customer: [
    { href: "/dashboard", label: "Dashboard", icon: "home" },
    { href: "/vehicles", label: "My Vehicles", icon: "car" },
    { href: "/tickets/new", label: "New Ticket", icon: "plus" },
    { href: "/tickets", label: "My Tickets", icon: "list" },
  ],
  Mechanic: [
    { href: "/dashboard", label: "Dashboard", icon: "home" },
    { href: "/tickets", label: "My Tickets", icon: "list" },
  ],
  Detailer: [
    { href: "/dashboard", label: "Dashboard", icon: "home" },
    { href: "/tickets", label: "My Tickets", icon: "list" },
  ],
  Admin: [
    { href: "/dashboard", label: "Dashboard", icon: "home" },
    { href: "/tickets", label: "Dispatch Board", icon: "list" },
    { href: "/staff", label: "Employees", icon: "users" },
    { href: "/manage", label: "Manage", icon: "sliders" },
  ],
  "Super Admin": [
    { href: "/dashboard", label: "Dashboard", icon: "home" },
    { href: "/tickets", label: "Dispatch Board", icon: "list" },
    { href: "/staff", label: "Employees", icon: "users" },
    { href: "/manage", label: "Manage", icon: "sliders" },
  ],
};

// Static (non-user) SVG markup — safe to assign via innerHTML.
const NAV_ICONS = {
  home: '<path d="M3 9.5 12 3l9 6.5"/><path d="M5 10v10h14V10"/>',
  car: '<path d="M5 11l1.5-4A2 2 0 0 1 8.4 6h7.2a2 2 0 0 1 1.9 1.3L19 11"/><rect x="3" y="11" width="18" height="6" rx="1.5"/><circle cx="7.5" cy="17.5" r="1.5"/><circle cx="16.5" cy="17.5" r="1.5"/>',
  plus: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
};

function navIcon(name) {
  const span = el("span", { className: "nav-icon" });
  span.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${NAV_ICONS[name] || ""}</svg>`;
  return span;
}

function isActive(href) {
  const path = window.location.pathname;
  if (path === href) return true;
  // Highlight the tickets item while viewing a specific ticket.
  if (href === "/tickets" && /^\/tickets\/\d+$/.test(path)) return true;
  return false;
}

function pageTitle(user) {
  const path = window.location.pathname;
  if (/^\/tickets\/\d+$/.test(path)) return "Ticket Details";
  const isAdmin = user.role === "Admin" || user.role === "Super Admin";
  const titles = {
    "/dashboard": "Dashboard",
    "/vehicles": "My Vehicles",
    "/tickets/new": "New Ticket",
    "/tickets": isAdmin ? "Dispatch Board" : "My Tickets",
    "/profile": "My Profile",
    "/staff": "Employees",
    "/manage": "Manage",
  };
  return titles[path] || "AutoCare";
}

function renderSideUser(user) {
  const container = document.getElementById("side-user");
  if (!container) return;
  clear(container);
  if (window.location.pathname === "/profile") container.classList.add("active");

  const fullName = [user.first_name, user.last_name].filter(Boolean).join(" ") || user.email;
  const initialSource = user.first_name || user.email;
  const initials = initialSource.slice(0, 1).toUpperCase();

  const avatar = el("span", { className: "avatar" });
  if (user.avatar_url) {
    const img = document.createElement("img");
    img.src = user.avatar_url;
    img.alt = initials;
    avatar.appendChild(img);
  } else {
    avatar.textContent = initials;
  }
  container.appendChild(avatar);
  container.appendChild(
    el("span", { className: "side-user-meta" }, [
      el("span", { className: "side-user-name", text: fullName }),
      el("span", { className: "side-user-role", text: user.role }),
    ])
  );
}

function renderSideNav(user) {
  const nav = document.getElementById("side-nav");
  if (!nav) return;
  clear(nav);

  (NAV_LINKS[user.role] || []).forEach((link) => {
    const a = el("a", { className: "side-link", attrs: { href: link.href } }, [
      navIcon(link.icon),
      el("span", { text: link.label }),
    ]);
    if (isActive(link.href)) a.classList.add("active");
    nav.appendChild(a);
  });
}

const SUN_SVG =
  '<svg viewBox="0 0 24 24" fill="#FFB347" stroke="#FFB347" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>';
const MOON_SVG =
  '<svg viewBox="0 0 24 24" fill="#3D4450" stroke="#3D4450" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>';

const BELL_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>';

function buildNotificationBell() {
  const wrapper = el("div", { className: "notif-wrapper" });
  const btn = el("button", {
    className: "theme-toggle notif-bell",
    attrs: { type: "button", "aria-label": "Notifications" },
  });
  btn.innerHTML = BELL_SVG;

  const badge = el("span", { className: "notif-badge", text: "" });
  badge.hidden = true;
  btn.appendChild(badge);

  const dropdown = el("div", { className: "notif-dropdown" });
  dropdown.hidden = true;

  btn.addEventListener("click", async (e) => {
    e.stopPropagation();
    const isOpen = !dropdown.hidden;
    dropdown.hidden = isOpen;
    if (!isOpen) {
      await loadNotifications(dropdown, badge);
    }
  });

  document.addEventListener("click", () => { dropdown.hidden = true; });
  dropdown.addEventListener("click", (e) => e.stopPropagation());

  wrapper.appendChild(btn);
  wrapper.appendChild(dropdown);

  refreshBadge(badge);

  return wrapper;
}

async function refreshBadge(badge) {
  try {
    const data = await apiRequest("/api/notifications/unread-count");
    if (data.count > 0) {
      badge.textContent = data.count > 9 ? "9+" : String(data.count);
      badge.hidden = false;
    } else {
      badge.hidden = true;
    }
  } catch (_) {
    badge.hidden = true;
  }
}

async function loadNotifications(dropdown, badge) {
  clear(dropdown);
  try {
    const notifs = await apiRequest("/api/notifications");
    if (notifs.length === 0) {
      dropdown.appendChild(el("div", { className: "notif-empty", text: "No notifications" }));
      return;
    }
    notifs.forEach((n) => {
      const item = el("a", {
        className: `notif-item${n.is_read ? "" : " unread"}`,
        text: n.message,
        attrs: { href: n.link || "#" },
      });
      const time = el("span", { className: "notif-time", text: timeAgo(n.created_at) });
      item.appendChild(time);
      dropdown.appendChild(item);
    });

    const hasUnread = notifs.some((n) => !n.is_read);
    if (hasUnread) {
      await apiRequest("/api/notifications/read", { method: "POST" });
      badge.hidden = true;
    }
  } catch (_) {
    dropdown.appendChild(el("div", { className: "notif-empty", text: "Could not load notifications" }));
  }
}

function timeAgo(isoString) {
  const diff = (Date.now() - new Date(isoString).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

function renderTopbar(user) {
  const title = document.getElementById("topbar-title");
  if (title) title.textContent = pageTitle(user);

  const actions = document.getElementById("topbar-actions");
  if (!actions) return;
  clear(actions);

  actions.appendChild(buildNotificationBell());

  const isDark = document.documentElement.dataset.theme === "dark";
  const themeBtn = el("button", {
    className: "theme-toggle",
    attrs: { type: "button", "aria-label": "Toggle theme" },
    onClick: () => {
      const dark = document.documentElement.dataset.theme === "dark";
      const next = dark ? "light" : "dark";
      document.documentElement.dataset.theme = next;
      localStorage.setItem("theme", next);
      themeBtn.innerHTML = next === "dark" ? SUN_SVG : MOON_SVG;
      themeBtn.title = next === "dark" ? "Switch to light mode" : "Switch to dark mode";
    },
  });
  themeBtn.innerHTML = isDark ? SUN_SVG : MOON_SVG;
  themeBtn.title = isDark ? "Switch to light mode" : "Switch to dark mode";
  actions.appendChild(themeBtn);

  actions.appendChild(
    el("button", {
      className: "secondary nav-logout small",
      text: "Log Out",
      onClick: async () => {
        try {
          await apiRequest("/api/auth/logout", { method: "POST" });
        } finally {
          window.location.href = "/";
        }
      },
    })
  );
}

// Sidebar open/close toggle. State persists across pages via localStorage so the
// sidebar stays hidden/shown as the user navigates.
function setupSidebarToggle() {
  const layout = document.querySelector(".app-layout");
  const toggle = document.getElementById("sidebar-toggle");
  if (!layout || !toggle) return;

  const isMobile = () => window.innerWidth <= 768;

  if (isMobile()) {
    layout.classList.add("sidebar-collapsed");
  } else if (localStorage.getItem("sidebarCollapsed") === "1") {
    layout.classList.add("sidebar-collapsed");
  }

  const overlay = document.createElement("div");
  overlay.className = "sidebar-overlay";
  layout.appendChild(overlay);

  overlay.addEventListener("click", () => {
    layout.classList.add("sidebar-collapsed");
    if (!isMobile()) localStorage.setItem("sidebarCollapsed", "1");
  });

  toggle.addEventListener("click", () => {
    const collapsed = layout.classList.toggle("sidebar-collapsed");
    if (!isMobile()) localStorage.setItem("sidebarCollapsed", collapsed ? "1" : "0");
  });
}

function renderNav(user) {
  renderSideUser(user);
  renderSideNav(user);
  renderTopbar(user);
  setupSidebarToggle();
}

async function requireUser() {
  try {
    const user = await apiRequest("/api/auth/me");
    renderNav(user);
    return user;
  } catch (err) {
    window.location.href = "/";
    return null;
  }
}
