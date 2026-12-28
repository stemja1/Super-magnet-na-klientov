# Sprint 8 – lokálny plánovač

## Použitie

Pred prvým spustením zálohujte existujúcu SQLite. Backend a worker musia používať rovnaký pracovný priečinok a DATABASE_URL. Pri štarte vytvoria tabuľku scheduled_workflows. Stav je v databáze, samotný proces sa po reštarte Windows zatiaľ nespúšťa automaticky.

1. Na karte Workflows zadajte ID existujúceho kontaktu, miestny dátum a čas a kliknite na Naplánovať. Potvrdením uložíte kópiu krokov. Správca môže cez Obnoviť plán skontrolovať posledných 50 úloh a zrušiť čakajúcu úlohu.
2. V samostatnom termináli spustite z koreňa projektu kontrolu jedného cyklu bez odosielania.

~~~powershell
Set-Location backend
$env:LLM_DISABLED = "1"
..\.venv-vulkan\Scripts\python.exe worker.py --once
~~~

3. Vynechaním --once bude worker kontrolovať úlohy každých 60 sekúnd. Interval upravuje --interval v sekundách, minimum je 5. Proces zastavíte Ctrl+C. Pri opätovnom spustení načíta splatné kroky. Naplánovaný krok enrich môže kontaktovať ORSR aj bez zapnutej pošty.

**Pozor na pamäť GPU.** Uvedený príkaz vypína model iba pre worker. Krok score potom používa pravidlá bez AI. Ak chcete lokálny model v samostatnom procese, najskôr ukončite ostatné kópie modelu. Dva plné modely sa pri skúške na RX 7700 XT nezmestili do VRAM.

## Pošta

Worker štandardne nevykonáva e-mailové kroky ani kampane. Parameter --allow-mail povoľuje odosielanie cez nastavený transport vrátane skutočných správ. Nezapínajte ho bez kontroly účtu, príjemcov, obsahu a oprávnenia. Spustenie spracuje aj staršie splatné sekvencie, nielen nové úlohy. Pri nepripojenom Gmaile režim sandbox posúva kroky simulovane.

Voliteľné --mailbox gmail alebo --mailbox imap pred každým cyklom prečíta doručenú poštu po 25 správach. Chyba, opakovaný kurzor alebo viac ako 100 strán ukončí cyklus pred odosielaním. Bez tohto parametra sa kontrolujú iba už uložené odpovede. Synchronizácia zatiaľ opakovane číta celé INBOX do limitu 2 500 správ. Pred použitím s veľkými schránkami treba doplniť priebežný kurzor.

Prijatá odpoveď zo známej adresy pozastaví jej sekvencie. Pri plánovanom e-maile sa kontroluje adresa kontaktu, jej zmena, odpovede importované od vytvorenia úlohy a zákaz kontaktovania. Pri doručení odpovede a odosielaní v rovnakom okamihu nemožno odvolať už rozbehnuté odoslanie. Návrhy na karte Deliverability sú jednoduché lokálne pravidlá podľa textu odpovede. Odmietnutie musí používateľ zaevidovať v pravidlách kontaktovania.

## Správanie a obnova

- POST /api/schedules prijíma workflow_id, lead_id a due s časovým pásmom. Rovnaká kombinácia v rovnakej sekunde UTC vráti rovnaký kľúč aj po zrušení. Pre nový pokus vyberte iný čas. GET /api/schedules podporuje offset. POST /api/schedules/{key}/cancel zruší čakajúcu úlohu. Všetky tri operácie vyžadujú správcu.
- Jeden cyklus vykoná najviac jeden krok každej z prvých 100 spracovaných úloh. Podporované kroky sú score, enrich, log, wait, condition a send_email. Podmienka môže cez API obsahovať vetvy then a else. Čakanie posunie termín ďalšieho kroku o zadaný počet hodín. Pôvodný okamžitý režim Spustiť čakanie iba zaznamenáva.
- Pri výpadku pred potvrdením bežného kroku sa jeho databázová transakcia vráti späť. Zápis sending sa potvrdzuje pred odoslaním. Po páde alebo nejasnej odpovedi poštového servera sa sending ani uncertain automaticky neopakuje. Skontrolujte odoslanú poštu a stav u poskytovateľa pred ručným rozhodnutím. Nie je zaručené doručenie presne raz. Manuálne okamžité spustenia workflow ani priame správy nemajú túto ochranu.
- Lokálne overenie zahŕňalo opakované spustenie samostatných procesov na tej istej dočasnej SQLite, druhú stránku schránky, chybu transportu, zmenu adresy, zákaz, zrušenie a podmienky. Externé poštové služby boli nahradené testovacími klientmi. Živé doručenie a dlhodobá prevádzka neboli overené.
