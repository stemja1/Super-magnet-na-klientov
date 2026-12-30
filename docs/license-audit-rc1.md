# Audit licencií 1.0.0-rc.1

**Rozhodnutie k 30. 12. 2026 – pozastaviť verejné šírenie EXE.** Technická kontrola pokrýva lokálny Windows x64 balík, zámky závislostí a prostredie zostavenia. Oprávnenie na redistribúciu nemožno potvrdiť iba z názvov licencií. [Výsledky inštalácie](release-1.0.0-rc.1.md)

## Rozsah a dôkazy

[Inventár](license-inventory.json) uvádza 798 záznamov. Počíta aj duplicitné umiestnenia, zostavovacie nástroje a iné platformy. Sekcia `server_files` uvádza SHA-256 všetkých 154 súborov lokálneho adresára servera vrátane 14 DLL, 46 PYD a licenčných textov. Hash EXE je v [protokole](windows-rc1.json). Archívy PyInstalleru a statické knižnice môžu obsahovať ďalší kód. Zoznam súborov nie je dôkazom pôvodu každej statickej súčasti.

| Oblasť | Počet | Zistenia |
| --- | ---: | --- |
| Projekt | 1 | [MIT](../LICENSE) pokrýva vlastný kód. |
| npm | 46 + 297 vývojových | Zámok obsahuje licencie pri všetkých závislostiach. Pribalené texty pokrývajú aj možné nepoužité produkčné balíky. Vývojové dáta caniuse-lite deklarujú CC-BY-4.0. |
| Cargo | 224 Windows + 159 ostatných | Vrátane zostavovacích závislostí. Alternatívne licencie ostávajú v pôvodnom vyjadrení. Pri výraze AND treba preveriť obe časti. |
| Python | 42 + 1 runtime | Celé prostredie vrátane testovacích nástrojov. CPython obsahuje aj oznámenia tretích strán. |
| Balenie | 8 + 12 vnorených | NSIS, PyInstaller a jeho nástroje vrátane pomocných modulov setuptools. Autocommand deklaruje LGPLv3 v prostredí zostavenia. |
| Natívne súčasti | 4 | Vulkan Loader a Headers, llama.cpp a OpenSSL. Ďalšie licencie sú vnorené v oznámeniach Pythonu a NumPy. |
| Voliteľné | 4 | Priame deklarácie faiss-cpu, sentence-transformers, redis a celery z PyPI. llama-cpp-python je už v prostredí. |

## Opravy a kontrola

- Zostavenie cez [skript](../scripts/build_desktop.ps1) pred balením vytvára `server/THIRD-PARTY-NOTICES.txt`. Obsahuje aj MIT projektu. Inštalačné skúšky vyžadujú neprázdny súbor. Zámky npm a Cargo kontroluje [test](../backend/tests/test_release.py).
- Pri chýbajúcich textoch dopĺňame [zdrojové licencie](../licenses/) pre alloc-stdlib a tri balíky webview2-com. Obe revízie webview2-rs mali identický licenčný súbor. Pre selectors používame rovnaký text MPL 2.0 z inej deklarovanej MPL závislosti. Pridali sme tiež licencie llama.cpp, OpenSSL, NSIS a historický text LGPL 2.1 pre predošlú zostavu.
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) má výnimku pre bootloader. Pre hooks sú priložené samostatné podmienky. NSIS 3.13 používa súbor COPYING z lokálneho nástroja. Pri zmene nástroja aktualizujte jeho text. NSIS pluginy a podmienky WebView2 treba potvrdiť pre konkrétny distribuovaný balík.
- Pri MPL 2.0 ide o certifi a päť balíkov Rustu (cssparser, cssparser-macros, dtoa-short, option-ext, selectors). Inventár uvádza odkazy na príslušné verzie. Pri distribúcii sprístupnite príslušné zdrojové súbory vrátane prípadných úprav a oznámte príjemcom spôsob ich získania podľa [Mozilla FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/).
- Pribalený wheel llama-cpp-python 0.3.38 Vulkan mal SHA-256 `8ff57108f7d4f5fe52b5c258a845a351db497f220f8257eee75c6191f408a065`. Licencia llama.cpp vychádza zo submodulu značky v0.3.38. Samotná značka nepreukazuje zhodu binárneho kódu. Pred vydaním overte pôvod wheelu a všetky jeho vnorené knižnice.

## Zmena redistribúcie

**Microsoft.** Z balíka sme odstránili 44 lokálnych kópií API set a UCRT aj štyri DLL Visual C++. Používame [UCRT vo Windows](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment) a samostatný [Visual C++ v14 x64 od Microsoftu](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). NSIS kontroluje prítomnosť štyroch súborov, nie ich verzie. Pri chýbajúcej závislosti skončí s kódom 42. Do verejného balíka nepridávajte ani samostatný inštalátor VC++ bez posúdenia [práva na redistribúciu](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files).

**NumPy 1.26.4.** [Skript](../scripts/redistribution.py) overí SHA-256 zdrojov z PyPI a vytvorí izolovanú [zostavu NumPy](https://numpy.org/doc/stable/building/) s interným LAPACK bez externého BLAS. Meson aktivuje prostredie Visual Studia a vyžaduje kompilátor MSVC pre C aj C++. Automatická voľba MinGW na Windows v CI viedla k pádu pri importe. Týmto zostavením odpadá pôvodná knižnica OpenBLAS so staticky pripojenou libquadmath. Overili sme konfiguráciu, riešenie sústavy rovníc a zhodu 13 pribalených rozšírení s vlastnou zostavou. Oznámenia zahŕňajú LAPACK a libdivide. Pole `numpy_build` eviduje zdroj, parametre a súčty. Pri zmene zostavy odstráňte odkaz `.cache/numpy-overlay.txt` a zostavte znova. Výkon rozsiahlych maticových operácií sa môže líšiť.

**Hranice auditu.** Nepublikujte tento inventár ako doklad pre inú zostavu. Python nemá úplný zámok tranzitívnych závislostí. Voliteľné modely GGUF, Whisper, doplnkové prostredia, obrazy Docker a ich systémové balíky nie sú súčasťou NSIS. Pri ich samostatnej distribúcii treba audit rozšíriť o konkrétne artefakty a licencie váh. Podmienky služieb a registrov sa posudzujú osobitne.

## Reprodukcia

Po zostavení v tom istom prostredí spustite z koreňa `.venv-vulkan/Scripts/python.exe scripts/audit_licenses.py --full`. Príkaz používa Cargo s uzamknutými verziami, môže stiahnuť balíky iných platforiem a aktualizuje inventár aj licenčný text v pracovnom adresári servera. Ak sa text zmení, inštalátor znovu zostavte a pretestujte. Bez `--full` sa vytvorí iba pracovný inventár pre Windows v `.cache/windows-licenses.json` a licenčný text. Skontrolujte aj súbory mimo automaticky rozpoznaných vzorov a zmeny licenčných podmienok.
