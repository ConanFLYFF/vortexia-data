"""Calendrier des matchs pour Vortexia.

Recupere les matchs des grands championnats europeens (de la veille a dans
30 jours) et ecrit matchs.json. Lance chaque nuit par GitHub Actions : la cle
reste dans les secrets du depot, l'application ne lit que le fichier produit.

Cle : variable FOOTBALL_DATA_TOKEN (compte gratuit football-data.org).
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.football-data.org/v4/"
OUTPUT = os.environ.get("VORTEXIA_FIXTURES_OUTPUT", "matchs.json")
DAYS_BEFORE = 2
DAYS_AFTER = 30
WINDOW = 10  # l'API accepte au plus 10 jours par demande

# Noms affiches en francais (code de la competition -> nom).
COMPETITIONS = {
    "FL1": "Ligue 1",
    "PL": "Premier League",
    "PD": "LaLiga",
    "SA": "Serie A",
    "BL1": "Bundesliga",
    "DED": "Eredivisie",
    "PPL": "Liga Portugal",
    "ELC": "Championship",
    "CL": "Ligue des champions",
    "EC": "Euro",
    "WC": "Coupe du monde",
}


def request(endpoint, params):
    token = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()
    if not token:
        sys.exit("FOOTBALL_DATA_TOKEN manquant.")
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    headers = {"X-Auth-Token": token, "User-Agent": "Vortexia-Data/1.0"}
    for attempt in range(5):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=30
            ) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            # Offre gratuite : 10 demandes par minute.
            if error.code == 429 or error.code >= 500:
                time.sleep(int(error.headers.get("Retry-After", "10")) + attempt)
                continue
            raise
        except urllib.error.URLError:
            time.sleep(3 + attempt * 2)
    raise RuntimeError("football-data ne repond pas : " + endpoint)


_crests = {}


def crest(url):
    """Logo en PNG : l'application n'affiche pas les SVG."""
    if not url or not url.lower().endswith(".svg"):
        return url or ""
    if url not in _crests:
        png = url[:-4] + ".png"
        try:
            urllib.request.urlopen(
                urllib.request.Request(png, method="HEAD",
                                       headers={"User-Agent": "Vortexia-Data/1.0"}),
                timeout=15,
            ).close()
            _crests[url] = png
        except (urllib.error.URLError, ValueError):
            _crests[url] = url
    return _crests[url]


def team(row):
    row = row or {}
    return {
        "nom": row.get("name") or "",
        "court": row.get("shortName") or row.get("name") or "",
        "code": row.get("tla") or "",
        "logo": crest(row.get("crest") or ""),
    }


def teams():
    """Toutes les equipes de chaque championnat (meme sans match proche)."""
    result = {}
    for code, name in COMPETITIONS.items():
        try:
            data = request(f"competitions/{code}/teams", {})
        except urllib.error.HTTPError as error:
            # Competition absente de l'offre gratuite ou hors saison.
            print(f"{code} : equipes indisponibles ({error.code})")
            continue
        rows = [team(row) for row in data.get("teams", [])]
        rows = [row for row in rows if row["nom"]]
        if rows:
            result[name] = sorted(rows, key=lambda row: row["nom"].lower())
        time.sleep(7)
    return result


def convert(match):
    code = (match.get("competition") or {}).get("code") or ""
    score = (match.get("score") or {}).get("fullTime") or {}
    return {
        "id": match.get("id"),
        "competition": COMPETITIONS.get(code)
        or (match.get("competition") or {}).get("name")
        or "",
        "code": code,
        "journee": match.get("matchday"),
        "debut": match.get("utcDate") or "",
        "statut": match.get("status") or "",
        "domicile": team(match.get("homeTeam")),
        "exterieur": team(match.get("awayTeam")),
        "score": [score.get("home"), score.get("away")],
    }


def build(today):
    matches = {}
    start = today - timedelta(days=DAYS_BEFORE)
    end = today + timedelta(days=DAYS_AFTER)
    while start < end:
        stop = min(start + timedelta(days=WINDOW - 1), end)
        data = request("matches", {
            "dateFrom": start.isoformat(),
            "dateTo": stop.isoformat(),
        })
        for row in data.get("matches", []):
            item = convert(row)
            if item["id"] is not None and item["debut"]:
                matches[item["id"]] = item
        start = stop + timedelta(days=1)
        time.sleep(7)
    ordered = sorted(matches.values(), key=lambda m: (m["debut"], m["id"]))
    return {
        "genere": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "matchs": ordered,
        "equipes": teams(),
    }


def main():
    data = build(datetime.now(timezone.utc).date())
    if not data["matchs"]:
        sys.exit("Aucun match recu : fichier precedent conserve.")
    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(data['matchs'])} matchs ecrits dans {OUTPUT}")


if __name__ == "__main__":
    main()
