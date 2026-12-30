# Code signing policy

**Pred vydaním 1.0.0** · Projekt nemá schválený verejný podpis. Testovacie podpisy slúžia len na interné overenie. SignPath Foundation zatiaľ neposkytuje projektu certifikát. Nepovažujte súbor TEST-ONLY za distribučný balík a nepridávajte jeho certifikát medzi dôveryhodné korene.

## Zodpovednosti

Repozitár vlastní účet [stemja1](https://github.com/stemja1). Pred prvou žiadosťou správca potvrdí verejné identifikátory členov pre každú rolu. Vlastníctvo repozitára samo osebe nepotvrdzuje súhlas konkrétnej osoby ani používanie MFA.

| Rola | Zodpovednosť | Obsadenie |
| --- | --- | --- |
| Committers | Zmeny zdrojov a zostavenia | Čaká na potvrdenie |
| Reviewers | Kontrola externých zmien, závislostí a CI | Čaká na potvrdenie |
| Approvers | Ručné schválenie každého vydania a jeho pôvodu | Čaká na potvrdenie |

Kým správca nepotvrdí roly a viacfaktorové prihlásenie, verejné podpisovanie zostáva pozastavené. Ak nadácia prijme projekt, doplňte na túto stránku atribúciu podľa [podmienok](https://signpath.org/terms.html) a odkaz na politiku pridajte ku každému vydaniu.

## Kontrola vydania

Schvaľovateľ skontroluje zdrojový commit, zostavovací postup, licencie, úspešné testy a presný obsah balíka. Na distribúciu schváli iba výsledok s overeným vydavateľom, platným podpisom a časovou pečiatkou po opakovaní skúšok inštalácie a aktualizácie. Pri nesúlade podpisu alebo podozrení na zmenu artefaktu distribúciu zastaví a preverí pôvod súboru s poskytovateľom. [Postup overenia](release-1.0.0.md#podpis-vydavateľa)

## Súkromie a sieťové prenosy

Kontakty, databáza, zálohy a lokálne modely zostávajú v profile používateľa. Exporty môžu vzniknúť aj mimo neho. Pri používaní sieťových funkcií môžu údaje opustiť počítač. Prenosy môžu vyvolať aj vopred nakonfigurované automatizácie.

| Funkcia | Príjemca a prenášané údaje |
| --- | --- |
| Vyhľadanie firmy | [ORSR](https://www.orsr.sk/), [RPO](https://api.statistics.sk/) a [RÚZ](https://www.registeruz.sk/) dostávajú vyhľadávacie údaje vrátane IČO. |
| Kontrola domény | DNS resolver dostáva názvy preverovaných domén. |
| E-mail a dokumenty | [Google](https://policies.google.com/privacy) alebo nastavený poskytovateľ SMTP a IMAP môže spracúvať údaje účtu, adresy a obsah správ. Sheets a Docs prijímajú vybrané exportované údaje. Pre vlastný poštový server platia podmienky jeho prevádzkovateľa. |
| Kontrola aktualizácií | [GitHub](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) prijíma požiadavku na posledné vydanie a sieťové údaje spojenia. |
| Prostredie Windows | [Microsoft](https://privacy.microsoft.com/privacystatement) poskytuje WebView2 a systémové súčasti s vlastnými pravidlami aktualizácií a diagnostiky. |

Do podpisového artefaktu nepatria používateľský profil, databáza, tokeny ani modely. Pred podaním musí správca overiť súlad oznámení a volieb pri inštalácii so skutočným správaním pribalených súčastí. [Podklady a otvorené otázky](oss-signing.md)
