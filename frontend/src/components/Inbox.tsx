import GoogleAccounts from "./GoogleAccounts";
import { baseUrl, desktop } from "../services/base";
import { useState } from "react";

type Reply = {suggestion:string; key:string; sender:string; subject:string; body:string; source:string; imported_at:string};
const base = (baseUrl) + "/api/email/";

export default function Inbox({token}:{token:string}) {
  const [rows,setRows] = useState<Reply[]>([]);
  const [source,setSource] = useState("gmail");
  const [cursor,setCursor] = useState<string|null>(null);
  const [offset,setOffset] = useState(0);
  const [message,setMessage] = useState("");
  const [busy,setBusy] = useState(false);

  async function request(path:string, data?:object) {
    const res = await fetch(base+path,{method:data?"POST":"GET",
      headers:{Authorization:"Bearer "+token,"Content-Type":"application/json"},
      body:data?JSON.stringify(data):undefined});
    const result = await res.json();
    if(!res.ok) throw Error(typeof result.detail === "string" ? result.detail : "Pošta nie je dostupná.");
    return result;
  }

  async function run(action:()=>Promise<void>){
    setBusy(true); setMessage("");
    try { await action(); } catch(e) { setMessage(String(e)); }
    finally { setBusy(false); }
  }
  async function list(page:number){
    const data = await request("replies?offset="+page);
    setRows(data); setOffset(page);
    if (!data.length) setMessage("Žiadne ďalšie uložené odpovede.");
  }
  async function sync(next:string|null){
    const result = await request("sync",{source,cursor:next});
    setCursor(result.next_cursor);
    await list(0);
    setMessage("Nové " +result.imported+" · už uložené "+result.duplicate+" · vynechané "+result.skipped);
  }
  return <section className="bg-white rounded-xl shadow p-5 space-y-3 text-sm">
    <h2 className="text-lg font-semibold">Odpovede klientov</h2>
    <p>Správca môže načítať po 25 správach. Odpoveď od známej adresy pozastaví jej aktívne sekvencie.</p>
    <fieldset disabled={busy} className="flex flex-wrap gap-3 items-center">
      <select aria-label="Schránka" value={source} className="border rounded p-2" onChange={e=>{
        setSource(e.target.value); setCursor(null); setMessage("");
      }}><option value="gmail">Gmail</option><option value="imap">IMAP</option></select>
      <button className="bg-slate-900 rounded text-white px-3" onClick={()=>run(()=>sync(null))}>Synchronizovať</button>
      {cursor && <button onClick={()=>run(()=>sync(cursor))}>Staršie správy</button>}
      <button className="text-blue-700" onClick={()=>run(()=>list(0))}>Uložené odpovede</button>
      {source==="gmail" && !desktop && <button className="text-blue-700" onClick={()=>run(async()=>{
        const {url} = await request("auth-url");
        window.location.assign(url);
      })}>Pripojiť Gmail</button>}
    </fieldset>
    {source==="gmail" && desktop && <GoogleAccounts token={token} gmailOnly />}
    <p role="status">{busy?"Načítavam…":message}</p>
    {rows.map(r=><details key={r.key} className="break-words border-t">
      <summary className="cursor-pointer">{r.sender} · {r.subject || "Bez predmetu"}</summary>
      <p className="text-slate-500">{r.source} · import {new Date(r.imported_at+"Z").toLocaleString("sk-SK")}</p>
      <p className="font-medium">Návrh podľa pravidiel · {r.suggestion}</p>
      <p className="whitespace-pre-wrap">{r.body || "Správa nemá textovú časť."}</p>
    </details>)}
    {offset>0 && <button disabled={busy} onClick={()=>run(()=>list(offset-25))}>Predchádzajúce</button>}
    {rows.length===25 && <button disabled={busy} onClick={()=>run(()=>list(offset+25))}>Ďalšie odpovede</button>}
  </section>;
}
