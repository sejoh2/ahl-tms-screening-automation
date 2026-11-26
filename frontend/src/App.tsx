import { NavLink, Route, Routes } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, N8N_URL, setN8nUrl, WORKFLOW_ID } from "./lib/api";
import ScreeningsPage from "./pages/ScreeningsPage";
import NewScreeningPage from "./pages/NewScreeningPage";
import RunPage from "./pages/RunPage";
import SystemPage from "./pages/SystemPage";
import { useState } from "react";

export default function App() {
  const me = useQuery({ queryKey: ["me"], queryFn: api.me, staleTime: Infinity });
  setN8nUrl(me.data?.n8n_url);
  const health = useQuery({ queryKey: ["health"], queryFn: () => api.health(), refetchInterval: 30_000 });
  const [menu, setMenu] = useState(false);
  const demo = me.data?.demo_mode;
  const running = health.data?.runs.running ?? 0;
  const review = health.data?.runs.needs_review ?? 0;

  return (
    <div className="shell">
      <aside className={`side${menu ? " open" : ""}`}>
        <div className="side-top">
          <a href="/" className="wordmark">Deal screening</a>
          <button className="menu-btn" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu(!menu)}>Menu</button>
        </div>
        <nav onClick={() => setMenu(false)}>
          <NavLink to="/" end>Screenings{review > 0 && <span className="count" title="Waiting for review">{review}</span>}</NavLink>
          {!demo && <NavLink to="/new">New screening</NavLink>}
          <NavLink to="/system">System{running > 0 && <span className="count live" title="Running now">{running}</span>}</NavLink>
        </nav>
        <div className="side-foot">
          {!demo && <a href={`${N8N_URL}/workflow/${WORKFLOW_ID}`} target="_blank" rel="noopener">Workflow in n8n</a>}
          <span className="engine-state">
            <i className={health.data?.engine.ok ? "up" : health.isError ? "down" : ""} />
            {health.isError ? "Engine unreachable" : `Engine ${health.data?.engine.version ?? ""}`}
          </span>
          {me.data?.auth && (
            <button className="linkish" onClick={async () => { await api.logout(); window.location.href = "/login"; }}>
              Sign out {me.data.user}
            </button>
          )}
        </div>
      </aside>
      <main className="content">
        {demo && <p className="banner">This is a read-only copy with the AgriWave results. New screenings run on the full system.</p>}
        <Routes>
          <Route path="/" element={<ScreeningsPage demo={!!demo} />} />
          <Route path="/new" element={<NewScreeningPage demo={!!demo} />} />
          <Route path="/runs/:id" element={<RunPage demo={!!demo} />} />
          <Route path="/system" element={<SystemPage demo={!!demo} />} />
          <Route path="*" element={<div className="empty"><h1>Page not found</h1><p><a href="/">Go to screenings</a></p></div>} />
        </Routes>
      </main>
    </div>
  );
}
