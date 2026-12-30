# Super magnet na klientov

[Kandidát 1.0.0-rc.1](docs/release-1.0.0-rc.1.md) · [Audit licencií](docs/license-audit-rc1.md) · [Príručka k verzii 1.0.0 a výsledky overenia](docs/release-1.0.0.md) · [Inštalácia pre Windows](docs/desktop.md)

Lokálne CRM pre slovenské B2B tímy. FastAPI a SQLite ukladajú údaje na počítači používateľa. React poskytuje webové rozhranie. AI beží lokálne. ORSR odosiela IČO na verejný register, DNS kontrola používa doménu a pripojené služby Google môžu preniesť obsah mimo počítača.

[Stav funkcií](PROJECT_STATUS.md) · [Plán](ROADMAP.md) · [Zmeny](CHANGELOG.md) · [Licencia MIT](LICENSE) · [Code signing policy](docs/code-signing-policy.md)

## Spustenie

Použi Python 3.11 alebo 3.12 a Node 22.12+. Na Linuxe alebo WSL môžeš spustiť `bash install.sh`. Ručný postup z koreňa repozitára v prvom termináli je

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

V druhom termináli spusti

```bash
cd frontend
npm ci
npm run dev
```

Otvor [aplikáciu](http://localhost:1420) a zvoľ **Prvý účet**. Prvý účet sa stane správcom. Ďalšie účty vytvára správca cez POST /api/auth/register s Bearer tokenom. Tím zdieľa kontakty, dáta a integrácie. Pre existujúce databázy skontroluj roly pred sprístupnením. Ak v starej databáze nie je správca, vlastník musí po zálohe prideliť rolu admin vybranému účtu v tabuľke users.

Alternatívou pre backend je `docker compose -f infrastructure/docker-compose.yml up --build`. Používa SQLite v backend/app.db. Nespúšťaj oba backendy súčasne. Voliteľný profil postgres vyžaduje POSTGRES_PASSWORD a sám neprepína databázu aplikácie. Docker obraz obsahuje základné závislosti bez llama.cpp.

## Konfigurácia a obnova

- Vzorom pre backend/.env je infrastructure/dev.env.example. Premenné procesu majú prednosť. VITE_API_BASE patrí do frontend/.env. Pre prácu bez požiadaviek na register nastav ORSR_MOCK=1.
- Odstráň starý vzorový JWT_SECRET. Bez neho sa v pracovnom adresári backendu vytvorí .jwt.key. Vlastný náhodný kľúč musí mať aspoň 32 bajtov. Zmena kľúča odhlási používateľov. CORS_ORIGINS povoľuje iba explicitné adresy.
- OAuth tokeny sa pri načítaní prešifrujú do formátu Fernet. Súbor .enc_key uchovaj oddelene od zálohy. Pri jeho strate bude treba opakovať autorizáciu. SQLite a exporty vyžadujú ochranu disku. Backend prevádzkuj lokálne s jedným procesom.
- Pred aktualizáciou spusti z backendu `python -m app.db.backup /bezpecna/cesta/kopia.db` s novým názvom v existujúcom adresári. Pri obnove zastav backend, odlož pôvodnú databázu aj súbory WAL a SHM a skopíruj overenú zálohu na miesto app.db. Záloha nezahŕňa modely, vektory ani kľúče.
- Diagnostika na prehľade a GET /api/diagnostics kontrolujú lokálny stav po prihlásení. Stav nastavené neznamená úspešné vzdialené volanie. Aktuálnu schému poskytuje [OpenAPI](http://localhost:8000/docs).

## Lokálna AI

**Sprint 5B** — [Návod pre RX 7700 XT a Vulkan](docs/radeon.md). Pre samotný model spusti `python models/download_qwen8.py`. Stiahne sa približne 5,03 GB. Po inštalácii CPU runtime môžeš vykonať `python backend/benchmark_ai.py --device cpu --model models/gguf/Qwen3-8B-Q4_K_M.gguf`.

Z koreňa projektu s aktívnym virtuálnym prostredím backendu spusti nasledujúce príkazy. Sťahujú CPU runtime a [Qwen3 0.6B Q8](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) s kontrolou SHA-256. Model má približne 639 MB a slúži na technickú skúšku. Na disku zostane v models/gguf a do Gitu sa nepridá.

```bash
python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.38
python models/download_test_model.py
(cd backend && LLM_GPU_LAYERS=0 python verify_model.py)
```

Po reštarte backendu skontroluj GET /api/llm/status. Bez dostupného modelu bude odpoveď simulovaná. LLM_DISABLED=1 vypne načítanie. Pre iný GGUF nastav LLM_MODEL_PATH na jeho presnú cestu. Ak zadáš adresár, prednosť má Qwen3-8B-Q4_K_M.gguf a potom prvý GGUF podľa názvu. Prepínač preferencie vo webovom rozhraní nenačítava inú váhu. CPU balík neposkytuje Vulkan.

Pri zapnutom RAG sa k otázke pridajú najviac tri úryvky z dokumentov uložených cez /api/embeddings/upsert. Texty sú uložené v backend/embeddings_store.npz. Starý pickle sa z bezpečnostných dôvodov nenačítava. Uchovaj ho oddelene a znova vlož dokumenty z pôvodného zdroja. Pri zmene embeddingového modelu použi nový EMBEDDINGS_PATH a nanovo vytvor index. Voliteľný model EMBEDDING_MODEL sa číta len z lokálneho disku alebo cache.

## Testovanie

```bash
(cd backend && .venv/bin/python -m pytest)
(cd frontend && npm run lint && npm run build)
docker compose -f infrastructure/docker-compose.yml config -q
```

GitHub Actions vykonáva testy aj zostavenie pri push a pull requestoch. Testy používajú oddelenú SQLite databázu. Modely a reálne účty sa pre CI nevyžadujú.

## Príklady API

Spúšťaj v izolovanej testovacej inštancii bez Google poverení. Príklady predpokladajú prázdnu databázu, simulované odosielanie a pracovný adresár v koreni repozitára. Použi vlastné heslo.

**Zdravotný stav**
```bash
curl http://localhost:8000/health
```

### Sprint 1 — Auth, Leads, Embeddings

**Registrácia + login (JWT)**
```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password123","role":"admin"}'

TOK=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"password123"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
```

**Spustenie promptu (mock režim)**
```bash
curl -X POST http://localhost:8000/api/llm/prompt -H "Authorization: Bearer $TOK" \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Ohodnoť lead: IT firma, 50 zamestnancov, rast tržieb.",
    "model_hint": "7b",
    "top_k": 40,
    "max_tokens": 256,
    "temperature": 0.7,
    "use_rag": false
  }'
```

**Stav LLM Orchestratora**
```bash
curl http://localhost:8000/api/llm/status
```

**Vytvorenie leadu (ORSR enrichment, ak je IČO)**
```bash
curl -X POST http://localhost:8000/api/leads \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"company_name":"Acme s.r.o.","ico":"12345678","email":"a@acme.sk","sector":"IT"}'
```

**LLM lead scoring (0–100)**
```bash
curl -X POST http://localhost:8000/api/leads/1/score -H "Authorization: Bearer $TOK"
```

**CSV import**
```bash
curl -X POST http://localhost:8000/api/leads/import \
  -H "Authorization: Bearer $TOK" \
  -F "file=@examples/sample_leads.csv;type=text/csv"
```

**Embeddings: upsert + search**
```bash
curl -X POST http://localhost:8000/api/embeddings/upsert \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"doc_id":"n1","text":"Lead scoring pre IT firmu na Slovensku"}'

curl "http://localhost:8000/api/embeddings/search?q=IT%20firma&top_k=3" \
  -H "Authorization: Bearer $TOK"
```

> 🔒 Endpointy `/api/leads` a `/api/embeddings` vyžadujú JWT (`Authorization: Bearer <token>`).

### Sprint 2 — Email, sekvencie, export

**Windows** · [Pripojenie Gmailu, Google Sheets a Docs v aplikácii](docs/desktop.md#účty-google) ponúka sprievodcu importom JSON klienta Desktop app bez reštartu. Nasledujúce nastavenia sú pre webový backend.

**Stav Gmail/OAuth (sandbox ak nie sú poverenia)**
```bash
curl http://localhost:8000/api/email/status
# {"configured": false, "mode": "sandbox"}
```

**Odoslanie emailu (sandbox vráti simulované message_id)**
```bash
curl -X POST http://localhost:8000/api/email/send \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"to":"klient@firma.sk","subject":" Ponuka","body":"Dobrý deň ..."}'
```

**Sekvencia: vytvorenie → zapísanie leadu → spustenie**
```bash
SID=$(curl -s -X POST http://localhost:8000/api/sequences \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"name":"Onboarding","steps":[{"delay_hours":24,"subject":"Ahoj {contact_name}","body":"Vitaj {company_name}"}]}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

curl -X POST http://localhost:8000/api/sequences/$SID/enroll \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"lead_ids":[1]}'

curl -X POST http://localhost:8000/api/sequences/$SID/run -H "Authorization: Bearer $TOK"
```

**Export CSV, Google Sheets a Docs**

[Pripojenie Google pre správcu](docs/windows-acceptance.md#pripojenie-google-sheets-a-docs) používa samostatný backend s pevnou adresou. V režime live nasledujúce POST požiadavky zapíšu skúšobné údaje do účtu Google. Spustite ich až po súhlase so zápisom.
```bash
curl http://localhost:8000/api/export/leads.csv -H "Authorization: Bearer $TOK"
curl -X POST http://localhost:8000/api/export/google-sheets \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"spreadsheet_id":"VASE_ID","rows":[["TEST"]]}'
curl -X POST http://localhost:8000/api/export/google-docs \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"title":"Skúška","content":"TEST"}'
```

> 💡 **XLSX export** prebieha priamo vo frontere cez **SheetJS** (tlačidlo
> „Export XLSX“ na stránke Leads) — žiadny round-trip na server. Google
> integrácie vyžadujú OAuth poverenia (env `GMAIL_CLIENT_ID/SECRET`,
> `GOOGLE_CLIENT_ID/SECRET`); bez nich bežia v sandbox režime.

> CSV vyžaduje prihlásenie. Google export a začatie autorizácie vyžadujú správcu. Návrat z Googlu používa jednorazový stav a cookie.

### Sprint 3 — Workflows, A/B testy, deliverability, transkripcia

**Workflow: vytvorenie a spustenie pre lead**
```bash
WF=$(curl -s -X POST http://localhost:8000/api/workflows \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"name":"Qualify","definition":{"steps":[{"type":"score"},{"type":"send_email","subject":"Ahoj {contact_name}","body":"Vitaj {company_name}"}]}}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

curl -X POST http://localhost:8000/api/workflows/execute \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d "{\"workflow_id\":$WF,\"lead_id\":1}"
```

**A/B sekvencia + report**
```bash
SID=$(curl -s -X POST http://localhost:8000/api/sequences \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"name":"AB","ab_enabled":true,"variants":{"A":[{"delay_hours":1,"subject":"A","body":"Variant A"}],"B":[{"delay_hours":1,"subject":"B","body":"Variant B"}]}}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -X POST http://localhost:8000/api/sequences/$SID/enroll -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" -d '{"lead_ids":[1]}'
curl http://localhost:8000/api/sequences/$SID/ab-report -H "Authorization: Bearer $TOK"
```

**Deliverability checker (SPF/DKIM/DMARC)**
```bash
curl -X POST http://localhost:8000/api/email/deliverability \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"domain":"firma.sk"}'
```

**Transkripcia + call insights**
```bash
curl -X POST http://localhost:8000/api/transcription/insights \
  -H "Content-Type: application/json" -H "Authorization: Bearer $TOK" \
  -d '{"transcript":"Zákazník má záujem o produkt a čaká na cenovú ponuku."}'
```

## Firmy

[Import firiem, filtre, registre a história zmien](docs/firmy.md) sú dostupné v časti Leads.

## E-mailové preferencie

[Odhlásenia, odmietnutia a evidencia právneho základu](docs/komunikacia.md) sú na karte Pošta.

## Kampane a automatizácia

Pozrite [poštové schránky](docs/komunikacia.md) a [lokálny plánovač](docs/planovac.md). Worker má odosielanie predvolene vypnuté.

## Sprint 9 – prvá časť rozhrania

Po prihlásení otvorte Prehľad. Ukazuje všetky kontakty, podiel hodnotených kontaktov a päť najnovších záznamov. Priemer zahŕňa nulové skóre a vynecháva chýbajúce hodnotenia. Tlačidlo Tmavý režim alebo Svetlý režim uloží voľbu v tomto prehliadači.

## Sprint 9 – obchodné rozhranie

[Kanban, reporty a vizuálny editor postupov](docs/rozhranie.md)

## Sprint 10 – kontrola pred nastavením desktopu

V koreňovom priečinku spustite vo Windows nasledujúci príkaz. Stačí Python 3.12.

~~~powershell
py -3.12 -X utf8 backend/desktop_check.py
~~~

Voľba --json pripraví výstup pre budúceho sprievodcu. Kontrola používa lokálne CIM a systémový vulkaninfo.exe. Pre jediný adaptér AMD Radeon RX 7700 XT zistený cez Vulkan a aspoň 15 000 MiB viditeľnej RAM navrhne úplný presun vrstiev. Pri inom výsledku navrhne CPU. Nastavenia nemení. Pri oboch režimoch navrhne kontext 4096 a najviac šesť fyzických jadier.

Z adresára models/gguf zobrazí názvy, veľkosti a výsledok kontroly prvých štyroch bajtov. Neoveruje celý obsah ani voľnú VRAM. Pred spustením väčšieho modelu skontrolujte dostupnú pamäť a použite [benchmark](docs/radeon.md). Výstup môže obsahovať vlastné názvy súborov. Zostáva lokálny.

## Desktop 1.0.0-rc.1 pre Windows

[Návod pre Windows a zostavenie inštalátora](docs/desktop.md). Desktop používa oddelené úložisko a vlastný lokálny server. Modely nie sú súčasťou balíka.
