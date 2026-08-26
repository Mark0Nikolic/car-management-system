let plateInput = null;
let editingId = null;
let allVehicles = [];

const STATUS_ORDER = { Idle: 0, "In Service": 1 };

let sortCol = null;
let sortDir = 0; // 0 = default (created_at desc), 1 = asc, 2 = desc

const EDIT_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="15" height="15"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/><path d="m15 5 4 4"/></svg>';
const TRASH_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" width="15" height="15"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>';

const SORTABLE_COLS = [
  { key: "manufacturer", type: "string" },
  { key: "model", type: "string" },
  { key: "year", type: "number" },
  { key: "fuel_type", type: "string" },
  { key: "color", type: "string" },
  { key: "status", type: "status" },
];

function populateCountrySelect() {
  const select = document.getElementById("plate_country");
  clear(select);
  COUNTRIES.forEach((c) => {
    select.appendChild(el("option", { text: `${c.name} (${c.code})`, attrs: { value: c.code } }));
  });
  select.value = DEFAULT_COUNTRY_CODE;
  select.addEventListener("change", () => plateInput.setCountry(select.value));
}

async function populateLookup(selectId, endpoint, placeholder) {
  const select = document.getElementById(selectId);
  clear(select);
  select.appendChild(el("option", { text: placeholder, attrs: { value: "" } }));
  const items = await apiRequest(endpoint);
  items.forEach((item) => {
    select.appendChild(el("option", { text: item.name, attrs: { value: item.name } }));
  });
}

function validateForm() {
  const plate = plateInput.getPlate();
  if (!plate) return "Please enter the license plate number.";
  if (!document.getElementById("manufacturer").value) return "Please select a manufacturer.";
  if (!document.getElementById("model").value.trim()) return "Please enter the vehicle model.";
  const yearField = document.getElementById("year");
  if (!yearField.value) return "Please enter the year of manufacture.";
  // The form is `novalidate`, so the input's own min/max never fire. Mirrors
  // _parse_year() in vehicles.py, which is the authoritative check.
  const year = Number(yearField.value);
  const maxYear = new Date().getFullYear() + 1;
  if (!Number.isInteger(year) || year < 1900 || year > maxYear) {
    return `Year must be between 1900 and ${maxYear}.`;
  }
  if (!document.getElementById("fuel_type").value) return "Please select a fuel type.";
  if (!document.getElementById("color").value.trim()) return "Please enter the vehicle color.";
  return null;
}

function enterEditMode(v) {
  editingId = v.id;

  plateInput.setPlate(v.plate);
  const countrySelect = document.getElementById("plate_country");
  countrySelect.value = v.plate_country;
  plateInput.setCountry(v.plate_country);

  document.getElementById("manufacturer").value = v.manufacturer;
  document.getElementById("model").value = v.model;
  document.getElementById("year").value = v.year;
  document.getElementById("fuel_type").value = v.fuel_type;
  document.getElementById("color").value = v.color;

  document.getElementById("submit-btn").textContent = "Update Vehicle";
  document.getElementById("cancel-btn").hidden = false;
  document.getElementById("form-heading").textContent = "Edit Vehicle";
  document.getElementById("vehicle-form").scrollIntoView({ behavior: "smooth" });
}

function exitEditMode() {
  editingId = null;
  document.getElementById("vehicle-form").reset();
  plateInput.reset();
  document.getElementById("plate_country").value = DEFAULT_COUNTRY_CODE;
  plateInput.setCountry(DEFAULT_COUNTRY_CODE);
  document.getElementById("submit-btn").textContent = "Register Vehicle";
  document.getElementById("cancel-btn").hidden = true;
  document.getElementById("form-heading").textContent = "Register a Vehicle";
}

function sortVehicles(vehicles) {
  const list = vehicles.slice();

  list.sort((a, b) => (STATUS_ORDER[a.status] ?? 99) - (STATUS_ORDER[b.status] ?? 99));

  if (sortCol && sortDir !== 0) {
    const col = SORTABLE_COLS.find((c) => c.key === sortCol);
    if (col) {
      const dir = sortDir === 1 ? 1 : -1;
      list.sort((a, b) => {
        if (col.type === "status") {
          return dir * ((STATUS_ORDER[a.status] ?? 99) - (STATUS_ORDER[b.status] ?? 99));
        }
        if (col.type === "number") {
          return dir * (Number(a[col.key]) - Number(b[col.key]));
        }
        return dir * String(a[col.key]).localeCompare(String(b[col.key]));
      });
    }
  }
  return list;
}

function updateSortIndicators() {
  document.querySelectorAll(".data-table th[data-sort]").forEach((th) => {
    const key = th.dataset.sort;
    th.classList.remove("sort-asc", "sort-desc");
    if (key === sortCol && sortDir === 1) th.classList.add("sort-asc");
    else if (key === sortCol && sortDir === 2) th.classList.add("sort-desc");
  });
}

function handleSort(key) {
  if (sortCol === key) {
    sortDir = (sortDir + 1) % 3;
    if (sortDir === 0) sortCol = null;
  } else {
    sortCol = key;
    sortDir = 1;
  }
  updateSortIndicators();
  applyFilter();
}

function iconBtn(svgHtml, cls, title, onClick) {
  const btn = el("button", { className: cls, onClick });
  btn.innerHTML = svgHtml;
  btn.title = title;
  return btn;
}

function renderVehicles(vehicles) {
  const tbody = document.getElementById("vehicle-rows");
  const emptyState = document.getElementById("empty-state");
  clear(tbody);

  const sorted = sortVehicles(vehicles);

  if (sorted.length === 0) {
    emptyState.hidden = false;
    return;
  }
  emptyState.hidden = true;

  sorted.forEach((v) => {
    const plateCell = el("td", {}, [renderPlateStatic(v.plate_country, v.plate, true)]);
    const isIdle = v.status === "Idle";
    const statusBadge = el("span", {
      className: `status-badge ${isIdle ? "status-idle" : "status-in-progress"}`,
      text: v.status,
    });
    const actions = el("td", { className: "row-actions" });
    if (isIdle) {
      actions.appendChild(iconBtn(EDIT_SVG, "icon-btn secondary", "Edit", () => enterEditMode(v)));
      actions.appendChild(iconBtn(TRASH_SVG, "icon-btn btn-danger", "Delete", () => deleteVehicle(v.id, v.plate)));
    }
    tbody.appendChild(
      el("tr", {}, [
        plateCell,
        textCell(v.manufacturer),
        textCell(v.model),
        textCell(v.year),
        textCell(v.fuel_type),
        textCell(v.color),
        el("td", {}, [statusBadge]),
        actions,
      ])
    );
  });
}

function applyFilter() {
  const idleOnly = document.getElementById("filter-idle").checked;
  const filtered = idleOnly ? allVehicles.filter((v) => v.status === "Idle") : allVehicles;
  renderVehicles(filtered);
}

function deleteVehicle(id, plate) {
  showModal({
    title: "Delete Vehicle",
    body: `Are you sure you want to delete the vehicle with plate "${plate}"? This action cannot be undone.`,
    confirmText: "Delete",
    danger: true,
    onConfirm: async () => {
      const errorBox = document.getElementById("error-box");
      errorBox.hidden = true;
      try {
        await apiRequest(`/api/vehicles/${id}`, { method: "DELETE" });
        if (editingId === id) exitEditMode();
        await loadVehicles();
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    },
  });
}

async function loadVehicles() {
  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;
  try {
    allVehicles = await apiRequest("/api/vehicles");
    applyFilter();
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }
}

document.getElementById("vehicle-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;

  const validationError = validateForm();
  if (validationError) {
    errorBox.textContent = validationError;
    errorBox.hidden = false;
    return;
  }

  const payload = {
    plate: plateInput.getPlate(),
    plate_country: document.getElementById("plate_country").value,
    manufacturer: document.getElementById("manufacturer").value,
    model: document.getElementById("model").value.trim(),
    year: document.getElementById("year").value,
    fuel_type: document.getElementById("fuel_type").value,
    color: document.getElementById("color").value.trim(),
  };

  await withButtonLock(document.getElementById("submit-btn"), async () => {
    try {
      if (editingId) {
        await apiRequest(`/api/vehicles/${editingId}`, { method: "PATCH", body: JSON.stringify(payload) });
        exitEditMode();
      } else {
        await apiRequest("/api/vehicles", { method: "POST", body: JSON.stringify(payload) });
        exitEditMode();
      }
      await loadVehicles();
    } catch (err) {
      errorBox.textContent = err.message;
      errorBox.hidden = false;
    }
  });
});

document.getElementById("cancel-btn").addEventListener("click", () => exitEditMode());
document.getElementById("filter-idle").addEventListener("change", applyFilter);

document.querySelectorAll(".data-table th[data-sort]").forEach((th) => {
  th.addEventListener("click", () => handleSort(th.dataset.sort));
});

requireUser().then(async (user) => {
  if (!user) return;

  plateInput = createPlateInput(DEFAULT_COUNTRY_CODE);
  document.getElementById("plate-mount").appendChild(plateInput.element);
  populateCountrySelect();

  document.getElementById("year").addEventListener("keydown", (e) => {
    if (["e", "E", "+", "-", "."].includes(e.key)) e.preventDefault();
  });

  try {
    await Promise.all([
      populateLookup("manufacturer", "/api/manufacturers", "Select manufacturer…"),
      populateLookup("fuel_type", "/api/fuel-types", "Select fuel type…"),
    ]);
  } catch (err) {
    const errorBox = document.getElementById("error-box");
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }

  await loadVehicles();
});
