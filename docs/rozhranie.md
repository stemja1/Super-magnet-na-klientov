# Obchodné rozhranie

Pred aktualizáciou zálohujte existujúcu SQLite. Pri štarte vznikne tabuľka opportunities. Kontakty sa nemenia. Každý kontakt predstavuje jednu príležitosť a bez uloženej fázy patrí medzi nové.

## Od firmy po výsledok

1. V Kontaktoch vyhľadajte firmu podľa IČO alebo názvu. Detail obsahuje kontakty a históriu. Samotná firma v katalógu ešte nemá kartu. Založte kontakt, prípadne zadajte rovnaké IČO.
2. V Kanbane presuňte kartu myšou alebo zvoľte fázu na karte. Presun nespúšťa poštu. ID zobrazené za znakom # použite v kampaniach a postupoch bez tohto znaku.
3. V Reportoch vyberte názov, odvetvie alebo presné #ID. Úspešnosť je podiel vyhraných na všetkých uzavretých obchodoch. Pomlčka znamená nulový menovateľ. CSV obsahuje súhrn piatich fáz aktuálneho výberu. Nejde o časový vývoj ani obrat.
4. Kanban a Reporty načítajú pri otvorení všetky karty. Po zmene iným používateľom použite Obnoviť. GET /api/leads/pipeline vráti revízie, PUT /api/leads/pipeline/{lead_id} vyžaduje stage a aktuálnu revision. Konflikt má odpoveď 409. Vymazaním kontaktu zaniká jeho fáza.

## Postupy a komunikácia

Pridajte podmienku, vyberte pole, porovnanie a hodnotu. Do vetiev Áno a Nie vložte samostatné kroky. Prázdna vetva pokračuje nasledujúcim spoločným krokom. Šípky menia poradie v rámci vetvy. Upraviť kópiu zachová pôvodný postup. Plánovač podporuje 100 krokov a osem úrovní vetvenia. Okamžité spustenie vynecháva čakanie a môže odoslať reálny e-mail. Pozrite [plánovač](planovac.md).

AI asistent pripravuje návrhy lokálne. V Pošte otvorte Uložené odpovede alebo synchronizujte nakonfigurovanú schránku. [Kampane a pravidlá](komunikacia.md) opisujú režim simulácie. Technické identifikátory, vložené texty a hlásenia externých služieb sa neprekladajú.

## Overenie vo Windows

Potrebujete Edge, produkčný build frontendu s predvolenou adresou API, Python so závislosťami backendu a playwright-core (testované 1.66.1). Spustite z koreňa projektu s voľnými portmi 8000 a 1420. Ak je balík nainštalovaný mimo projektu, nastavte NODE_PATH na príslušný priečinok node_modules.

~~~powershell
.\.venv-vulkan\Scripts\python.exe scripts/test_board_windows.py
~~~

Test vytvorí dočasnú SQLite, overí presun, obnovenie, filtrovaný CSV, obe vetvy, zmenu poradia, kópiu, kontrolu ID a zaradenie do kampane bez spustenia odosielania. Používa syntetické dáta a vypnutý model.
