document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target, err = document.getElementById("err"), btn = form.querySelector("button");
  err.hidden = true;
  btn.disabled = true;
  try {
    const r = await fetch("/api/login", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: form.username.value.trim(), password: form.password.value }),
    });
    if (r.ok) { location.href = "/"; return; }
    const d = await r.json().catch(() => ({}));
    err.textContent = d.detail || "Sign-in failed";
    err.hidden = false;
  } finally { btn.disabled = false; }
});
