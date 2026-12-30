# llama.cpp s Vulkan SDK 1.4.370.0

## Zostavenie pre Windows x64

[Postup zostavenia](desktop.md) používa Python 3.12, MSVC 2022 a [Vulkan SDK](https://vulkan.lunarg.com/doc/view/latest/windows/getting_started.html). SDK poskytuje glslc, hlavičky Vulkan a SPIR-V, importnú knižnicu a diagnostické nástroje. Do inštalátora aplikácie SDK nevkladáme. Pre prenosný runtime zostáva loader zostavený zo zdrojov Khronos.

Lokálna kompilácia použila SDK v režime copy_only. Winget dokončil aj systémovú inštaláciu a aktualizoval VC++ na 14.52.37029. Obe kópie prešli rovnakou kontrolou nástrojov a hlavičiek. [Skript](../scripts/build_llama.py) overuje pôvod zdrojov a výsledné súbory. [Inventár](license-inventory.json) uvádza presný odtlačok wheelu. Pri kompilácii sa objavili upozornenia MSVC C4003, C4068, C4244 a C4319 v závislostiach. Voliteľné HTTPS v cpp-httplib bolo vypnuté. Aplikácia používa lokálny model.

## Skúška inferencie

Na RX 7700 XT sme použili [stories260K.gguf](https://huggingface.co/ggml-org/models/tree/main/tinyllamas) s SHA-256 `270cba1bd5109f42d03350f60406024560464db173c0e387d91f0426d3bd256d`, kontextom 128 a dvoma vláknami. Pri vstupe „Once upon a time“ a teplote 0 oba režimy vygenerovali 10 tokenov. Logy llama.cpp potvrdili 0/6 vrstiev na GPU pre CPU a 6/6 pre Vulkan s 0,99 MiB pre model na Vulkan0. Test potvrdzuje funkčnosť inferencie, kvalitu slovenčiny z neho nehodnotíme.

Prvý pokus o Qwen3 8B Q4_K_M s SDK skončil chybou ErrorOutOfDeviceMemory pri alokácii 1 052 935 168 bajtov. Iná aplikácia používala približne 6,6 GiB VRAM. Náhradnú simulovanú odpoveď test odmietol.

## Qwen3 8B Q4_K_M na RX 7700 XT

Po uvoľnení pamäte prešli oba režimy s kontextom 4096 a šiestimi vláknami. Vulkan presunul na Radeon 37/37 vrstiev, model zabral 4 455,34 MiB na Vulkan0. Špička využitia adaptéra bola 7 124,4 MiB vrátane iných aplikácií. CPU presunul na GPU 0/37 vrstiev. [Kompletné merania a výstupy](llama-sdk-benchmarks.json) používajú fiktívne údaje.

| Zostava SDK | Prvý token | Celkový čas | Tokeny za sekundu |
| --- | ---: | ---: | ---: |
| Vulkan, e-mail | 0,142 s | 1,123 s | 56,97 |
| CPU, e-mail | 15,002 s | 26,684 s | 2,51 |
| Vulkan, zhrnutie | 0,098 s | 0,558 s | 51,93 |
| CPU, zhrnutie | 0,810 s | 6,019 s | 4,82 |

Rýchlosť zahŕňa čas do prvého tokenu. Výstupy mali všetky kontrolované výrazy a žiadny neskončil limitom. V troch scenároch hodnotenia kontaktu sa výsledné skóre zmestilo do očakávaného intervalu. Pri chýbajúcich poznámkach pravidlo zvýšilo surové skóre 20 na 40. Tri príklady nestačia na posúdenie presnosti v praxi.

V ďalších dvoch striedavých meraniach na GPU so zhodným 64-tokenovým výstupným rozsahom pre e-mail dosiahla zostava so samostatným glslc 56,83 a 57,11 tok/s, verzia so SDK 56,19 a 55,84 tok/s. Pri zhrnutí boli výsledky 52,52 a 52,13 oproti 52,56 a 52,48 tok/s. Meranie nepreukázalo zrýchlenie vďaka SDK. Prvé samostatné meranie bez SDK s pomalším štartom (31,82 tok/s) preto nepoužívame ako základ porovnania.

## Zopakovanie merania

Po vytvorení balíka z koreňa repozitára použite PowerShell a lokálny súbor modelu.

~~~powershell
$llama = Get-Content .cache/llama-root.txt -Raw
$numpy = Get-Content .cache/numpy-overlay.txt -Raw
$env:PYTHONPATH = "$PWD/.cache/$llama/runtime;$PWD/.cache/$numpy"
$env:Path = "$PWD/.cache/build-loader/loader/Release;$env:Path"
.cache/release/Scripts/python scripts/build_llama.py --check
.cache/release/Scripts/python backend/benchmark_ai.py --model models/gguf/Qwen3-8B-Q4_K_M.gguf --device vulkan --threads 6 --context 4096
.cache/release/Scripts/python backend/benchmark_ai.py --model models/gguf/Qwen3-8B-Q4_K_M.gguf --device cpu --threads 6 --context 4096
~~~
