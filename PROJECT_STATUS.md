# Stav projektu a audit

Hodnotenie vychádza z kontroly zdrojov backendu, webu, inštalácie, modelových skriptov a dokumentácie, testov API a lokálneho prehliadača. Stav platí pre lokálnu tímovú inštaláciu. Nejde o certifikáciu bezpečnosti ani pripravenosti na verejnú prevádzku.

| Funkcia | Stav | Dôkaz alebo hranica |
|---|---|---|
| Registrácia, prihlásenie, JWT, správca | Funkčné | Testy blokujú ďalšiu verejnú registráciu a správu účtov bežným členom. Staršie roly treba skontrolovať ručne. |
| Tímová databáza | Funkčné | SQLite, CRUD, cudzie kľúče, opakovateľné doplnenie stĺpcov a kontrola integrity kópie. Úplná obnova reálnej databázy neotestovaná. |
| Kontakty a export | Funkčné | CSV import a export, Chromium overil prvý účet, prehľad a XLSX. Limit CSV 5 MiB. |
| ORSR | Čiastočne overené | IČO 35763469 vrátilo Slovak Telekom, a.s. Jeden pokus vypršal. Kontroluje sa názov, ďalšie údaje nie sú zaručené. ORSR_MOCK=1 používa demo profil. |
| FinStat, RPO, živnostenský register | Nedokončené | Chýbajú konektory. |
| Embeddings | Funkčné lokálne | Náhradný hash a NumPy. Kvalita neurónového modelu a FAISS neotestovaná. |
| Gmail a Google Sheets / Docs | Simulované | Testy používajú sandbox. Reálne OAuth oprávnenia a doručenie neotestované. Jednorazový stav Gmail platí desať minút v jednom procese. |
| Sekvencie a A/B | Čiastočne funkčné | Ručný beh, ďalšie kroky podľa času, počty variantov. Testované správy sú simulované. Súbežné odosielanie a účinnosť kampaní neoverené. |
| Workflow | Čiastočne funkčné | Podmienky, skóre a spustenie krokov. Wait iba zapíše oneskorenie, nepozastaví ďalší krok. |
| DNS | Neoverené | Bez DNS nástroja je výsledok unchecked. Overuje sa iba predvolený DKIM selektor. |
| Prepis | Simulovaný | Test s náhradou CLI overuje výstup a čistenie súborov. Skutočné audio a Whisper neoverené. Limit 50 MiB. |
| Diagnostika | Funkčné | Autorizované API a obnovenie v Chromium. Ukazuje možnosti procesu, neskúša odosielanie ani dostupnosť externých účtov. |
| Nasadenie | Čiastočne overené | Testy, lint, zostavenie webu a konfigurácia Compose. PostgreSQL, Redis ako front úloh, celý inštalátor a macOS neotestované. |
| Tauri a plánovač | Nedokončené | Chýba Rust projekt a trvalé plánovanie. |

## Zostávajúce riziká

Chráň lokálne súbory a zálohy šifrovaním disku. Token prehliadača je v localStorage. Tím má spoločný prístup k údajom a integráciám. Chýba obmedzenie pokusov o prihlásenie, odvolanie jednotlivých JWT, úplný audit prístupov a verzované migrácie s návratom späť. Automatické testy nedokazujú spoľahlivosť externých služieb.
