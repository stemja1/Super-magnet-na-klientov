# Kontrola pred vydaním 1.0.0

## 1. Windows 11 Sandbox

### Aktualizácia 0.10.0 → 1.0.0

**30. 12. 2026 · PASS** · [Protokoly, fázy skúšok a SHA-256](windows-upgrade-0.10.0.json)

V dvoch samostatných offline reláciách Windows 11 Enterprise (26100) prešli aktualizácia aj čistá inštalácia opraveného lokálneho balíka. Obe skúšky overili aj odinštalovanie. Použili sme nepodpísané lokálne balíky a fiktívny profil. Po podpise zopakujte skúšku s konečnými súbormi.

- Pri prvom pokuse chýbala starému desktopu knižnica VCRUNTIME140.dll. Len pre spustenie 0.10.0 test pridáva do PATH priečinok server/_internal z tej istej inštalácie. Pôvodný inštalátor zostal nezmenený. Nový balík túto pomoc nedostáva.
- Pri druhom pokuse po odinštalovaní zostalo osem súborov v cryptography-46.0.7.dist-info. Opravený inštalátor kontroluje predchádzajúcu verziu a cestu, odstráni konkrétne súbory a následne len prázdne priečinky. Test overuje aj zachovanie nesúvisiaceho súboru.
- Pri treťom pokuse test overil verzie v registri aj v API, pôvodné prihlásenie a kontakt, tri vlákna, pôvodnú a novú migračnú zálohu, zachovanie databázy a dva štarty 1.0.0 s WebView2. Štvrtý pokus overil čistú inštaláciu rovnakého EXE.

Na opakovanie použite presne túto dvojicu lokálnych súborov. Prvý príkaz kontroluje konfiguráciu a odmietnutie nesprávnych súčtov. Druhý spustí virtuálny počítač. Po výsledku Sandbox zatvorte.

~~~powershell
./scripts/test_sandbox_config.ps1 -Installer 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_1.0.0_x64-setup.exe' -Sha256 D681381E1A9205DDA1DF8480361AEA56156801F7A9AAA4899E023B93F8C33698 -PreviousInstaller 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_0.10.0_x64-setup.exe' -PreviousSha256 411BB0223CA6416CBE61754924E6DF0529D1CB209ACEBCFC07E9316C518A5279
./scripts/test_sandbox.ps1 -Installer 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_1.0.0_x64-setup.exe' -Sha256 D681381E1A9205DDA1DF8480361AEA56156801F7A9AAA4899E023B93F8C33698 -PreviousInstaller 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_0.10.0_x64-setup.exe' -PreviousSha256 411BB0223CA6416CBE61754924E6DF0529D1CB209ACEBCFC07E9316C518A5279
~~~

### Predchádzajúci test čistej inštalácie

**30. 12. 2026 · PASS** · [Protokol hosťovského systému](windows-sandbox-53bae83.json)

Na hostiteľovi Windows 11 Pro po reštarte prešiel nepodpísaný lokálny inštalátor 1.0.0 x64 z commitu `53bae83` skúškou vo Windows Sandbox 0.8.114.0. Hosťovský Windows 11 Enterprise (26100) mal vypnutú sieť, schránku, mikrofón a vGPU. Test overil inštaláciu, WebView2, zachovanie testovacieho účtu a kontaktu po opätovnom spustení a odinštalovanie. Neoveroval živé služby Google ani výkon GPU.

SHA-256 testovaného EXE je `F4B1E1CEF7D7B0EF09A36D957F8D5DEC9513EF2CF4B093A3C13D618616AAF547`. Výsledok platí iba pre tento súbor. Po podpise zopakujte skúšku s novým súčtom.

### Opakovanie testu

Ak je Sandbox už aktívny, pokračujte krokom 3.

1. Uložte prácu. Na tomto AMD počítači zapnite v UEFI položku SVM Mode a po návrate do Windows skontrolujte virtualizáciu v Správcovi úloh v časti Výkon → Procesor.
2. V správe voliteľných súčastí Windows povoľte Windows Sandbox alebo ako správca spustite nasledujúci príkaz. Po dokončení reštartujte počítač, ak to Windows vyžiada. Pozrite [inštaláciu podľa Microsoftu](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install).

~~~powershell
Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All -NoRestart
~~~

3. V koreňovom priečinku projektu spustite test pod bežným kontom. Zadajte nezávisle overený súčet konkrétneho EXE. Po každom zostavení alebo podpise sa súčet môže zmeniť.

~~~powershell
$exe = 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_1.0.0_x64-setup.exe'
$hash = Read-Host 'Overený SHA-256 inštalátora'
./scripts/test_sandbox_config.ps1 -Installer $exe -Sha256 $hash
./scripts/test_sandbox.ps1 -Installer $exe -Sha256 $hash
~~~

Prvý príkaz skriptu kontroluje XML, súbory a odmietnutie nesprávneho súčtu. Druhý čaká najviac 12 minút na nový súbor .cache/sandbox-…/results/result.json. Úspech vyžaduje PASS, príslušný SHA-256 a zostavu klientského Windows aspoň 22000. Test vytvorí fiktívny účet a kontakt cez lokálne API, po reštarte ich načíta, skontroluje proces WebView2 a odinštaluje aplikáciu. Nevypovedá o vizuálnom vzhľade rozhrania. Po skončení zatvorte Sandbox a uchovajte protokol so záznamom o verzii a pôvode EXE.

[Konfigurácia Sandboxu](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file) sprístupňuje iba inštalátor a dva skripty na čítanie a nový prázdny priečinok výsledkov na zápis. Nepoužívajte v ňom reálne prihlasovacie údaje. Sieť je štandardne vypnutá. Ak prostrediu chýba WebView2 a inštalátor potrebuje sťahovanie, zaznamenajte neúspech offline testu. Iba na dôveryhodnej sieti zopakujte druhý príkaz s prepínačom -Networking a výsledok označte ako sieťovú inštaláciu. Pri zlyhaní alebo chýbajúcom protokole vydanie pozastavte.

## 2. Podpis

[Testovacia kópia](windows-signing-test.json) prešla inštaláciou a aktualizáciou. Verejná distribúcia vyžaduje novú skúšku s dôveryhodným podpisom a časovou pečiatkou.

1. Overte pôvod EXE, zhodu zdrojového commitu s testovaným commitom a úspešné CI. V PowerShelli spustite z koreňa projektu `./scripts/sign_release.ps1 -Check -Sha256 $hash`. Počet certifikátov musí byť aspoň jeden. Úspech kontroly s nulou nepotvrdzuje možnosť podpísať.
2. Použite certifikát vydavateľa na podpis kódu s dostupným súkromným kľúčom v CurrentUser/My. Vypíšte iba verejné údaje príkazom `Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Select-Object Subject,Thumbprint,NotAfter,HasPrivateKey`. Do $thumbprint zadajte overený odtlačok vydavateľa a do $tsa jeho schválenú HTTPS adresu časovej autority. Kľúč ani PIN nepatria do Git, logov či chatu.
3. Použite [podpisový skript a overenie](release-1.0.0.md#podpis-vydavateľa). Skript podpisuje iba kópiu NSIS inštalátora. Skontrolujte vydavateľa, časovú pečiatku a výstupný súčet. Otestujte práve túto kópiu v novom Sandboxe.

~~~powershell
./scripts/sign_release.ps1 -Sha256 $hash -Thumbprint $thumbprint -TimestampUrl $tsa
$signed = Get-Item '.cache/signed-1.0.0/Super magnet na klientov_1.0.0_x64-setup.exe'
$sig = Get-AuthenticodeSignature -LiteralPath $signed.FullName
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Thumbprint -ne $thumbprint -or !$sig.TimeStamperCertificate) { throw 'Invalid signature' }
$signedHash = ((Get-Content -LiteralPath ($signed.FullName + '.sha256') -Raw) -split '\s+')[0]
./scripts/test_sandbox.ps1 -Installer $signed.FullName -Sha256 $signedHash
~~~

Bez certifikátu nevydávajte skúšobný balík ako podpísaný. Po podpise EXE neupravujte.

## 3. Živé integrácie

Použite samostatný testovací účet, prázdnu databázu a fiktívne údaje. Všetky tajomstvá nastavte lokálne v prostredí procesu pred štartom. Každý profil potrebuje vlastné DATABASE_URL, JWT_KEY_FILE, ENCRYPTION_KEY_FILE, GMAIL_TOKEN_PATH a GOOGLE_TOKEN_PATH mimo repozitára. Tokeny sú viazané na šifrovací kľúč. Nezdieľajte ich medzi profilmi. Nespúšťajte plánovač ani kampane.

Pre desktop postupujte podľa [nastavenia účtov Google](desktop.md#účty-google). Po súhlase reštartujte aplikáciu a overte stav oboch pripojení. Živý zápis testujte len so súhlasom na testovacích údajoch.

Pre webový OAuth použite samostatný backend s pevnou adresou. Desktop používa náhodný port a súkromnú cestu. V prostredí backendu spustite z priečinka backend `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`. Ak je port obsadený, nepoužívajte neznámu službu. Zmeňte port aj registrovanú návratovú adresu. Prihláste sa ako správca cez POST /api/auth/login. Pri chránených požiadavkách používajte krátkodobý Bearer token. Nelogujte návratové URL s autorizačným kódom.

| Integrácia | Príprava a skúška | Úspech |
|---|---|---|
| Gmail | V testovacom projekte povoľte Gmail API a testovacieho používateľa. Nastavte MAIL_TRANSPORT=gmail, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET a GMAIL_REDIRECT_URI presne na registrované http://localhost:8000/api/email/callback. Otvorte URL z GET /api/email/auth-url a dokončite súhlas v tom istom behu do 10 minút. Konektor žiada gmail.send, gmail.compose a gmail.readonly. | GET /api/email/status hlási live. Overte čítanie pomocou POST /api/email/sync s telom {"source":"gmail"} a už existujúcou testovacou odpoveďou. |
| IMAP | Nastavte IMAP_HOST, IMAP_PORT=993, IMAP_USER a IMAP_PASSWORD. V samostatnej testovacej schránke použite POST /api/email/sync s telom {"source":"imap"}. | Overte výsledok cez GET /api/email/replies a zopakujte synchronizáciu bez duplicít. Čítanie môže lokálne uložiť správy a zastaviť sekvencie. |
| SMTP | Nastavte MAIL_TRANSPORT=smtp, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD a SMTP_FROM. Port 465 používa TLS priamo, 587 STARTTLS. | GET /api/email/status overuje len konfiguráciu. Doručenie zostáva neoverené až do samostatne schváleného testu. |
| Sheets a Docs | Správca pripája samostatný exportný účet podľa postupu nižšie. | Stav live a až po súhlase kontrola skutočného zápisu vo vyhradenom dokumente a tabuľke. |

### Pripojenie Google Sheets a Docs

1. V [Google Cloud](https://console.cloud.google.com/) povoľte Sheets API a Docs API. Pripravte testovacieho používateľa a OAuth klienta typu webová aplikácia. Zaregistrujte presnú adresu `http://localhost:8000/api/export/callback`. Postup poskytovateľa opisuje [OAuth pre webový server](https://developers.google.com/identity/protocols/oauth2/web-server).
2. Nastavte GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI a samostatný GOOGLE_TOKEN_PATH mimo Git. Export používa vlastný šifrovaný súbor. Ak neuvediete ID alebo tajomstvo, existujúca konfigurácia môže použiť zodpovedajúce nastavenie klienta Gmail. Token Gmailu na export nestačí. Nepoužívajte spoločnú cestu tokenov. Zálohujte šifrovací kľúč oddelene.
3. Spustite jeden proces backendu podľa pokynov vyššie. V prehliadači otvorte `http://localhost:8000/docs`. Prihláste sa cez POST /api/auth/login a v Authorize zadajte access_token správcu. Zachovajte rovnakú schému, hostiteľa, port a profil prehliadača. Adresa 127.0.0.1 nie je v tomto postupe zameniteľná za localhost. Desktop používa vlastný návrat na náhodnom porte.
4. Spustite GET /api/export/auth-url a otvorte hodnotu url v tom istom prehliadači. Prijmite iba požadované oprávnenia spreadsheets a documents pre určený účet. Nová žiadosť nahrádza predošlú. Jednorazový stav s PKCE a cookie HttpOnly platí desať minút. Google vráti prehliadač na GET /api/export/callback bez aplikačného JWT. Pri odmietnutí, zmene prehliadača, reštarte backendu alebo vypršaní času začnite odznova.
5. GET /api/export/status je dostupný správcovi. Hodnota configured znamená dostupnosť nastavení. Režim sandbox simuluje zápis, live označuje lokálne pripojenie a reconnect vyžaduje nový súhlas. Samotný stav nepotvrdzuje úspešný prenos. HTTP 409 vyžaduje nové pripojenie, 422 opravu výberu údajov. Pri 502 najprv skontrolujte cieľ. Vytvorenie dokumentu a vloženie obsahu sú dve požiadavky a prvá už mohla uspieť.
6. Až po schválení externého zápisu použite POST /api/export/google-sheets s telom `{"spreadsheet_id":"ID_TESTOVACEJ_TABULKY","range":"Sheet1!A1","rows":[["TEST"]]}` a POST /api/export/google-docs s telom `{"title":"Test","content":"TEST"}`. Prispôsobte názov hárka. Skontrolujte jediný nový riadok a dokument podľa documentId. Obe operácie vyžadujú správcu a používajú spoločný účet pre celý backend. V živom režime chýbajúci alebo prázdny výber nespustí export celej databázy. Ten vyžaduje výslovné `"all_leads": true` bez rows alebo content. Na takéto testovanie nepoužívajte produkčné údaje.

Verejné registre overte v izolovanom profile cez POST /api/companies/31333532/refresh?source=rpo, potom s parametrami ruz a orsr. GET /api/companies/31333532 má vrátiť ESET. Nejednoznačné výsledky, chyby služby ani simulácie neoznačujte za úspech.

Po testoch ukončite backend, odvolajte skúšobné prístupy u poskytovateľa a odstráňte dočasné poverenia. Do protokolu zaznamenajte len dátum, commit, testovanú službu, režim a výsledok bez obsahu správ, hesiel alebo tokenov.
