"""Tendances TMDB pour Vortexia.

Recupere les films et series les plus consultes (jour et semaine) sur TMDB
et ecrit tendances.json. Lance chaque jour par GitHub Actions : la cle TMDB
reste dans les secrets du depot, l'application ne lit que le fichier produit.

Cle : variable TMDB_TOKEN (jeton de lecture v4, "eyJ...") ou TMDB_API_KEY
(cle v3, 32 caracteres).
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API = "https://api.themoviedb.org/3/"
PAGES = 5  # 20 titres par page : 100 par liste
OUTPUT = os.environ.get("VORTEXIA_TRENDS_OUTPUT", "tendances.json")


def request(endpoint, params):
    token = os.environ.get("TMDB_TOKEN", "").strip()
    key = os.environ.get("TMDB_API_KEY", "").strip()
    if not token and not key:
        sys.exit("TMDB_TOKEN ou TMDB_API_KEY manquant.")

    query = dict(params)
    headers = {"Accept": "application/json", "User-Agent": "Vortexia-Data/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    else:
        query["api_key"] = key

    url = API + endpoint + "?" + urllib.parse.urlencode(query)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=30
            ) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 429 or error.code >= 500:
                time.sleep(int(error.headers.get("Retry-After", "5")) + attempt)
                continue
            raise
        except urllib.error.URLError:
            time.sleep(3 + attempt * 2)
    raise RuntimeError("TMDB ne repond pas : " + endpoint)


def year(row):
    date = row.get("release_date") or row.get("first_air_date") or ""
    return int(date[:4]) if date[:4].isdigit() else None


def trending(kind, period):
    result = []
    seen = set()
    for page in range(1, PAGES + 1):
        data = request(
            f"trending/{kind}/{period}", {"language": "fr-FR", "page": page}
        )
        for row in data.get("results", []):
            ident = row.get("id")
            if not isinstance(ident, int) or ident in seen or row.get("adult"):
                continue
            seen.add(ident)
            result.append({
                "id": ident,
                "rang": len(result) + 1,
                "titre": row.get("title") or row.get("name") or "",
                "annee": year(row),
                "note": round(float(row.get("vote_average") or 0), 1),
                "votes": int(row.get("vote_count") or 0),
                "popularite": round(float(row.get("popularity") or 0), 1),
            })
        if page >= int(data.get("total_pages") or 0):
            break
    return result


def main():
    data = {
        "version": 1,
        "source": "TMDB",
        "mention": "Ce produit utilise l'API TMDB mais n'est ni approuvé "
                   "ni certifié par TMDB.",
        "genere": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    for kind, name in (("movie", "films"), ("tv", "series")):
        data[name] = {
            "semaine": trending(kind, "week"),
            "jour": trending(kind, "day"),
        }
        if len(data[name]["semaine"]) < 20:
            sys.exit(f"Trop peu de tendances pour {name}, fichier non remplace.")

    temporary = OUTPUT + ".tmp"
    with open(temporary, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, separators=(",", ":"))
    os.replace(temporary, OUTPUT)
    print(
        f"{OUTPUT} : {len(data['films']['semaine'])} films, "
        f"{len(data['series']['semaine'])} series (semaine)."
    )


if __name__ == "__main__":
    main()
