import { useEffect, useState } from "react";

const phases = {
  new: "Nové", talk: "Rokovanie", offer: "Ponuka", won: "Vyhrané", lost: "Prehrané",
};
type Phase = keyof typeof phases;
type Card = {
  id: number; company_name: string; sector: string | null; score: number | null;
  stage: Phase; revision: number;
};
const keys = Object.keys(phases) as Phase[];
const colors = ["#64748b", "#0284c7", "#d97706", "#059669", "#e05268"];
const url = (import.meta.env.VITE_API_BASE ?? "http://localhost:8000") + "/api/leads/pipeline";

export default function Pipeline({token, report}: {token: string; report: boolean}) {
  const [rows, setRows] = useState<Card[]>([]);
  const [search, setSearch] = useState("");
  const [revision, refresh] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [drag, setDrag] = useState<Card>();
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setBusy(true);
    setError("");
    fetch(url, {headers: {Authorization: "Bearer " + token}, signal: controller.signal})
      .then(res => { if (!res.ok) throw Error(); return res.json(); })
      .then(data => { if (!controller.signal.aborted) setRows(data); })
      .catch(() => { if (!controller.signal.aborted) setError("Údaje sa nepodarilo načítať."); })
      .finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  }, [revision, token]);

  async function move(card: Card, stage: Phase) {
    if (busy || card.stage === stage || error) return;
    setBusy(true);
    setNotice("");
    try {
      const res = await fetch(url + "/" + card.id, {
        method: "PUT", headers: {Authorization: "Bearer " + token, "Content-Type": "application/json"},
        body: JSON.stringify({stage, revision: card.revision}),
      });
      if (res.status === 409) {
        setError("Fázu medzitým zmenil iný používateľ. Obnovte prehľad.");
        return;
      }
      if (!res.ok) throw Error();
      const saved = await res.json();
      setRows(old => old.map(row => row.id === card.id ? {...row, ...saved} : row));
      setNotice(card.company_name + " · " + phases[stage]);
    } catch { setError("Presun sa nepodarilo potvrdiť. Obnovte prehľad."); }
    finally { setBusy(false); }
  }

  const query = search.trim().toLowerCase();
  const filtered = rows.filter(c => /^#[0-9]+$/.test(query) ? "#" + c.id === query :
    [c.company_name, c.sector].join(" ").toLowerCase().includes(query));
  const groups = keys.map(k => filtered.filter(row => row.stage === k));
  const won = groups[3].length;
  const closed = won + groups[4].length;
  const percent = (part: number, total: number) => total ? Math.round(part / total * 100) + " %" : "—";

  function download() {
    const csv = ["Fáza;Počet;Podiel", ...keys.map((k,i) =>
      [phases[k], groups[i].length, percent(groups[i].length, filtered.length)].join(";"))];
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob(["\ufeff" + csv.join("\r\n")], {type:"text/csv;charset=utf-8"}));
    link.download = "obchodne-fazy.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  return <section className="mx-auto max-w-screen-2xl p-4 md:p-8 space-y-5">
    <div className="flex flex-wrap gap-3 justify-between items-center">
      <h1 className="text-2xl font-semibold">{report ? "Obchodné reporty" : "Obchodný Kanban"}</h1>
      <div className="flex gap-3 flex-wrap items-center min-w-0">
        <input type="search" className="border rounded-lg p-2 max-w-full" value={search}
          placeholder="Firma, odvetvie alebo #ID" aria-label="Filtrovať kontakty"
          onChange={e => setSearch(e.target.value)}/>
        <button disabled={busy} className="text-blue-700" onClick={() => {setNotice(""); refresh(n=>n+1);}}>Obnoviť</button>
      </div>
    </div>
    <p role="status" className="text-sm break-words">{busy ? "Načítavam…" : error || notice ||
      (!filtered.length ? "Žiadne kontakty vo výbere." : report ? "Aktuálny stav vybraných kontaktov." :
        "Presuňte kartu myšou alebo vyberte fázu priamo na karte.")}</p>
    {!error && (rows.length > 0 || !busy) && (report ?
      <div className="mx-auto max-w-4xl space-y-5">
        <div className="grid gap-3 sm:grid-cols-3">
          {Object.entries({"Otvorené": filtered.length-closed, "Uzavreté":closed, "Úspešnosť uzavretých":percent(won,closed)})
            .map(([label,value]) => <div key={label} className="bg-white border rounded-xl p-5">
              <p className="text-sm text-slate-600">{label}</p><strong className="text-3xl">{value}</strong>
            </div>)}
        </div>
        <div className="bg-white rounded-xl border p-5 space-y-4">
          <h2 className="font-semibold">Rozdelenie podľa fázy · {filtered.length}</h2>
          {keys.map((k,i) => <div key={k}>
            <div className="flex justify-between text-sm mb-1"><span>{phases[k]}</span>
              <span>{groups[i].length} · {percent(groups[i].length, filtered.length)}</span></div>
            <div className="h-3 bg-slate-100 rounded-full overflow-hidden">
              <div className="h-full rounded-full" style={{width: 100*groups[i].length/(filtered.length||1)+"%",background:colors[i]}}/>
            </div>
          </div>)}
          <button disabled={busy} onClick={download} className="bg-slate-900 text-white px-4 py-2 rounded-lg">Stiahnuť CSV</button>
        </div>
      </div> :
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 items-stretch">
        {keys.map((k,i) => <section key={k} aria-label={phases[k]} style={{borderTopColor:colors[i]}}
          className="bg-slate-100 border-t-4 rounded-xl p-3 space-y-3 min-w-0"
          onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault(); if(drag) void move(drag,k); setDrag(undefined);}}>
          <h2 className="flex justify-between font-semibold">{phases[k]} <span>{groups[i].length}</span></h2>
          {groups[i].map(c=><article key={c.id} draggable={!busy} onDragStart={()=>setDrag(c)}
            onDragEnd={()=>setDrag(undefined)} className="bg-white rounded-lg shadow-sm p-3 cursor-grab break-words">
            <p className="text-xs text-slate-500">#{c.id} · {c.score == null ? "Bez skóre" : c.score+"/100"}</p>
            <h3 className="font-semibold my-2">{c.company_name}</h3>
            {c.sector && <p className="text-sm text-slate-600 mb-2">{c.sector}</p>}
            <select className="border rounded-lg p-2 w-full text-sm" disabled={busy} aria-label={"Fáza pre "+c.company_name}
              value={k} onChange={e=>void move(c,e.target.value as Phase)}>
              {keys.map(s=><option key={s} value={s}>{phases[s]}</option>)}
            </select>
          </article>)}
          {!groups[i].length && <p className="text-sm text-slate-500 py-3 text-center border border-dashed rounded-lg">Bez kontaktov</p>}
        </section>)}
      </div>)}
  </section>;
}
