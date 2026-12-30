# Super magnet na klientov 1.0.0 · kandidát na vydanie

Balík pre Windows x64 je pripravený na lokálnu akceptáciu. Nie je podpísaný certifikátom vydavateľa. Verejné produkčné vydanie ani automatická inštalácia aktualizácií neprebehli.

## Použitie

1. Pred aktualizáciou otvorte Počítač, vytvorte zálohu a ukončite aplikáciu. Pri zatvorenom serveri skopírujte celý priečinok %LOCALAPPDATA%\SuperMagnet na chránené miesto. Obsahuje aj účty a lokálne nastavenia.
2. Skontrolujte pôvod balíka a SHA-256. Spustite inštalátor pre aktuálny účet Windows. Vyžaduje WebView2. Podrobný postup je v [návode](desktop.md).
3. Pri aktualizácii sa prihláste pôvodným účtom. Pri novej inštalácii vyberte Prvý účet. Na karte Počítač nastavte lokálny model. Po reštarte skontrolujte Prehľad. Ak model chýba, aplikácia používa simuláciu.
4. V Kontaktoch vytvorte skúšobnú firmu, zmeňte fázu v Kanbane a overte Reporty. Pozrite [obchodné rozhranie](rozhranie.md), [pravidlá komunikácie](komunikacia.md) a [plánovač](planovac.md). Pripojenie pošty a skutočné odosielanie nie sú potrebné na overenie desktopu.
5. Pri návrate k starším údajom zvoľte na karte Počítač zálohu podľa času UTC. Potvrďte obnovu a reštartujte aplikáciu. Skontrolujte účty aj kontakty. Obnova SQLite nemení verziu programu. Pri návrate k staršiemu programu pracujte s kópiou pôvodného profilu.

## Lokálne overenie

Súbor Super magnet na klientov_1.0.0_x64-setup.exe má vedľa seba súbor .sha256. Súčet platí iba pre jednu zostavu a nenahrádza podpis. Prenosná knižnica vulkan-1.dll je potrebná aj pre režim CPU pri použitej väzbe llama.cpp. Zostavenie porovná jej kontrolný súčet a test overí prítomnosť po inštalácii.

- Windows 11 Pro, Python 3.12. Backend 142 úspešných testov, jedno upozornenie Starlette na budúcu zmenu testovacieho klienta. Prešli aj Rust, ESLint, TypeScript a Vite.
- Inštalácia NSIS pod aktuálnym používateľom, overenie obsahu, samostatný server, test obnovy a odinštalovanie v dočasnom priečinku. V okne Tauri prešli registrácia, sprievodca, uloženie nastavení, záloha a prehľad.
- Skript scripts/test_upgrade.py očakáva dve cesty k server.exe v poradí 0.10.0 a 1.0.0. So syntetickým profilom prešli prihlásenie pôvodným účtom, odmietnutie starej relácie, kontrola profilu a fázy, obnova pôvodnej zálohy a dva štarty. Neskúšala sa inštalácia cez už používaný produkčný profil.
- Edge overil Kanban, export reportov, vetvy, poradie krokov, kampane bez doručenia, režimy zobrazenia a odhlásenie. Chromium skontrolovalo 12 stavov v štyroch veľkostiach. Zabalený server načítal Qwen3 8B Q4_K_M a vygeneroval 20 tokenov. Nie je to nové meranie presunu vrstiev GPU.
- Pri 20 000 syntetických kontaktoch na tom istom PC a v rovnakom prostredí porovnávací test zmeral 1,801 s a 31,85 MiB pred úpravou a 0,497 s a 2,15 MiB po nej. Ide o jednotlivé merania alokácií Pythonu cez tracemalloc, bez sieťového prenosu. SHA-256 výsledkov bol rovnaký. Export nad 512 KiB používa aj dočasný súbor a dokončí čítanie pred odosielaním, aby pomalý klient neblokoval zápisy.

## Kontrola závislostí a hranice overenia

V samostatnom prostredí vydania pip check prešiel. pip-audit po aktualizácii nehlásil známe zraniteľnosti. npm audit hlásil nulu. Staršie prostredie .venv-vulkan sa nemenilo. Pre nové zostavy použite čisté prostredie s aktuálnym backend/requirements.txt a overenou väzbou Vulkan. Skripty zostavenia a testu prijímajú parameter -Venv s cestou vzhľadom na koreň projektu.

Výsledok auditu Rust je nižšie. Audit závislostí nenahrádza kompletný bezpečnostný audit.

[Aktualizácia 0.10.0 → 1.0.0 v Sandboxe](windows-acceptance.md) aj čistá inštalácia opraveného balíka prešli s lokálnymi inštalátormi. Staršia aplikácia použila vlastnú knižnicu VCRUNTIME140.dll z priečinka servera.

Pred verejnou distribúciou zostáva podpis, samostatná skúška na Windows Home alebo Pro mimo Sandboxu a overenie aktualizácie medzi publikovanými inštalátormi. Správy neboli reálne odoslané. Živé OAuth, Gmail, SMTP, IMAP, Google Sheets a Docs neboli v tomto behu overené. Nevystavujte lokálne API verejne.

## Testy desktopu

Validácia lokálnej adresy servera sa testuje cez cargo test --lib bez inicializácie grafickej aplikácie. Zostavenie Tauri, skúška zabaleného servera a inštalačný test prebiehajú samostatne. Test knižnice neoveruje spustenie okna WebView2.

Test porovnáva nainštalovaný server priamo s výstupom PyInstalleru v priečinku frontend/src-tauri/server a aplikáciu s výstupom Tauri v target/release.

## Záverečná skúška lokálnych modelov

Pri prázdnom WHISPER_MODEL zostáva prepis označený ako simulácia. Ak je nastavený, backend spúšťa WHISPER_CLI s automatickým rozpoznaním jazyka, pokiaľ nie je nastavené WHISPER_LANGUAGE=sk. Pri nedostupnom modeli, chybe programu alebo prázdnom výstupe vráti HTTP 503. Skontrolujte cesty a vyskúšajte platný súbor WAV. Chybný súbor nevytvoril fiktívny rozhovor.

V samostatnom prostredí Python 3.12 prešli ďalšie dva testy. Pri bežnom behu sa bez premenných preskočia. V koreňovom priečinku spustite `python -m pytest backend/tests/test_local_models.py -v` a skontrolujte, že oba testy prešli.

- Pre prepis nastavte SMK_TEST_WHISPER na whisper-cli.exe (whisper.cpp v1.7.6), SMK_TEST_MODEL na ggml-tiny.bin a SMK_TEST_AUDIO na samples/jfk.wav z toho istého projektu. Prešiel aj samostatný test zabaleného servera s externým Whisperom a poškodeným WAV. Anglická vzorka nemeria presnosť slovenských hovorov.
- Nastavte SMK_TEST_MINILM na lokálny adresár sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (e8f8c211226b894fcb81acc59f3b34ba3efd5f42) a HF_HUB_OFFLINE na 1. Overené s faiss-cpu 1.16.1, sentence-transformers 6.3.0 a torch 2.16.0+cpu. Test obnoví index z disku, porovná skóre s NumPy a skontroluje poradie dvoch slovenských dokumentov. Knižnica hlási budúce premenovanie metódy na zistenie rozmeru vektora. Tento profil sa líši od requirements-llm.txt. Neurónový model a FAISS neboli súčasťou EXE.
- Pred zmenou rozmeru vektorov zálohujte pôvodný index a vytvorte nový z pôvodných dokumentov.

## RustSec a Tauri 2

Pred migráciou hlásil cargo-audit sedem upozornení (chrono, fxhash, instant, proc-macro-error, glib, rand a tao). Tauri a jeho CLI sú teraz vo verzii 2.13.1. V novom Cargo.lock je glib 0.22.11 a tao 0.38.0. Zvyšných päť balíkov už v tomto strome nie je. Audit 384 závislostí s 1 701 záznamami RustSec prešiel bez výnimiek a upozornení. Opakovanie z koreňa projektu s cargo-audit 0.23.0 na PATH:

```powershell
cargo audit --deny warnings --file frontend/src-tauri/Cargo.lock
```

Zostáva rovnaký identifikátor, názov EXE, inštalácia pre aktuálneho používateľa a pôvod HTTPS vo WebView2. Server sa hľadá v adresári zdrojov aplikácie. Chybu štartu hlási natívne okno Windows bez pridania oprávnení pre webové rozhranie.

Pri inštalácii Tauri zmení v hlavnom EXE označenie __TAURI_BUNDLE_TYPE_VAR_UNK na __TAURI_BUNDLE_TYPE_VAR_NSS. Test vyžaduje jediný pôvodný výskyt a porovnáva celý výsledok bajt po bajte. Ostatné súbory naďalej porovnáva cez SHA-256.

## Slovenský prepis

Test prebehol lokálne cez whisper.cpp v1.7.6 na CPU bez nahrávok zákazníkov. Tri syntetické rozhovory nahovoril jediný hlas Microsoft Filip (sk-SK), WAV mono 16 kHz, 16 bitov. Obsahovali žiadosť o ponuku, zmenu termínu a odmietnutie kontaktu. Vzorka prirodzenej reči obsahovala prvých šesť nahrávok podľa dev.tsv zo [slovenskej časti Google FLEURS](https://huggingface.co/datasets/google/fleurs/tree/main/data/sk_sk). Ide o dve čítané vety vo viacerých podaniach. Ani jedna skupina nemeria presnosť telefonátov so šumom a prekrývaním hlasov.

| Model a jazyk | Syntetické rozhovory | Prirodzená čítaná reč |
|---|---:|---:|
| tiny, auto | 37/56 (66,1 %) | 67/81 (82,7 %) |
| small, auto | 10/56 (17,9 %) | 40/81 (49,4 %) |
| small, sk | 10/56 (17,9 %) | 28/81 (34,6 %) |

WER je súčet vložení, vynechaní a zámen slov delený počtom referenčných slov. Ignorujeme interpunkciu a veľkosť písmen. Diakritika a rozdiely medzi číslicami a slovami sa počítajú. Small zachoval odmietnutie ďalšieho kontaktu, tiny ho skomolil. Pri výhradne slovenských hovoroch odporúčame small a sk. Pred obchodným rozhodnutím overte význam a termíny ručne.

Na zopakovanie pripravte v jednom priečinku dvojice 01.wav a 01.txt atď. Referencie uložte v UTF-8. Skript vypisuje iba poradie, počty chýb a čas. Modely, zvuk a prepisy sa do Git nepridávajú.

```powershell
$env:WHISPER_LANGUAGE = 'sk'
python scripts/benchmark_slovak.py C:\test\hovory --model C:\modely\ggml-small.bin --cli C:\whisper\whisper-cli.exe
```

Pre desktop nastavte WHISPER_MODEL a WHISPER_CLI na absolútne cesty spolu s WHISPER_LANGUAGE pred spustením aplikácie. Bez voľby jazyka zostáva auto. Modely ani whisper-cli nie sú súčasťou inštalátora.

## Oddelená inštalácia Windows

Úloha windows zostaví EXE, overí SHA-256 a SignTool. Na jeden deň uloží nepodpísaný inštalátor a testovací skript ako testovací artefakt Actions. Úloha windows-fresh preberá konkrétny artefakt a očakávaný súčet nezávisle z výstupu prvej úlohy. Beží na novej virtuálnej inštancii Windows Server 2025 bez checkoutu a bez prípravy Pythonu, Node.js či Rustu. Obraz GitHubu obsahuje vývojárske nástroje. Pri spustení aplikácie test obmedzí PATH na systémové adresáre. Ide o samostatný test nasadenia, nie dôkaz správania na čistom Windows 11.

Na jednorazovom Windows 11 s WebView2 a bez existujúcej inštalácie stačí preniesť EXE a scripts/test_clean_windows.ps1. Použite súčet konkrétneho balíka získaný dôveryhodným kanálom.

```powershell
./test_clean_windows.ps1 -Installer ./setup.exe -Sha256 $hash
```

Test vykoná tichú inštaláciu pre aktuálneho používateľa. V dočasnom profile vytvorí účet a kontakt cez lokálne API nainštalovaného servera. Po reštarte sa prihlási a overí totožnosť kontaktu. Dvakrát kontroluje proces WebView2 a databázu, potom odinštaluje skúšobnú kópiu. Profil s fiktívnymi dátami zostáva v TEMP až do vyčistenia prostredia. Samotný test procesov nehodnotí vykreslenie obrazovky. Lokálne na Windows 11 Pro s vývojárskymi nástrojmi test prešiel.

## Podpis vydavateľa

[Code signing policy](code-signing-policy.md) · [Bezplatné možnosti a podklady k žiadosti](oss-signing.md)

SignPath Foundation zatiaľ projekt neschválila. Pred podaním treba doložiť vydanie Windows EXE, reputáciu, roly a licencie pribalených súčastí.

**30. 12. 2026 · Verejný podpis zatiaľ chýba.** V oboch osobných úložiskách Windows bolo nula použiteľných certifikátov na podpis kódu. [Výsledky skúšky](windows-signing-test.json) platia len pre testovaciu kópiu. Tá prešla čistou inštaláciou a aktualizáciou z 0.10.0 v samostatných offline reláciách Windows 11 Enterprise 26100. Pôvodný inštalátor zostáva nepodpísaný.

### Skúška bez certifikátu vydavateľa

Po nastavení `$hash` na nezávisle overený SHA-256 nepodpísaného balíka spustite `./scripts/test_signing.ps1 -Sha256 $hash`. Test používa [SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool) zo súpravy Windows SDK. Dočasný neexportovateľný kľúč a certifikát vytvorí v CurrentUser/My a po podpise kópie ich odstráni. Nemení dôveryhodné korene. Overí odmietnutie testovacieho certifikátu aj zmenu jedného bajtu. Ako kladnú vzorku kontroly podpisu a časovej pečiatky použije podpísaný súbor SignTool zo SDK. Vlastný testovací podpis časovú pečiatku nemá.

Windows CI spúšťa túto skúšku bez produkčného kľúča. Testovacia kópia sa štandardne odstráni. Na lokálnu skúšku v Sandboxe použite `-KeepCopy` a cestu aj súčet z výstupu TEST ONLY. Súbor z priečinka `.cache/test-sign-*` nedistribuujte. Po prerušení procesu skontrolujte, či v osobnom úložisku nezostal certifikát s názvom SuperMagnet TEST ONLY.

### Podpis pre distribúciu

Z koreňa projektu použite PowerShell a SignTool z Windows SDK. Do premennej $hash vložte vopred overený SHA-256 nepodpísaného NSIS balíka. Kontrola nič nepodpisuje a môže úspešne skončiť aj s nulovým počtom certifikátov.

```powershell
./scripts/sign_release.ps1 -Check -Sha256 $hash
./scripts/sign_release.ps1 -Sha256 $hash -Thumbprint $thumbprint -TimestampUrl $tsa
```

Pri certifikáte v LocalMachine/My pridajte k obom príkazom `-MachineStore`. Kontrola vypíše počet časovo platných kandidátov so súkromným kľúčom. Samotný počet nezaručuje dôveryhodnosť ani prístup ku kľúču.

Druhý príkaz vyžaduje odtlačok dôveryhodného certifikátu na podpis kódu s dostupným súkromným kľúčom v CurrentUser/My a HTTPS adresu časovej autority vydavateľa. Nikdy nevkladajte kľúč ani heslo do Git. Skript podpisuje iba kópiu inštalátora pomocou SHA-256, žiada časovú pečiatku, overuje podpis, odtlačok a pečiatku a až potom sprístupní .cache/signed-1.0.0 s novým súčtom. Existujúci výstup neprepíše. Vnútorné EXE tým nezískajú vlastný podpis. Pri zlyhaní nepoužívajte pracovný priečinok sign-*. Pred distribúciou zopakujte akceptáciu s podpísaným EXE a jeho novým súčtom.

Na nezávislom počítači so SDK overte kópiu bez súkromného kľúča. Premenné predstavujú cestu k podpísanému EXE, očakávaný SHA-256 podpísaného súboru a vopred potvrdený odtlačok certifikátu vydavateľa. Hodnoty nezískavajte iba zo skúmaného súboru.

~~~powershell
./scripts/sign_release.ps1 -VerifyFile $signedExe -Sha256 $signedHash -Thumbprint $thumbprint
~~~

Kontrola musí potvrdiť podpis, vydavateľa aj časovú pečiatku. Dôvera závisí od úložiska overujúceho počítača. Živý podpis vydavateľa a služba časových pečiatok zostávajú neoverené.

Lokálne prešla kontrola vstupu a SignTool. Nesprávny súčet aj neexistujúci certifikát boli odmietnuté. V úložisku chýba podpisový certifikát. Podpis, časová pečiatka a pozitívne overenie podpisu preto neprebehli.

## Integračná skúška

Zabalený server v izolovanom profile pre IČO 31333532 úspešne obnovil údaje z RPO, RÚZ aj ORSR (HTTP 200). Tri priame konektory vrátili ESET, spol. s r.o. Pri iných IČO sa vyskytli aj HTTP 503, timeout a viaceré výsledky. Nejednoznačné údaje sa nemajú automaticky vyberať. Testy lokálneho prepisu, MiniLM a FAISS prešli samostatne. Gmail, Sheets a Docs hlásili sandbox. Živé overenie pošty a Google vyžaduje nakonfigurované účty. Test neodoslal žiadne e-maily.

## Kontrolný postup

[Windows 11 Sandbox, podpis a živé integrácie](windows-acceptance.md). Lokálny balík z commitu `53bae83` prešiel 30. 12. 2026 offline skúškou v čistom Windows 11 Enterprise (26100). [Výsledok a SHA-256](windows-sandbox-53bae83.json).

## OAuth pre export

Samostatný backend podporuje [pripojenie Google Sheets a Docs](windows-acceptance.md#pripojenie-google-sheets-a-docs). Nové integračné testy používajú simulované odpovede Google s reálnym šifrovaním lokálnych tokenov. Testujú oprávnenia, jednorazový návrat, odmietnutie, obnovu prístupu, výber údajov a oba exporty. Živý súhlas a zápis do Google zostávajú neoverené. Účet môže pripojiť a používať iba správca. Klienti API musia pre celý zoznam výslovne poslať all_leads=true.

## Desktopové pripojenie Google

[Postup pre správcu](desktop.md#účty-google) pokrýva Gmail a spoločné pripojenie Sheets a Docs. Lokálne prešli šesť testov so simulovaným poskytovateľom vrátane kontroly návratovej adresy a opakovaného použitia kódu. WebView2 overil chýbajúcu konfiguráciu, odmietnutie webového klienta a import fiktívneho desktopového JSON bez reštartu v skutočnej aplikácii, čakanie, zrušenie a pripojený export so simulovanými odpoveďami. Na hostiteľskom Windows prešla inštalácia, obnova databázy a odinštalovanie. Živý súhlas a prenosy zostávajú neoverené pre chýbajúce poverenia.
