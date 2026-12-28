# Zmeny

## 0.6.0 · Sprint 5, lokálny procesor

- Overiteľné stiahnutie testovacieho GGUF, automatické vyhľadanie modelu a chatové šablóny. Serializované generovanie s obmedzenou cache.
- Vkladanie dokumentov aktualizuje rovnaké ID. RAG používa uložené texty. Zmena formátu indexu na NPZ vyžaduje opätovné vloženie starších dokumentov.
- Rozlíšenie heuristiky a modelu pri hodnotení, šablóny pre obchodné úlohy a samostatná skúška miestnej AI.

## 0.5.0 · Sprint 4

- Prvý účet je správca. Ďalšie registrácie a začatie Gmail OAuth vyžadujú správcu. Prompt vyžaduje JWT. Predchádzajúce účty zostávajú v databáze.
- Náhodný podpisový kľúč, silnejšie odvodenie hesiel pre nové účty, šifrovanie OAuth tokenov, jednorazový stav OAuth, explicitné CORS a lokálne porty.
- SQLite kontroluje cudzie kľúče. Pribudla záloha, limity CSV a zvuku, oprava duplicitných zápisov do sekvencií, výstupu Whisper a vyhľadávania v ORSR.
- Diagnostika na prehľade, oprava prihlásenia po registrácii, nová knižnica pre XLSX, aktualizované závislosti a GitHub Actions.

## 0.4.0

Workflow, A/B varianty, DNS a transkripcia. [Staršie overenie](docs/verification.md) opisuje stav pred Sprintom 4.
