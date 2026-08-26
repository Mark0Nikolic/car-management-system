let currentUser = null;
let allStaff = [];

const ROLE_BADGE = {
  Customer: "badge-customer",
  Mechanic: "badge-mechanic",
  Detailer: "badge-detailer",
  Admin: "badge-admin",
  "Super Admin": "badge-super-admin",
};

// Must stay in sync with STAFF_CREATABLE_ROLES in auth.py: a missing role
// leaves the dropdown with no match, silently reassigning the account on save.
function editableRoles() {
  if (currentUser.role === "Super Admin") {
    return ["Customer", "Mechanic", "Detailer", "Admin", "Super Admin"];
  }
  return ["Mechanic", "Detailer"];
}

function staffCard(user) {
  const card = el("div", { className: "staff-card" });

  const top = el("div", { className: "staff-card-top" });

  const initial = (user.first_name || user.email).slice(0, 1).toUpperCase();
  const avatar = el("span", { className: "staff-avatar", text: initial });
  top.appendChild(avatar);

  const info = el("div", { className: "staff-card-info" });
  const fullName = [user.first_name, user.last_name].filter(Boolean).join(" ");
  if (fullName) {
    info.appendChild(el("div", { className: "staff-card-name", text: fullName }));
  }
  info.appendChild(el("div", { className: "staff-card-email", text: user.email }));
  top.appendChild(info);

  const badge = el("span", {
    className: `status-badge ${ROLE_BADGE[user.role] || ""}`,
    text: user.role,
  });
  top.appendChild(badge);

  card.appendChild(top);

  if (!user.is_active) {
    const tag = el("span", { className: "staff-inactive-tag", text: "Deactivated" });
    card.appendChild(tag);
  }

  const actions = el("div", { className: "staff-card-actions" });

  actions.appendChild(
    el("button", {
      className: "small",
      text: "Edit",
      onClick: () => openEditModal(user),
    })
  );

  actions.appendChild(
    el("button", {
      className: "small btn-danger",
      text: "Delete",
      onClick: () => {
        showModal({
          title: "Delete Account",
          body: `Are you sure you want to permanently delete ${user.email}? This cannot be undone.`,
          confirmText: "Delete",
          danger: true,
          onConfirm: async () => {
            try {
              await apiRequest(`/api/auth/staff/${user.id}`, { method: "DELETE" });
              await loadStaff();
            } catch (err) {
              showError(err.message);
            }
          },
        });
      },
    })
  );

  card.appendChild(actions);
  return card;
}

function openEditModal(user) {
  const form = document.createElement("div");
  form.className = "edit-staff-form";

  const fields = [
    { label: "Email", id: "edit-email", type: "email", value: user.email },
    { label: "First Name", id: "edit-first", type: "text", value: user.first_name || "" },
    { label: "Last Name", id: "edit-last", type: "text", value: user.last_name || "" },
    { label: "New Password", id: "edit-password", type: "password", value: "", placeholder: "Leave blank to keep current" },
  ];

  fields.forEach((f) => {
    form.appendChild(el("label", { text: f.label, attrs: { for: f.id } }));
    form.appendChild(
      el("input", {
        attrs: {
          type: f.type,
          id: f.id,
          value: f.value,
          placeholder: f.placeholder || "",
        },
      })
    );
  });

  form.appendChild(el("label", { text: "Role", attrs: { for: "edit-role" } }));
  const roleSelect = document.createElement("select");
  roleSelect.id = "edit-role";
  editableRoles().forEach((r) => {
    const opt = document.createElement("option");
    opt.value = r;
    opt.textContent = r;
    if (r === user.role) opt.selected = true;
    roleSelect.appendChild(opt);
  });
  form.appendChild(roleSelect);

  form.appendChild(el("label", { text: "Status", attrs: { for: "edit-active" } }));
  const activeSelect = document.createElement("select");
  activeSelect.id = "edit-active";
  [{ v: "true", t: "Active" }, { v: "false", t: "Deactivated" }].forEach((o) => {
    const opt = document.createElement("option");
    opt.value = o.v;
    opt.textContent = o.t;
    if ((o.v === "true") === user.is_active) opt.selected = true;
    activeSelect.appendChild(opt);
  });
  form.appendChild(activeSelect);

  showModal({
    title: "Edit Account",
    body: form,
    confirmText: "Save Changes",
    onConfirm: async () => {
      const payload = {};
      const email = document.getElementById("edit-email").value.trim();
      if (email && email !== user.email) payload.email = email;

      const first = document.getElementById("edit-first").value.trim();
      if (first !== (user.first_name || "")) payload.first_name = first;

      const last = document.getElementById("edit-last").value.trim();
      if (last !== (user.last_name || "")) payload.last_name = last;

      const pw = document.getElementById("edit-password").value;
      if (pw) payload.password = pw;

      const role = document.getElementById("edit-role").value;
      if (role !== user.role) payload.role = role;

      const active = document.getElementById("edit-active").value === "true";
      if (active !== user.is_active) payload.is_active = active;

      if (Object.keys(payload).length === 0) return;

      try {
        await apiRequest(`/api/auth/staff/${user.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        await loadStaff();
      } catch (err) {
        showError(err.message);
      }
    },
  });
}

function showError(message) {
  const box = document.getElementById("error-box");
  box.textContent = message;
  box.hidden = false;
}

async function loadStaff() {
  document.getElementById("error-box").hidden = true;
  const list = document.getElementById("staff-list");
  const empty = document.getElementById("empty-state");
  clear(list);

  try {
    allStaff = await apiRequest("/api/auth/staff");
    document.getElementById("staff-count").textContent = `${allStaff.length} account${allStaff.length !== 1 ? "s" : ""}`;

    if (allStaff.length === 0) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;

    list.className = "staff-grid";
    allStaff.forEach((u) => list.appendChild(staffCard(u)));
  } catch (err) {
    showError(err.message);
  }
}

requireUser().then(async (user) => {
  if (!user) return;
  if (user.role !== "Admin" && user.role !== "Super Admin") {
    window.location.href = "/dashboard";
    return;
  }
  currentUser = user;
  await loadStaff();
});
