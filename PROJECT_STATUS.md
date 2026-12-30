# Stav projektu a audit

[Kontrola pôvodu](docs/license-audit-rc1.md) porovnáva 66 natívnych súborov vrátane 12 súborov vlastnej zostavy llama.cpp s Vulkan SDK 1.4.370.0. Pri vydaní priložte MPL-sources.zip a uchovajte záznam llama-build.

[1.0.0-rc.1](docs/release-1.0.0-rc.1.md) prešiel lokálnou inštaláciou a obnovou databázy. [Merania llama.cpp](docs/llama-sdk.md). Nový balík vyžaduje samostatný VC++ v14 x64 a používa NumPy bez OpenBLAS a libquadmath. Verejné šírenie EXE je pozastavené pre [otvorené licenčné otázky](docs/license-audit-rc1.md).

Aktuálny stav má prednosť pred historickými záznamami nižšie. [Kandidát 1.0.0](docs/release-1.0.0.md) prešiel lokálnym testom inštalácie a migrácie servera. Prešiel aj [offline test aktualizácie 0.10.0 → 1.0.0 a čistej inštalácie vo Windows 11 Enterprise v Sandboxe](docs/windows-acceptance.md). [Testovací podpis](docs/windows-signing-test.json) prešiel skúškami v Sandboxe. [Podklady pre SignPath Foundation](docs/oss-signing.md) sú pripravené na doplnenie správcom. Žiadosť nebola odoslaná. Zostáva dôveryhodný podpis vydavateľa s časovou pečiatkou, overenie na čistom Windows Home alebo Pro mimo Sandboxu a živé integrácie.

## Čo sa dá používať v RC.1

- Lokálne CRM podporuje kontakty, obchodné fázy, filtre, CSV, XLSX a reporty. [Firmy](docs/firmy.md) majú dopyty podľa IČO v RÚZ, ORSR a RPO. Živnostenský register vyžaduje ručné overenie a FinStat oprávnený export.
- [Qwen3 8B](docs/llama-sdk.md) bežal na CPU aj RX 7700 XT. Pri nedostatku VRAM môže načítanie zlyhať. MiniLM a Whisper prešli voliteľnými testami s obmedzením vlákien. Chýba skúška na reálnom slovenskom obchodnom hovore.
- [Plánovač](docs/planovac.md) ukladá úlohy do SQLite, vyžaduje spustený worker. [Komunikácia](docs/komunikacia.md) má pripravené konektory. Živé doručenie, synchronizácia a zápisy do Google dokumentov zostávajú neoverené.
- Tauri spúšťa lokálny server. Kontrola dostupnosti vydania sama neinštaluje aktualizáciu. [Podpis](docs/oss-signing.md) zatiaľ chýba.

## Historický audit pred ďalšími sprintmi

Nasledujúca tabuľka zachytáva pôvodný stav. Pre RC.1 použite prehľad vyššie.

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
| Tauri a plánovač | Nedokončené | Automatický štart workera nie je zapnutý. |

## Sprint 5B · porovnanie Qwen3

Jedno meranie na model, procesor s limitom dvoch jadier, dve vlákna, kontext 4096 a llama-cpp-python 0.3.38. Generovanie bez cache s teplotou 0. Meranie začína po načítaní modelu. Rýchlosť zahŕňa spracovanie vstupného textu. Tieto čísla nepredpovedajú výkon počítača s RX 7700 XT.

| Skúška | [0.6B Q8](docs/qwen-06b-cpu.json) | [8B Q4_K_M](docs/qwen-8b-cpu.json) |
|---|---|---|
| Návrh e-mailu | 12,22 s, 6,71 tokenu/s | 30,84 s, 2,17 tokenu/s |
| Zhrnutie | 5,66 s, 3,89 tokenu/s | 28,34 s, 1,02 tokenu/s |
| Odmietnutie, pôvodné → upravené skóre | 100 → 20 | 0 → 0 |
| Bez poznámok | 100 → 50 | 20 → 40 |
| Žiadosť o cenovú ponuku | 100 → 90 | 70 → 70 |

Väčší model napísal zrozumiteľný e-mail s predmetom a navrhnutým dňom telefonátu. V zhrnutí zachoval produkt aj čas zaslania ponuky, ale použil chybný tvar „pošlaná“. Menší model vynechal predmet aj prisľúbenú ponuku v zhrnutí. Texty treba pred použitím skontrolovať.

Skóre obmedzujú pravidlá pre vybrané slovenské formulácie. Tri príklady overujú správanie pravidiel, nie štatistickú presnosť ani pravdepodobnosť predaja. Pôvodný aj upravený výsledok vracia API, do databázy sa ukladá upravená hodnota. Staršie záznamy sa automaticky neprepočítajú.

**Neoverené na fyzickom hardvéri** — zostavenie Vulkanu, prenos vrstiev a meranie VRAM na RX 7700 XT. Dostupná je [lokálna skúška](docs/radeon.md). Stav podpory GPU v diagnostike sám o sebe nepotvrdzuje akceleráciu.

## Sprint 5 · historická skúška verzie 0.6.0 na CPU

- **Funkčné** — llama-cpp-python 0.3.38 načítal Qwen3 0.6B Q8. Odpoveď Bratislava trvala 1,66 s. Druhá požiadavka použila cache. Model prečítal kód ZELENA47 z vloženého dokumentu za 2,33 s. Ide o jednotlivé merania po načítaní modelu. Postup opakuje backend/verify_model.py.
- **Čiastočne funkčné** — skóre malo platný formát, ale žiadosť o ponuku dostala 100 bodov aj napriek pokynu 70 až 90. Model pri zhrnutí vynechal sľúbenú ponuku. Návrh e-mailu v Chromium obsahoval chybnú slovenčinu. Výstupy vyžadujú kontrolu človekom. Nepoužívaj ich na automatické rozhodovanie.
- **Simulované** — bez načítaného modelu je prompt a zhrnutie ukážkou. Hodnotenie počíta pravidlá podľa vyplnených polí. Diagnostika uvádza aktívny režim. Staršie skóre v databáze nemá uložený pôvod.
- **Neotestované** — Qwen3 8B, Gemma, Vulkan a konkrétna RX 7700 XT. Voľby profil firmy a odpoveď klienta používajú ručne zadané podklady. Automatické načítanie pošty a overenie obchodnej presnosti sú nedokončené.

## Zostávajúce riziká

Chráň lokálne súbory a zálohy šifrovaním disku. Token prehliadača je v localStorage. Tím má spoločný prístup k údajom a integráciám. Chýba obmedzenie pokusov o prihlásenie, odvolanie jednotlivých JWT, úplný audit prístupov a verzované migrácie s návratom späť. Automatické testy nedokazujú spoľahlivosť externých služieb.

## Sprint 6 – prvé funkcie API

Prihlásený používateľ môže overiť osemmiestne IČO cez GET /api/leads/ruz/{ico} alebo GET /api/leads/rpo/{ico}. Dopyt odošle IČO do príslušného registra. Výsledok obsahuje odkaz na zdroj a nemení databázu. Stav 404 znamená prázdny výsledok, 409 viac záznamov, 429 dočasný limit, 502 neplatnú alebo nedostupnú odpoveď. Živé kontroly s IČO 31333532 vrátili ESET. RPO vrátil aj 429 a 503, jeho dostupnosť kolíše. Automatické testy simulujú HTTP odpovede.

GET /api/leads podporuje aj filtre ico, company_size a source. POST /api/leads/import?merge_ico=true vyžaduje názov a osemmiestne IČO v každom riadku CSV (UTF-8, čiarka). Pri jednom existujúcom kontakte doplní iba prázdne sector a company_size. Iné polia vrátane nového kontaktu ignoruje. Pri viacerých zhodách vráti chybu riadka. Režim nepoužíva ORSR a hlási created, updated, skipped a errors. Importy spúšťaj postupne. Súbežné zápisy nechráni unikátny index, keďže firma môže mať viac kontaktov. Pôvodný režim bez merge_ico zostáva dostupný.

Zostáva história zmien, práca s viacerými kontaktmi, ŽR, licencované dáta FinStat, rozsiahle synchronizácie a používateľské rozhranie.

## Sprint 6 – katalóg firiem

[Postup a obmedzenia](docs/firmy.md). Overených 86 backend testov, ESLint, build, Edge a lokálne skórovanie. ŽR vyžaduje ručné overenie a FinStat oprávnený CSV export. Verejné kontakty sa zadávajú alebo importujú.

## Sprint 7 – prvá časť

[Pravidlá kontaktovania](docs/komunikacia.md) platia pre priame správy, sekvencie a workflow. 95 testov prešlo, ESLint a build prešli. Edge overil odhlásenie a históriu. Odosielanie sa testovalo iba simuláciou. Zostáva SMTP/IMAP, synchronizácia odpovedí, kampane, plánovanie a živé overenie Gmailu a DNS.

## Sprint 7 – pošta a kampane

103 testov, ESLint, build, Edge a Chromium prešli. Verejné DNS overené. Gmail, SMTP a IMAP bez živej schránky, testované simuláciou. Párovanie odpovedí podľa adresy, nie presného vlákna. [Podrobnosti](docs/komunikacia.md)

## Sprint 8 – plánovač

[Lokálne spustenie a obmedzenia](docs/planovac.md). Po doplnení automatizácie prešlo 123 backendových testov. Pri predchádzajúcej kontrole prešli ESLint, build, Edge a 16 stavov Chromium bez chýb. Worker nie je nainštalovaný ako služba. Test so 102 simulovanými stranami prešiel. Synchronizácia stále číta celú schránku. Žiadne živé odosielanie neprebehlo.

## Sprint 9 – prvá časť rozhrania

GET /api/leads/overview vyžaduje prihlásenie a počíta kontakty nezávisle od stránkovania. Prešlo 124 testov, ESLint a produkčný build. V Edge sa overili navigácia, téma po obnovení, opakovanie po chybe a odhlásenie. Chromium skontrolovalo 12 stavov pri šírkach 320, 390, 820 a 1280 px.

## Sprint 9 – obchodné rozhranie

[Kanban, reporty a editor](docs/rozhranie.md) sú implementované. Prešlo 125 backendových testov, ESLint, build a lokálny scenár Edge. Chromium skontrolovalo 12 stavov v štyroch veľkostiach. Živá pošta ani reálny prepis neboli súčasťou skúšky.

## Sprint 10 – úvodná diagnostika

Lokálny nástroj backend/desktop_check.py overený na Windows 11 Pro s Ryzen 5 5600, RX 7700 XT a Qwen3 8B Q4_K_M. Overený text aj JSON. Profily bez Vulkanu sú pokryté simulovanými testami.

## Desktop 0.10.0 pre Windows

Tauri a NSIS x64 sa zostavili lokálne. Overená registrácia v okne WebView2, načítanie hardvéru, uloženie profilu, záloha, obnova, reštart a lokálna odpoveď Qwen3 8B v zabalenom serveri. Prešlo 136 testov Pythonu a test adresy v Ruste. Vydania sa kontrolujú voliteľne, prechod na novú verziu je manuálny. Balík nemá podpis vydavateľa. Pozrite [návod](docs/desktop.md).

## Sprint 11 – prvý integračný test

[Akceptačný test inštalátora](docs/desktop.md) overil lokálnu inštaláciu, súbory, obnovu a odinštalovanie. Produkčné vydanie 1.0.0 ešte nie je pripravené.
