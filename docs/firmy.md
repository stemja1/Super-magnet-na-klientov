# Firemný katalóg

V časti **Leads → Firmy** vyberte **Pridať alebo aktualizovať firmu**. Pre RÚZ, ORSR alebo RPO zadajte osemmiestne IČO vrátane úvodných núl. Uloženie odošle IČO vybranému registru. Názov sa aktualizuje podľa registra. RÚZ môže nahradiť aj mesto a odvetvie kódom SK NACE. ORSR vyžaduje zhodu mena a IČO vo výpise. Pri výpadku sa neuložia náhradné ani demo údaje.

Pre [Živnostenský register](https://www.zrsr.sk/) overte výpis v oficiálnom formulári a vyberte **ŽR · ručne overené**. Údaje z tohto zdroja zadáva používateľ. Aplikácia neobchádza overenie ALTCHA. FinStat podporuje import údajov z oprávneného exportu po potvrdení licencie. Priamy prístup k platenému API nie je zapnutý. Potvrdenie aplikácie neoveruje licenciu u poskytovateľa.

## Import a aktualizácia

V časti **Hromadný import firiem** vyberte CSV v UTF-8 s čiarkami alebo bodkočiarkami, maximálne 5 MiB a 5 000 riadkov. Prvé dva stĺpce príkladu sú povinné. Na poradí nezáleží. Neznáme stĺpce sa ignorujú. Pri exporte z iného systému najprv prispôsobte hlavičky.

~~~csv
IČO;Názov;Mesto;Odvetvie;Veľkosť;E-mail;Telefón;Poznámka
00045678;Lipka;Žilina;IT;10;info@example.org;;Pošlite cenovú ponuku
~~~

Záznam je syntetický. Zapisujte iba kontakty, ktoré smiete spracúvať. E-mail a telefón sa zadávajú alebo importujú z verejných firemných podkladov. Aplikácia ich sama nevyhľadáva na webe. Údaje a ich staršie hodnoty zostávajú v lokálnej databáze a zálohách.

- IČO sa zbaví medzier. Jedna firma môže mať viac kontaktov v CRM. Existujúce kontakty s rovnakým IČO sa zobrazia v detaile. Katalóg nemení kontakty ani ich skóre. Pôvodný import kontaktov zostal samostatný.
- Neprázdne hodnoty aktualizujú údaje firmy. Prázdne polia nič nemažú. Zmena zneplatní staré skóre. Identické riadky nevytvoria ďalšiu verziu. Konfliktné riadky s rovnakým IČO alebo neplatný riadok zrušia celú dávku.
- Filter názvu hľadá časť textu, IČO začiatok čísla. Mesto, veľkosť, odvetvie a posledný zdroj vyžadujú presnú zhodu. Zdroje sú manual, csv, ruz, rpo, orsr, zrsr a finstat. Filter kontaktu kontroluje e-mail alebo telefón firmy. História uvádza UTC čas, zdroj, referenciu a hodnoty pred a po zmene. Kontroly bez zmeny údajov nevytvárajú nový záznam.
- **Vyhodnotiť potenciál** používa lokálny model a firemnú poznámku. Ak nie je načítaný, rozhranie označí pravidlá bez AI. Skóre nie je pravdepodobnosť predaja.

## API a overenie

Všetky operácie pod /api/companies vyžadujú prihlásenie. GET a POST na koreň vyhľadávajú a zapisujú, POST /import spracuje súbor, GET /{ico} zobrazí detail, POST /{ico}/refresh načíta register, POST /{ico}/score hodnotí. Parametre uvádza [OpenAPI](api_spec.yaml). Pri existujúcej inštalácii pred prvým spustením zálohujte SQLite. Pri štarte vzniknú tabuľky companies a company_changes.

Lokálny test 28. 12. 2026 overil ESET (31333532) cez ORSR, RÚZ a RPO. Edge s dočasnou SQLite prešiel registráciou, importom vzorovej Lipky, filtrom, detailom a skórovaním Qwen3 8B (70/100). Pytest simuluje externé registre. Automatická synchronizácia ŽR ani priame API FinStat sa netestovali.
