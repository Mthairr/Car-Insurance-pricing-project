# Interface de démonstration (Streamlit)

**URL publique : https://prime-ui.onrender.com**

Petit formulaire web qui appelle l'API déjà déployée sur Render
(https://car-insurance-pricing-project.onrender.com) et affiche le résultat
(probabilité de sinistre, montant attendu, prime pure). Ce n'est **pas**
l'API elle-même (voir [`../api/README.md`](../api/README.md)) — c'est une
démonstration visuelle en plus, utile pour une présentation.

## Lancer en local

```bash
pip install -r ui/requirements.txt
streamlit run ui/app.py
```

Puis ouvrir http://localhost:8501.

## Remarque

Le champ `API_URL` en haut de [`app.py`](app.py) pointe vers l'API en
production. Pour tester contre une API lancée en local à la place
(`uvicorn api.main:app`), changer cette valeur en `http://localhost:8000`.

Le plan gratuit de Render met le service en veille après 15 minutes
d'inactivité : le premier appel après une veille peut prendre jusqu'à une
minute (c'est normal, l'interface l'indique).

## Déploiement : comment ça marche (CI/CD)

Ce service et l'API ([`../api/README.md`](../api/README.md)) sont déployés
**indépendamment**, mais tous les deux déclenchés par le même événement :
un `git push` sur la branche `Moussa_1`.

```
git push (branche Moussa_1)
        │
        ├──► GitHub Actions (CI)        teste et build UNIQUEMENT l'API
        │        (.github/workflows/ci.yml)
        │        - ruff + pytest sur api/
        │        - build de l'image Docker de l'API
        │
        ├──► Render : service "prime-api"     (CD, indépendant de la CI)
        │        - détecte le push, reconstruit l'image Docker, redéploie
        │
        └──► Render : service "prime-ui"      (CD, indépendant de la CI)
                 - détecte le push, réinstalle ui/requirements.txt, redéploie
```

Deux points importants à retenir :

1. **La CI (GitHub Actions) ne couvre que l'API.** Il n'y a aucun test
   automatique pour `ui/app.py` — ce service n'a pas de suite de tests
   (à la différence de `api/tests/`, 16 tests). C'est un choix volontaire :
   l'UI est une démonstration visuelle annexe, pas le livrable évalué par le
   TD.

2. **Render ne dépend pas du résultat de la CI.** Render surveille le dépôt
   GitHub directement (webhook sur la branche `Moussa_1`) et redéploie dès
   qu'un commit arrive, **même si le job GitHub Actions a échoué ou est
   encore en cours**. Les deux pipelines (CI sur GitHub, déploiement sur
   Render) sont déclenchés par le même push mais ne sont pas connectés entre
   eux — contrairement à un CI/CD "gated" classique où le déploiement
   attendrait que les tests passent.

Concrètement, pour ce service `prime-ui` :
- **Type de service Render** : Web Service Python natif (pas de Docker,
  contrairement à l'API)
- **Build Command** : `pip install -r ui/requirements.txt`
- **Start Command** : `streamlit run ui/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
- **URL publique** : https://prime-ui.onrender.com
