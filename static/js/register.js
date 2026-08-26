const EYE_OPEN =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
const EYE_CLOSED =
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

document.querySelectorAll(".password-toggle").forEach((btn) => {
  btn.innerHTML = EYE_CLOSED;
  btn.addEventListener("click", () => {
    const input = document.getElementById(btn.dataset.target);
    const hidden = input.type === "password";
    input.type = hidden ? "text" : "password";
    btn.innerHTML = hidden ? EYE_OPEN : EYE_CLOSED;
  });
});

document.getElementById("register-form").addEventListener("submit", async (event) => {
  event.preventDefault();

  const errorBox = document.getElementById("error-box");
  errorBox.hidden = true;

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const confirmPassword = document.getElementById("confirm-password").value;

  if (!isValidEmail(email)) {
    errorBox.textContent = "Please enter a valid email address (e.g. name@example.com).";
    errorBox.hidden = false;
    return;
  }

  if (password !== confirmPassword) {
    errorBox.textContent = "Passwords do not match.";
    errorBox.hidden = false;
    return;
  }

  await withButtonLock(event.target.querySelector("button[type=submit]"), async () => {
    try {
      await apiRequest("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      window.location.href = "/?registered=1";
    } catch (err) {
      errorBox.textContent = err.message;
      errorBox.hidden = false;
    }
  });
});
