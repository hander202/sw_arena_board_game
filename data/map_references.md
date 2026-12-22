# Референсы карт (вид сверху) — что заимствуем

Источники: [Dust II](https://counterstrike.fandom.com/wiki/Dust_II), [WoLD CS layout guide](https://www.worldofleveldesign.com/categories/csgo-tutorials/csgo-how-to-design-gameplay-map-layouts.php), обзоры CSDB / CS2 Hub.

| Карта | Что повторяем на 32×32 (стены 2×1) |
|-------|-------------------------------------|
| **Dust II** | Два прохода с преградами; длинные коридоры с укрытиями вдоль, не «шум» |
| **Mirage** | Mid-контроль; площадки с двумя входами |
| **Inferno** | Узкий choke + открытый фланг; L-укрытия |
| **Nuke** | Компактная зона vs открытый двор |
| **Overpass** | Две высотные линии (упрощённо — два коридора + центр) |
| **Ancient** | Два «сайта», сходящиеся к mid |
| **Vertigo** | Короткие L и площадки в центре арены |
| **Anubis** | Симметричные коридоры к mid |
| **Cobblestone** | Блочные укрытия на одной стороне |
| **Office** | Линейные перегородки |

Ограничения LEGO: стены из деталей **2×1 studs** толщиной 1 stud, проходимость **4×4**, без запертых зон — `mapgen/wall_rules_2x1.py`, генератор `mapgen/plate_engine.py`.