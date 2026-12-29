import Diagnostics from "../components/Diagnostics";
import { useEffect, useState } from "react";
import { listLeads, overview, type Lead, type Overview } from "../services/api";

type Data = { stats: Overview; recent: Lead[] };

export default function DashboardPage({ token, openContacts }: { token: string; openContacts: () => void }) {
  const [data, setData] = useState<Data | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let active = true;
    Promise.all([overview(token), listLeads(token)])
      .then(([stats, leads]) => {
        if (active) setData({ stats, recent: leads.slice(0, 5) });
      })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [token, retry]);

  const stats = data?.stats;
  const avg = stats?.scored ? Math.round(stats.score_sum / stats.scored) : "—";
  const percent = stats?.total ? Math.round(stats.scored * 100 / stats.total) : 0;

  return (
    <div className="max-w-5xl mx-auto p-4 sm:p-8 space-y-5">
      <section className="rounded-2xl bg-gradient-to-br from-slate-900 to-teal-800 text-white p-6 sm:p-8 flex flex-wrap justify-between items-center gap-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Obchodný prehľad</h1>
          {stats && <p className="mt-2 text-sm text-teal-100">
            {!stats.total ? "Začnite pridaním prvého kontaktu." :
              stats.total === stats.scored ? "Všetky kontakty majú skóre." :
              `Na hodnotenie čaká ${stats.total - stats.scored} z ${stats.total} kontaktov.`}
          </p>}
          {stats && stats.total > 0 && <div className="mt-4 flex gap-3 items-center text-xs">
            <div className="flex-1 rounded-full bg-white/20 h-2 overflow-hidden">
              <div className="bg-teal-300 h-full" style={{ width: percent + "%" }} />
            </div>
            {percent} % hodnotených
          </div>}
        </div>
        <button onClick={openContacts} className="rounded-lg bg-teal-300 text-teal-950 font-semibold px-4 py-3 hover:bg-teal-200">
          Otvoriť kontakty →
        </button>
      </section>
      {failed ? <p role="alert">Prehľad sa nepodarilo načítať.{" "}
        <button className="underline" onClick={() => { setFailed(false); setRetry(retry + 1); }}>Skúsiť znova</button>
      </p> : !stats ? <p role="status">Načítavam prehľad…</p> : <>
        <dl className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {Object.entries({ Kontakty: stats.total, Hodnotené: stats.scored, "Priemerné skóre": avg, Obohatené: stats.enriched })
            .map(([label, value]) => <div key={label} className="bg-white rounded-xl shadow-sm border p-4">
              <dt className="text-sm text-slate-600">{label}</dt>
              <dd className="mt-2 text-2xl font-semibold tabular-nums">{value.toLocaleString("sk-SK")}</dd>
            </div>)}
        </dl>
        <section className="bg-white rounded-xl shadow-sm border p-5">
          <h2 className="font-semibold mb-3">Nedávno pridané kontakty</h2>
          <ul className="text-sm divide-y">
            {data?.recent.map(l => <li key={l.id} className="py-3 flex gap-3 items-center justify-between">
              <span className="break-all">{l.company_name}</span>
              <span className="shrink-0 rounded-md bg-slate-100 px-2 py-1 text-slate-600">
                {l.score == null ? "Bez skóre" : l.score + " / 100"}
              </span>
            </li>)}
          </ul>
          {!stats.total && <p className="text-sm text-slate-500">Zatiaľ nemáte žiadne kontakty.</p>}
        </section>
      </>}
      <Diagnostics token={token} />
    </div>
  );
}
