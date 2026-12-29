import { useEffect, useState } from "react";

type Company = {
  ico: string; name: string; city?: string; sector?: string; email?: string;
  phone?: string; company_size?: string; notes?: string; source: string; score?: number;
};
type Detail = {
  company: Company;
  contacts: { id: number; contact_name?: string; email?: string; phone?: string }[];
  history: { id: number; at: string; source: string; reference?: string;
    changes: Record<string, [string | null, string | null]> }[];
};

const labels: Record<string, string> = {
  ico: "IČO", name: "Názov", city: "Mesto", sector: "Odvetvie", company_size: "Veľkosť",
  email: "Verejný e-mail", phone: "Telefón", notes: "Poznámka", score: "Skóre",
};
const input = "border rounded-lg px-3 py-2 min-w-0 bg-white";
const button = "rounded-lg px-4 py-2 bg-slate-900 text-white hover:bg-slate-700";
const base = (import.meta.env.VITE_API_BASE ?? "http://localhost:8000") + "/api/companies";

export default function Companies({ token }: { token: string }) {
  const [rows, setRows] = useState<Company[]>([]);
  const [detail, setDetail] = useState<Detail>();
  const [filters, setFilters] = useState("");
  const [offset, setOffset] = useState(0);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);

  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const res = await fetch(base + path, { ...init,
      headers: { Authorization: "Bearer " + token, ...init?.headers } });
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === "string" ? data.detail : "Skontrolujte zadané údaje.");
    return data;
  }

  useEffect(() => {
    let current = true;
    request<Company[]>("?limit=20&offset=" + offset + "&" + filters)
      .then(data => { if (current) setRows(data); })
      .catch(e => { if (current) setMessage(e.message); });
    return () => { current = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filters, offset, revision, token]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try { await action(); } catch (e) { setMessage(String(e)); }
    finally { setBusy(false); }
  }
  async function show(ico: string) {
    setDetail(await request<Detail>("/" + ico));
  }
  async function save(form: HTMLFormElement) {
    const data = new FormData(form);
    const source = String(data.get("source"));
    const ico = String(data.get("ico")).replace(/\s/g, "");
    data.delete("source");
    const manual = ["manual", "zrsr"].includes(source);
    if (!/^\d{8}$/.test(ico)) throw Error("IČO musí mať osem číslic.");
    const body = Object.fromEntries([...data.entries()].filter(([, v]) => String(v).trim()));
    const result = await request<{status:string}>(
      (manual ? "" : "/" + ico + "/refresh") + "?source=" + source,
      manual ? { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body) }
        : { method: "POST" });
    form.reset();
    setRevision(n => n + 1);
    setMessage(result.status === "unchanged" ? "Bez zmeny." : "Firma uložená.");
    await show(ico);
  }

  return <section className="bg-white rounded-xl shadow p-5 space-y-4 text-sm">
    <div className="flex items-center justify-between">
      <h2 className="text-xl font-semibold">Firmy</h2>
      <span className="text-slate-500">Katalóg podľa IČO</span>
    </div>
    <fieldset disabled={busy} className="space-y-4 min-w-0">
      <details>
        <summary className="cursor-pointer text-blue-700 font-medium">Pridať alebo aktualizovať firmu</summary>
        <form className="grid gap-2 sm:grid-cols-3 mt-3" onSubmit={e => {
          e.preventDefault(); const f = e.currentTarget; void run(() => save(f));
        }}>
          <input required name="ico" placeholder="IČO" className={input}/>
          <select name="source" aria-label="Zdroj firmy" className={input}>
            <option value="ruz">RÚZ</option><option value="rpo">RPO</option><option value="orsr">ORSR</option>
            <option value="manual">Ručný zápis</option><option value="zrsr">ŽR · ručne overené</option>
          </select>
          <button className={button}>Uložiť firmu</button>
          <p className="sm:col-span-3 text-slate-600">RÚZ, RPO a ORSR použijú iba IČO a uložia výsledok registra.
            Pri ručnom zápise vyplňte aj názov. <a className="underline" href="https://www.zrsr.sk/" target="_blank" rel="noreferrer">Otvoriť ŽR</a></p>
          {Object.entries(labels).filter(([k]) => !["ico","score"].includes(k)).map(([k,v]) =>
            <input key={k} className={input} name={k} placeholder={v} aria-label={v}/>)}
        </form>
      </details>
      <details>
        <summary className="cursor-pointer text-blue-700 font-medium">Hromadný import firiem</summary>
        <form className="mt-3 flex flex-wrap gap-3 items-center" onSubmit={e => {
          e.preventDefault(); const data = new FormData(e.currentTarget);
          void run(async () => {
            const counts = await request<{created:number;updated:number;unchanged:number}>(
              "/import?source=" + data.get("source") + "&licensed=" + data.has("licensed"),
              { method: "POST", body: data });
            setMessage("Nové " + counts.created + " · aktualizované " + counts.updated + " · bez zmeny " + counts.unchanged);
            setRevision(n => n+1); setDetail(undefined); setOffset(0);
          });
        }}>
          <p className="w-full text-slate-600">CSV v UTF-8 s hlavičkami IČO a Názov. Prázdne polia ponechajú staré hodnoty.</p>
          <input name="file" type="file" required accept=".csv" className="max-w-full"/>
          <select name="source" aria-label="Zdroj CSV" className={input}>
            <option value="csv">CSV</option><option value="finstat">FinStat</option><option value="zrsr">ŽR</option>
          </select>
          <label><input type="checkbox" name="licensed"/> Mám licenciu na export FinStat</label>
          <button className={button}>Importovať firmy</button>
        </form>
      </details>
      <form className="grid sm:grid-cols-4 gap-2" onSubmit={e => {
        e.preventDefault();
        const params = new URLSearchParams();
        new FormData(e.currentTarget).forEach((value,key) => {if(value) params.set(key,String(value));});
        setFilters(params.toString()); setOffset(0); setDetail(undefined);
      }}>
        {[["q","Názov alebo IČO"],["city","Mesto"],["sector","Odvetvie"],["company_size","Veľkosť"],
          ["source","Zdroj (napr. ruz)"],["min_score","Min. skóre"]].map(([key,title]) =>
          <input key={key} className={input} name={key} aria-label={title} placeholder={title}
            type={key === "min_score" ? "number" : "text"} min="0" max="100"/>)}
        <label className="self-center"><input type="checkbox" name="contact" value="true"/> S kontaktom</label>
        <button className={button}>Vyhľadať</button>
      </form>
      <p role="status" className="text-slate-600">{busy ? "Spracúvam…" : message}</p>
      {!rows.length && <p className="py-3 text-slate-500">Žiadne firmy v tomto výbere.</p>}
      {rows.map(c => <button key={c.ico} onClick={() => run(() => show(c.ico))}
        className="w-full flex justify-between text-left border-t pt-3 hover:text-blue-700">
        <span><strong>{c.name}</strong> · {c.ico}<br/>{[c.city,c.sector,c.source==="manual"?"Ručný zápis":c.source.toUpperCase()].filter(Boolean).join(" · ")}</span>
        <span>{c.score == null ? "Detail" : c.score + "/100"}</span>
      </button>)}
      <div className="flex justify-between">
        {offset > 0 && <button onClick={() => setOffset(offset-20)}>Predchádzajúce</button>}
        {rows.length === 20 && <button onClick={() => setOffset(offset+20)}>Ďalšie</button>}
      </div>
      {detail && <div className="bg-slate-50 p-4 space-y-3 rounded-xl break-words">
        <h3 className="font-semibold">{detail.company.name} · {detail.company.ico}</h3>
        <p>{[detail.company.email,detail.company.phone,detail.company.notes].filter(Boolean).join(" · ")}</p>
        <button className={button} onClick={() => run(async () => {
          const key = detail.company.ico;
          const result = await request<{mode:string;reason:string;score:number}>("/"+key+"/score",{method:"POST"});
          setMessage((result.mode === "llama_cpp" ? "Lokálna AI" : "Pravidlá bez AI") + " · " + result.score + "/100 · " + result.reason);
          setRevision(n => n+1); await show(key);
        })}>Vyhodnotiť potenciál</button>
        <h4 className="font-semibold">Kontakty v CRM ({detail.contacts.length})</h4>
        {detail.contacts.map(c => <p key={c.id}>{[c.contact_name,c.email,c.phone].filter(Boolean).join(" · ")}</p>)}
        <h4 className="font-semibold">História zmien</h4>
        {detail.history.map(h => <div key={h.id} className="border-t pt-2">
          <p>{new Date(h.at + "Z").toLocaleString("sk-SK")} · {h.source==="manual"?"Ručný zápis":h.source.toUpperCase()} · {h.reference}</p>
          {Object.entries(h.changes).map(([field,[old,next]]) =>
            <p key={field}>{labels[field]} · {old ?? "—"} → {next ?? "—"}</p>)}
        </div>)}
      </div>}
    </fieldset>
  </section>;
}
