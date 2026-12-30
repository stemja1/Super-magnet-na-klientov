# Zmeny

## 1.0.0-rc.1 · interný kandidát

- Pred výberom vstupu pre SignPath kontrolujeme SHA-256 archívu aj otestovaného EXE a odmietame ďalšie položky ZIP.
- Pribudla [diagnostika frontu CI a kontrola vstupu pre SignPath](docs/oss-signing.md). Príprava inštalátora kontroluje aj zhodu s návrhom pravidla pre podpis.

- CI pripraví po úspešných testoch na main samostatný nepodpísaný NSIS inštalátor. Overuje produkt, verziu, stav podpisu a SHA-256.

- Desktop zostavuje llama.cpp zo zdrojov s Vulkan SDK 1.4.370.0. Kontroluje revízie, hlavičky, kompilátor shaderov a DLL pre CPU aj Vulkan.

- Zostavenie kontroluje pôvod natívnych knižníc a balí zdroje MPL 2.0. Licenčné oznámenia zahŕňajú doplnok Tauri pre NSIS a ďalšie knižnice llama.cpp.

- Windows vyžaduje samostatný VC++ v14 x64. Vlastné NumPy používa interný LAPACK. Inštalátor už nepribaľuje 48 DLL Microsoftu ani OpenBLAS s libquadmath.


- Inštalátor obsahuje licenčné texty. Zostavenie kontroluje metadáta a testy porovnávajú inventár so zámkami npm a Cargo.
- Kontrola aktualizácií rozlišuje kandidáta a stabilnú verziu 1.0.0.

## 1.0.0 · predchádzajúce skúšobné zostavenia

- Windows podporuje kontrolu a podpis z osobného úložiska používateľa alebo počítača a overenie podpísaného súboru bez súkromného kľúča. CI testuje dočasný podpis aj odmietnutie zmeneného súboru.

- Inštalátor Windows pri aktualizácii z 0.10.0 odstraňuje zastarané metadáta knižnice cryptography. V Sandboxe prešla aktualizácia, čistá inštalácia aj odinštalovanie.

- Sprievodca Google OAuth importuje JSON klienta Desktop app bez reštartu a pri chybnom súbore zachová pôvodné nastavenie.
- Správca môže priamo v desktopovej aplikácii pripojiť Gmail a samostatne Sheets s Docs cez systémový prehliadač. Návrat chráni PKCE a jednorazový stav.

- OAuth pre Google Sheets a Docs na samostatnom backende, chránený návrat a obnova tokenov. Živý export kontaktov vyžaduje správcu a explicitný výber údajov.

- Samostatný test inštalácie na druhej inštancii Windows a príprava podpisu kópie inštalátora.
- Migrácia na Tauri 2.13.1 odstránila sedem upozornení RustSec. Pribudlo lokálne meranie slovenského prepisu.
- Zlyhanie nastaveného Whisperu vráti chybu bez simulovaného textu. Pribudli voliteľné integračné testy prepisu a slovenského vyhľadávania.
- Jednotná verzia rozhraní a balíka, aktualizované závislosti a test prechodu z 0.10.0.
- Export CSV s obmedzenou pamäťou uvoľní databázu pred prenosom.
- [Overenie a obmedzenia](docs/release-1.0.0.md).

## Nevydané

- Windows x64 môže použiť hotový Vulkan balík. Benchmark kontroluje skutočný počet vrstiev a meria prvý token aj pamäť.
- Pribudli dopyty RÚZ a RPO, filtre firiem a voliteľné dopĺňanie údajov pri CSV importe podľa IČO.

## 0.6.1 · Sprint 5B

- Voliteľný Qwen3 8B Q4_K_M s kontrolou integrity a obnovou sťahovania. Automatický výber uprednostní tento model.
- Samostatná inštalácia Vulkanu pre RX 7700 XT a meranie času, výkonu a VRAM.
- Pravidlá pre odmietnutie, žiadosť o ponuku a chýbajúcu aktivitu. API pri hodnotení vracia pôvodné aj upravené skóre.

## 0.6.0 · Sprint 5, lokálny procesor

- Overiteľné stiahnutie testovacieho GGUF, automatické vyhľadanie modelu a chatové šablóny. Serializované generovanie s obmedzenou cache.
- Vkladanie dokumentov aktualizuje rovnaké ID. RAG používa uložené texty. Zmena formátu indexu na NPZ vyžaduje opätovné vloženie starších dokumentov.
- Rozlíšenie heuristiky a modelu pri hodnotení, šablóny pre obchodné úlohy a samostatná skúška miestnej AI.

## 0.5.0 · Sprint 4

- Prvý účet je správca. Ďalšie registrácie a začatie Gmail OAuth vyžadujú správcu. Prompt vyžaduje JWT. Predchádzajúce účty zostávajú v databáze.
- Náhodný podpisový kľúč, silnejšie odvodenie hesiel pre nové účty, šifrovanie OAuth tokenov, jednorazový stav OAuth, explicitné CORS a lokálne porty.
- SQLite kontroluje cudzie kľúče. Pribudla záloha, limity CSV a zvuku, oprava duplicitných zápisov do sekvencií, výstupu Whisper a vyhľadávania v ORSR.
- Diagnostika na prehľade, oprava prihlásenia po registrácii, nová knižnica pre XLSX, aktualizované závislosti a GitHub Actions.

## 0.4.0

Workflow, A/B varianty, DNS a transkripcia. [Staršie overenie](docs/verification.md) opisuje stav pred Sprintom 4.

## Sprint 6 – katalóg

- Jedinečné IČO, história polí, hromadná aktualizácia, lokálne skórovanie a prepojenie s kontaktmi.
- Overenie identity vo výpise ORSR a oprava mobilnej navigácie.

## Sprint 7 – evidencia rozhodnutí

- Odhlásenie a odmietnutie zastavujú správy na adresu. Správca môže evidovať právny základ a čítať históriu. Pri chýbajúcom základe sekvencia počká na opätovné zaradenie.

## Sprint 7 – pošta a kampane

Pribudli SMTP s TLS, čítanie odpovedí z IMAP a Gmailu, následné správy, kontrola DNS podľa selektora a zastavenie sekvencie po odpovedi. [Podrobnosti](docs/komunikacia.md)

## Sprint 8 – prvá časť

- Trvalé plánovanie workflow, čakanie a zrušenie úloh, kontrola správ pred spracovaním a lokálne návrhy k odpovediam.


## Sprint 8 – automatizácia

- Worker kontroluje aj schránky nad 100 strán pred vykonaním úloh.
- Rezervácia kroku podľa adresy bráni dvojitému odoslaniu kampane.
- Presné odhlásenia a odmietnutia vrátane starších odpovedí sa zapisujú do pravidiel kontaktovania. Postup aktualizácie je v [návode](docs/planovac.md).

## Sprint 9 – prvá časť rozhrania

Slovenská navigácia a voľba témy. Obchodný prehľad počíta celú databázu kontaktov. Pri chybe načítania ponúkne opakovanie.

## Sprint 9 – obchodné rozhranie

Trvalé obchodné fázy, ochrana pred zastaraným zápisom, report s CSV, vetvenie a kópie postupov, slovenské popisy a kontrola ID kontaktov.

## Sprint 10 – úvodná diagnostika

Pridaná lokálna detekcia hardvéru a inventár GGUF pre budúceho sprievodcu. Bez zápisu do nastavení.

## Desktop 0.10.0 pre Windows

Aplikácia Tauri pre Windows s automatickým spustením súkromného servera, sprievodcom, výberom modelu a voliteľnou kontrolou vydaní. Záloha a obnova SQLite vrátane ochrany pred opakovaním prerušenej obnovy.

## Sprint 11 – prvý integračný test

[Akceptačný test inštalátora](docs/desktop.md) overil lokálnu inštaláciu, súbory, obnovu a odinštalovanie. Produkčné vydanie 1.0.0 ešte nie je pripravené.
