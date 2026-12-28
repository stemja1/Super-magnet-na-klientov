import { useState } from "react";

type Action = "unsubscribe" | "refusal" | "basis";
const labels: Record<Action, string> = {
  unsubscribe: "Odhlásenie",
  refusal: "Odmietnutie kontaktu",
  basis: "Právny základ",
};
type History = {
  id: number; action: Action; evidence: string; actor: string; at: string;
};

export default function MailPreferences({ token }: { token: string }) {
  const [email, setEmail] = useState("");
  const [action, setAction] = useState<Action>("unsubscribe");
  const [evidence, setEvidence] = useState("");
  const [message, setMessage] = useState("");
  const [events, setEvents] = useState<History[]>([]);
  const [busy, setBusy] = useState(false);
  async function submit(lookup: boolean) {
    if (!lookup && action !== "basis" &&
        !window.confirm("Natrvalo zastaviť kontaktovanie adresy " + email + "?")) return;
    setBusy(true);
    setEvents([]);
    setMessage("");
    try {
      const base = import.meta.env.VITE_API_BASE ?? "http://localhost:8000";
      const r = await fetch(base + "/api/email/preferences" + (lookup ? "/lookup" : ""), {
        method: "POST",
        headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
        body: JSON.stringify(lookup ? { email } : { email, action, evidence }),
      });
      const data = await r.json();
      if (!r.ok) throw Error(typeof data.detail === "string" ? data.detail : "Skontrolujte údaje.");
      if (lookup) {
        setEvents(data.events);
        setMessage(data.blocked ? "Kontaktovanie zakázané" :
          data.events.length ? "Právny základ zaevidovaný" : "Adresa bez záznamu");
      } else {
        setMessage(data.blocked ? "Kontaktovanie zastavené. Počet zastavených sekvencií " + data.stopped :
          "Právny základ zaevidovaný.");
        setEvidence("");
      }
    } catch (e) { setMessage(String(e)); }
    finally { setBusy(false); }
  }
  return <form className="bg-white p-5 rounded-xl shadow space-y-3 text-sm"
    onSubmit={e => { e.preventDefault(); void submit(false); }}>
    <h2 className="font-semibold text-lg">Pravidlá kontaktovania</h2>
    <p>Odhlásenie a odmietnutie zastavia aj naplánované správy na túto adresu.
      Históriu a zápis právneho základu spravuje administrátor.</p>
    <fieldset disabled={busy} className="grid gap-3">
      <input required type="email" placeholder="E-mail príjemcu" aria-label="E-mail príjemcu"
        className="border rounded p-2" value={email} onChange={e => {
          setEmail(e.target.value); setEvents([]); setEvidence(""); setMessage("");
        }}/>
      <select aria-label="Druh záznamu" value={action} className="border rounded p-2 bg-white"
        onChange={e => {setAction(e.target.value as Action); setEvidence(""); setMessage("");}}>
        {Object.entries(labels).map(([k,v]) => <option key={k} value={k}>{v}</option>)}
      </select>
      <textarea maxLength={500} required={action === "basis"} value={evidence}
        onChange={e => setEvidence(e.target.value)} className="border rounded p-2"
        placeholder={action === "basis" ? "Právny základ a odkaz na dôkaz" : "Poznámka k záznamu (voliteľná)"}/>
      <div className="flex flex-wrap gap-3">
        <button className="px-4 py-2 bg-slate-900 rounded text-white">Uložiť záznam</button>
        <button className="text-blue-700" type="button" disabled={!email}
          onClick={() => submit(true)}>Zobraziť históriu</button>
      </div>
    </fieldset>
    <p role="status">{busy ? "Načítavam…" : message}</p>
    {events.map(item => <article key={item.id} className="border-t pt-2 break-words">
      <strong>{labels[item.action]}</strong> · {item.actor} · {new Date(item.at+"Z").toLocaleString("sk-SK")}
      <p>{item.evidence}</p>
    </article>)}
  </form>;
}
