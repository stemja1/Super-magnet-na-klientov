import GoogleAccounts from "./GoogleAccounts";
import { useEffect, useState } from "react";
import { baseUrl } from "../services/base";

interface Profile { model: string; vulkan: boolean; threads: number }
interface Status {
  version: string; profile: Profile; configured: boolean; backups: string[]; pending: boolean;
  warning: string;
  check: {
    hardware: {cpu?: string; ram_mib?: number; os?: string};
    models: {name: string; bytes: number; header: boolean}[];
    vulkan: string[]; warnings: string[];
    suggested: {LLM_GPU_LAYERS: number; LLM_THREADS: number};
  };
}

async function request(token: string, action = "", data?: Profile) {
  const res = await fetch(baseUrl + "/api/desktop" + action, {
    method: action ? "POST" : "GET",
    headers: {Authorization:"Bearer "+token, "Content-Type":"application/json"},
    body: data && JSON.stringify(data),
  });
  const result = await res.json();
  if (!res.ok) throw Error(res.status === 403 ? "Nastavenia sú dostupné len správcovi." :
    typeof result.detail === "string" ? result.detail : "Operácia zlyhala.");
  return result;
}

export default function Desktop({token}: {token:string}) {
  const [status,setStatus] = useState<Status>();
  const [profile,setProfile] = useState<Profile>({model:"", threads:4, vulkan:false});
  const [busy,setBusy] = useState(true);
  const [message,setMessage] = useState("");
  const [auto,setAuto] = useState(localStorage.getItem("check_updates")==="yes");
  useEffect(()=>{
    let active = true;
    request(token).then((s:Status)=>{
      if (!active) return;
      setStatus(s);
      setProfile(s.configured ? s.profile : {model:"",threads:s.check.suggested.LLM_THREADS,
        vulkan:s.check.suggested.LLM_GPU_LAYERS===-1});
    }).catch(e=>{if(active) setMessage(e.message);}).finally(()=>{if(active) setBusy(false);});
    return ()=>{active=false;};
  },[token]);

  async function run(action:string) {
    setBusy(true);
    setMessage("");
    try {
      if (action) {
        const result = await request(token,action,action==="/profile"?profile:undefined);
        setMessage(result.message);
      }
      if (!["/profile","/updates"].includes(action)) setStatus(await request(token));
    } catch (e) {setMessage(e instanceof Error ? e.message : "Operácia zlyhala.");}
    finally {setBusy(false);}
  }
  const box="bg-white shadow-sm border rounded-xl p-5 space-y-3";
  const button="bg-slate-900 rounded-lg text-white px-4 py-2";
  const info=status?.check;
  return <section className="p-5 mx-auto max-w-4xl space-y-4">
    <h1 className="text-2xl font-semibold">Nastavenie počítača</h1>
    <p role="status" className="break-words">{busy ? "Kontrolujem nastavenia…" : message}</p>
    {status && info && <fieldset disabled={busy} className="min-w-0 space-y-4 text-sm">
      {status.warning && <p role="alert" className="text-red-600">{status.warning}</p>}
      <div className="bg-gradient-to-br from-slate-900 to-teal-800 text-white rounded-xl p-6 space-y-2">
        <h2 className="text-lg font-semibold">1 · Zariadenie</h2>
        <p>{info.hardware.os} · {info.hardware.cpu} · {info.hardware.ram_mib ?? "?"} MiB RAM</p>
        <p>Vulkan · {info.vulkan.join(", ") || "Nezistený"}</p>
        {info.warnings.map(w=><p key={w}>{w.replace("models/gguf", "priečinku modelov")}</p>)}
      </div>
      <div className={box}>
        <h2 className="text-lg font-semibold">2 · Lokálny model</h2>
        <p>Skopírujte dôveryhodný súbor GGUF do priečinka <code className="break-all">%LOCALAPPDATA%\SuperMagnet\models</code> a obnovte zoznam.</p>
        <button className="text-blue-700" onClick={()=>run("")}>Obnoviť zoznam</button>
        <label className="block">Model
          <select className="block p-2 w-full border rounded" value={profile.model} onChange={e=>setProfile({...profile,model:e.target.value})}>
            <option value="">Bez modelu · simulácia</option>
            {info.models.map(m=><option key={m.name} value={m.name} disabled={!m.header}>
              {m.name} · {(m.bytes/1e9).toFixed(2)} GB {!m.header && "· chybná hlavička"}
            </option>)}
          </select>
        </label>
        <div className="flex flex-wrap gap-4 items-center">
          <label>Vlákna CPU <input className="border rounded p-2 w-24" type="number" min={1} max={256}
            value={profile.threads} onChange={e=>setProfile({...profile,threads:Number(e.target.value)})}/></label>
          <label><input type="checkbox" checked={profile.vulkan} disabled={!info.vulkan.length}
            onChange={e=>setProfile({...profile,vulkan:e.target.checked})}/> Vulkan · všetky vrstvy</label>
        </div>
        <p>Bez Vulkanu sa použije CPU. Pri nedostatku pamäte zvoľte menší model. Výsledok po reštarte overte v Prehľade.</p>
        <button className={button} onClick={()=>run("/profile")}>Uložiť nastavenie</button>
      </div>
      <div className={box}>
        <h2 className="text-lg font-semibold">3 · Zálohy databázy</h2>
        <p>Zálohy v priečinku SuperMagnet\backups obsahujú aj účty a kontakty. Neobsahujú modely ani prihlasovacie kľúče služieb.</p>
        <button className={button} onClick={()=>run("/backup")}>Vytvoriť zálohu</button>
        {status.pending && <button className="text-red-600 ml-3" onClick={()=>run("/cancel")}>Zrušiť plánovanú obnovu</button>}
        {status.backups.map(name=><div key={name} className="flex gap-2 flex-wrap justify-between border-t pt-2">
          <span>{name} · UTC</span>
          <button className="text-blue-700" disabled={status.pending} onClick={()=>{
            if(confirm("Pri ďalšom štarte nahradiť databázu vrátane účtov zálohou "+name+"? Aktuálny stav sa predtým zálohuje."))
              void run("/restore?name="+encodeURIComponent(name));
          }}>Obnoviť po reštarte</button>
        </div>)}
      </div>
      <GoogleAccounts token={token} />
      <div className={box}>
        <h2 className="text-lg font-semibold">Aktualizácie · {status.version}</h2>
        <label className="flex items-center gap-2"><input type="checkbox" checked={auto} onChange={e=>{
          setAuto(e.target.checked); localStorage.setItem("check_updates",e.target.checked?"yes":"no");
        }}/> Po prihlásení kontrolovať vydania na GitHube</label>
        <button className="block text-blue-700 py-2" onClick={()=>run("/updates")}>Skontrolovať vydania</button>
        <p>Nový inštalátor spustite ručne po zálohe. Vydania nájdete na github.com/stemja1/Super-magnet-na-klientov/releases.</p>
      </div>
    </fieldset>}
  </section>;
}

export function UpdateNotice({token}: {token:string}) {
  const [text,setText] = useState("");
  useEffect(()=>{
    if(localStorage.getItem("check_updates")!=="yes") return;
    request(token,"/updates").then(r=>setText(r.message)).catch(e=>setText(e.message));
  },[token]);
  return text ? <p className="text-center p-2 text-sm">{text}</p> : null;
}
