import { contactId } from "../services/contact";
import { useEffect, useState } from "react";
import {
  abReportSequence,
  createSequence,
  enrollSequence,
  listSequences,
  runSequence,
  type Sequence,
  type SequenceStep,
} from "../services/api";

export default function SequencesPage({ token }: { token: string }) {
  const [seqs, setSeqs] = useState<Sequence[]>([]);
  const [name, setName] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [follow, setFollow] = useState("");
  const [delay, setDelay] = useState(24);
  const [abEnabled, setAbEnabled] = useState(false);
  const [varA, setVarA] = useState({ subject: "", body: "" });
  const [varB, setVarB] = useState({ subject: "", body: "" });
  const [enrollId, setEnrollId] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  async function load() {
    try {
      setSeqs(await listSequences(token));
    } catch {
      setSeqs([]);
    }
  }
  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    const next = follow.trim() ? [{ delay_hours: delay, subject: "Re: " + subject, body: follow }] : [];
    const steps: SequenceStep[] = [{ delay_hours: 0, subject, body }, ...next];
    const payload: any = { name, steps };
    if (abEnabled) {
      payload.ab_enabled = true;
      payload.variants = {
        A: [{ delay_hours: 0, subject: varA.subject, body: varA.body }, ...next.map(step=>({...step,subject:"Re: "+varA.subject}))],
        B: [{ delay_hours: 0, subject: varB.subject, body: varB.body }, ...next.map(step=>({...step,subject:"Re: "+varB.subject}))],
      };
    }
    try {
      await createSequence(
        payload.name,
        payload.steps,
        token,
        payload.ab_enabled,
        payload.variants
      );
      setName("");
      setSubject("");
      setBody("");
      setFollow("");
      setVarA({ subject: "", body: "" });
      setVarB({ subject: "", body: "" });
      setAbEnabled(false);
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  async function enroll(sid: number) {
    const ids: number[] = [];
    for (const raw of enrollId.split(",")) {
      const id = contactId(raw);
      if (!id) { setMsg("Zadajte platné ID kontaktov oddelené čiarkou."); return; }
      ids.push(id);
    }
    try {
      const r = await enrollSequence(sid, ids, token);
      setMsg("Zaradené kontakty · "+r.enrolled);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  async function run(sid: number) {
    if (!window.confirm("Spustiť splatné kroky? Pri živej schránke sa odošlú skutočné správy.")) return;
    try {
      const r = await runSequence(sid, token);
      setMsg("Spracované · "+r.processed+" · odoslané vrátane simulácie · "+r.sent+" · neisté · "+(r.uncertain??0));
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  async function abReport(sid: number) {
    try {
      const r = await abReportSequence(sid, token);
      setMsg("Variant A · "+r.A+" · variant B · "+r.B+" · spolu · "+r.total);
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Chyba");
    }
  }

  return (
    <main className="max-w-3xl mx-auto p-6 space-y-6">
      <form onSubmit={create} className="bg-white p-5 rounded-xl shadow space-y-3">
        <h2 className="font-semibold">Nová sekvencia</h2>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Názov"
          required
          className="w-full border rounded p-2 text-sm"
        />
        {!abEnabled && (
          <>
            <input
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Predmet (použi {contact_name})"
              className="w-full border rounded p-2 text-sm"
            />
            <textarea
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Text e-mailu ({company_name})"
              rows={3}
              className="w-full border rounded p-2 text-sm"
            />
          </>
        )}
        <p className="text-sm">Prvá správa je pripravená po zaradení. Premenné {"{contact_name}, {company_name}, {email}"} sa doplnia z kontaktu.</p>
        <textarea value={follow} onChange={e=>setFollow(e.target.value)} placeholder="Následná správa (voliteľná)"
          className="w-full border rounded p-2 text-sm" />
        <label className="block text-sm">Hodiny po prvej správe
        <input min={0} max={8760} required
          type="number"
          value={delay}
          onChange={(e) => setDelay(Number(e.target.value))}
          placeholder="Oneskorenie (hod)"
          className="w-48 border rounded p-2 text-sm"
        /></label>

        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input type="checkbox" checked={abEnabled} onChange={(e) => setAbEnabled(e.target.checked)} />
          Porovnať varianty A a B
        </label>

        {abEnabled && (
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <div className="text-xs font-medium">Variant A</div>
              <input
                value={varA.subject}
                onChange={(e) => setVarA({ ...varA, subject: e.target.value })}
                placeholder="Predmet A"
                className="w-full border rounded p-1 text-sm"
              />
              <textarea
                value={varA.body}
                onChange={(e) => setVarA({ ...varA, body: e.target.value })}
                placeholder="Telo A"
                rows={2}
                className="w-full border rounded p-1 text-sm"
              />
            </div>
            <div className="space-y-2">
              <div className="text-xs font-medium">Variant B</div>
              <input
                value={varB.subject}
                onChange={(e) => setVarB({ ...varB, subject: e.target.value })}
                placeholder="Predmet B"
                className="w-full border rounded p-1 text-sm"
              />
              <textarea
                value={varB.body}
                onChange={(e) => setVarB({ ...varB, body: e.target.value })}
                placeholder="Telo B"
                rows={2}
                className="w-full border rounded p-1 text-sm"
              />
            </div>
          </div>
        )}

        <button className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium">
          Vytvoriť
        </button>
      </form>

      {msg && <div className="text-sm bg-slate-100 p-2 rounded">{msg}</div>}

      <section className="bg-white rounded-xl shadow p-4 space-y-2">
        <h3 className="font-medium">Sekvencie</h3>
        {seqs.map((s) => (
          <div key={s.id} className="border-t pt-2 text-sm flex items-center justify-between gap-2 flex-wrap">
            <div>
              <b>{s.name}</b> · {s.steps.length} krokov
              {s.ab_enabled ? " · A/B" : ""}
            </div>
            <div className="flex flex-wrap gap-2 items-center">
              <input
                value={enrollId}
                onChange={(e) => setEnrollId(e.target.value)}
                placeholder="ID kontaktov oddelené čiarkou"
                className="border rounded p-1 text-xs w-52 max-w-full"
              />
              <button onClick={() => enroll(s.id)} className="text-blue-600 hover:underline text-xs">
                Zapísať
              </button>
              <button onClick={() => run(s.id)} className="text-emerald-600 hover:underline text-xs">
                Spustiť
              </button>
              {s.ab_enabled && (
                <button onClick={() => abReport(s.id)} className="text-slate-600 hover:underline text-xs">
                  Výsledky A/B
                </button>
              )}
            </div>
          </div>
        ))}
        {seqs.length === 0 && <div className="text-slate-400">Zatiaľ žiadne sekvencie.</div>}
      </section>
    </main>
  );
}
