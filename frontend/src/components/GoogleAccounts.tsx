import { useEffect, useState } from "react";
import { baseUrl } from "../services/base";

type Service = "gmail" | "export";
type Status = Record<Service, { state: string; connected: boolean }>;
const names = { gmail: "Gmail", export: "Google Sheets a Docs" };
const messages: Record<string, string> = {
  pending: "Čakám na súhlas v prehliadači. Máte 10 minút.",
  denied: "Súhlas nebol udelený.",
  expired: "Čas na súhlas vypršal.",
  failed: "Pripojenie zlyhalo. Skontrolujte sieť a oprávnenia.",
  cancelled: "Pripojenie bolo zrušené.",
  reconnect: "Prístup vypršal. Pripojte účet znova.",
};

async function request(token: string, action = ""): Promise<Status> {
  const res = await fetch(baseUrl + "/api/desktop/google" + action, {
    method: action ? "POST" : "GET",
    headers: { Authorization: "Bearer " + token }, cache: "no-store",
  });
  const result = await res.json();
  if (!res.ok) throw Error(res.status === 403 ? "Účty pripája správca." :
    typeof result.detail === "string" ? result.detail : "Stav účtov sa nepodarilo načítať.");
  return result;
}

export default function GoogleAccounts({ token, gmailOnly = false }: { token: string; gmailOnly?: boolean }) {
  const [accounts, setAccounts] = useState<Status>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    let timer: number;
    async function refresh() {
      try {
        const data = await request(token);
        if (!active) return;
        setAccounts(data);
        if (Object.values(data).some(item => item.state === "pending"))
          timer = window.setTimeout(refresh, 2000);
      } catch {
        if (active) setError("Stav účtov nie je dostupný. Skontrolujte prístup správcu.");
      }
    }
    if (!busy) void refresh();
    return () => { active = false; window.clearTimeout(timer); };
  }, [token, busy]);

  async function act(service: Service, action: string) {
    setBusy(true);
    setError("");
    try { setAccounts(await request(token, "/" + service + "/" + action)); }
    catch (e) { setError(e instanceof Error ? e.message : "Pripojenie zlyhalo."); }
    finally { setBusy(false); }
  }

  const services: Service[] = gmailOnly ? ["gmail"] : ["gmail", "export"];
  const missing = accounts && ["missing", "invalid"].includes(accounts.gmail.state);
  return <section className="bg-white shadow-sm border rounded-xl p-5 space-y-3">
    <h2 className="text-lg font-semibold">Účty Google</h2>
    <p>Správca pripája účty pre celý profil. Súhlas sa otvorí v systémovom prehliadači.</p>
    {missing && <p className="break-words" role="status">
      {accounts.gmail.state === "invalid" ? "Skontrolujte klienta typu Desktop app a šifrované tokeny." : "Chýba klient typu Desktop app."}
      {" "}Uložte súbor Google ako <code>%LOCALAPPDATA%\SuperMagnet\google-desktop.json</code> a reštartujte aplikáciu.
    </p>}
    {error && <p role="alert" className="text-red-600">{error}</p>}
    {accounts && services.map(service => {
      const { state, connected } = accounts[service];
      const pending = state === "pending";
      return <div key={service} className="flex flex-wrap items-center justify-between gap-3 border-t pt-3">
        <div>
          <strong>{names[service]}</strong>
          <p role="status">{connected ? "Pripojené" : "Nepripojené"}{messages[state] && " · " + messages[state]}</p>
        </div>
        {!missing && <button type="button" disabled={busy} className="bg-slate-900 rounded-lg text-white px-4 py-2"
          onClick={() => act(service, pending ? "cancel" : "start")}>
          {pending ? "Zrušiť" : connected ? "Zmeniť účet" : "Pripojiť"} {names[service]}
        </button>}
      </div>;
    })}
  </section>;
}
