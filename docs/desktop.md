# Desktop pre Windows x64 · 1.0.0-rc.1

Pred inštaláciou použite aktuálny [Microsoft Visual C++ Redistributable v14 x64](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/). Pri chybe 42 ho nainštalujte a spustite inštalátor aplikácie znova. Pri prvom zostavení treba MSVC a prístup na PyPI pre NumPy.

[Stav RC a obmedzenia distribúcie](release-1.0.0-rc.1.md). Licenčné texty sú v priečinku server v súbore THIRD-PARTY-NOTICES.txt.

## Prvé spustenie

Lokálny inštalátor NSIS je v priečinku frontend/src-tauri/target/release/bundle/nsis. Vyžaduje WebView2 a inštaluje sa pre aktuálneho používateľa. Nie je podpísaný certifikátom vydavateľa. Pred distribúciou overte pôvod balíka. Repozitár obsahuje zdroje, bez inštalátora, modelov, profilov a kľúčov.

Aplikácia Tauri spúšťa vlastný zabalený backend s náhodným portom na 127.0.0.1. Každé spustenie má samostatnú adresu a podpisový kľúč relácie. Po zatvorení okna sa server ukončí. Lokálnu webovú databázu desktop automaticky nepreberá. Pri prvom štarte vytvorte účet správcu. Po každom spustení sa prihláste. Sprievodca sa prvý raz zobrazí po prihlásení, neskôr ho otvoríte na karte Počítač. Dve súbežné inštancie nesmú používať rovnaký profil.

Údaje sú v %LOCALAPPDATA%\\SuperMagnet. Databáza app.db a zálohy obsahujú citlivé informácie. Zabezpečte svoj účet Windows a úložisko. Modely vložte do podpriečinka models, obnovte zoznam, zvoľte súbor GGUF a počet vlákien. Pri vypnutom Vulkane sa využije CPU. Uloženie sa prejaví po reštarte. Ak načítanie modelu spôsobí pád, pri ďalšom štarte sa model vynechá. Skontrolujte diagnostiku v Prehľade. Bez modelu pracuje asistent v simulácii. Hlavička GGUF nepotvrdzuje bezpečnosť ani úplnosť súboru.

## Obnova a aktualizácie

Správca môže vytvoriť samostatnú kópiu SQLite v backups. Vyberte zálohu podľa času UTC, potvrďte obnovu a reštartujte aplikáciu. Pred reštartom ju možno zrušiť. Záloha musí prejsť kontrolou SQLite, obsahovať správcu a od výberu sa nesmie zmeniť. Pri obnove sa vytvorí aj kópia stavu pred obnovou. Prerušená požiadavka sa automaticky neopakuje. Skontrolujte stav a podľa potreby ju zadajte znova. Záloha vracia aj používateľské účty a heslá platné v danom okamihu. Neobnovuje externé služby, modely, vektorový index ani súbory mimo SQLite.

Pred aktualizáciou zálohujte databázu a zatvorte aplikáciu. Voliteľná kontrola vydaní po prihlásení alebo na vyžiadanie kontaktuje verejný GitHub API projektu bez kontaktov, tokenov a obsahu databázy. Pri nedostupnom alebo súkromnom vydaní sa verzia nedá overiť. Použite iba dôveryhodný inštalátor. Automatická inštalácia a podpisovanie balíkov nie sú zapnuté. Pred zmenou zaznamenanej verzie schémy server vytvorí ďalšiu kópiu SQLite. Plánovač odosielania sa nespúšťa spolu s desktopom.

## Zostavenie z koreňa projektu

Vyžaduje sa Python 3.12 x64 s prostredím pre zostavenie, Node.js, npm, Rust MSVC so stabilným toolchainom, Visual Studio Build Tools 2022, CMake 3.22.1 alebo novší, Git a WebView2. Na zostavenie je potrebné sieťové pripojenie. Python väzba aj llama.cpp sa kompilujú zo zdrojového archívu PyPI. Na vývojovom počítači sa vyžaduje [Vulkan SDK 1.4.370.0](https://vulkan.lunarg.com/sdk/home) s nástrojom glslc a hlavičkami SPIR-V. Po inštalácii otvorte nový terminál a skontrolujte premennú VULKAN_SDK. Podporovaný je aj [režim copy_only](https://vulkan.lunarg.com/doc/view/latest/windows/getting_started.html) v `.cache/sdk/1.4.370.0`. Pri nenastavenej premennej skript najprv hľadá túto lokálnu kópiu. Koncový používateľ SDK nepotrebuje. Skript zostaví prenosnú knižnicu vulkan-1.dll z pripnutých revízií Vulkan-Loader a Vulkan-Headers v1.4.321 od Khronos a pribalí ju s licenciami. Ovládač grafiky zostáva súčasťou systému.

~~~powershell
py -3.12 -m venv .cache/release
.cache/release/Scripts/python -m pip install -r backend/requirements.txt diskcache==5.6.4 jinja2==3.1.6
npm.cmd ci --prefix frontend
./scripts/build_desktop.ps1 -Venv .cache/release
~~~

Stavba predvolene kompiluje nový wheel. Pri opakovanom lokálnom balení možno použiť parameter `-ReuseLlamaBuild` po úspešnej kompilácii v rovnakom prostredí. Kontrola porovná záznam, odtlačok a 12 natívnych súborov. CI vždy kompiluje od začiatku.

Skript vytvorí ikonu, lokálne zabalí Python cez PyInstaller, otestuje zabalený server s dočasnou databázou, zostaví React a Rust a vytvorí NSIS EXE. Adresáre frontend/src-tauri/server a .cache/pybuild sú generované výstupy a pri zostavení sa prepisujú. Nevkladajte do nich dáta. Testy backendu spustíte z backend cez python -m pytest. Linuxové CI nenahrádza test inštalátora vo Windows.

## Sprint 11 – akceptačný test inštalátora

Na testovacom účte Windows bez predchádzajúcej inštalácie použite z koreňa projektu skript scripts/test_installer.ps1 s parametrom -Sha256 a dôveryhodným súčtom lokálne zostaveného EXE. Test vyžaduje zodpovedajúce zostavené súbory v target/release, WebView2 a prostredie .venv-vulkan. Spustí skutočný NSIS pre aktuálny účet bez odkazov. Pri existujúcej registrácii alebo histórii inštalácie sa zastaví. Nepoužívajte ho na testovanie neznámych balíkov. Kontrolný súčet nie je podpisom vydavateľa.

Test porovná rozbalené súbory so zostavou okrem generovaného odinštalátora, vyhľadá známe názvy súkromných súborov a preverí spustenie servera, autentifikáciu, uloženie nastavení, zrušenie obnovy, opätovnú obnovu pri štarte a zachovanie predchádzajúceho stavu. Odinštaluje iba identifikovanú testovaciu kópiu a overí odstránenie registračného záznamu. Ak NSIS ponechá cestu k dočasnému priečinku, odstráni ju iba po overení obsahu a pôvodu.

[Overenie verzie 1.0.0](release-1.0.0.md) zahŕňa aj obnovu zálohy z predošlej verzie. Lokálne prešiel negatívny test nesprávneho súčtu aj test balíka 0.10.0 x64 na Windows 11 Pro. Skúška na čistom obraze Windows bez vývojárskych nástrojov, podpisovanie, bezpečnostný audit a aktualizácia medzi dvoma publikovanými verziami ostávajú otvorené.

## Slovenské hovory

Pred spustením nastavte WHISPER_CLI na cestu k whisper-cli.exe, WHISPER_MODEL na cestu k viacjazyčnému ggml-small.bin a WHISPER_LANGUAGE na sk. Pre rôzne jazyky ponechajte auto. [Výsledky a hranice merania](release-1.0.0.md#slovenský-prepis).

## Účty Google

1. V [Google Cloud](https://console.cloud.google.com/) povoľte Gmail API, Google Sheets API a Google Docs API. Nastavte obrazovku súhlasu a pri testovacom režime pridajte svoj účet medzi testovacích používateľov.
2. Stiahnite JSON klienta OAuth typu **Desktop app**. Ako správca otvorte **Počítač → Účty Google → Nastaviť Google OAuth → Mám súbor JSON**. Vyberte vlastný súbor do 64 KiB. Aplikácia odmietne webového klienta. Údaje `installed.client_id` a `installed.client_secret` uloží lokálne do `%LOCALAPPDATA%\SuperMagnet\google-desktop.json`. Chráňte oba súbory pred zdieľaním a nezaraďujte ich do Gitu. Konfigurácia klienta je v čitateľnom formáte, tokeny sa šifrujú samostatne.
3. Po potvrdení importu môžete hneď pokračovať bez reštartu. Ak potrebujete nahradiť konfiguráciu, najprv zrušte prebiehajúci súhlas a odpojte aktívne účty podľa postupu nižšie. V časti **Nahradiť konfiguráciu Google** vyberte nový súbor. Neplatný import pôvodné nastavenia zachová.
4. V časti **Počítač → Účty Google** vyberte Gmail alebo spoločné pripojenie Sheets a Docs. Gmail je dostupný aj v časti **Pošta**. Každé pripojenie schváľte samostatne v systémovom prehliadači. Gmail požaduje čítanie, tvorbu konceptov a odosielanie. Export potrebuje prístup k tabuľkám a dokumentom.
5. Aplikáciu nechajte otvorenú. [Google OAuth pre desktop](https://developers.google.com/identity/protocols/oauth2/native-app) používa lokálny návrat na náhodnom porte a PKCE. Kód nekopírujte ani nezdieľajte návratovú adresu. Po návrate skontrolujte stav v aplikácii. Po desiatich minútach začnite znova. Zrušením rozpracovanej zmeny účtu zostáva pôvodné pripojenie zachované.

Na odobratie prístupu zrušte povolenie aplikácie v účte Google. Môže to ovplyvniť obe služby. Po zatvorení aplikácie odstráňte príslušné šifrované súbory `.desktop-gmail-*.enc` alebo `.desktop-export-*.enc` z profilu. Zachovajte kľúč `.enc_key`. Stav pripojenia sám osebe nepotvrdzuje úspešný prenos údajov.
