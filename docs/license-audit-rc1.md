# Audit licencií 1.0.0-rc.1

**Rozhodnutie k 30. 12. 2026 – pozastaviť verejné šírenie EXE.** Technická kontrola pokrýva lokálny Windows x64 balík, zámky závislostí a prostredie zostavenia. Oprávnenie na redistribúciu nemožno potvrdiť iba z názvov licencií. [Výsledky inštalácie](release-1.0.0-rc.1.md)

## Rozsah a dôkazy

[Inventár](license-inventory.json) uvádza 801 záznamov. Počíta aj duplicitné umiestnenia, zostavovacie nástroje a iné platformy. Sekcia `server_files` uvádza SHA-256 všetkých 154 súborov lokálneho adresára servera vrátane 14 DLL, 46 PYD a licenčných textov. Hash EXE je v [protokole](windows-rc1.json). Archívy PyInstalleru a statické knižnice môžu obsahovať ďalší kód. Zoznam súborov nie je dôkazom pôvodu každej statickej súčasti.

| Oblasť | Počet | Zistenia |
| --- | ---: | --- |
| Projekt | 1 | [MIT](../LICENSE) pokrýva vlastný kód. |
| npm | 46 + 297 vývojových | Zámok obsahuje licencie pri všetkých závislostiach. Pribalené texty pokrývajú aj možné nepoužité produkčné balíky. Vývojové dáta caniuse-lite deklarujú CC-BY-4.0. |
| Cargo | 224 Windows + 159 ostatných | Vrátane zostavovacích závislostí. Alternatívne licencie ostávajú v pôvodnom vyjadrení. Pri výraze AND treba preveriť obe časti. |
| Python | 42 + 1 runtime | Celé prostredie vrátane testovacích nástrojov. CPython obsahuje aj oznámenia tretích strán. |
| Balenie | 9 + 12 vnorených | NSIS, PyInstaller a jeho nástroje vrátane pomocných modulov setuptools. Autocommand deklaruje LGPLv3 v prostredí zostavenia. V lokálnych zoznamoch PyInstalleru (*.toc) sme ho nenašli. |
| Natívne súčasti | 6 | Vulkan Loader, Vulkan Headers, SPIRV-Headers, llama.cpp, jeho vnorené oznámenia a OpenSSL. Ďalšie licencie sú vnorené v oznámeniach Pythonu a NumPy. |
| Voliteľné | 4 | Priame deklarácie faiss-cpu, sentence-transformers, redis a celery z PyPI. llama-cpp-python je už v prostredí. |

## Opravy a kontrola

- Zostavenie cez [skript](../scripts/build_desktop.ps1) pred balením vytvára `server/THIRD-PARTY-NOTICES.txt`. Obsahuje aj MIT projektu. Inštalačné skúšky vyžadujú neprázdny súbor. Zámky npm a Cargo kontroluje [test](../backend/tests/test_release.py).
- Pri chýbajúcich textoch dopĺňame [zdrojové licencie](../licenses/) pre alloc-stdlib a tri balíky webview2-com. Obe revízie webview2-rs mali identický licenčný súbor. Pre selectors používame rovnaký text MPL 2.0 z inej deklarovanej MPL závislosti. Pridali sme tiež licencie llama.cpp, OpenSSL, NSIS a historický text LGPL 2.1 pre predošlú zostavu.
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) má výnimku pre bootloader. Pre hooks sú priložené samostatné podmienky.

## Pôvod a kontrola balíka

[Kontrola pôvodu](../scripts/provenance.py) porovnáva súbory bajt po bajte s obsahom [uzamknutých archívov](../scripts/binary-sources.json). Prvé spustenie vyžaduje internet. Zmena zdroja, odtlačku alebo obsahu vyžaduje preskúmanie pred aktualizáciou zoznamu. Pri nezhode nepoužívajte ani už vytvorené EXE.

| Súčasti servera | Počet | Porovnanie |
| --- | ---: | --- |
| CPython 3.12.10 | 24 | [Windows embeddable x64](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) vrátane OpenSSL, SQLite a libffi |
| Natívne rozšírenia PyPI | 15 | Desať wheelov. Odtlačky z metadát jednotlivých vydaní PyPI |
| llama_cpp_python | 12 | Šesť DLL a šesť importných knižníc z lokálnej kompilácie |
| NumPy | 13 | Zhodné s lokálnou zostavou zo zdrojov |
| Vulkan Loader | 2 | Dve zhodné kópie z lokálneho CMake zostavenia |

**Vlastná zostava Vulkan.** [Zostavovací skript](../scripts/build_llama.py) overí [zdrojový archív 0.3.38](https://pypi.org/project/llama-cpp-python/0.3.38/#files) so SHA-256 `0570c9736b5e2a239b651da18687238eeba7fc2369dcdfd8cbb009dc1321e23f`. Kontroluje revízie uvedené v archíve pre [Python väzbu](https://github.com/abetlen/llama-cpp-python/tree/12b4de4141a7419080b451b8254a21abc99fb97f) a [llama.cpp](https://github.com/ggml-org/llama.cpp/tree/f5e6915c28f10330885fcb9243a93ae98d3115ab) aj šesť licenčných textov. Porovnali sme 4 621 bežných súborov pod vendor/llama.cpp s [archívom revízie](https://codeload.github.com/ggml-org/llama.cpp/tar.gz/f5e6915c28f10330885fcb9243a93ae98d3115ab). Všetky sa zhodujú, navyše je iba súbor .git. CMake hlásil f5e6915-dirty. Skript preto kontroluje aj odtlačok usporiadaného zoznamu ciest a SHA-256 súborov. Závislosť vydania od cudzieho Vulkan wheelu tým odpadla. Na kompiláciu slúži [LunarG Vulkan SDK 1.4.370.0](https://vulkan.lunarg.com/license/). Nástroje SDK do aplikácie nepribaľujeme. Prenosná knižnica vulkan-1.dll sa naďalej zostavuje zo zdrojov Khronos. Hlavičky SPIR-V od Khronos majú vlastné oznámenia. V inventári je záznam `llama_build` a CI ukladá príslušný artefakt `llama-build`. Kontrola zahŕňa 21 externých archívov zo zoznamu binary-sources.json a samostatne zdrojový archív llama-cpp-python. Inštalátor SDK kontroluje CI podľa SHA-256. Odtlačok miestneho wheelu platí pre konkrétny beh. Záznam nie je podpísaná atestácia a nezaručuje bitovo totožnú opakovanú kompiláciu.

**Balenie.** Skript pripraví z overeného archívu nový adresár NSIS 3.13 a nastaví NSIS_PATH aj vyhľadávaciu cestu iba počas zostavenia. Predchádzajúci beh CI našiel systémový NSIS mimo kontrolovaného adresára a kontrola ho odmietla. Lokálne sme pri opakovaní sledovali oba procesy makensis.exe z overeného adresára. Overujeme vstupný bootloader PyInstalleru pred úpravami podľa wheelu 6.16.0, súbory nástroja [NSIS 3.13](https://github.com/tauri-apps/binary-releases/releases/tag/nsis-3.13) vrátane zásuvných modulov podľa archívu Tauri a [nsis-tauri-utils 0.6.1](https://github.com/tauri-apps/nsis-tauri-utils/releases/tag/nsis_tauri_utils-v0.6.1) pre x86 Unicode. Oznámenia obsahujú COPYING a MIT doplnku. Lokálny vygenerovaný installer.nsi používa downloadBootstrapper s prázdnymi cestami k pribalenému runtime a bootstrapperu. Pri chýbajúcom WebView2 je potrebná sieť na [stiahnutie od Microsoftu](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution). Toto posúdenie neplatí pre vložený offline inštalátor.

**Zdrojové súbory MPL 2.0.** K EXE vždy priložte `.cache/MPL-sources.zip` z toho istého zostavenia. Archív obsahuje SHA256SUMS, pôvodné zdroje certifi z PyPI a cssparser, cssparser-macros, dtoa-short, option-ext a selectors podľa Cargo.lock. V CI stiahnite artefakt MPL-sources a priložte vnútorný ZIP. Príjemca nájde odkazy a odtlačky aj v THIRD-PARTY-NOTICES.txt. Pri úpravách závislostí treba poskytnúť aj ich zmenené zdroje podľa [Mozilla FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/).

## Zmena redistribúcie

**Microsoft.** Z balíka sme odstránili 44 lokálnych kópií API set a UCRT aj štyri DLL Visual C++. Používame [UCRT vo Windows](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment) a samostatný [Visual C++ v14 x64 od Microsoftu](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). NSIS kontroluje prítomnosť štyroch súborov, nie ich verzie. Pri chýbajúcej závislosti skončí s kódom 42. Do verejného balíka nepridávajte ani samostatný inštalátor VC++ bez posúdenia [práva na redistribúciu](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files).

**NumPy 1.26.4.** [Skript](../scripts/redistribution.py) overí SHA-256 zdrojov z PyPI a vytvorí izolovanú [zostavu NumPy](https://numpy.org/doc/stable/building/) s interným LAPACK bez externého BLAS. Meson aktivuje prostredie Visual Studia a vyžaduje kompilátor MSVC pre C aj C++. Automatická voľba MinGW na Windows v CI viedla k pádu pri importe. Týmto zostavením odpadá pôvodná knižnica OpenBLAS so staticky pripojenou libquadmath. Overili sme konfiguráciu, riešenie sústavy rovníc a zhodu 13 pribalených rozšírení s vlastnou zostavou. Oznámenia zahŕňajú LAPACK a libdivide. Pole `numpy_build` eviduje zdroj, parametre a súčty. Pri zmene zostavy odstráňte odkaz `.cache/numpy-overlay.txt` a zostavte znova. Výkon rozsiahlych maticových operácií sa môže líšiť.

**Hranice auditu.** Nepublikujte tento inventár ako doklad pre inú zostavu. Python nemá úplný zámok tranzitívnych závislostí. Voliteľné modely GGUF, Whisper, doplnkové prostredia, obrazy Docker a ich systémové balíky nie sú súčasťou NSIS. Pri ich samostatnej distribúcii treba audit rozšíriť o konkrétne artefakty a licencie váh. Podmienky služieb a registrov sa posudzujú osobitne.

## Reprodukcia

Po zostavení overte balík cez `.venv-vulkan/Scripts/python.exe scripts/provenance.py`. V tom istom prostredí spustite z koreňa `.venv-vulkan/Scripts/python.exe scripts/audit_licenses.py --full`. Príkaz používa Cargo s uzamknutými verziami, môže stiahnuť balíky iných platforiem a aktualizuje inventár aj licenčný text v pracovnom adresári servera. Ak sa text zmení, inštalátor znovu zostavte a pretestujte. Bez `--full` sa vytvorí iba pracovný inventár pre Windows v `.cache/windows-licenses.json` a licenčný text. Skontrolujte aj súbory mimo automaticky rozpoznaných vzorov a zmeny licenčných podmienok.
