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

async function request(token: string, action = "", body?: File): Promise<Status> {
  const res = await fetch(baseUrl + "/api/desktop/google" + action, {
    body, method: action ? "POST" : "GET",
    headers: { Authorization: "Bearer " + token }, cache: "no-store",
  });
  const result = await res.json();
  if (!res.ok) throw Error(res.status === 403 ? "Účty pripája správca." :
    typeof result.detail === "string" ? result.detail : "Stav účtov sa nepodarilo načítať.");
  return result;
}

export default function GoogleAccounts({ token, gmailOnly = false }: { token: string; gmailOnly?: boolean }) {
  const [accounts, setAccounts] = useState<Status>();
  const [step, setStep] = useState(1);
  const [imported, setImported] = useState(false);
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

  async function upload(file: File) {
    setError("");
    setImported(false);
    if (!file.name.toLowerCase().endsWith(".json") || !file.size || file.size > 65536) {
      setError("Vyberte neprázdny súbor JSON do 64 KiB.");
      return;
    }
    setBusy(true);
    try {
      setAccounts(await request(token, "/import", file));
      setImported(true);
      setStep(1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Import zlyhal.");
    } finally { setBusy(false); }
  }

  const services: Service[] = gmailOnly ? ["gmail"] : ["gmail", "export"];
  const missing = accounts && ["missing", "invalid"].includes(accounts.gmail.state);
  return <section className="bg-white shadow-sm border rounded-xl p-5 space-y-3">
    <h2 className="text-lg font-semibold">Účty Google</h2>
    <p>Správca pripája účty pre celý profil. Súhlas sa otvorí v systémovom prehliadači.</p>
    {accounts && !Object.values(accounts).some(item => item.connected || item.state === "pending") &&
      <details open={!!missing} key={String(!!missing)} className="rounded-lg border p-4">
        <summary className="cursor-pointer font-semibold">{missing ? "Nastaviť Google OAuth" : "Nahradiť konfiguráciu Google"}</summary>
        {accounts.gmail.state === "invalid" && <p role="alert">Uložená konfigurácia alebo tokeny sú neplatné.</p>}
        {step === 1 ? <div className="mt-3 space-y-3">
          <h3 className="font-medium">1 z 3 · Pripravte klienta</h3>
          <ol className="list-decimal pl-5 space-y-1">
            <li>V konzole Google Cloud povoľte Gmail API, Google Sheets API a Google Docs API.</li>
            <li>Nastavte obrazovku súhlasu. V testovacom režime pridajte svoj účet medzi testovacích používateľov.</li>
            <li>Vytvorte klienta OAuth typu Desktop app a stiahnite súbor JSON.</li>
          </ol>
          <button type="button" className="bg-slate-900 rounded-lg text-white px-4 py-2" onClick={() => setStep(2)}>Mám súbor JSON</button>
        </div> : <div className="mt-3 space-y-3">
          <h3 className="font-medium">2 z 3 · Importujte konfiguráciu</h3>
          <p>Vyberte vlastný súbor z Google Cloud do 64 KiB. Údaje klienta sa uložia len do tohto profilu.{!missing && " Výberom platného súboru nahradíte pôvodné nastavenie."}</p>
          <input type="file" aria-label="Konfigurácia Google OAuth" accept=".json,application/json" disabled={busy}
            className="block max-w-full" onChange={event => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) void upload(file);
            }} />
          <button type="button" className="underline" disabled={busy} onClick={() => { setError(""); setStep(1); }}>Späť</button>
        </div>}
      </details>}
    {imported && !missing && <p role="status">Konfigurácia uložená.</p>}
    {accounts && !missing && <h3 className="font-medium">{imported && "3 z 3 · "}Pripojenie účtov</h3>}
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
