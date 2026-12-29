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

- Windows 11 Pro, Python 3.12. Backend 139 úspešných testov, jedno upozornenie Starlette na budúcu zmenu testovacieho klienta. Prešli aj Rust, ESLint, TypeScript a Vite.
- Inštalácia NSIS pod aktuálnym používateľom, overenie obsahu, samostatný server, test obnovy a odinštalovanie v dočasnom priečinku. V okne Tauri prešli registrácia, sprievodca, uloženie nastavení, záloha a prehľad.
- Skript scripts/test_upgrade.py očakáva dve cesty k server.exe v poradí 0.10.0 a 1.0.0. So syntetickým profilom prešli prihlásenie pôvodným účtom, odmietnutie starej relácie, kontrola profilu a fázy, obnova pôvodnej zálohy a dva štarty. Neskúšala sa inštalácia cez už používaný produkčný profil.
- Edge overil Kanban, export reportov, vetvy, poradie krokov, kampane bez doručenia, režimy zobrazenia a odhlásenie. Chromium skontrolovalo 12 stavov v štyroch veľkostiach. Zabalený server načítal Qwen3 8B Q4_K_M a vygeneroval 20 tokenov. Nie je to nové meranie presunu vrstiev GPU.
- Pri 20 000 syntetických kontaktoch na tom istom PC a v rovnakom prostredí porovnávací test zmeral 1,801 s a 31,85 MiB pred úpravou a 0,497 s a 2,15 MiB po nej. Ide o jednotlivé merania alokácií Pythonu cez tracemalloc, bez sieťového prenosu. SHA-256 výsledkov bol rovnaký. Export nad 512 KiB používa aj dočasný súbor a dokončí čítanie pred odosielaním, aby pomalý klient neblokoval zápisy.

## Kontrola závislostí a hranice overenia

V samostatnom prostredí vydania pip check prešiel. pip-audit po aktualizácii nehlásil známe zraniteľnosti. npm audit hlásil nulu. Staršie prostredie .venv-vulkan sa nemenilo. Pre nové zostavy použite čisté prostredie s aktuálnym backend/requirements.txt a overenou väzbou Vulkan. Skripty zostavenia a testu prijímajú parameter -Venv s cestou vzhľadom na koreň projektu.

cargo-audit 0.23.0 skontroloval 421 závislostí a uviedol sedem upozornení. Štyri sa týkajú údržby chrono, fxhash, instant a proc-macro-error. Ďalšie sú glib (RUSTSEC-2024-0429), rand 0.7.3 (RUSTSEC-2026-0097) a tao (RUSTSEC-2026-0717). V strome pre Windows sa glib nenachádzal, upozornenie tao sa týka X11 a rand sa vyskytuje cez phf_generator. Pred distribúciou treba vyhodnotiť prechod na novšiu vetvu Tauri. Audit závislostí nie je kompletný bezpečnostný audit.

Pred verejnou distribúciou zostáva podpis, čistý spotrebiteľský Windows bez vývojárskych nástrojov a overenie aktualizácie medzi publikovanými inštalátormi. Správy neboli reálne odoslané. Živé OAuth, Gmail, SMTP, IMAP, Google Sheets a Docs, reálny zvuk, neurónové embeddings a FAISS neboli v tomto behu overené. Nevystavujte lokálne API verejne.

## Testy desktopu

Validácia lokálnej adresy servera sa testuje cez cargo test --lib bez inicializácie grafickej aplikácie. Zostavenie Tauri, skúška zabaleného servera a inštalačný test prebiehajú samostatne. Test knižnice neoveruje spustenie okna WebView2.

Test porovnáva nainštalovaný server priamo s výstupom PyInstalleru v priečinku frontend/src-tauri/server a aplikáciu s výstupom Tauri v target/release.
