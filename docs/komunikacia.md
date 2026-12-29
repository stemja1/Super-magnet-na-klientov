# Sprint 7 – pravidlá kontaktovania

Na karte **Deliverability** je formulár **Pravidlá kontaktovania**. Zadajte jednu adresu bez zobrazovaného mena. Používajte jednoduché ASCII adresy. Pri porovnaní sa odstránia okolité medzery a nerozlišuje sa veľkosť písmen. Alias alebo ďalšia adresa rovnakej osoby nie sú automaticky spojené.

1. Prihlásený používateľ môže zaznamenať odhlásenie alebo odmietnutie. Po potvrdení sa zápis uloží do SQLite a zastaví aktívne aj čakajúce sekvencie pre danú adresu.
2. Správca môže zobraziť históriu a zapísať právny základ s odkazom na dôkaz. Do poznámky nevkladajte heslá, prístupové údaje ani celé správy. Ide o evidenciu. Aplikácia neposudzuje oprávnenosť komunikácie.
3. Zákaz má prednosť pred starším základom. Rozhranie neumožňuje zákaz zrušiť ani prepísať novým základom. Kontrola sa vykoná aj v simulácii. Už odovzdanú správu nevie odvolať.

## Správanie pri odosielaní

- Priama správa cez POST /api/email/send vráti 422 pri nepodporovanej adrese a 403 pri zákaze alebo chýbajúcom základe v živom režime. Gmail v režime sandbox umožňuje skúšky bez základu, ak adresa nemá zákaz.
- Workflow zaznamená dôvod vynechania kroku. Sekvencia pri zákaze prejde do stavu stopped. Ak chýba základ v živom režime, počká v stave waiting_basis. Po zaevidovaní základu ju treba výslovne opäť zaradiť cez POST /api/sequences/{sid}/enroll s pôvodným lead_ids. Zachová krok aj variant A/B. Zápis základu sám nespúšťa odoslanie.
- POST /api/email/preferences prijíma email, action (unsubscribe, refusal alebo basis) a evidence (povinné pri basis). POST /api/email/preferences/lookup prijíma email. Adresa sa neposiela v URL. Záznam obsahuje používateľské meno a čas UTC. Pred prvým spustením na existujúcej databáze vytvorte zálohu. Pri štarte pribudne tabuľka mail_events.

## Overenie a hranice

Testy overujú zákaz vo všetkých troch cestách, oprávnenia správcu, odmietnutie zoznamu adries a pokračovanie druhým krokom. Gmail API nahradil testovací klient bez sieťového spojenia. V Edge sa použila dočasná databáza so syntetickou adresou. Skutočná správa nebola odoslaná.

## Sprint 7 – schránka a kampane

V izolovanom prostredí aktualizujte závislosti cez python -m pip install -r backend/requirements.txt. Pred spustením na existujúcej SQLite vytvorte zálohu. Pribudne tabuľka mail_replies. Nastavenia patria do prostredia servera alebo ignorovaného backend/.env. Nedávajte ich do frontendu ani do Gitu.

- Gmail je predvolený. Bez pripojeného účtu simuluje odosielanie. Nastavte GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET a GMAIL_REDIRECT_URI (predvolene http://localhost:8000/api/email/callback). V konzole poskytovateľa musí byť tá istá adresa. Správca vyberie Deliverability → Pripojiť Gmail a po autorizácii sa vráti do aplikácie. Pre staršie tokeny zopakujte súhlas vrátane gmail.readonly. Pripojenie umožní živé odosielanie po kontrole právneho základu.
- SMTP zapnete cez MAIL_TRANSPORT=smtp, SMTP_HOST, SMTP_USER, SMTP_PASSWORD a voliteľne SMTP_FROM. Port SMTP_PORT=465 používa priame TLS, iné porty (napríklad 587) vyžadujú STARTTLS pred prihlásením. SMTP nemá simulovaný režim. Heslo sa neukladá do SQLite.
- IMAP vyžaduje IMAP_HOST, IMAP_USER, IMAP_PASSWORD a voliteľný IMAP_PORT (predvolene 993 s TLS). Synchronizácia cez IMAP otvára INBOX iba na čítanie. Gmail číta správy cez API.

Správca na karte Pošta vyberie zdroj a Synchronizovať. POST /api/email/sync prijíma source (gmail alebo imap) a voliteľný cursor z predchádzajúceho next_cursor. Prvá dávka číta najnovších 25 správ, ďalšie tlačidlo prechádza staršie. GET /api/email/replies?offset=0 vracia správcom uložené odpovede. Načítavajú sa aj nesúvisiace správy, lokálne sa ukladajú iba odpovede so známou adresou kontaktu a hlavičkou In-Reply-To alebo References. Správy nad 2 MiB sa preskočia. Uloží sa predmet a maximálne 8 000 znakov obyčajného textu. HTML ani prílohy sa nezobrazujú. Pri ďalšom čítaní sa porovná odosielateľ a Message-ID, prípadne obsah.

Párovanie podľa adresy nie je overenie odosielateľa ani presného vlákna. Pre istotu odpoveď zastaví aktívne sekvencie pre túto adresu aj pri inom vlákne. Presné príkazy na odhlásenie zo známej adresy spracuje aj bez hlavičky odpovede podľa [pravidiel plánovača](planovac.md). Ostatné odmietnutia zapíšte ručne. Už odovzdanú správu synchronizácia nedokáže stiahnuť.

Na karte Kampane zadajte prvý text a voliteľný ďalší krok s intervalom 0 až 8 760 hodín. Premenné {company_name}, {contact_name} a {email} sa doplnia z kontaktu. Prvý krok je splatný ihneď, nasledujúci po zadanom intervale od spustenia prvého kroku. Manuálne spustenie vykoná splatné kroky. Rovnaký kontakt už druhýkrát nezačne tú istú kampaň. Neistý výsledok transportu (uncertain) a nedokončené odosielanie (sending) vyžadujú kontrolu v odoslanej pošte a neopakujú sa automaticky.

Kontrola DNS zisťuje prítomnosť rozpoznateľných TXT záznamov pre doménu a zvolený selektor DKIM. Neoveruje podpis konkrétnej správy, úplnú platnosť politiky ani doručenie. Pri výpadku DNS je skóre neurčené.

Testy 28. 12. 2026 overili 103 backendových prípadov, Edge a 12 stavov v Chromium. Verejný DNS test google.com so selektorom 20251104 našiel všetky tri záznamy. Gmail OAuth, SMTP a IMAP boli testované s náhradnými klientmi bez živej schránky. Žiadny skutočný e-mail nebol odoslaný.

## Mobilné ovládanie

Po zväčšení dotykových prvkov na minimálne 44 px prešla kontrola šírky a veľkosti tlačidiel, polí a rozbaľovacích prvkov v Edge na 15 rozlíšeniach (45 stavov). Pred úpravou hlásil 100x v Chromium 423 upozornení na malé prvky. Opakovanie celej matice v Chromium sa zaseklo. Samostatná kontrola 4 rozlíšení po oprave prešla bez chýb a upozornení.
