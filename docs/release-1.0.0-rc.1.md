# Super magnet na klientov 1.0.0-rc.1

**Interný kandidát pre Windows x64. Verejné vydanie pozastavené.** Zostavenie obsahuje lokálne CRM, import a export, sprievodcu Google OAuth a lokálnu AI s voľbou CPU alebo Vulkanu. Modely, účty a poverenia si používateľ poskytuje samostatne.

[Inštalácia](desktop.md) · [Code signing policy](code-signing-policy.md) · [Audit licencií](license-audit-rc1.md) · [Výsledky Sandboxu](windows-rc1.json)

## Overený lokálny balík

- `Super magnet na klientov_1.0.0-rc.1_x64-setup.exe` je nepodpísaný. SHA-256 je `0B35F90F9B18A0666CBAAE69AC91BC007C18442861A3CE776442EEB9D4099840`. Tento súčet neplatí pre inú zostavu.
- Povinná príloha `MPL-sources.zip` má SHA-256 `841272893649914EA98156DB479E0B8AF880807AD4DFA40757C7A5F83389AE85`. Obsahuje šesť zdrojových archívov a ich súčty. Pri inom zostavení použite prílohu z rovnakého behu CI.
- Na hostiteľovi s VC++ 14.52.37025 prešla aj aktualizácia z 0.10.0 s kontrolou odstránenia starých DLL, používateľských údajov a reštartu. Windows Sandbox 26100 bez VC++ správne odmietol inštaláciu s kódom 42 pred zápisom servera. Pozitívny test nového balíka v Sandboxe s VC++ čaká na súhlas s licenciou.
- **Historický výsledok pred odstránením DLL** patrí len k časti `historical` protokolu. Windows 11 Enterprise 26100 bez siete zvládol čistú inštaláciu aj prechod z 0.10.0. Test potvrdil licenčný súbor, účet, kontakt, nastavenia, zálohy, dva štarty a odinštalovanie. Starší desktop použil MSVC runtime zo svojho servera len pri starom štarte.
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

Pred verejným vydaním posúďte zostávajúcu neistotu pri staticky vložených súčastiach Vulkan wheelu. Zaznamenajte rozhodnutie vydavateľa o použití binárky bez overenej atestácie alebo ju zostavte z presných zdrojov a zopakujte audit. Na jednom schválenom artefakte zopakujte overenie licencií, podpisu a inštalácie. Až po schválení správcom pripravte tag `v1.0.0-rc.1` a GitHub Release označený ako predbežný. Priložte presný súčet distribuovaného EXE, licenčné texty a výsledky z rovnakého zostavenia. Schválenie SignPath ani reputácia SmartScreen nie sú potvrdené.
