import { useEffect, useState } from "react";
import { diagnostics } from "../services/api";

const labels: Record<string, string> = {
  ok: "Funguje", configured: "Nastavené, neoverené", mock: "Simulácia",
  sandbox: "Simulácia", unavailable: "Nedostupné", unchecked: "Neoverené",
  manual: "Ručné spustenie", unused: "Nepoužíva sa", error: "Chyba",
  hash: "Lokálny hash", local: "Lokálny model", llama_cpp: "Lokálny llama.cpp",
};

export default function Diagnostics({ token }: { token: string }) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    setMessage("Kontrolujem služby…");
    setValues({});
    diagnostics(token).then(data => {
      if (active) { setValues(data); setMessage(""); }
    }).catch(error => { if (active) setMessage(error.message); });
    return () => { active = false; };
  }, [token, refresh]);

  return <section className="bg-white rounded-xl shadow p-5">
    <div className="flex items-center justify-between mb-3">
      <h2 className="font-semibold">Diagnostika služieb</h2>
      <button className="text-sm text-blue-700" onClick={() => setRefresh(n => n + 1)}>Obnoviť</button>
    </div>
    <p role="status">{message}</p>
    <dl className="grid gap-x-8 md:grid-cols-2 text-sm">
      {Object.entries(values).map(([name, value]) => (
        <div key={name} className="flex justify-between gap-3 border-t py-2">
          <dt>{name === "Sekvencie / workflow" ? "Sekvencie a postupy" : name === "Embeddings" ? "Vektorové reprezentácie" : name}</dt>
          <dd className={["mock", "sandbox", "error", "unavailable"].includes(value) ? "text-amber-800" : "text-slate-600"}>
            {labels[value] ?? value}
          </dd>
        </div>
      ))}
    </dl>
    <p className="text-xs text-slate-500 mt-3">Kontrola prebieha lokálne. Pripojenie k externým službám sa netestuje.</p>
  </section>;
}
