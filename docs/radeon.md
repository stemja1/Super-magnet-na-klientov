# Qwen3 8B na RX 7700 XT

## Lokálny benchmark 28. 12. 2026

Windows 11 Pro 26300, Ryzen 5 5600, 16 GB RAM, RX 7700 XT, ovládač 32.0.32031.5009, Vulkan 1.4.367. Vulkan hlásil 11,73 GiB lokálnej pamäte. Qwen3 8B Q4_K_M s overeným SHA-256, Python 3.12.10, llama-cpp-python 0.3.38 Vulkan, 6 vlákien. Odporúčanie pre jeden proces je LLM_GPU_LAYERS=-1, LLM_CONTEXT=4096, LLM_THREADS=6. Súbežné načítanie druhej kópie pri záverečnom teste zlyhalo s ErrorOutOfDeviceMemory. Backend aj benchmark spúšťaj po jednom.

| Vrstvy | Kontext | Prvý token e-mailu (s) | E-mail (s) | tok/s | Súhrn (s) | RAM MiB | VRAM pred / maximum MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| 37/37 | 4096 | 2.7342 | 3.776 | 16.95 | 0.557 | 5312.2 | 2093.2 / 7573.6 |
| 37/37 | 4096 | 0.1391 | 1.124 | 56.92 | 0.558 | 5240.5 | 2064.2 / 7570.7 |
| 37/37 | 4096 | 0.1414 | 1.14 | 56.14 | 0.565 | 5239.8 | 2094.7 / 7868.1 |
| 37/37 | 8192 | 0.1412 | 1.151 | 55.59 | 0.547 | 5248.8 | 2168.7 / 8549.5 |
| 0/37 | 4096 | 14.1453 | 25.823 | 2.59 | 5.489 | 5360.8 | 2159.2 / 3089.1 |
| 0/37 | 8192 | 13.9162 | 25.626 | 2.61 | 5.66 | 5921.7 | 2142.2 / 3089.6 |
| 18/37 | 4096 | 7.9908 | 14.226 | 4.71 | 3.134 | 5580.9 | 2264.9 / 5286.7 |
| 18/37 | 8192 | 7.3655 | 13.852 | 4.84 | 3.103 | 5843.1 | 2170.7 / 5892.2 |

Osem izolovaných behov v poradí plný presun, čiastočný, CPU. Prvé tri riadky sú nezávislé opakovania. Pri prvom štarte bola odozva dlhšia. Priepustnosť zahŕňa prompt, nezahŕňa načítanie modelu. Kontext označuje kapacitu, vstupy boli krátke. Logy llama.cpp potvrdili Vulkan0 (AMD Radeon RX 7700 XT), 37/37 vrstiev s 4455,34 MiB modelu, 18/37 s 2367,58 MiB a 0/37 na CPU. [Surové merania](radeon-qwen8.json)

Všetky e-maily zachovali firmu a štvrtok, bez doplnenej ceny či času. Pred odoslaním treba doplniť podpis. Súhrn zachoval význam, ale veta „Bude mu pošlaná cenová ponuka zajtra“ znie neprirodzene. Vhodnejšie je „Zajtra mu pošleme cenovú ponuku.“ Model zoradil tri syntetické prípady správne v každom behu. Pred kalibráciou bolo odmietnutie 0 alebo 10, bez poznámky 20 a žiadosť 70. Kalibrácia zdvihla prostredné skóre na 40. Tri príklady nestačia na odhad presnosti predaja na reálnych dátach.

Samostatný backend/verify_model.py overil lokálnu odpoveď, cache, RAG, skóre a zhrnutie textu. Prepis audia sa tým netestuje.

## Windows x64 bez SDK

Stačí Python 3.12 x64, ovládač AMD s Vulkanom a dostupný vulkaninfo. Prvý príkaz overí adaptér. Druhý použije vo vlastnom prostredí hotový balík Vulkan od autora llama-cpp-python 0.3.38 s pevnou kontrolou SHA-256 a spustí benchmark.

~~~powershell
py -3.12 backend/setup_vulkan.py --prebuilt --check
py -3.12 backend/setup_vulkan.py --prebuilt
~~~

Podporované hodnoty --context sú 4096 a 8192. Pre čiastočný presun zvoľ --device vulkan --layers 18, pre plný --layers -1. Pri --device cpu sa presun vypne. Čas prvého tokenu zahŕňa spracovanie promptu po načítaní modelu. Môže ísť o riadiaci token. Peak working set zahŕňa rezidentné stránky procesu vrátane mapovaného modelu. VRAM je vzorkovaná za celý adaptér vrátane ostatných programov.

## Windows so zostavením zo zdroja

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
