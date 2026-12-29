# Kontrola pred vydaním 1.0.0

## 1. Windows 11 Sandbox

Na lokálnom Windows 11 Pro 26300 hlásil Ryzen 5 5600 vypnutú virtualizáciu vo firmvéri a Windows mal vypnutú funkciu Sandbox. Hosťovský systém sa nespustil. Príprava balíka prešla cez PowerShell 7 aj Windows PowerShell 5.1. Samotný inštalačný test na hostiteľovi prešiel aj cez PowerShell 5.1. Windows Server v Actions a kontrola XML nenahrádzajú skúšku v hosťovskom Windows 11.

1. Uložte prácu. Na tomto AMD počítači zapnite v UEFI položku SVM Mode a po návrate do Windows skontrolujte virtualizáciu v Správcovi úloh v časti Výkon → Procesor.
2. V správe voliteľných súčastí Windows povoľte Windows Sandbox alebo ako správca spustite nasledujúci príkaz. Po dokončení reštartujte počítač, ak to Windows vyžiada. Pozrite [inštaláciu podľa Microsoftu](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install).

~~~powershell
Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All -NoRestart
~~~

3. V koreňovom priečinku projektu spustite test pod bežným kontom. Nasledujúci súčet platí iba pre pôvodný lokálny nepodpísaný balík. Po novom zostavení alebo podpise použite nezávisle overený súčet konkrétneho EXE.

~~~powershell
$exe = 'frontend/src-tauri/target/release/bundle/nsis/Super magnet na klientov_1.0.0_x64-setup.exe'
$hash = 'B7A3DD7FA221F227EDE39378D9D2E6FE5048405A6B879F76FD322D015DE7F83D'
./scripts/test_sandbox_config.ps1 -Installer $exe -Sha256 $hash
./scripts/test_sandbox.ps1 -Installer $exe -Sha256 $hash
~~~

Prvý príkaz skriptu kontroluje XML, súbory a odmietnutie nesprávneho súčtu. Druhý čaká najviac 12 minút na nový súbor .cache/sandbox-…/results/result.json. Úspech vyžaduje PASS, príslušný SHA-256 a zostavu klientského Windows aspoň 22000. Test vytvorí fiktívny účet a kontakt cez lokálne API, po reštarte ich načíta, skontroluje proces WebView2 a odinštaluje aplikáciu. Nevypovedá o vizuálnom vzhľade rozhrania. Po skončení zatvorte Sandbox a uchovajte protokol so záznamom o verzii a pôvode EXE.

[Konfigurácia Sandboxu](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file) sprístupňuje iba inštalátor a dva skripty na čítanie a nový prázdny priečinok výsledkov na zápis. Nepoužívajte v ňom reálne prihlasovacie údaje. Sieť je štandardne vypnutá. Ak prostrediu chýba WebView2 a inštalátor potrebuje sťahovanie, zaznamenajte neúspech offline testu. Iba na dôveryhodnej sieti zopakujte druhý príkaz s prepínačom -Networking a výsledok označte ako sieťovú inštaláciu. Pri zlyhaní alebo chýbajúcom protokole vydanie pozastavte.

## 2. Podpis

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

Pre OAuth použite samostatný backend s pevnou adresou. Desktop používa náhodný port a súkromnú cestu. V prostredí backendu spustite z priečinka backend `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log`. Ak je port obsadený, nepoužívajte neznámu službu. Zmeňte port aj registrovanú návratovú adresu. Prihláste sa ako správca cez POST /api/auth/login. Pri chránených požiadavkách používajte krátkodobý Bearer token. Nelogujte návratové URL s autorizačným kódom.

| Integrácia | Príprava a skúška | Úspech |
|---|---|---|
| Gmail | V testovacom projekte povoľte Gmail API a testovacieho používateľa. Nastavte MAIL_TRANSPORT=gmail, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET a GMAIL_REDIRECT_URI presne na registrované http://localhost:8000/api/email/callback. Otvorte URL z GET /api/email/auth-url a dokončite súhlas v tom istom behu do 10 minút. Konektor žiada gmail.send, gmail.compose a gmail.readonly. | GET /api/email/status hlási live. Overte čítanie pomocou POST /api/email/sync s telom {"source":"gmail"} a už existujúcou testovacou odpoveďou. |
| IMAP | Nastavte IMAP_HOST, IMAP_PORT=993, IMAP_USER a IMAP_PASSWORD. V samostatnej testovacej schránke použite POST /api/email/sync s telom {"source":"imap"}. | Overte výsledok cez GET /api/email/replies a zopakujte synchronizáciu bez duplicít. Čítanie môže lokálne uložiť správy a zastaviť sekvencie. |
| SMTP | Nastavte MAIL_TRANSPORT=smtp, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD a SMTP_FROM. Port 465 používa TLS priamo, 587 STARTTLS. | GET /api/email/status overuje len konfiguráciu. Doručenie zostáva neoverené až do samostatne schváleného testu. |
| Sheets a Docs | Nastavte GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI a povoľte Sheets a Docs API. Konektor očakáva http://localhost:8000/api/export/callback, no v tejto verzii táto trasa ani začiatok autorizácie exportu nie sú implementované. Gmail token nestačí. | Bez platnej oddelenej autorizácie je skúška blokovaná. Po jej doplnení a schválení zápisu použite iba skúšobnú tabuľku a dokument. |

Pri schválenom exporte volajte POST /api/export/google-sheets s neprázdnym spreadsheet_id a rows, napríklad [["TEST"]]. Pre POST /api/export/google-docs nastavte title aj neprázdny content. Prázdne rows alebo content môžu spôsobiť export celej databázy. Overte skutočný zápis v cieľovom účte. Simulovaná odpoveď nie je dôkazom zápisu. Bez súhlasu neposielajte správy ani nezapisujte do externých dokumentov.

Verejné registre overte v izolovanom profile cez POST /api/companies/31333532/refresh?source=rpo, potom s parametrami ruz a orsr. GET /api/companies/31333532 má vrátiť ESET. Nejednoznačné výsledky, chyby služby ani simulácie neoznačujte za úspech.

Po testoch ukončite backend, odvolajte skúšobné prístupy u poskytovateľa a odstráňte dočasné poverenia. Do protokolu zaznamenajte len dátum, commit, testovanú službu, režim a výsledok bez obsahu správ, hesiel alebo tokenov.
