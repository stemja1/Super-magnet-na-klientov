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

Zatiaľ ide o ručnú evidenciu. Synchronizácia odpovedí, automatické rozpoznávanie odmietnutí, SMTP/IMAP a živá autorizácia Gmail ostávajú na ďalšiu časť Sprintu 7. Kontrola prebieha pred odoslaním, neuzamyká odosielanie medzi procesmi počas súbežného zápisu zákazu.

## Mobilné ovládanie

Po zväčšení dotykových prvkov na minimálne 44 px prešla kontrola šírky a veľkosti tlačidiel, polí a rozbaľovacích prvkov v Edge na 15 rozlíšeniach (45 stavov). Pred úpravou hlásil 100x v Chromium 423 upozornení na malé prvky. Opakovanie celej matice v Chromium sa zaseklo. Samostatná kontrola 4 rozlíšení po oprave prešla bez chýb a upozornení.
