# Car-Insurance-pricing-project


# Industrialisation du modèle de tarification automobile

Ce document décrit comment les deux modèles du TD de Data Science (fréquence et montant des sinistres) ont été transformés en une **API de tarification** testée, conteneurisée et déployée, en suivant les étapes du TD 2 « Industrialisation IA ».

**API en ligne** : https://car-insurance-pricing-project.onrender.com/docs

---

## 1. Pourquoi industrialiser ?

Un notebook sert à **prouver qu'un modèle fonctionne** : les données sont en mémoire, on lance les cellules dans l'ordre et on lit les résultats. Une entreprise ne peut pas l'exploiter tel quel. Le site de devis ou l'outil des conseillers d'un assureur doit pouvoir envoyer **un contrat** et recevoir **sa prime**, automatiquement, de façon fiable et répétable, sans personne à côté.

Industrialiser, c'est construire cette chaîne :

```
Notebooks (TD 1)            entraînement hors ligne, une fois
      │
      ▼
Modèles sauvegardés          models/*.pkl
      │
      ▼
Traitement à l'unité         un contrat JSON -> une ligne de DataFrame
      │
      ▼
API FastAPI                  valide l'entrée, prédit, répond en JSON
      │
      ▼
Tests automatiques           31 cas, à chaque modification
      │
      ▼
Image Docker                 code + modèles + dépendances figées
      │
      ▼
CI/CD (GitHub Actions)       lint, tests, build, publication, déploiement
```

**Ce que calcule l'API** : la **prime pure**, c'est-à-dire le coût moyen attendu des sinistres du contrat. Le prix réellement payé par le client (prime commerciale) y ajoute des frais, une marge et des taxes, qui sortent du périmètre du projet.

---

## 2. Les deux modèles

```
premium = frequency × amount
          P(au moins un sinistre)   montant attendu d'un sinistre
          (modèle de fréquence)     (modèle de montant)
```

| | Modèle de fréquence | Modèle de montant |
|---|---|---|
| Fichier | `models/proba_model.pkl` | `models/montant_model.pkl` |
| Algorithme | Random Forest (300 arbres) | XGBoost |
| Variables | 15 (voir `api/features.py`) | 2 : `maxi`, `anciennete_vehicule` |
| Sortie | probabilité entre 0 et 1 | montant en euros |
| Prétraitement | inclus dans le pickle (imputation, encodage) | imputation incluse ; `maxi` est calculée à part, dans `api/features.py` |

Les modèles sont **entraînés une seule fois, hors ligne**, dans les notebooks de `developement/`, puis sauvegardés en pickle. L'API ne les ré-entraîne jamais : elle les charge au démarrage et ne fait que prédire.

---

## 3. Organisation du dépôt

```
api/
  main.py            application FastAPI : chargement des modèles, 4 routes, gestion des erreurs 422
  schemas.py         schéma Pydantic du contrat d'entrée et des réponses
  features.py        préparation d'un contrat pour chacun des deux modèles
  tests/             test_features.py (6 cas) et test_api.py (25 cas)
  requirements.txt   dépendances utilisées par l'image Docker
models/              les deux modèles entraînés (pickle)
inference_test/      preparation.py (requis pour charger proba_model.pkl) et l'inférence par lot historique
developement/        notebooks d'exploration et d'entraînement
ui/                  interface de démonstration Streamlit (bonus, hors TD)
Dockerfile           image de l'API
pyproject.toml       dépendances du projet (uv)
uv.lock              versions exactes figées
ruff.toml            configuration du linter
.github/workflows/   CI/CD
```

---

## 4. Démarrage rapide

Toutes les commandes se lancent depuis la racine du dépôt.

**Installer et tester** (avec [uv](https://docs.astral.sh/uv/)) :
```bash
uv sync
uv run ruff check api/
uv run pytest api/tests -v
```

**Lancer l'API en local** :
```bash
uv run uvicorn api.main:app --reload --app-dir .
```
Puis ouvrir http://127.0.0.1:8000/docs, choisir `/predict`, cliquer sur « Try it out » : le contrat d'exemple est déjà rempli.

Sans uv, les mêmes commandes fonctionnent après `pip install -r api/requirements.txt ruff`, en retirant `uv run`.

**Avec Docker** :
```bash
docker build -t prime-api .
docker run --rm -p 8000:8000 prime-api
curl http://localhost:8000/health
```

**Interface de démonstration** : voir [`ui/README.md`](../ui/README.md).

---

## 5. Les étapes du TD

### Étape 1 : récupération des modèles et mise en commun

- Les deux modèles entraînés sont dans `models/`.
- Les notebooks de développement (`developement/`) et l'inférence par lot (`inference_test/`) sont conservés pour la traçabilité.
- Tout est centralisé sur le dépôt GitHub. Chaque membre travaille sur sa branche, les changements arrivent sur `main` par pull request relue par le binôme.

### Étape 2 : traitement des données à l'unité

Les notebooks traitent un DataFrame entier ; l'API reçoit **un contrat à la fois**. C'est le rôle de `api/features.py` :

- `preparer_frequence(contrat)` sélectionne les 15 colonnes brutes attendues par `proba_model.pkl`. L'imputation et l'encodage sont déjà dans le pickle.
- `preparer_montant(contrat)` calcule `maxi = (type_contrat == "Maxi")`, qui n'est pas dans le pickle du modèle de montant (voir `developement/price_prediction.ipynb`), et transmet `anciennete_vehicule`.

Chacune renvoie un DataFrame d'**une ligne**.

### Étape 3 : utilisation des modèles

- Les deux modèles sont sauvegardés en pickle.
- Ils sont chargés **une seule fois**, au démarrage de l'API (`lifespan` dans `main.py`), et non à chaque requête.
- Point technique : `proba_model.pkl` fait référence au module `preparation` (`inference_test/preparation.py`). Ce dossier est donc ajouté au `sys.path` avant le chargement, et copié dans l'image Docker.
- Le Random Forest est passé sur un seul thread au chargement (`n_jobs=1`). Avec `n_jobs=-1`, les arbres sont additionnés en parallèle dans un ordre variable, ce qui changeait le dernier chiffre de la prédiction d'un appel à l'autre.

### Étape 4 : l'API

Framework **FastAPI** : la validation des entrées est faite par Pydantic, et la documentation OpenAPI est générée automatiquement sur `/docs` et `/openapi.json`.

| Route | Méthode | Exemple de réponse |
|---|---|---|
| `/health` | GET | `{"status": "ok"}` |
| `/predict_frequency` | POST | `{"frequency": 0.12}` |
| `/predict_amount` | POST | `{"amount": 1500.0}` |
| `/predict` | POST | `{"frequency": 0.12, "amount": 1500.0, "premium": 180.0}` |

**Validation du contrat d'entrée** (`api/schemas.py`). Le schéma `Contrat` reprend toutes les colonnes du jeu de données, hors cibles :

- tous les champs sont obligatoires ; seuls `sex_conducteur2` et `anciennete_vehicule` peuvent valoir `null` ;
- **types stricts** : `"29"` est refusé pour un entier, `36233` est refusé pour `code_postal` ;
- **modalités autorisées** : les variables catégorielles n'acceptent que les valeurs présentes dans les données (`type_contrat` ∈ Maxi, Median1, Median2, Mini, etc.) ;
- **bornes plausibles** : âges entre 0 et 120, bonus entre 0 et 5, etc. Elles sont volontairement plus larges que les données, et les 100 000 contrats de `train.csv` et `test.csv` les respectent ;
- `NaN` et `Infinity` sont refusés.

Toute entrée invalide renvoie une **erreur 422** indiquant le champ en cause. Un gestionnaire d'erreur dédié (`validation_exception_handler`) ne recopie pas la valeur reçue dans la réponse : par défaut, FastAPI le fait, et une valeur `NaN` ou `Infinity` ne pouvant pas être écrite en JSON, l'erreur 422 se transformait en erreur 500.

### Étape 5 : intégration et déploiement

Voir les sections 7 (Docker), 8 (CI/CD) et 9 (hébergement).

---

## 6. Stratégie de tests

Principe : **chaque règle du contrat d'API du TD est couverte par au moins un test**, puis on cherche activement les entrées qui font échouer l'API. Les tests d'API utilisent `TestClient`, qui envoie de vraies requêtes HTTP à l'application sans lancer de serveur.

Les tests sont écrits sous forme de **16 fonctions**, dont 4 paramétrées (`@pytest.mark.parametrize`) : pytest les exécute une fois par jeu de valeurs, soit **31 cas**.

| Niveau | Fichier | Ce qui est vérifié | Cas |
|---|---|---|---|
| Unitaire | `test_features.py` | colonnes produites pour un contrat, calcul de `maxi` (Maxi et non-Maxi), valeurs `null` et champ absent | 6 |
| API, cas nominal | `test_api.py` | `/health`, réponses numériques positives ou nulles, fréquence entre 0 et 1, `premium = frequency × amount`, champs `null` acceptés, `/docs` et `/openapi.json` | 6 |
| API, déterminisme | `test_api.py` | même entrée, même réponse (2 appels, puis 30 appels) | 2 |
| API, robustesse | `test_api.py` | toujours 4xx, jamais 500 : champ manquant, mauvais type, corps vide, valeurs hors bornes (`1e308`, `-1`), types incorrects (`"29"`, `29.5`, `36233`, `"10"`), modalités inconnues (`"Gold"`, `"Maybe"`), `NaN`, `Infinity`, `-Infinity`, corps non JSON sur les 3 routes de prédiction | 17 |

À ces tests s'ajoutent, dans la CI, l'analyse du code par **ruff** et un **test de démarrage** du conteneur Docker (section 8).

**Bugs trouvés grâce à cette démarche** :

| Bug | Cause | Correction |
|---|---|---|
| Prédiction légèrement différente d'un appel à l'autre | Random Forest en `n_jobs=-1` | `n_jobs=1` au chargement |
| `"bonus": 1e308` provoquait une erreur 500 | valeur trop grande pour le Random Forest (float32) | bornes sur les champs numériques |
| `NaN` et `Infinity` provoquaient une erreur 500 | FastAPI recopie la valeur reçue dans l'erreur 422 | refus de ces valeurs et gestionnaire d'erreur 422 dédié |
| `"type_contrat": "Gold"` ou `"bonus": NaN` donnaient une prime sans erreur | schéma trop permissif | modalités et types stricts |

**Limites connues** : les tests ne vérifient pas la **qualité** des prédictions, évaluée au TD 1. Deux ajouts naturels seraient un test de non-régression (le contrat d'exemple donne toujours la même prime, pour détecter un pickle remplacé par erreur) et un test comparant le traitement d'un contrat seul au traitement par lot des notebooks.

---

## 7. Docker

L'image contient Python, les dépendances aux versions exactes, le code de l'API et les modèles. Elle tourne à l'identique sur un poste de développement, dans la CI et chez l'hébergeur. C'est essentiel pour un pickle, qui doit être rechargé avec la même version de scikit-learn que celle utilisée à l'entraînement.

Points clés du `Dockerfile` :

- base `python:3.14-slim` ;
- les dépendances sont installées **avant** de copier le code : Docker garde cette étape en cache et ne réinstalle rien quand seul le code change ;
- xgboost est installé sans sa dépendance `nvidia-nccl-cu13`, qui sert au calcul sur GPU et est inutile ici. L'image passe de 1,28 Go à 859 Mo ;
- seuls `api/`, `models/` et `inference_test/preparation.py` sont copiés ; `.dockerignore` exclut les notebooks, les données et les environnements virtuels ;
- un `HEALTHCHECK` appelle `/health` toutes les 30 secondes ;
- le port est lu dans la variable `PORT` fournie par l'hébergeur, 8000 par défaut.

Le Dockerfile installe les dépendances avec pip depuis `api/requirements.txt`, pour conserver l'optimisation de xgboost. Les versions de ce fichier doivent rester identiques à celles de `pyproject.toml`.

---

## 8. CI/CD

Fichier : `.github/workflows/ci.yml`. Il se déclenche à chaque push et à chaque pull request.

```
push / pull request
   │
   ▼
Job « Lint and tests »  (serveur Ubuntu neuf)
   1. installation de uv
   2. uv sync --locked : dépendances exactes de uv.lock
   3. ruff check api/  : qualité du code
   4. pytest api/tests : 31 cas
   │  si une étape échoue, le commit est marqué en échec et la suite ne s'exécute pas
   ▼
Job « Build and publish Docker image »  (seulement si le premier job réussit)
   5. docker build
   6. test de démarrage : le conteneur doit répondre sur /health
   7. sur main uniquement : publication de l'image sur ghcr.io
   ▼
Render : redéploiement automatique, seulement si toutes les vérifications réussissent
```

- **CI (intégration continue)** : chaque modification est vérifiée automatiquement **avant** d'être fusionnée ou déployée. Comme la CI part d'un serveur neuf, elle prouve aussi que le projet s'installe à partir du dépôt seul.
- **`--locked`** : si `pyproject.toml` et `uv.lock` ne correspondent plus, l'installation échoue au lieu d'installer d'autres versions.
- **CD (déploiement continu)** : l'image validée est publiée sur GitHub Container Registry (`ghcr.io/mthairr/car-insurance-pricing-project`), et Render redéploie le service quand `main` change. Le réglage Render *Auto-Deploy : After CI Checks Pass* fait qu'il ne déploie que si la CI a réussi.

---

## 9. Hébergement : veille et choix

Le TD demande une veille sur le déploiement et une solution d'hébergement open source.

| Solution | Open source | Besoin d'un serveur | Coût | Remarque |
|---|---|---|---|---|
| Coolify | oui | oui (VM) | gratuit, hors serveur | interface web, déploie une image Docker ou un dépôt Git |
| Dokku | oui | oui (VM) | gratuit, hors serveur | déploiement par `git push`, en ligne de commande |
| CapRover | oui | oui (VM) | gratuit, hors serveur | interface web, basé sur Docker Swarm |
| Render | non (service géré) | non | offre gratuite | se met en veille après 15 min sans requête |
| Hugging Face Spaces (Docker) | non | non | payant | — |
| Koyeb | non | non | carte bancaire exigée | — |

**Choix** : les solutions open source supposent une machine virtuelle, dont nous ne disposons pas. Nous avons donc déployé sur **Render**, à partir du même `Dockerfile`. Comme l'image est standard et publiée sur `ghcr.io`, elle peut être déployée telle quelle sur Coolify, Dokku ou CapRover dès qu'un serveur est disponible.

**Limite de l'offre gratuite** : après 15 minutes sans requête, le service se met en veille ; la requête suivante attend environ 30 secondes, le temps du redémarrage. L'interface Streamlit réessaie automatiquement dans ce cas.

---

## 10. Limites et perspectives

- **Ré-entraînement** : il se fait aujourd'hui à la main, depuis les notebooks. En production, on en ferait un script lancé à chaque révision tarifaire. Le nouveau pickle passerait ensuite par la même chaîne CI/CD.
- **Monitoring** : surveiller la dérive des variables d'entrée par rapport aux données d'entraînement, par exemple avec le PSI (Population Stability Index). Cela demande d'enregistrer les requêtes reçues, ce que l'API ne fait pas encore. La comparaison des prédictions aux sinistres réels n'est possible qu'avec retard : un contrat court sur un an, et le montant d'un sinistre peut mettre longtemps à être connu.
- **Modèles** : le modèle de fréquence prédit la probabilité d'avoir au moins un sinistre, et non le nombre moyen de sinistres ; la prime calculée en est une approximation. Le modèle de montant n'utilise que 2 variables, et ses prédictions restent comprises entre environ 1 230 € et 2 050 €.

---

## 11. Glossaire

- **Pickle** : format Python qui sauvegarde un objet, ici un modèle entraîné, pour le recharger tel quel.
- **API** : programme qui reçoit des requêtes réseau (par exemple `POST /predict`) et répond en JSON.
- **FastAPI / Pydantic** : FastAPI crée l'API ; Pydantic décrit la forme attendue des données et refuse ce qui n'y correspond pas.
- **Linter (ruff)** : outil qui analyse le code sans l'exécuter, pour repérer erreurs probables et problèmes de style.
- **uv** : gestionnaire de dépendances Python ; `uv.lock` fige les versions exactes.
- **Docker** : outil qui empaquette une application et son environnement dans une image, exécutée de façon identique partout. Une image en cours d'exécution s'appelle un conteneur.
- **CI** : vérifications automatiques (lint, tests, build) à chaque modification du code.
- **CD** : livraison et mise en ligne automatiques d'une version validée.
- **PSI** : indicateur qui mesure l'écart entre deux distributions d'une même variable, utilisé pour détecter une dérive des données.
