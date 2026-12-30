# Bezplatný podpis Windows 1.0.0-rc.1

Stav k 30. 12. 2026 pre [verejný repozitár](https://github.com/stemja1/Super-magnet-na-klientov) na vetve `main`. [Podklady v angličtine](signpath-application.md) sú návrh. Registrácia, prenos EXE ani publikovanie neprebehli.

| Možnosť | Vhodnosť pre tento projekt |
| --- | --- |
| [SignPath Foundation](https://signpath.org/terms.html) | Prvá voľba pre existujúci NSIS EXE. Bezplatný spravovaný podpis pod menom nadácie podlieha individuálnemu schváleniu. Súkromný kľúč sa projektu nevydáva. |
| [Microsoft Store s MSIX](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | Microsoft podpisuje prijatý MSIX bez poplatku za podpis. Vyžaduje samostatný balík, certifikáciu a overenie správania servera, dát a aktualizácií. Pri distribúcii EXE cez Store zabezpečuje podpis vydavateľ. |
| [Azure Artifact Signing](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | Platená služba. Do projektu sme ju nezapojili. |
| [Lokálny testovací certifikát](windows-signing-test.json) | Overuje postup podpisovania. Nedáva verejnú dôveru. Ani platný podpis sám osebe nezaručuje okamžitú reputáciu SmartScreen. |

## Kontrola pred podaním

1. **Doložiť predchádzajúce vydanie a reputáciu.** Pri kontrole GitHub API vrátilo 0 verejných vydaní, 0 hviezdičiek a 0 forkov. Vzdialený Git nemal tagy. Ak EXE už vyšiel inde, doplňte verejnú stránku s opisom, verziou, dátumom, odkazom na súbor a zdrojový commit. Priložte overiteľné údaje o používaní, nezávislé recenzie alebo odkazy na používateľské hlásenia. Jednodňový artefakt CI nestačí ako doklad vydania. Nadácia uvádza reputáciu ako podmienku, schválenie sa nedá odvodiť z počtu hviezdičiek. Bez dôkazov žiadosť odložte. Nevydávajte neoverený balík len kvôli žiadosti.
2. **Skontrolovať licencie a pôvod.** [Audit RC](license-audit-rc1.md) eviduje vlastnú kompiláciu llama.cpp, samostatný systémový VC++ a kontrolu 66 natívnych súborov. K vydaniu priložte zodpovedajúce zdroje MPL. Podmienky posudzuje poskytovateľ. Samostatne nepodpisujte cudzie binárne súbory.
3. **Potvrdiť oprávnenia.** Správca overí vlastníctvo, mená autorov s právom zápisu, kontrolórov a schvaľovateľov. Každý člen musí používať MFA pre GitHub aj SignPath. Zmeny externých prispievateľov vyžadujú kontrolu. Každý podpis vyžaduje ručné schválenie. Doplňte [politiku](code-signing-policy.md) a odkaz na každej stránke stiahnutia. Pred podaním skontrolujte všetky sieťové prenosy a prípadnú potrebu vypnutia pri inštalácii podľa [podmienok](https://signpath.org/terms.html).
4. **Podať [formulár](https://signpath.org/apply.html)** až po potvrdení údajov oprávneným správcom. Kontaktné údaje vyplňte priamo u poskytovateľa. Po prijatí pridajte do politiky presnú atribúciu podľa aktuálnych podmienok.

## Príprava bez podpisového kľúča

[Workflow](../.github/workflows/ci.yml) obsahuje úlohu `signing-input` iba pre push na main v pôvodnom repozitári. Vyžaduje úspech backendu, frontendu, zostavenia Windows aj samostatnej inštalácie windows-fresh. Preberá identifikátor testovaného artefaktu a porovnáva jeho EXE so SHA-256 zo zostavovacej úlohy. [Kontrola](../scripts/prepare_signing.ps1) vyžaduje nepodpísaný súbor, názov produktu a verziu z konfigurácie Tauri. Zlyhanie zastaví odovzdanie.

Sedemdňový artefakt `unsigned-nsis-<run_id>-<run_attempt>` obsahuje len EXE. Jeho ID, commit a SHA-256 samotného EXE sú v súhrne úlohy. Odtlačok archívu ZIP je odlišný. Nezamieňajte ID s jednodňovým testovacím artefaktom windows-acceptance, ktorý obsahuje aj skript. Pri exspirácii zopakujte celý beh pre skontrolovaný commit. Vytvorenie artefaktu neudeľuje súhlas s podpisom. CI neodosiela nič do SignPath.

Lokálny test `scripts/test_signing.ps1` pripravil jednu kópiu EXE, odmietol nesprávny súčet aj predtým podpísaný testovací súbor. Overil odmietnutie neznámeho vydavateľa, zmenu obsahu a odstránenie testovacieho kľúča. Pri kontrole pred testovaním nebol v CurrentUser/My ani LocalMachine/My platný podpisový certifikát so súkromným kľúčom. Výsledok overenia produkčného podpisu zostáva otvorený.

## Kontrola frontu a vstupu do SignPath

Spustite `python scripts/check_actions.py` z koreňa projektu. Príkaz číta verejné API pre posledný commit na main. PENDING znamená čakanie pred vytvorením úloh, QUEUED označuje úlohy bez prideleného runnera. BLOCKED bráni výberu artefaktu. Len REVIEW vracia kód 0 po piatich úspešných úlohách rovnakého pokusu a nájdení jediného platného záznamu očakávaného artefaktu. Diagnostika kontroluje aj formát údaja digest z API. Samotný údaj nepotvrdzuje obsah archívu.

30. 12. 2026 čakali behy 52813971076, 52816854448 a [52829515686](https://github.com/stemja1/Super-magnet-na-klientov/actions/runs/52829515686) pred prvým krokom na ubuntu-latest aj windows-2022. Rovnaké značky fungovali v behu 52766032398. Prvý beh čakal od 18:32 UTC. [Incident GitHubu](https://www.githubstatus.com/incidents/7tc25rmr251l) z 20:05 UTC uvádza vlastné a väčšie runnery. Súvis so štandardnými runnermi sa nepotvrdil. Pri pretrvávaní problému skontrolujte obmedzenia účtu a podpore GitHubu poskytnite ID behov, časy UTC a značky runnerov. Nové behy zoskupujeme podľa udalosti a referencie. Beh 52833305536 zostal v stave pending za behom 52831900908 bez runnera. Preto nový push na main ruší predchádzajúci beh rovnakej skupiny aj počas testovania. Pri ostatných udalostiach sa rozbehnutý beh zachová. Toto pravidlo nepridelí runner ani nezruší behy spustené pred zavedením skupiny.

[Návrh pravidla](../scripts/signpath-rc.xml) pre [GitHub Actions](https://docs.signpath.io/trusted-build-systems/github) prešiel [schémou v1](https://app.signpath.io/Web/artifact-configuration/v1.xsd). Pri zmene verzie upravte aj XML. Pravidlo vyberá na podpis jeden presne pomenovaný inštalátor so zhodným produktom a verziou. Skontrolujte aj neprítomnosť ďalších súborov v ZIP. Návrh zatiaľ nebol nasadený v SignPath.

## Keď sa kontrola zastaví

Hlásenie `API rate limit` sa týka čítania stavu. O stave runnera nič nevypovedá. Dodržte uvedený čas UTC alebo interval Retry-After. Medzitým skontrolujte [prehľad behov](https://github.com/stemja1/Super-magnet-na-klientov/actions). Pri nepridelenom runneri a bez ďalších upozornení účtu môže vlastník použiť tento návrh pre [podporu GitHubu](https://support.github.com/). Pred odoslaním aktualizujte časy a čísla behov.

> On 30 December 2026, standard GitHub-hosted jobs for stemja1/Super-magnet-na-klientov remained queued on both ubuntu-latest and windows-2022. Run 52833465737 (20:26 UTC) showed no runner assignment for jobs 163548796652, 163548797061 and 163548797216. Run 52766032398 succeeded on the same labels. Could you check account-level scheduling restrictions and whether incident 7tc25rmr251l affected these standard runners?

## Kontrola nahratého ZIP

Úloha signing-input stiahne archív podľa ID z kroku upload-artifact. Používa oprávnenie actions: read len v tejto úlohe. [Kontrola](../scripts/verify_archive.py) porovná SHA-256 stiahnutého ZIP s výstupom upload-artifact a SHA-256 jediného EXE s výsledkom testovania na Windows. Archív sa nerozbaľuje na disk. Ďalšie položky, odlišná cesta alebo nesúlad súčtov zastavia úlohu. Artefakt môže pri chybe zostať na GitHube. Na podpis ho nepoužívajte.

Lokálne zopakovanie s hodnotami SHA-256 bez predpony, získanými z príslušných krokov rovnakého pokusu, používa `python scripts/verify_archive.py cesta.zip SHA256_ZIP SHA256_EXE`. Lokálny test prešiel s inštalátorom RC.1 v skúšobnom archíve. Stiahnutie z GitHub Actions a overenie v SignPath ešte neprebehli.

## Po schválení

- Pri [integrácii SignPath s GitHubom](https://docs.signpath.io/trusted-build-systems/github) použite ID artefaktu unsigned-nsis a pravidlo pre jediný konkrétny PE súbor v ZIP. Pred každou žiadosťou vyžadujte manuálne schválenie.
- Povoľte iba skontrolovaný zdrojový commit a chránené vydanie. Zakážte žiadosti z pull requestov. Organizáciu, projekt a podpisovú politiku nastavte až po pridelení. Použite ID artefaktu GitHub Actions, obmedzené oprávnenia a chránené tajomstvo. Schvaľovateľ porovná zdroj, zmeny CI, názov produktu, verziu a súčet.
- [Lokálny kandidát](windows-rc1.json) má názov produktu `Super magnet na klientov` a verziu `1.0.0-rc.1`. Podpis obalu nepodpíše vnútorné EXE.
- Vrátený súbor overte pomocou [režimu VerifyFile](release-1.0.0.md#podpis-vydavateľa) s odtlačkom potvrdeným nadáciou a súčtom podpísaného výsledku z dôveryhodného kanála. Lokálny režim podpisu cez úložisko certifikátov sa pri SignPath nepoužíva. Zopakujte [čistú inštaláciu a aktualizáciu](windows-acceptance.md) s novým súčtom. Pred distribúciou uchovajte commit, ID behu, schválenie a oba súčty.
