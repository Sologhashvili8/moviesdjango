import os
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'moviehub.settings')
django.setup()

from entertainment.services import fetch_by_imdb_id, upsert_movie_from_omdb, OMDbAPIError  # noqa: E402

IMDB_IDS = [
    "tt0111161", "tt0068646", "tt0071562", "tt0468569", "tt0050083",
    "tt0108052", "tt0167260", "tt0110912", "tt0060196", "tt0120737",
    "tt0137523", "tt0109830", "tt1375666", "tt0167261", "tt0080684",
    "tt0133093", "tt0099685", "tt0073486", "tt0114369", "tt0038650",
    "tt0047478", "tt0102926", "tt0120815", "tt0317248", "tt0118799",
    "tt0120689", "tt0076759", "tt0088763", "tt0245429", "tt0253474",
    "tt0054215", "tt0110413", "tt0120586", "tt0816692", "tt0110357",
    "tt0056058", "tt0027977", "tt0064116", "tt0169547", "tt0082971",
    "tt1675434", "tt0114814", "tt0056172", "tt0086190", "tt0361748",
    "tt0338013", "tt0097576", "tt0180093", "tt0209144", "tt0405094",
    "tt0057012", "tt0910970", "tt0081505", "tt0119698", "tt0113277",
    "tt6751668", "tt0090605", "tt0021749", "tt0034583", "tt0043014",
    "tt1853728", "tt0086879", "tt0078748", "tt0078788", "tt0032553",
    "tt0405159", "tt0435761", "tt2582802", "tt0095327", "tt0112573",
    "tt0119217", "tt0325980", "tt0993846", "tt0407887", "tt0massive",
    "tt4154796", "tt4154756", "tt0848228", "tt0372784", "tt1345836",
    "tt0468569", "tt0758758", "tt0266697", "tt0378194", "tt1049413",
    "tt2380307", "tt0435761", "tt0198781", "tt2096673", "tt0317705",
    "tt1049413", "tt0114709", "tt0435761", "tt0910970", "tt0058331",
    "tt0069704", "tt0071853", "tt0079470", "tt0119116", "tt0208092",
    "tt0286499", "tt0287978", "tt3170832", "tt5013056", "tt1345836",
]

seen = set()
ids = []
for i in IMDB_IDS:
    if i in seen or not i.startswith("tt") or not i[2:].isdigit():
        continue
    seen.add(i)
    ids.append(i)

ok = 0
fail = 0
for idx, imdb_id in enumerate(ids, 1):
    try:
        payload = fetch_by_imdb_id(imdb_id)
        movie = upsert_movie_from_omdb(payload)
        ok += 1
        print(f"[{idx}/{len(ids)}] OK  {imdb_id}  {movie.title} ({movie.year})")
    except OMDbAPIError as exc:
        fail += 1
        print(f"[{idx}/{len(ids)}] SKIP {imdb_id}: {exc}")
    except Exception as exc:
        fail += 1
        print(f"[{idx}/{len(ids)}] ERR  {imdb_id}: {exc}")
    time.sleep(0.12)

print(f"\nDone. cached_ok={ok} failed={fail} unique_ids={len(ids)}")
