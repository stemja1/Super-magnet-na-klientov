# Bezplatný podpis Windows 1.0.0

Stav k 30. 12. 2026 pre [verejný repozitár](https://github.com/stemja1/Super-magnet-na-klientov) na vetve `main`. [Podklady v angličtine](signpath-application.md) sú návrh. Registrácia, prenos EXE ani publikovanie neprebehli.

| Možnosť | Vhodnosť pre tento projekt |
| --- | --- |
| [SignPath Foundation](https://signpath.org/terms.html) | Prvá voľba pre existujúci NSIS EXE. Bezplatný spravovaný podpis pod menom nadácie podlieha individuálnemu schváleniu. Súkromný kľúč sa projektu nevydáva. |
| [Microsoft Store s MSIX](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | Microsoft podpisuje prijatý MSIX bez poplatku za podpis. Vyžaduje samostatný balík, certifikáciu a overenie správania servera, dát a aktualizácií. Pri distribúcii EXE cez Store zabezpečuje podpis vydavateľ. |
| [Azure Artifact Signing](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options) | Platená služba. Do projektu sme ju nezapojili. |
| [Lokálny testovací certifikát](windows-signing-test.json) | Overuje postup podpisovania. Nedáva verejnú dôveru. Ani platný podpis sám osebe nezaručuje okamžitú reputáciu SmartScreen. |

## Kontrola pred podaním

1. **Doložiť predchádzajúce vydanie a reputáciu.** Pri kontrole GitHub API vrátilo 0 verejných vydaní, 0 hviezdičiek a 0 forkov. Vzdialený Git nemal tagy. Ak EXE už vyšiel inde, doplňte verejnú stránku s opisom, verziou, dátumom, odkazom na súbor a zdrojový commit. Priložte overiteľné údaje o používaní, nezávislé recenzie alebo odkazy na používateľské hlásenia. Jednodňový artefakt CI nestačí ako doklad vydania. Nadácia uvádza reputáciu ako podmienku, schválenie sa nedá odvodiť z počtu hviezdičiek. Bez dôkazov žiadosť odložte. Nevydávajte neoverený balík len kvôli žiadosti.
2. **Skontrolovať licencie a pôvod.** Vlastný kód má [MIT](../LICENSE). Zostavte zoznam licencií všetkých balených komponentov vrátane PyInstalleru, Pythonu, Tauri, llama.cpp a Vulkanu. Overte prípadné duálne licencovanie a výnimku pre systémové knižnice. Lokálny adresár servera obsahoval aj `MSVCP140.dll`, `VCRUNTIME140.dll` a `VCRUNTIME140_1.dll`. Vyžiadajte si stanovisko nadácie k týmto súborom. Samostatne nepodpisujte cudzie binárne súbory.
3. **Potvrdiť oprávnenia.** Správca overí vlastníctvo, mená autorov s právom zápisu, kontrolórov a schvaľovateľov. Každý člen musí používať MFA pre GitHub aj SignPath. Zmeny externých prispievateľov vyžadujú kontrolu. Každý podpis vyžaduje ručné schválenie. Doplňte [politiku](code-signing-policy.md) a odkaz na každej stránke stiahnutia. Pred podaním skontrolujte všetky sieťové prenosy a prípadnú potrebu vypnutia pri inštalácii podľa [podmienok](https://signpath.org/terms.html).
4. **Podať [formulár](https://signpath.org/apply.html)** až po potvrdení údajov oprávneným správcom. Kontaktné údaje vyplňte priamo u poskytovateľa. Po prijatí pridajte do politiky presnú atribúciu podľa aktuálnych podmienok.

## Po schválení

- Podľa [integrácie GitHub](https://docs.signpath.io/trusted-build-systems/github) použite overiteľnú zostavu na GitHubom hostovaných strojoch. [Dnešné CI](../.github/workflows/ci.yml) zabalí `setup.exe` spolu s testovacím skriptom. Pre podpis vytvorte samostatný artefakt iba s nepodpísaným NSIS EXE z rovnakého behu po úspešných testoch. Overte jeho SHA-256 proti testovanému balíku. Pre štandardný ZIP nastavte pravidlá pre archív a konkrétny PE súbor v ňom.
- Povoľte iba skontrolovaný zdrojový commit a chránené vydanie. Zakážte žiadosti z pull requestov. Organizáciu, projekt a podpisovú politiku nastavte až po pridelení. Použite ID artefaktu GitHub Actions, obmedzené oprávnenia a chránené tajomstvo. Schvaľovateľ porovná zdroj, zmeny CI, názov produktu, verziu a súčet.
- Lokálny balík s [overeným súčtom](windows-signing-test.json) má `ProductName` rovný `Super magnet na klientov` a `ProductVersion` rovný `1.0.0`. Rovnaké hodnoty má lokálne hlavné EXE. Skontrolovaný `server.exe` tieto polia nemal. Pred samostatným podpisom servera ich doplňte pri balení a overte vo výsledku CI. Pri samotnom podpise obalu vnútorné EXE nezískajú vlastný podpis.
- Vrátený súbor overte pomocou [režimu VerifyFile](release-1.0.0.md#podpis-vydavateľa) s odtlačkom potvrdeným nadáciou a súčtom podpísaného výsledku z dôveryhodného kanála. Lokálny režim podpisu cez úložisko certifikátov sa pri SignPath nepoužíva. Zopakujte [čistú inštaláciu a aktualizáciu](windows-acceptance.md) s novým súčtom. Pred distribúciou uchovajte commit, ID behu, schválenie a oba súčty.
