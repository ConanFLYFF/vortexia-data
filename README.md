# vortexia-data

Tendances TMDB (films et séries les plus consultés du jour et de la semaine)
pour Vortexia. GitHub les récupère chaque jour et publie `tendances.json`.
Vortexia télécharge ce fichier une fois par jour : la clé TMDB n'est jamais
dans l'application.

Adresse lue par Vortexia :

    https://raw.githubusercontent.com/<compte>/vortexia-data/main/tendances.json

## Mise en place (une seule fois)

1. Sur github.com : **New repository**, nom `vortexia-data`, **Public**
   (il ne contient que des tendances publiques, jamais la clé).
2. **Add file → Upload files** : déposer `build_trends.py` et `README.md`.
3. **Add file → Create new file**, nom `.github/workflows/tendances.yml`,
   coller le contenu du fichier `tendances.yml`, **Commit changes**.
4. **Settings → Secrets and variables → Actions → New repository secret** :
   nom `TMDB_TOKEN`, valeur = ton jeton de lecture TMDB
   (themoviedb.org → Paramètres → API → « Jeton d'accès en lecture à l'API »).
   Avec une clé v3 de 32 caractères, nomme le secret `TMDB_API_KEY`.
5. **Actions → Tendances TMDB → Run workflow** : au bout d'une minute,
   `tendances.json` apparaît dans le dépôt. Ensuite, c'est automatique
   chaque jour.

## Usage commercial

L'API TMDB est gratuite pour un usage non commercial. Avant de vendre
Vortexia, il faut un accord commercial avec TMDB, et afficher dans
l'application : « Ce produit utilise l'API TMDB mais n'est ni approuvé ni
certifié par TMDB. »
