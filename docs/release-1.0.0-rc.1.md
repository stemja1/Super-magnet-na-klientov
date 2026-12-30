# Super magnet na klientov 1.0.0-rc.1

**Interný kandidát pre Windows x64. Verejné vydanie pozastavené.** Zostavenie obsahuje lokálne CRM, import a export, sprievodcu Google OAuth a lokálnu AI s voľbou CPU alebo Vulkanu. Modely, účty a poverenia si používateľ poskytuje samostatne.

[Inštalácia](desktop.md) · [Code signing policy](code-signing-policy.md) · [Audit licencií](license-audit-rc1.md) · [Výsledky Sandboxu](windows-rc1.json)

## Overený lokálny balík

- `Super magnet na klientov_1.0.0-rc.1_x64-setup.exe` je nepodpísaný. SHA-256 je `8D1D69C0CC4A18A16D910A470712A240F884FF1BA9D5C288CCB1EED7A76B21E3`. Tento súčet neplatí pre inú zostavu.
- Povinná príloha `MPL-sources.zip` má SHA-256 `841272893649914EA98156DB479E0B8AF880807AD4DFA40757C7A5F83389AE85`. Obsahuje šesť zdrojových archívov a ich súčty. Pri inom zostavení použite prílohu z rovnakého behu CI.
- Zostava s [Vulkan SDK](llama-sdk.md) prešla inštaláciou na hostiteľovi s VC++ 14.52.37029. Prešla aj aktualizácia z 0.10.0 so zachovaním účtu a kontaktu. V čistom Sandboxe bez VC++ sa inštalácia zastavila pred zápisom servera s očakávaným kódom 42. Pozitívny test v Sandboxe so samostatným VC++ vyžaduje súhlas s licenciou.
- Na hostiteľovi prešla kontrola nainštalovaných súborov, obnova databázy a podpis skúšobnej kópie vrátane odmietnutia zmeneného obsahu. Živé účty Google ani verejný podpis sa netestovali.
- Kontrola aktualizácií rozpozná stabilnú 1.0.0 ako novšiu než RC. Číselná verzia PE je 1.0.0.0, textová verzia obsahuje príponu RC. Po zostavení finálnej verzie treba preveriť aj skutočný prechod z RC na finálny inštalátor.

## Opakovanie testov

V koreni repozitára použite PowerShell, po príprave prostredia podľa [návodu](desktop.md). Súčet nového zostavenia overte samostatne. Pred testom používaného profilu zatvorte aplikáciu a uložte samostatnú zálohu. Automatické skúšky pracujú s fiktívnymi dátami.

```powershell
./scripts/build_desktop.ps1
$exe = 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_1.0.0-rc.1_x64-setup.exe'
$sha = Read-Host 'Overený SHA-256 kandidáta'
./scripts/test_sandbox_config.ps1 -Installer $exe -Sha256 $sha
./scripts/test_sandbox.ps1 -Installer $exe -Sha256 $sha -ExpectMissingRuntime
```

Prvý test kontroluje konfiguráciu a druhý očakáva chýbajúci runtime. Pre úspešnú inštaláciu stiahnite [VC++ x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) od Microsoftu. Po oboznámení s licenciou a len ak s ňou súhlasíte, nahraďte v druhom príkaze `-ExpectMissingRuntime` parametrami `-RuntimeInstaller .cache/vc_redist.x64.exe -AcceptRuntimeLicense`. Skript overí podpis na hostiteľovi a hash v hosťovi. VC++ nainštaluje iba v Sandboxe. Po zatvorení Sandboxu zopakujte pozitívny test aj s parametrami `-PreviousInstaller` a `-PreviousSha256` pre balík 0.10.0. Historické príkazy pre 1.0.0 sa vzťahujú na starší stav zdrojov.

## Pred publikovaním

[Podpisový postup](oss-signing.md) používa samostatný artefakt unsigned-nsis. Skontrolujte ID, commit a SHA-256 v súhrne GitHub Actions. Lokálne súčty nie sú náhradou za odtlačky z rovnakého behu CI.

Pri vydaní uchovajte artefakt `llama-build` z toho istého behu CI ako EXE a zdroje MPL. Na jednom schválenom artefakte zopakujte overenie licencií, podpisu a inštalácie. Až po schválení správcom pripravte tag `v1.0.0-rc.1` a GitHub Release označený ako predbežný. Priložte presný súčet distribuovaného EXE, licenčné texty a výsledky z rovnakého zostavenia. Schválenie SignPath ani reputácia SmartScreen nie sú potvrdené.
