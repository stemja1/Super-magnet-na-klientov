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

- Windows 11 Pro, Python 3.12. Backend 141 úspešných testov, jedno upozornenie Starlette na budúcu zmenu testovacieho klienta. Prešli aj Rust, ESLint, TypeScript a Vite.
- Inštalácia NSIS pod aktuálnym používateľom, overenie obsahu, samostatný server, test obnovy a odinštalovanie v dočasnom priečinku. V okne Tauri prešli registrácia, sprievodca, uloženie nastavení, záloha a prehľad.
- Skript scripts/test_upgrade.py očakáva dve cesty k server.exe v poradí 0.10.0 a 1.0.0. So syntetickým profilom prešli prihlásenie pôvodným účtom, odmietnutie starej relácie, kontrola profilu a fázy, obnova pôvodnej zálohy a dva štarty. Neskúšala sa inštalácia cez už používaný produkčný profil.
- Edge overil Kanban, export reportov, vetvy, poradie krokov, kampane bez doručenia, režimy zobrazenia a odhlásenie. Chromium skontrolovalo 12 stavov v štyroch veľkostiach. Zabalený server načítal Qwen3 8B Q4_K_M a vygeneroval 20 tokenov. Nie je to nové meranie presunu vrstiev GPU.
- Pri 20 000 syntetických kontaktoch na tom istom PC a v rovnakom prostredí porovnávací test zmeral 1,801 s a 31,85 MiB pred úpravou a 0,497 s a 2,15 MiB po nej. Ide o jednotlivé merania alokácií Pythonu cez tracemalloc, bez sieťového prenosu. SHA-256 výsledkov bol rovnaký. Export nad 512 KiB používa aj dočasný súbor a dokončí čítanie pred odosielaním, aby pomalý klient neblokoval zápisy.

## Kontrola závislostí a hranice overenia

V samostatnom prostredí vydania pip check prešiel. pip-audit po aktualizácii nehlásil známe zraniteľnosti. npm audit hlásil nulu. Staršie prostredie .venv-vulkan sa nemenilo. Pre nové zostavy použite čisté prostredie s aktuálnym backend/requirements.txt a overenou väzbou Vulkan. Skripty zostavenia a testu prijímajú parameter -Venv s cestou vzhľadom na koreň projektu.

cargo-audit 0.23.0 skontroloval 421 závislostí a uviedol sedem upozornení. Štyri sa týkajú údržby chrono, fxhash, instant a proc-macro-error. Ďalšie sú glib (RUSTSEC-2024-0429), rand 0.7.3 (RUSTSEC-2026-0097) a tao (RUSTSEC-2026-0717). V strome pre Windows sa glib nenachádzal, upozornenie tao sa týka X11 a rand sa vyskytuje cez phf_generator. Pred distribúciou treba vyhodnotiť prechod na novšiu vetvu Tauri. Audit závislostí nie je kompletný bezpečnostný audit.

Pred verejnou distribúciou zostáva podpis, čistý spotrebiteľský Windows bez vývojárskych nástrojov a overenie aktualizácie medzi publikovanými inštalátormi. Správy neboli reálne odoslané. Živé OAuth, Gmail, SMTP, IMAP, Google Sheets a Docs neboli v tomto behu overené. Nevystavujte lokálne API verejne.

## Testy desktopu

Validácia lokálnej adresy servera sa testuje cez cargo test --lib bez inicializácie grafickej aplikácie. Zostavenie Tauri, skúška zabaleného servera a inštalačný test prebiehajú samostatne. Test knižnice neoveruje spustenie okna WebView2.

Test porovnáva nainštalovaný server priamo s výstupom PyInstalleru v priečinku frontend/src-tauri/server a aplikáciu s výstupom Tauri v target/release.

## Záverečná skúška lokálnych modelov

Pri prázdnom WHISPER_MODEL zostáva prepis označený ako simulácia. Ak je nastavený, backend spúšťa WHISPER_CLI s automatickým rozpoznaním jazyka. Pri nedostupnom modeli, chybe programu alebo prázdnom výstupe vráti HTTP 503. Skontrolujte cesty a vyskúšajte platný súbor WAV. Chybný súbor nevytvoril fiktívny rozhovor.

V samostatnom prostredí Python 3.12 prešli ďalšie dva testy. Pri bežnom behu sa bez premenných preskočia. V koreňovom priečinku spustite `python -m pytest backend/tests/test_local_models.py -v` a skontrolujte, že oba testy prešli.

- Pre prepis nastavte SMK_TEST_WHISPER na whisper-cli.exe (whisper.cpp v1.7.6), SMK_TEST_MODEL na ggml-tiny.bin a SMK_TEST_AUDIO na samples/jfk.wav z toho istého projektu. Prešiel aj samostatný test zabaleného servera s externým Whisperom a poškodeným WAV. Anglická vzorka nemeria presnosť slovenských hovorov.
- Nastavte SMK_TEST_MINILM na lokálny adresár sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 (e8f8c211226b894fcb81acc59f3b34ba3efd5f42) a HF_HUB_OFFLINE na 1. Overené s faiss-cpu 1.16.1, sentence-transformers 6.3.0 a torch 2.16.0+cpu. Test obnoví index z disku, porovná skóre s NumPy a skontroluje poradie dvoch slovenských dokumentov. Knižnica hlási budúce premenovanie metódy na zistenie rozmeru vektora. Tento profil sa líši od requirements-llm.txt. Neurónový model a FAISS neboli súčasťou EXE.
- Pred zmenou rozmeru vektorov zálohujte pôvodný index a vytvorte nový z pôvodných dokumentov.

## Vyhodnotenie RustSec pre Windows x64

Opakovaný audit Cargo.lock má stále sedem upozornení. Pri kontrole cez cargo tree pre x86_64-pc-windows-msvc sa chrono, proc-macro-error a glib v strome nezobrazili. fxhash prichádza cez selectors a instant cez tao. Sú neudržiavané. rand 0.7.3 sa používa cez phf_generator pri generovaní kódu. Hlásenie pre tao sa týka X11. Prechod na novšiu hlavnú verziu Tauri vyžaduje samostatnú migráciu, kontrolu oprávnení a opakovanie testov aktualizácie. Upozornenia zostávajú otvorené.
