const LIST_LIMIT = 10;

function showError(message) {
  const box = document.getElementById("error-box");
  box.textContent = message;
  box.hidden = false;
}

function clearError() {
  document.getElementById("error-box").hidden = true;
}

function makeList(config) {
  const listEl = document.getElementById(config.listId);

  async function load() {
    clearError();
    const items = await apiRequest(config.endpoint);
    clear(listEl);
    if (items.length === 0) {
      listEl.appendChild(el("li", { className: "lookup-empty muted", text: "None yet." }));
      return;
    }

    const needsTruncate = items.length > LIST_LIMIT;
    let expanded = false;

    function render() {
      clear(listEl);
      const visible = expanded ? items : items.slice(0, LIST_LIMIT);
      visible.forEach((item) => {
        const removeBtn = el("button", {
          className: "secondary small",
          text: "Remove",
          onClick: async () => {
            clearError();
            try {
              await apiRequest(`${config.endpoint}/${item.id}`, { method: "DELETE" });
              await load();
            } catch (err) {
              showError(err.message);
            }
          },
        });
        listEl.appendChild(el("li", { className: "lookup-item" }, [el("span", { text: item.name }), removeBtn]));
      });

      if (needsTruncate) {
        const remaining = items.length - LIST_LIMIT;
        const toggle = el("li", { className: "lookup-toggle" }, [
          el("button", {
            className: "view-more-btn",
            text: expanded ? "Show less" : `View more (${remaining})`,
            onClick: () => { expanded = !expanded; render(); },
          }),
        ]);
        listEl.appendChild(toggle);
      }
    }

    render();
  }

  document.getElementById(config.formId).addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();
    const input = document.getElementById(config.inputId);
    const name = input.value.trim();
    if (!name) return;
    try {
      await apiRequest(config.endpoint, { method: "POST", body: JSON.stringify({ name }) });
      input.value = "";
      await load();
    } catch (err) {
      showError(err.message);
    }
  });

  return load;
}

requireUser().then(async (user) => {
  if (!user) return;
  if (user.role !== "Admin" && user.role !== "Super Admin") {
    window.location.href = "/dashboard";
    return;
  }

  const loadManufacturers = makeList({
    listId: "manufacturer-list",
    formId: "manufacturer-form",
    inputId: "manufacturer-input",
    endpoint: "/api/manufacturers",
  });
  const loadFuel = makeList({
    listId: "fuel-list",
    formId: "fuel-form",
    inputId: "fuel-input",
    endpoint: "/api/fuel-types",
  });

  await Promise.all([loadManufacturers(), loadFuel()]);
});
