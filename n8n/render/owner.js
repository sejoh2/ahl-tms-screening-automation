// Creates the n8n owner account once n8n is up. Login from N8N_OWNER_EMAIL / N8N_OWNER_PASSWORD.
const port = process.env.N8N_PORT || "5678";
const base = `http://127.0.0.1:${port}`;
const email = process.env.N8N_OWNER_EMAIL;
const password = process.env.N8N_OWNER_PASSWORD;

async function main() {
  if (!email || !password) { console.log("N8N_OWNER_EMAIL / N8N_OWNER_PASSWORD not set; owner not created"); return; }
  for (let i = 0; i < 90; i++) {
    try { if ((await fetch(`${base}/healthz`)).ok) break; } catch {}
    await new Promise((r) => setTimeout(r, 2000));
  }
  // /healthz answers before the REST API is mounted, so retry while the route is still missing.
  for (let i = 0; i < 60; i++) {
    const res = await fetch(`${base}/rest/owner/setup`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, firstName: "AHL", lastName: "Analyst" }),
    }).catch(() => null);
    if (res && res.status !== 404) {
      console.log(res.ok ? `n8n owner account ready: ${email}` : `owner setup returned ${res.status} (already set up?)`);
      return;
    }
    await new Promise((r) => setTimeout(r, 2000));
  }
  console.log("owner setup: REST API never became available");
}
main().catch((e) => { console.error(e); process.exit(1); });
