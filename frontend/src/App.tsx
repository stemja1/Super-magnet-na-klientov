import { desktop } from "./services/base";
import Desktop, { UpdateNotice } from "./components/Desktop";
import Pipeline from "./pages/Pipeline";
import { useState } from "react";
import PromptPage from "./pages/PromptPage";
import LeadsPage from "./pages/LeadsPage";
import DashboardPage from "./pages/DashboardPage";
import SequencesPage from "./pages/SequencesPage";
import WorkflowsPage from "./pages/WorkflowsPage";
import DeliverabilityPage from "./pages/DeliverabilityPage";
import TranscriptionPage from "./pages/TranscriptionPage";
import AuthForm from "./components/AuthForm";

type View =
  | "dashboard"
  | "leads"
  | "sequences"
  | "workflows"
  | "deliverability"
  | "transcription"
  | "prompt" | "pipeline" | "reports" | "desktop";

const NAV: View[] = [
  "dashboard",
  "leads",
  "sequences",
  "workflows",
  "deliverability",
  "transcription",
  "prompt", "pipeline", "reports",
];

if (desktop) NAV.push("desktop");

const labels: Record<View, string> = {
  desktop: "Počítač", pipeline: "Kanban", reports: "Reporty", dashboard: "Prehľad", leads: "Kontakty", sequences: "Kampane",
  workflows: "Postupy", deliverability: "Pošta", transcription: "Prepisy", prompt: "AI asistent",
};

export default function App() {
  const [dark, setDark] = useState(() => localStorage.getItem("smk_theme") === "dark");
  function toggleTheme() {
    localStorage.setItem("smk_theme", dark ? "light" : "dark");
    setDark(!dark);
  }
  const [token, setToken] = useState<string>(desktop ? "" : localStorage.getItem("smk_token") || "");
  const [view, setView] = useState<View>("dashboard");

  function handleAuth(t: string) {
    localStorage.setItem("smk_token", t);
    if (desktop && !localStorage.getItem("desktop_seen")) {
      setView("desktop");
      localStorage.setItem("desktop_seen","1");
    }
    setToken(t);
  }
  function logout() {
    localStorage.removeItem("smk_token");
    setView("dashboard");
    setToken("");
  }

  if (!token) {
    return (
      <div data-theme={dark ? "dark" : "light"} className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="w-full max-w-sm bg-white p-6 rounded-xl shadow">
          <h1 className="text-xl font-semibold mb-4">Super magnet na klientov</h1>
          <AuthForm onAuth={handleAuth} />
        </div>
      </div>
    );
  }

  return (
    <div data-theme={dark ? "dark" : "light"} className="min-h-screen bg-slate-50 text-slate-800">
      <header className="bg-slate-900 text-white px-6 py-3 flex flex-wrap gap-2 items-center justify-between">
        <div className="flex items-center gap-4 flex-wrap">
          <span className="font-semibold">Super magnet na klientov</span>
          <nav className="flex flex-wrap gap-3 text-sm">
            {NAV.map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                aria-current={view === v ? "page" : undefined}
                className="nav-item"
              >
                {labels[v]}
              </button>
            ))}
          </nav>
        </div>
        <div className="flex items-center gap-4">
          <button className="text-sm rounded-full border border-slate-500 px-3 py-1" onClick={toggleTheme}>
            {dark ? "Svetlý režim" : "Tmavý režim"}
          </button>
          <button onClick={logout} className="text-sm text-slate-300 hover:text-white">
            Odhlásiť
          </button>
        </div>
      </header>
      {desktop && <UpdateNotice token={token} />}
      <main>
        {desktop && view === "desktop" && <Desktop token={token} />}
        {(view === "pipeline" || view === "reports") && <Pipeline key={view} token={token} report={view === "reports"} />}
        {view === "dashboard" && <DashboardPage token={token} openContacts={() => setView("leads")} />}
        {view === "leads" && <LeadsPage token={token} />}
        {view === "sequences" && <SequencesPage token={token} />}
        {view === "workflows" && <WorkflowsPage token={token} />}
        {view === "deliverability" && <DeliverabilityPage token={token} />}
        {view === "transcription" && <TranscriptionPage token={token} />}
        {view === "prompt" && <PromptPage />}
      </main>
    </div>
  );
}
