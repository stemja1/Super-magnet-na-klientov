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
  | "prompt";

const NAV: View[] = [
  "dashboard",
  "leads",
  "sequences",
  "workflows",
  "deliverability",
  "transcription",
  "prompt",
];

export default function App() {
  const [token, setToken] = useState<string>(localStorage.getItem("smk_token") || "");
  const [view, setView] = useState<View>("dashboard");

  function handleAuth(t: string) {
    localStorage.setItem("smk_token", t);
    setToken(t);
  }
  function logout() {
    localStorage.removeItem("smk_token");
    setToken("");
  }

  if (!token) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="w-full max-w-sm bg-white p-6 rounded-xl shadow">
          <h1 className="text-xl font-semibold mb-4">Super magnet na klientov</h1>
          <AuthForm onAuth={handleAuth} />
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800">
      <header className="bg-slate-900 text-white px-6 py-3 flex flex-wrap gap-2 items-center justify-between">
        <div className="flex items-center gap-4 flex-wrap">
          <span className="font-semibold">Super magnet na klientov</span>
          <nav className="flex flex-wrap gap-3 text-sm">
            {NAV.map((v) => (
              <button
                key={v}
                onClick={() => setView(v)}
                className={view === v ? "text-emerald-400 capitalize" : "text-slate-300 capitalize"}
              >
                {v === "prompt" ? "LLM Prompt" : v}
              </button>
            ))}
          </nav>
        </div>
        <button onClick={logout} className="text-sm text-slate-300 hover:text-white">
          Odhlásiť
        </button>
      </header>
      <main>
        {view === "dashboard" && <DashboardPage token={token} />}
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
