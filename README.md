# Civ Plan

Drugi ekran za Age of Empires II: Definitive Edition. Kad ti počne meč, na telefonu se pojavi veliko dugme, a iza njega plan za tvoju civilizaciju:

- **Plan:** bonusi (ekonomija, vojska), glavne jedinice (one koje najviše dobijaju od bonusa civilizacije i tima), trash i team bonusi
- **Jedinice:** dokle ide svaka linija i koje nadogradnje joj fale (kopno i voda), unique jedinice i tehnologije
- **Nadogradnje:** Blacksmith po dobima i šta fali u ostalim zgradama
- **Timovi:** civilizacije saigrača i protivnika; dodir otvara plan za tu civilizaciju

Radi za ranked, quick play i unranked mečeve.

## Pokretanje

Statičan sajt, bez builda:

    python -m http.server 8620

Zatim http://localhost:8620/. `?demo` prikazuje primjer meča, a `?id=<profileId>` odmah bira igrača.

## Kako radi

- `js/feed.js`: WebSocket aoe2companion.com sa mečevima u toku, filtriran na jednog igrača. Ostaje otvoren i javlja početak i kraj meča.
- `js/app.js`: ekrani. `css/app.css`: izgled (telefon, a od 900 px sve četiri kartice jedna pored druge).
- `data/civs.json` i `img/` pravi `python tools/build_data.py`. Pokreni ga poslije svakog patcha igre.

Vrijeme meča je procjena: stvarno vrijeme od početka puta brzina igre.

## Izvori

- Tech tree: [SiegeEngineers/aoe2techtree](https://github.com/SiegeEngineers/aoe2techtree) (MIT)
- Mečevi: [aoe2companion.com](https://www.aoe2companion.com)

Age of Empires II © Microsoft Corporation. Civ Plan was created under Microsoft's "[Game Content Usage Rules](https://www.xbox.com/en-us/developers/rules)" using assets from Age of Empires II, and it is not endorsed by or affiliated with Microsoft.
