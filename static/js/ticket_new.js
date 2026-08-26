async function loadVehicleOptions() {
  const select = document.getElementById("vehicle_id");
  const notice = document.getElementById("no-vehicles-notice");
  const errorBox = document.getElementById("error-box");

  try {
    const vehicles = await apiRequest("/api/vehicles");
    const idleVehicles = vehicles.filter((v) => v.status === "Idle");
    clear(select);

    if (idleVehicles.length === 0) {
      notice.hidden = false;
      document.getElementById("ticket-form").hidden = true;
      return;
    }

    idleVehicles.forEach((v) => {
      select.appendChild(
        el("option", { text: `${v.plate} — ${v.manufacturer} ${v.model}`, attrs: { value: v.id } })
      );
    });
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.hidden = false;
  }
}

document.getElementById("ticket-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;

  const vehicleSelect = document.getElementById("vehicle_id");
  const vehicleText = vehicleSelect.options[vehicleSelect.selectedIndex].text;
  const needsMech = document.getElementById("needs_mechanical").checked;
  const needsClean = document.getElementById("needs_cleaning").checked;
  const location = document.getElementById("original_location").value.trim();

  if (!needsMech && !needsClean) {
    errorBox.textContent = "Please select at least one service.";
    errorBox.hidden = false;
    return;
  }
  if (!location) {
    errorBox.textContent = "Please enter the drop-off location.";
    errorBox.hidden = false;
    return;
  }

  const services = [needsMech && "Mechanical", needsClean && "Cleaning"].filter(Boolean).join(" + ");

  const details = el("div", {}, [
    el("p", { text: `Vehicle: ${vehicleText}` }),
    el("p", { text: `Services: ${services}` }),
    el("p", { text: `Location: ${location}` }),
  ]);

  showModal({
    title: "Submit Service Ticket",
    body: details,
    confirmText: "Submit Ticket",
    onConfirm: async () => {
      const payload = {
        vehicle_id: Number(vehicleSelect.value),
        needs_mechanical: needsMech,
        needs_cleaning: needsClean,
        original_location: location,
      };
      try {
        const ticket = await apiRequest("/api/tickets", { method: "POST", body: JSON.stringify(payload) });
        window.location.href = `/tickets/${ticket.id}`;
      } catch (err) {
        errorBox.textContent = err.message;
        errorBox.hidden = false;
      }
    },
  });
});

requireUser().then((user) => {
  if (!user) return;
  loadVehicleOptions();
});
