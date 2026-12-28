# Architektúra — Super magnet na klientov

Lokálny, modulárny Apollo.io klon pre slovenský B2B trh. Všetka LLM inference
prebieha **lokálne** (llama.cpp / GGUF), externé API (Google, Gmail)
len cez OAuth pre oficiálne integrácie.

## Hardvérový cieľ

| Komponent | Špecifikácia |
|-----------|--------------|
| CPU | AMD Ryzen 5 5600 (6C/12T) |
| RAM | 16 GB |
| GPU | AMD RX 7700 XT (12 GB VRAM) — llama.cpp GPU vrstvy |

Odporúčané modely: 7B Q4_K_M (GPU), voliteľne 3B (CPU/RAM).

> Nasledujúca schéma znázorňuje aj plánované komponenty. Aktuálnu implementáciu opisuje časť pod schémou.

## Vysokoúrovňový diagram

```mermaid
flowchart LR
  UI[Tauri Desktop UI\nReact + Tailwind] <--> API[FastAPI Backend\nUvicorn]
  API <--> SVC[Service Modules]
  API --> DB[(SQLite / Postgres)]
  API --> FAISS[(FAISS index)]
  API --> FS[(Local File Store\nšifrované AES-256)]

  subgraph SVC[Service Modules]
    LLM[LLM Orchestrator\nllama.cpp]
    ENR[Enrichment\nORSR / FinStat]
    EMB[Embedding + FAISS]
    EMAIL[Email Service\nGmail / Outlook]
    WF[Workflow Engine]
    TR[Transcription\nwhisper.cpp]
  end

  ENR --> EXT1[(ORSR API)]
  EMAIL --> EXT2[(Gmail API)]
  WF --> REDIS[(Redis / Celery)]
```

## Aktuálna implementácia

React volá FastAPI cez HTTP. Jeden proces obsluhuje lokálny tím, načítaný GGUF model, stav Gmail OAuth a vektorový index. SQLAlchemy ukladá údaje do SQLite. Pri štarte vytvorí chýbajúce tabuľky a doplní staršie stĺpce sekvencií. Šifrovanie na úrovni aplikácie sa týka OAuth tokenov. Disk musí byť chránený samostatne.

Používateľ ručne spúšťa sekvencie a workflow. Redis v Compose ešte neznamená aktívny plánovač. WebSocket streaming, synchronizácia HubSpot a samostatný Tauri klient sú plánované.

## Lokálna AI

- Backend načíta jeden GGUF model pri štarte. Prepnutie vyžaduje zmenu konfigurácie a reštart. Pri nedostupnom modeli aktivuje simuláciu.
- Dokumenty pre RAG sú uložené v NPZ s textom, metadátami a vektormi. Index využíva FAISS alebo NumPy. Pri absencii lokálneho modelu embeddings sa použije hash slov.
- Zámok serializuje inferenciu. Cache uchová najviac 128 odpovedí v pamäti procesu. Vstup do modelu môže obsahovať najviac tri úryvky z dokumentov.
- Výstup skórovania má vynútený číselný formát. Jeho obchodnú správnosť treba vyhodnotiť samostatne.

[Stav jednotlivých funkcií](../PROJECT_STATUS.md) · [Plán](../ROADMAP.md)
