"""Calendrier de tous les sports (hors foot) pour Vortexia : sports.json.

Donnees publiques gratuites d'ESPN, sans cle. Le robot les recupere chaque
nuit, jour par jour (hier a J+8), pour que l'application n'ait plus qu'un
fichier a telecharger ; elle relit seulement les scores du jour en direct.
Format des lignes identique a matchs.json, avec sport, titre, detail,
minutes et lieu en plus.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

OUTPUT = os.environ.get("VORTEXIA_SPORTS_OUTPUT", "sports.json")
ROOT = "https://site.api.espn.com/apis/site/v2/sports/"

# (sport, competition, chemin ESPN, duree en minutes) : comme l'application.
LEAGUES = [
    ("Rugby", "Top 14", "rugby/270559", 100),
    ("Rugby", "Champions Cup", "rugby/271937", 100),
    ("Rugby", "Tournoi des Six Nations", "rugby/180659", 100),
    ("Rugby", "Super Rugby", "rugby/242041", 100),
    ("Basket", "NBA", "basketball/nba", 150),
    ("Basket", "WNBA", "basketball/wnba", 130),
    ("Tennis", "ATP", "tennis/atp", 120),
    ("Tennis", "WTA", "tennis/wta", 110),
    ("F1", "Formule 1", "racing/f1", 120),
    ("Foot US", "NFL", "football/nfl", 200),
    ("Hockey", "NHL", "hockey/nhl", 160),
    ("Baseball", "MLB", "baseball/mlb", 190),
]

SESSIONS = {
    "FP1": "Essais libres 1", "FP2": "Essais libres 2",
    "FP3": "Essais libres 3", "Qual": "Qualifications",
    "SS": "Qualifs sprint", "Sprint": "Sprint", "Race": "Course",
}

# Memes noms francais que l'application (vortex_sport_fr.dart).
TEAMS = {
    "Stade Francais Paris": "Stade Français Paris",
    "Stade Francais": "Stade Français",
    "Bordeaux Begles": "Bordeaux-Bègles",
    "Montpellier Herault": "Montpellier Hérault",
    "Clermont Auvergne": "ASM Clermont Auvergne",
    "France": "France", "England": "Angleterre", "Ireland": "Irlande",
    "Scotland": "Écosse", "Wales": "Pays de Galles", "Italy": "Italie",
}
RUGBY_ONLY = {"Toulouse": "Stade Toulousain", "La Rochelle": "Stade Rochelais"}


def fetch(path, day):
    url = f"{ROOT}{path}/scoreboard?dates={day:%Y%m%d}"
    request = urllib.request.Request(url, headers={"User-Agent": "Vortexia-Data/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)
        except (urllib.error.URLError, ValueError):
            time.sleep(2 + attempt * 2)
    return {}


def status(raw):
    kind = ((raw or {}).get("type") or {})
    state = kind.get("state")
    if state == "in":
        return "IN_PLAY"
    if state == "post":
        return "FINISHED"
    return "POSTPONED" if "POSTPONED" in str(kind.get("name")) else "TIMED"


def side(competitor, sport):
    team = competitor.get("team")
    if team:
        name = team.get("displayName") or ""
        name = TEAMS.get(name) or (RUGBY_ONLY.get(name) if sport == "Rugby" else None) or name
        return {"nom": name, "court": team.get("shortDisplayName") or "",
                "code": team.get("abbreviation") or "", "logo": team.get("logo") or ""}
    athlete = competitor.get("athlete") or {}
    name = athlete.get("displayName") or ""
    return {"nom": name, "court": name.split(" ")[-1] if name else "", "code": "",
            "logo": (athlete.get("flag") or {}).get("href") or ""}


def number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def convert(sport, name, path, minutes, data):
    rows = []
    for event in data.get("events") or []:
        groups = event.get("groupings")
        matches = ([m for g in groups for m in g.get("competitions") or []]
                   if groups else event.get("competitions") or [])
        for match in matches:
            ident = number(match.get("id") or event.get("id"))
            start = match.get("date") or event.get("date")
            if ident is None or not start:
                continue
            base = {"id": ident, "competition": name, "code": "espn:" + path,
                    "debut": start, "statut": status(match.get("status")),
                    "sport": sport, "minutes": minutes,
                    "lieu": (match.get("venue") or {}).get("fullName") or ""}
            if sport == "F1":
                kind = (match.get("type") or {}).get("abbreviation") or ""
                base.update({
                    "domicile": {"nom": SESSIONS.get(kind, kind)}, "exterieur": {},
                    "titre": event.get("name") or "", "minutes": 120 if kind == "Race" else 60,
                    "lieu": (event.get("circuit") or {}).get("fullName") or base["lieu"],
                    "score": [None, None]})
                rows.append(base)
                continue
            competitors = {c.get("homeAway"): c for c in match.get("competitors") or []}
            home, away = competitors.get("home"), competitors.get("away")
            if not home or not away:
                continue
            started = ((match.get("status") or {}).get("type") or {}).get("state") != "pre"
            score = [number(home.get("score")) if started else None,
                     number(away.get("score")) if started else None]
            detail = ""
            if sport == "Tennis":
                sets, won = [], [0, 0]
                for h, a in zip(home.get("linescores") or [], away.get("linescores") or []):
                    sets.append(f"{int(h.get('value') or 0)}-{int(a.get('value') or 0)}")
                    won[0] += 1 if h.get("winner") else 0
                    won[1] += 1 if a.get("winner") else 0
                detail = "  ".join(sets)
                score = won if sets else [None, None]
            base.update({"domicile": side(home, sport), "exterieur": side(away, sport),
                         "score": score, "detail": detail,
                         "titre": (event.get("name") or "") if sport == "Tennis" else ""})
            rows.append(base)
    return rows


def build(today):
    rows = {}
    for sport, name, path, minutes in LEAGUES:
        for offset in range(-1, 9):
            data = fetch(path, today + timedelta(days=offset))
            for row in convert(sport, name, path, minutes, data):
                rows[f"{row['code']}#{row['id']}"] = row
            time.sleep(0.3)
    ordered = sorted(rows.values(), key=lambda r: (r["debut"], r["id"]))
    return {"genere": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "matchs": ordered}


def main():
    data = build(datetime.now(timezone.utc).date())
    if not data["matchs"]:
        sys.exit("Aucun evenement recu : fichier precedent conserve.")
    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(data['matchs'])} evenements ecrits dans {OUTPUT}")


if __name__ == "__main__":
    main()
