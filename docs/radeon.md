# Qwen3 8B na RX 7700 XT

Cloudová relácia nepoužíva grafickú kartu domáceho počítača. Otvor lokálnu kópiu repozitára v Codexe na počítači s kartou a vyber lokálne vykonávanie. Alternatívou je spustiť nasledujúce príkazy priamo v termináli. Sieťový prístup na počítač ani zdieľanie hesla nie sú potrebné.

## Windows

Nainštaluj aktuálny ovládač AMD, Python 3.12 x64, CMake, Vulkan SDK vrátane glslc a vulkaninfo a Visual Studio Build Tools s podporou C++. Po inštalácii otvor **Developer PowerShell for VS 2022** pre x64 v koreňovom priečinku projektu. Vyhraď aspoň 12 GB voľného miesta pre zdroje, kompiláciu, prostredie a model.

```powershell
py -3.12 backend/setup_vulkan.py --check
py -3.12 backend/setup_vulkan.py
```

Prvý príkaz kontroluje dostupnosť nástrojov a názov karty. Druhý vytvorí samostatné prostredie .venv-vulkan, zostaví llama-cpp-python s GGML_VULKAN=ON, stiahne oficiálny [Qwen3 8B Q4_K_M](https://huggingface.co/Qwen/Qwen3-8B-GGUF) a overí SHA-256. Po prerušení zopakuj príkaz. Prepínač --rebuild vynúti nové zostavenie väzby. Existujúce CPU prostredie zostáva samostatné.

Po úspešnom meraní skontroluj vulkan-report.json. Pole vulkan_verified musí byť true a vulkan_device musí obsahovať RX 7700 XT. Pri viacerých kartách nastav GGML_VK_VISIBLE_DEVICES na index Radeonu podľa poradia llama.cpp a skús test znova. Samotné GPU vrstvy požadované v konfigurácii nedokazujú použitie GPU. Skript zlyhá aj pri neznámom formáte logu, preto v takom prípade skontroluj výstup ovládača.

Backend treba spustiť v tom istom prostredí. Zastav pôvodný backend a z koreňa repozitára spusti

```powershell
$env:LLM_MODEL_PATH = (Resolve-Path models/gguf/Qwen3-8B-Q4_K_M.gguf).Path
$env:LLM_GPU_LAYERS = "-1"
$env:LLM_THREADS = "6"
$env:LLM_CONTEXT = "4096"
Set-Location backend
..\.venv-vulkan\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Linux a samostatné porovnanie

Na Linuxe použi Python 3.11 alebo 3.12 s venv, C++ kompilátor, CMake, Vulkan headers, glslc, vulkaninfo a funkčný ovládač AMD. V koreňovom priečinku spusti `python3 backend/setup_vulkan.py`. Ak chceš porovnať režimy na rovnakom počítači bez opätovnej inštalácie, spusti s aktivovaným prostredím Vulkan

```bash
python backend/benchmark_ai.py --model models/gguf/Qwen3-8B-Q4_K_M.gguf --device cpu --threads 6
python backend/benchmark_ai.py --model models/gguf/Qwen3-8B-Q4_K_M.gguf --device vulkan --threads 6
```

Pri nedostatku pamäte vyskúšaj --layers 20. Rovnakú hodnotu potom použi pre LLM_GPU_LAYERS. Test používa syntetické dáta, nečíta kontakty a neodosiela správy. Pred zdieľaním si výsledok prezri. Obsahuje údaje o modeli a zariadení, texty a namerané hodnoty.

## Interpretácia

- Časy úloh zahŕňajú spracovanie vstupu a generovanie po načítaní modelu. Rýchlosť je počet výstupných tokenov delený celým časom požiadavky. Jedno meranie nenahrádza opakované testy.
- baseline_vram_mib a peak_vram_mib sú súčty namerané na dostupných adaptéroch vrátane iných aplikácií. Windows používa počítadlá GPUAdapterMemory, Linux údaje DRM. Nedostupná hodnota je null. Vzorkovanie môže minúť krátke špičky. vulkan_model_mib opisuje vyrovnávaciu pamäť modelu podľa logu.
- missing_terms je kontrola prítomnosti reťazcov. Over aj gramatiku, cenu, dátumy a súhlas s kontaktovaním. raw_score je pôvodný odhad, score výsledok po uplatnení pravidiel. Nie je to pravdepodobnosť konverzie. Nízke skóre samo osebe neblokuje odoslanie.
