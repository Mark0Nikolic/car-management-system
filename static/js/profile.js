const EYE_OPEN_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
const EYE_CLOSED_SVG =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

function roleBadgeClass(role) {
  switch (role) {
    case "Customer": return "badge-customer";
    case "Mechanic": return "badge-mechanic";
    case "Detailer": return "badge-detailer";
    case "Admin": return "badge-admin";
    case "Super Admin": return "badge-super-admin";
    default: return "";
  }
}

function showMessage(id, type, text) {
  const box = document.getElementById(id);
  box.className = `alert alert-${type}`;
  box.textContent = text;
  box.hidden = false;
}

function renderAvatar(user) {
  const container = document.getElementById("profile-avatar");
  container.innerHTML = "";
  if (user.avatar_url) {
    const img = document.createElement("img");
    img.src = user.avatar_url;
    img.alt = "Profile photo";
    container.appendChild(img);
  } else {
    const initial = (user.first_name || user.email || "?").charAt(0).toUpperCase();
    container.textContent = initial;
  }
}

function fillProfile(user) {
  document.getElementById("email").value = user.email;
  document.getElementById("first_name").value = user.first_name || "";
  document.getElementById("last_name").value = user.last_name || "";

  const badge = document.getElementById("role-badge");
  badge.textContent = user.role;
  badge.className = `badge ${roleBadgeClass(user.role)}`;

  renderAvatar(user);
}

function setupAvatarUpload() {
  const avatar = document.getElementById("profile-avatar");
  avatar.addEventListener("click", () => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = "image/png,image/jpeg,image/webp";
    input.addEventListener("change", async () => {
      if (!input.files.length) return;
      const form = new FormData();
      form.append("avatar", input.files[0]);
      try {
        const res = await fetch("/api/profile/avatar", { method: "POST", body: form });
        if (!res.ok) {
          const data = await res.json();
          throw new Error(data.error || "Upload failed.");
        }
        const updated = await res.json();
        renderAvatar(updated);
        showMessage("profile-message", "success", "Photo updated.");
      } catch (err) {
        showMessage("profile-message", "error", err.message);
      }
    });
    input.click();
  });
}

function setupPasswordToggles() {
  document.querySelectorAll(".password-toggle").forEach((btn) => {
    btn.innerHTML = EYE_CLOSED_SVG;
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.target);
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.innerHTML = isHidden ? EYE_OPEN_SVG : EYE_CLOSED_SVG;
      btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
    });
  });
}

document.getElementById("profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    first_name: document.getElementById("first_name").value.trim(),
    last_name: document.getElementById("last_name").value.trim(),
  };
  try {
    const updated = await apiRequest("/api/profile", { method: "PATCH", body: JSON.stringify(payload) });
    fillProfile(updated);
    showMessage("profile-message", "success", "Profile updated.");
  } catch (err) {
    showMessage("profile-message", "error", err.message);
  }
});

document.getElementById("password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const currentPassword = document.getElementById("current_password").value;
  const newPassword = document.getElementById("new_password").value;
  const confirmPassword = document.getElementById("confirm_password").value;

  if (newPassword !== confirmPassword) {
    showMessage("password-message", "error", "New passwords do not match.");
    return;
  }

  try {
    await apiRequest("/api/profile/password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    event.target.reset();
    document.querySelectorAll(".password-toggle").forEach((btn) => {
      btn.innerHTML = EYE_CLOSED_SVG;
      document.getElementById(btn.dataset.target).type = "password";
    });
    showMessage("password-message", "success", "Password updated.");
  } catch (err) {
    showMessage("password-message", "error", err.message);
  }
});

setupPasswordToggles();
setupAvatarUpload();

requireUser().then((user) => {
  if (!user) return;
  fillProfile(user);
});
