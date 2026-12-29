import { contactId } from "../services/contact";
import { useEffect, useState } from "react";
import {
  createWorkflow,
  executeWorkflow,
  listWorkflows,
  type Workflow,
} from "../services/api";

type Job = {key:string; workflow_id:number; lead_id:number; due:string; state:string; next?:string};
const jobsUrl = (import.meta.env.VITE_API_BASE ?? "http://localhost:8000") + "/api/schedules";
const states:Record<string,string> = {queued:"Čaká", cancelled:"Zrušené", done:"Hotovo", sending:"Overte odoslanie",
  blocked:"Zablokované", failed:"Chyba", uncertain:"Neisté odoslanie", replied:"Odpoveď", recipient_changed:"Zmenený príjemca", missing_lead:"Kontakt chýba"};

interface WFStep {
  type: string;
  subject?: string;
  body?: string;
  hours?: number;
  message?: string;
  field?: string;
  op?: string;
  value?: string;
  then?: WFStep[];
  else?: WFStep[];
}

const labels: Record<string,string> = {
  score:"Ohodnotiť", enrich:"Doplniť údaje", send_email:"Odoslať e-mail",
  log:"Zapísať poznámku", condition:"Podmienka", wait:"Počkať",
};
const fields = {score:"Skóre", sector:"Odvetvie", company_size:"Veľkosť firmy",
  company_name:"Názov firmy", source:"Zdroj", enriched:"Obohatenie (0 alebo 1)"};

function count(steps: WFStep[]): number {
  return steps.reduce((n,s) => n + 1 + count(s.then || []) + count(s.else || []), 0);
}

function Flow({steps, change, depth=0}: {steps:WFStep[]; change:(steps:WFStep[])=>void; depth?:number}) {
  const box = "border p-2 rounded-lg w-full min-w-0";
  return <div className="space-y-3 text-sm min-w-0">
    {steps.map((s,i) => {
      function replace(step:WFStep) {change(steps.map((item,j)=>i===j ? step : item));}
      function shift(delta:number) {
        const copy = steps.slice();
        copy.splice(i+delta,0,...copy.splice(i,1));
        change(copy);
      }
      return <div key={i}>
        {i>0 && <div aria-hidden className="text-center text-slate-500 pb-2">↓</div>}
        <div className="rounded-xl border bg-white p-2 space-y-3">
          <div className="flex items-center flex-wrap gap-2">
            <strong className="rounded-full bg-slate-100 px-3 py-1">{i+1}</strong>
            <select aria-label="Typ kroku" value={s.type} className="rounded-lg border p-2 max-w-full"
              onChange={e=>replace(e.target.value==="condition" ?
                {type:"condition",field:"score",op:">=",then:[],else:[]} : {type:e.target.value})}>
              {Object.entries(labels).map(([k,v])=><option disabled={depth>=8 && k==="condition"} key={k} value={k}>{v}</option>)}
            </select>
            <button type="button" className="disabled:opacity-40 px-2" disabled={!i} aria-label="Posunúť vyššie" onClick={()=>shift(-1)}>↑</button>
            <button type="button" className="disabled:opacity-40 px-2" disabled={i===steps.length-1} aria-label="Posunúť nižšie" onClick={()=>shift(1)}>↓</button>
            <button type="button" className="text-red-600" onClick={()=>change(steps.filter((_,j)=>i!==j))}>Odstrániť</button>
          </div>
          {s.type==="send_email" && <>
            <input required placeholder="Predmet" className={box} value={s.subject||""} onChange={e=>replace({...s,subject:e.target.value})}/>
            <textarea required placeholder="Text správy" className={box} value={s.body||""} onChange={e=>replace({...s,body:e.target.value})}/>
          </>}
          {s.type==="wait" && <label>Čakanie v hodinách<input className={box} type="number" min={0} max={8760}
            value={s.hours??24} onChange={e=>replace({...s,hours:Number(e.target.value)})}/></label>}
          {s.type==="log" && <input required placeholder="Poznámka" className={box} value={s.message||""}
            onChange={e=>replace({...s,message:e.target.value})}/>}
          {s.type==="condition" && <>
            <div className="flex gap-2 flex-wrap">
              <select aria-label="Pole" className={box} value={s.field??"score"} onChange={e=>replace({...s,field:e.target.value})}>
                {Object.entries(fields).map(([k,v])=><option key={k} value={k}>{v}</option>)}
              </select>
              <select aria-label="Porovnanie" className={box} value={s.op??">="} onChange={e=>replace({...s,op:e.target.value})}>
                {["==","!=",">=","<=",">","<"].map(op=><option key={op}>{op}</option>)}
              </select>
              <input required className={box} placeholder="Hodnota" value={s.value??""} onChange={e=>replace({...s,value:e.target.value})}/>
            </div>
            <div className={depth ? "space-y-2" : "grid md:grid-cols-2 gap-3"}>
              {(["then","else"] as const).map(branch=><fieldset key={branch} className="min-w-0 bg-slate-100 rounded-lg p-2">
                <legend className="font-semibold bg-slate-900 rounded-lg px-3 py-1 text-white">{branch==="then"?"Áno":"Nie"}</legend>
                <Flow depth={depth+1} steps={s[branch]||[]} change={next=>replace({...s,[branch]:next})}/>
              </fieldset>)}
            </div>
          </>}
        </div>
      </div>;
    })}
    <button type="button" className="text-blue-700 border border-dashed rounded-lg p-2 w-full"
      onClick={()=>change([...steps,{type:"score"}])}>+ Pridať krok</button>
  </div>;
}

export default function WorkflowsPage({ token }: { token: string }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [due, setDue] = useState("");
  const [name, setName] = useState("");
  const [steps, setSteps] = useState<WFStep[]>([{ type: "score" }]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [leadId, setLeadId] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    try {
      setWorkflows(await listWorkflows(token));
    } catch {
      setWorkflows([]);
    }
  }
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await createWorkflow(name, { steps }, token);
      setName("");
      setSteps([{ type: "score" }]);
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  async function schedule(workflow?:number, cancel?:string) {
    try {
      const headers = {Authorization:"Bearer "+token, "Content-Type":"application/json"};
      if (workflow || cancel) {
        const id = contactId(leadId);
        if(workflow && !id) throw Error("Zadajte platné ID kontaktu.");
        if(workflow && !due) throw Error("Vyplňte dátum.");
        if(workflow && !window.confirm("Naplánovať postup pre kontakt #"+id+"? Pri zapnutom odosielaní môže odoslať poštu.")) return;
        const response = await fetch(jobsUrl+(cancel?"/"+cancel+"/cancel":""), {
          method:"POST", headers, body:cancel?undefined:JSON.stringify({
            workflow_id:workflow, lead_id:id, due:new Date(due).toISOString()
          })});
        if(!response.ok) throw Error((await response.json()).detail || "Zmena zlyhala.");
      }
      const result = await fetch(jobsUrl,{headers});
      if(!result.ok) throw Error("Plánovač je dostupný správcovi.");
      setJobs(await result.json());
      setMsg(workflow ? "Naplánované." : cancel ? "Zrušené." : null);
    } catch (e) {setMsg(e instanceof Error ? e.message : "Zmena zlyhala.");}
  }

  async function run(wfId: number) {
    const id = contactId(leadId);
    if (!id) {
      setMsg("Zadajte platné ID kontaktu.");
      return;
    }
    if (!window.confirm("Spustiť postup pre kontakt #"+id+" bez čakania? Môže odoslať skutočnú poštu.")) return;
    try {
      const r = await executeWorkflow(wfId, id, token);
      setMsg(r.steps.map((step: {type:string; skipped?:string; mode?:string; message?:string; score?:number}) =>
        [labels[step.type], step.skipped ? "Vynechané" : step.mode==="sandbox" ? "Simulácia" :
          step.mode==="live" ? "Odoslané" : step.message ?? step.score].filter(x=>x!=null).join(" · ")).join(" → ") || "Bez vykonaných krokov");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  return (
    <main className="max-w-3xl mx-auto p-6 space-y-6">
      <form onSubmit={save} className="bg-white p-5 rounded-xl shadow space-y-3">
        <h2 className="font-semibold">Nový postup</h2>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Názov postupu"
          required
          className="w-full border rounded p-2 text-sm"
        />
        <Flow steps={steps} change={setSteps}/>
        <p className="text-sm">Počet krokov vrátane vetiev · {count(steps)} / 100</p>
        <button disabled={!steps.length || count(steps)>100 || !name.trim()} className="disabled:opacity-40 bg-blue-600 text-white px-4 py-2 rounded-lg">
          Uložiť postup
        </button>
      </form>

      {msg && <div role="status" className="text-sm bg-slate-100 p-2 rounded break-words">{msg}</div>}

      <section className="bg-white rounded-xl shadow p-4 space-y-2">
        <h3 className="font-medium">Postupy</h3>
        <div className="flex items-center gap-2 mb-2">
          <input
            value={leadId}
            onChange={(e) => setLeadId(e.target.value)}
            placeholder="ID kontaktu"
            className="border rounded p-1 text-sm w-40"
          />
        </div>
        <label className="block text-sm">Termín v miestnom čase
          <input type="datetime-local" value={due} onChange={e=>setDue(e.target.value)}
            className="block border p-2 rounded max-w-full"/>
        </label>
        {workflows.map((w) => (
          <div key={w.id} className="border-t pt-2 text-sm flex flex-wrap gap-2 justify-between">
            <div>
              <b>{w.name}</b> · {w.definition.steps.length} krokov
            </div>
            <button className="text-blue-700" onClick={()=>{
              if ((name || steps.length!==1 || steps[0].type!=="score") && !window.confirm("Nahradiť rozpísaný postup?")) return;
              setSteps(w.definition.steps); setName(w.name+" – kópia"); window.scrollTo(0,0);
            }}>Upraviť kópiu</button>
            <button className="text-blue-700" onClick={()=>schedule(w.id)}>Naplánovať</button>
            <button
              onClick={() => run(w.id)}
              className="text-emerald-600 hover:underline text-xs"
            >
              Spustiť
            </button>
          </div>
        ))}
        {workflows.length === 0 && (
          <div className="text-slate-400">Zatiaľ žiadne postupy.</div>
        )}
      </section>
      <section className="rounded-xl shadow bg-white p-4 text-sm space-y-3">
        <h3 className="font-medium">Plánovač · posledných 50 úloh</h3>
        <p>Na vykonanie musí bežať lokálny proces worker.py. Pošta je predvolene vypnutá.</p>
        <button className="text-blue-700" onClick={()=>schedule()}>Obnoviť plán</button>
        {jobs.map(j=><div key={j.key} className="border-t py-2">
          Postup {j.workflow_id} · kontakt {j.lead_id} · {new Date(j.due).toLocaleString("sk-SK")} · {states[j.state] || j.state} {j.next && labels[j.next]}
          {j.state==="queued" && <button className="ml-3 text-red-700" onClick={()=>schedule(undefined,j.key)}>Zrušiť</button>}
        </div>)}
      </section>
    </main>
  );
}
