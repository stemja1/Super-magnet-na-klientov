# Overenie funkčnosti verzie 0.4.0

Testovaná revízia `3ded193`. Lokálne API bežalo cez Uvicorn s prázdnou databázou SQLite. Frontend bežal cez Vite s adresou API v `VITE_API_BASE`. Test nepoužíval produkčné účty ani skutočných príjemcov.

## Čo prešlo

- V priečinku backend prešlo 42 testov pytest. V priečinku frontend prešli `npm run lint` a `npm run build`.
- Všetkých 25 HTTP volaní v príkladoch README pre sprinty 0 až 3 vrátilo 2xx. Použil som lokálny port 18000 a namiesto chýbajúceho leads.csv súbor `examples/sample_leads.csv`. Príklady predpokladajú prvý lead s ID 1.
- Registrácia a prihlásenie vydali použiteľný JWT. Po vytvorení jedného leadu import pridal tri bez chýb. Export CSV obsahoval štyri záznamy. Vyhľadávanie vrátilo vložený dokument n1.
- V prehliadači Chromium som sa prihlásil, otvoril zoznam leadov a stiahol XLSX. Hárok Leads mal rozsah A1 až F5 a obsahoval Gamma Finance.
- Sekvencia spracovala jeden zápis. A/B report započítal jeden lead do jednej z dvoch skupín. Workflow vykonal hodnotenie a simulované odoslanie. Dlhodobé plánovanie a účinnosť variantov sa netestovali.
- Všetkých 33 kombinácií metódy a cesty zo súboru api_spec.yaml je v živom OpenAPI. Statická špecifikácia vynecháva GET /, GET /api/sequences/{sid}/ab-report a POST /api/workflows/{wid}/execute. Porovnanie ciest neoveruje zhodu dátových schém.

## Hranice výsledkov

| Oblasť | Pozorovanie |
| --- | --- |
| AI | Model nebol načítaný. Prompt a analýza hovoru použili mock. Skóre 75 pochádza z náhradnej logiky. |
| E-mail a Google | Gmail, Sheets a Docs vrátili sandbox. Počítadlo sent nepotvrdzuje doručenie. |
| DNS | Pre firma.sk API vrátilo unchecked. Nulové skóre nepotvrdzuje chýbajúce SPF, DKIM ani DMARC. |
| ORSR | Príznak enriched nepotvrdzuje pôvod údajov. Konektor pri výpadku vracia náhradný profil. |
| Zvuk | Test nahral simulované dáta. Prepis skutočnej nahrávky cez whisper.cpp nebol overený. |
| Nasadenie | Predchádzajúci test backendu cez Compose s dočasným certifikátom proxy vrátil HTTP 200 na /health. Celý stack, inštalátor a GPU neboli overené. Desktop Tauri čaká na src-tauri podľa deployment.md. |

### Spoločný test MiniLM a Whisperu na Windows

Pri lokálnom teste 30. 12. 2026 po načítaní MiniLM proces whisper-cli skončil kódom 3221226505 a API vrátilo 503. Samostatný prepis prešiel. V prostredí s voliteľnými závislosťami a nastavenými cestami SMK_TEST_MINILM, SMK_TEST_WHISPER, SMK_TEST_AUDIO a SMK_TEST_MODEL prešli oba testy pri tomto nastavení v samostatnej relácii PowerShellu.

```powershell
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '1'
python -m pytest backend/tests/test_local_models.py -q
```

Skúška používa jfk.wav a ggml-tiny.bin. Príčina pádu zostáva nepotvrdená. Produkčné nastavenie sa nemenilo.
