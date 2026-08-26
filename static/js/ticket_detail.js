let currentUser = null;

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

function renderInfo(ticket) {
  const badge = document.getElementById("overall-status");
  badge.textContent = statusLabel(ticket.overall_status);
  badge.className = `status-badge ${statusClass(ticket.overall_status)}`;

  const info = document.getElementById("ticket-info");
  clear(info);
  [
    ["Vehicle", `${ticket.vehicle.plate} — ${ticket.vehicle.manufacturer} ${ticket.vehicle.model}`],
    ["Customer", ticket.customer.email],
    ["Services Requested", serviceLabel(ticket)],
    ["Original Location", ticket.original_location],
    ["Current Location", ticket.current_location],
    ["Created", new Date(ticket.created_at).toLocaleString()],
    ["Last Updated", new Date(ticket.updated_at).toLocaleString()],
  ].forEach(([label, value]) => {
    info.appendChild(el("dt", { text: label }));
    info.appendChild(el("dd", { text: value }));
  });

  const logsBox = document.getElementById("work-logs");
  const noLogs = document.getElementById("no-logs");
  clear(logsBox);
  if (!ticket.work_logs || ticket.work_logs.length === 0) {
    noLogs.hidden = false;
  } else {
    noLogs.hidden = true;
    ticket.work_logs.forEach((log) => {
      const meta = el("div", {
        className: "log-meta",
        text: `${log.log_type} · ${log.author_email} · ${new Date(log.created_at).toLocaleString()}`,
      });
      const text = el("div", { text: log.text });
      logsBox.appendChild(el("div", { className: "log-entry" }, [meta, text]));
    });
  }
}

// ── Mechanic form (for Mechanic role, standalone) ──

function buildMechanicalForm(ticket, user) {
  const container = document.getElementById("mechanic-actions");
  clear(container);

  const canAct =
    ticket.needs_mechanical &&
    ticket.overall_status !== "Archived" &&
    user.role === "Mechanic" && ticket.mechanic && ticket.mechanic.id === user.id;

  if (!canAct) return;

  const block = el("div", { className: "action-block" }, [el("h2", { text: "Mechanical Work" })]);
  block.appendChild(buildStatusForm("mechanical", ticket));
  container.appendChild(block);
}

// ── Cleaning form (for Detailer role, standalone) ──

function buildCleaningForm(ticket, user) {
  const container = document.getElementById("cleaning-actions");
  clear(container);

  const canAct =
    ticket.needs_cleaning &&
    ticket.overall_status !== "Archived" &&
    user.role === "Detailer" && ticket.detailer && ticket.detailer.id === user.id;

  if (!canAct) return;

  const block = el("div", { className: "action-block" }, [el("h2", { text: "Cleaning Work" })]);
  block.appendChild(buildStatusForm("cleaning", ticket));
  container.appendChild(block);
}

// ── Shared status update form builder ──

function buildStatusForm(type, ticket) {
  const isMech = type === "mechanical";
  const endpoint = isMech ? "mechanical" : "cleaning";
  const statuses = isMech
    ? ["Diagnostics", "Repair In Progress", "Waiting For Parts", "Completed"]
    : ["Cleaning In Progress", "Drying", "Completed"];

  const form = el("form", {});
  form.addEventListener("submit", (e) => e.preventDefault());

  const statusSelect = el("select", {});
  statusSelect.appendChild(el("option", { text: "No status change", attrs: { value: "" } }));
  statuses.forEach((s) => statusSelect.appendChild(el("option", { text: s, attrs: { value: s } })));

  const locationInput = el("input", { attrs: { type: "text", placeholder: "Move vehicle to…" } });
  const noteInput = el("textarea", { attrs: { placeholder: "Work performed (optional)" } });

  form.appendChild(el("label", { text: "Update Status" }));
  form.appendChild(statusSelect);
  form.appendChild(el("label", { text: "Update Location" }));
  form.appendChild(locationInput);
  form.appendChild(el("label", { text: "Log Note" }));
  form.appendChild(noteInput);
  form.appendChild(
    el("button", {
      text: "Save",
      onClick: async () => {
        const payload = {};
        if (statusSelect.value) payload.status = statusSelect.value;
        if (locationInput.value.trim()) payload.location = locationInput.value.trim();
        if (noteInput.value.trim()) payload.note = noteInput.value.trim();
        if (Object.keys(payload).length === 0) {
          alertInline("Provide a status update, location update, or note.");
          return;
        }
        try {
          await apiRequest(`/api/tickets/${TICKET_ID}/${endpoint}`, {
            method: "PATCH",
            body: JSON.stringify(payload),
          });
          await refresh(true);
        } catch (err) {
          alertInline(err.message);
        }
      },
    })
  );

  return form;
}

// ── Admin: two-panel split ──

const WRENCH_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3L10.7 10.5a6 6 0 0 1 7.94-7.94z"/></svg>';

const DROPLET_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>';

async function buildAdminPanels(ticket, user) {
  const container = document.getElementById("staff-panels");
  clear(container);

  if (user.role !== "Admin" && user.role !== "Super Admin") return;

  container.className = "staff-panels-grid";

  const mechPanel = buildRolePanel(ticket, "mechanical");
  const cleanPanel = buildRolePanel(ticket, "cleaning");

  const [mechanics, detailers] = await Promise.all([
    ticket.needs_mechanical
      ? apiRequest("/api/tickets/staff?role=Mechanic") : Promise.resolve([]),
    ticket.needs_cleaning
      ? apiRequest("/api/tickets/staff?role=Detailer") : Promise.resolve([]),
  ]);

  if (ticket.needs_mechanical && ticket.overall_status !== "Archived") {
    if (!ticket.mechanic) {
      mechPanel.appendChild(buildAssignForm(mechanics, "mechanic_id", "Assign Mechanic"));
    } else {
      mechPanel.appendChild(buildStaffInfo("Assigned to", ticket.mechanic.email));
      mechPanel.appendChild(buildStatusInfo("Status", ticket.mechanical_status));
      mechPanel.appendChild(buildReassignToggle(mechanics, "mechanic_id", "Reassign Mechanic", ticket.mechanic.id));
      mechPanel.appendChild(buildStatusForm("mechanical", ticket));
    }
  }

  if (ticket.needs_cleaning && ticket.overall_status !== "Archived") {
    if (!ticket.detailer) {
      cleanPanel.appendChild(buildAssignForm(detailers, "detailer_id", "Assign Detailer"));
    } else {
      cleanPanel.appendChild(buildStaffInfo("Assigned to", ticket.detailer.email));
      cleanPanel.appendChild(buildStatusInfo("Status", ticket.cleaning_status));
      cleanPanel.appendChild(buildReassignToggle(detailers, "detailer_id", "Reassign Detailer", ticket.detailer.id));
      cleanPanel.appendChild(buildStatusForm("cleaning", ticket));
    }
  }

  container.appendChild(mechPanel);
  container.appendChild(cleanPanel);
}

function buildRolePanel(ticket, type) {
  const isMech = type === "mechanical";
  const needed = isMech ? ticket.needs_mechanical : ticket.needs_cleaning;
  const title = isMech ? "Mechanical" : "Detailing";
  const icon = isMech ? WRENCH_SVG : DROPLET_SVG;

  const panel = el("div", { className: `staff-panel${needed ? "" : " disabled"}` });

  const header = el("div", { className: "staff-panel-header" });
  const iconEl = el("span", { className: "staff-panel-icon" });
  iconEl.innerHTML = icon;
  header.appendChild(iconEl);
  header.appendChild(el("h3", { text: title }));

  if (!needed) {
    header.appendChild(el("span", { className: "staff-panel-tag", text: "Not requested" }));
  } else if (ticket.overall_status === "Archived") {
    const status = isMech ? ticket.mechanical_status : ticket.cleaning_status;
    header.appendChild(el("span", { className: "staff-panel-tag done", text: status || "Completed" }));
  }

  panel.appendChild(header);

  if (!needed) {
    panel.appendChild(el("p", { className: "staff-panel-empty", text: `This ticket does not require ${title.toLowerCase()} service.` }));
  }

  return panel;
}

function buildStaffInfo(label, value) {
  const row = el("div", { className: "staff-info-row" });
  row.appendChild(el("span", { className: "staff-info-label", text: label }));
  row.appendChild(el("span", { className: "staff-info-value", text: value }));
  return row;
}

function buildStatusInfo(label, value) {
  const row = el("div", { className: "staff-info-row" });
  row.appendChild(el("span", { className: "staff-info-label", text: label }));
  const badge = el("span", { className: "status-badge staff-status-badge", text: value || "—" });
  row.appendChild(badge);
  return row;
}

function buildAssignForm(staffList, payloadKey, buttonLabel) {
  const wrapper = el("div", { className: "staff-assign-form" });
  const select = el("select", {});
  select.appendChild(el("option", { text: "Select…", attrs: { value: "" } }));
  staffList.forEach((s) => select.appendChild(el("option", { text: s.email, attrs: { value: s.id } })));

  wrapper.appendChild(select);
  wrapper.appendChild(
    el("button", {
      text: buttonLabel,
      onClick: async () => {
        if (!select.value) return;
        try {
          await apiRequest(`/api/tickets/${TICKET_ID}/assign`, {
            method: "PATCH",
            body: JSON.stringify({ [payloadKey]: Number(select.value) }),
          });
          await refresh(true);
        } catch (err) {
          alertInline(err.message);
        }
      },
    })
  );
  return wrapper;
}

function buildReassignToggle(staffList, payloadKey, buttonLabel, currentId) {
  const wrapper = el("div", { className: "reassign-wrapper" });
  const toggleBtn = el("button", {
    className: "reassign-toggle",
    text: buttonLabel,
    onClick: () => {
      const form = wrapper.querySelector(".staff-assign-form");
      if (form) {
        form.remove();
        return;
      }
      const others = staffList.filter((s) => s.id !== currentId);
      wrapper.appendChild(buildAssignForm(others, payloadKey, "Confirm"));
    },
  });
  wrapper.appendChild(toggleBtn);
  return wrapper;
}

function buildAdminClose(ticket, user) {
  const container = document.getElementById("admin-close");
  clear(container);

  if (user.role !== "Admin" && user.role !== "Super Admin") return;
  if (ticket.overall_status !== "Ready For Pickup") return;

  container.appendChild(
    el("button", {
      className: "close-ticket-btn",
      text: "Close Ticket",
      onClick: async () => {
        try {
          await apiRequest(`/api/tickets/${TICKET_ID}/close`, { method: "POST" });
          await refresh(true);
        } catch (err) {
          alertInline(err.message);
        }
      },
    })
  );
}

// ── Time tracking ──

function formatDuration(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

function buildTimeTracking(ticket, user) {
  const container = document.getElementById("time-tracking");
  if (!container) return;
  clear(container);

  const isAssigned =
    (user.role === "Mechanic" && ticket.mechanic && ticket.mechanic.id === user.id) ||
    (user.role === "Detailer" && ticket.detailer && ticket.detailer.id === user.id);

  const entries = ticket.time_entries || [];
  if (entries.length === 0 && !isAssigned) return;

  const block = el("div", { className: "time-block" });
  block.appendChild(el("h3", { text: "Time Tracking" }));

  if (entries.length > 0) {
    const totalSeconds = entries.reduce((sum, te) => sum + te.duration_seconds, 0);
    block.appendChild(el("div", { className: "time-total", text: `Total: ${formatDuration(totalSeconds)}` }));

    const list = el("div", { className: "time-entries-list" });
    entries.forEach((te) => {
      const start = new Date(te.started_at).toLocaleString();
      const end = te.ended_at ? new Date(te.ended_at).toLocaleString() : "In progress";
      const row = el("div", { className: "time-entry-row" }, [
        el("span", { text: `${te.user_email}` }),
        el("span", { text: `${start} — ${end}` }),
        el("span", { text: formatDuration(te.duration_seconds) }),
      ]);
      list.appendChild(row);
    });
    block.appendChild(list);
  }

  if (isAssigned && ticket.overall_status !== "Archived") {
    const myActive = entries.find((te) => te.ended_at === null && te.user_email === user.email);
    const btn = el("button", {
      className: `small clock-btn${myActive ? " active" : ""}`,
      text: myActive ? "Clock Out" : "Clock In",
      onClick: async () => {
        try {
          const endpoint = myActive ? "clock-out" : "clock-in";
          await apiRequest(`/api/tickets/${TICKET_ID}/${endpoint}`, { method: "POST" });
          await refresh(true);
        } catch (err) {
          alertInline(err.message);
        }
      },
    });
    block.appendChild(btn);
  }

  container.appendChild(block);
}

// ── Vehicle history ──

async function loadVehicleHistory(vehicleId) {
  const container = document.getElementById("vehicle-history");
  if (!container) return;
  clear(container);

  try {
    const history = await apiRequest(`/api/vehicles/${vehicleId}/history`);
    if (history.length <= 1) {
      container.hidden = true;
      return;
    }

    container.hidden = false;
    container.appendChild(el("h2", { text: "Vehicle Service History" }));
    const list = el("div");
    history.forEach((t) => {
      if (t.id === TICKET_ID) return;
      const badge = el("span", {
        className: `status-badge ${statusClass(t.status)}`,
        text: statusLabel(t.status),
      });
      const date = new Date(t.created_at).toLocaleDateString();
      const card = el("div", { className: "ticket-card" }, [
        el("div", { className: "ticket-card-header" }, [
          el("h3", { text: `#${t.id} — ${t.services.join(" + ")} (${date})` }),
          badge,
        ]),
      ]);
      list.appendChild(card);
    });
    container.appendChild(list);
  } catch (_) {}
}

// ── Main refresh ──

async function refresh(rebuildActions) {
  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;
  try {
    const ticket = await apiRequest(`/api/tickets/${TICKET_ID}`);
    renderInfo(ticket);
    buildTimeTracking(ticket, currentUser);
    if (rebuildActions) {
      const isAdmin = currentUser.role === "Admin" || currentUser.role === "Super Admin";
      if (isAdmin) {
        buildAdminClose(ticket, currentUser);
        await buildAdminPanels(ticket, currentUser);
      }
      buildMechanicalForm(ticket, currentUser);
      buildCleaningForm(ticket, currentUser);
      await loadVehicleHistory(ticket.vehicle.id);
    }
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }
}

requireUser().then(async (user) => {
  if (!user) return;
  currentUser = user;
  await refresh(true);
});
