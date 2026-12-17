# P06 - Monitoring des performances applicatives

Projet du module Bases de donnees NoSQL - Licence d'Excellence, filiere
SIIA, Faculte Polydisciplinaire de Khouribga.

Realise par Mohamed Lakhba et Elhachimi Mohamed (groupe NoSQL Squad),
encadre par Pr. Y. Khourdifi.

L'application supervise cinq applications fictives. Un collecteur Python
genere 10 000 mesures de performance, les stocke dans Apache Cassandra,
une API FastAPI permet de les consulter et un tableau de bord Streamlit
affiche les temps de reponse, les erreurs et les alertes.

## Architecture

```text
Applications simulees
        |
Collecteur Python (scripts/generate_data.py)
        |
Apache Cassandra (keyspace monitoring_ks)
        |
API FastAPI (app/main.py)
        |
Tableau de bord Streamlit (dashboard.py)
```

## Modele Cassandra

La modelisation est orientee requetes :

- `applications` : liste des applications supervisees ;
- `metrics_by_app_day` : mesures d'une application pour un jour,
  partition `(app_id, day)`, tri chronologique par `measured_at` ;
- `errors_by_app_day` : uniquement les erreurs, pour les retrouver
  sans filtrer toute la table des mesures ;
- `daily_stats_by_app` : statistiques calculees par jour ;
- `alerts_by_app` : depassements de seuils (temps moyen superieur a
  900 ms ou taux d'erreur superieur a 15 % sur une heure).

Le schema complet est dans `database/schema.cql` et les requetes
principales dans `database/queries.cql`.

## Resultats obtenus

- 5 applications supervisees, 10 000 mesures reparties sur 7 jours
  (2 000 mesures par application) ;
- 245 erreurs et 7 alertes detectees ;
- temps de reponse moyen de 374,2 ms, percentile 95 de 799 ms ;
- alerte lorsqu'une heure compte au moins 20 mesures et que le temps
  moyen depasse 900 ms ou que le taux d'erreur depasse 15 % ;
- API FastAPI de 11 routes et 3 tests unitaires qui passent.

## Structure du projet

```text
app/            API FastAPI et logique metier
dashboard.py    Tableau de bord Streamlit
database/       Schema Cassandra et requetes CQL principales
scripts/        Initialisation de la base et generation des donnees
tests/          Tests unitaires
docker-compose.yml  Cassandra 4.1 en conteneur
```

## Installation sur Mac

Prerequis : Python 3.10 ou plus recent, et Cassandra demarre
(voir les deux possibilites ci-dessous).

```bash
cd projet-p06-monitoring
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Possibilite 1 : Cassandra avec Docker

Si Docker Desktop est deja installe :

```bash
docker compose up -d
```

Attendre environ une minute, le temps que Cassandra demarre.

### Possibilite 2 : Cassandra deja installe

Demarrer Cassandra normalement, par exemple dans la machine virtuelle
Ubuntu, avec le port 9042 accessible depuis le Mac. Si le projet tourne
dans la meme machine que Cassandra, aucune configuration n'est necessaire.

Par defaut le projet cherche Cassandra sur `127.0.0.1:9042`. Pour une
autre adresse :

```bash
export CASSANDRA_HOST=adresse_de_la_machine
export CASSANDRA_PORT=9042
```

## Initialisation et donnees

```bash
python scripts/init_db.py
python scripts/generate_data.py --reset
```

Le deuxieme script insere les 5 applications, 10 000 mesures reparties
sur 7 jours, les erreurs, les statistiques journalieres et les alertes.
L'option `--reset` vide les tables avant insertion, ce qui permet de
relancer la generation proprement.

## Lancement

Terminal 1, l'API :

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Documentation de l'API : http://127.0.0.1:8000/docs

Terminal 2, le tableau de bord :

```bash
source .venv/bin/activate
python -m streamlit run dashboard.py
```

Le tableau de bord s'ouvre sur http://127.0.0.1:8501

## Endpoints principaux

- `GET /health`
- `GET /applications`
- `POST /applications`
- `PUT /applications/{app_id}`
- `GET /applications/{app_id}/metrics?day=AAAA-MM-JJ`
- `GET /applications/{app_id}/errors?day=AAAA-MM-JJ`
- `GET /applications/{app_id}/stats`
- `GET /applications/{app_id}/summary?day=AAAA-MM-JJ`
- `GET /applications/{app_id}/alerts`
- `POST /metrics`

## Tests

```bash
python -m unittest discover -s tests
```

Les tests verifient la generation des 10 000 mesures, leur repartition
sur les 5 applications, les statistiques et la detection des alertes.

## Scenario de demonstration

1. Montrer le keyspace et les tables dans `cqlsh` avec `DESCRIBE`.
2. Executer deux ou trois requetes de `database/queries.cql`.
3. Ouvrir la documentation de l'API et appeler `/health`,
   puis `/applications/plateforme-ecommerce/summary`.
4. Ouvrir le tableau de bord, changer d'application et de jour.
5. Montrer une application en alerte et ses erreurs du jour.
6. Ajouter une mesure avec `POST /metrics`, puis actualiser le tableau
   de bord.

## Arret

`Ctrl+C` dans les deux terminaux. Avec Docker :

```bash
docker compose down
```

Les donnees Cassandra sont conservees dans le volume Docker.
`docker compose down -v` les supprime.

## Problemes frequents

- **Connection refused sur 9042** : Cassandra n'est pas encore demarre
  ou n'est pas accessible a l'adresse configuree. Attendre, puis reessayer.
- **Port 8000 deja utilise** : lancer l'API sur un autre port et adapter
  `API_URL` avant de lancer Streamlit.
- **Aucune application dans le tableau de bord** : relancer
  `python scripts/generate_data.py --reset`.
