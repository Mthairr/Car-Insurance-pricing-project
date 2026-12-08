# Car-Insurance-pricing-project


# Industrialising the car insurance pricing model

This document describes how the two models from the Data Science practical (claim frequency and claim amount) were turned into a tested, containerised and deployed **pricing API**, following the steps of practical 2, "AI Industrialisation".

**Live de l'application**: https://prime-ui.onrender.com/

Lien de la documentation API : https://car-insurance-pricing-project.onrender.com/docs

---

## 1. Why industrialise?

A notebook is meant to **prove that a model works**: the data is in memory, cells are run in order and results are read on screen. A company cannot use it as is. An insurer's quote website or its advisors' tool must be able to send **one contract** and receive **its premium**, automatically, reliably and repeatably, with nobody watching.

Industrialising means building this chain:

```
Notebooks (practical 1)     offline training, once
      │
      ▼
Saved models                 models/*.pkl
      │
      ▼
Single-row processing        one JSON contract -> one DataFrame row
      │
      ▼
FastAPI API                  validates the input, predicts, answers in JSON
      │
      ▼
Automated tests              49 cases, on every change
      │
      ▼
Docker image                 code + models + pinned dependencies
      │
      ▼
CI/CD (GitHub Actions)       lint, tests, build, publication, deployment
```

**What the API computes**: the **pure premium**, i.e. the expected average cost of the contract's claims. The price actually paid by the customer (commercial premium) adds fees, a margin and taxes, which are outside the scope of the project.

---

## 2. The two models

```
premium = frequency × amount
          P(at least one claim)     expected amount of a claim
          (frequency model)         (amount model)
```

| | Frequency model | Amount model |
|---|---|---|
| File | `models/proba_model.pkl` | `models/montant_model.pkl` |
| Algorithm | Random Forest (300 trees) | XGBoost |
| Features | 15 (see `api/features.py`) | 2: `maxi`, `anciennete_vehicule` |
| Output | probability between 0 and 1 | amount in euros |
| Preprocessing | included in the pickle (imputation, encoding) | imputation included; `maxi` is computed separately, in `api/features.py` |

The models are **trained once, offline**, in the notebooks in `developement/`, then saved as pickles. The API never retrains them: it loads them at startup and only predicts.

---

## 3. Repository layout

```
api/
  main.py            FastAPI application: model loading, 4 routes, 422 error handling
  schemas.py         Pydantic schema of the input contract and of the responses
  features.py        preparation of a contract for each of the two models
tests/               tests of all the Python code (api, inference_test, ui): 49 cases
models/              the two trained models (pickle)
inference_test/      preparation.py (required to load proba_model.pkl) and the original batch inference
developement/        exploration and training notebooks
ui/                  Streamlit demo interface (bonus, outside the practical)
Dockerfile           API image
pyproject.toml       project dependencies (uv), ruff, pytest and coverage configuration
uv.lock              pinned exact versions
.github/workflows/   CI/CD
```

---

## 4. Quick start

All commands are run from the repository root.

**Install and test** (with [uv](https://docs.astral.sh/uv/)):
```bash
uv sync
uv run ruff check api/ tests/ inference_test/ ui/
uv run pytest -v --cov
```
`--cov` shows the test coverage of the code, file by file.

**Run the API locally**:
```bash
uv run uvicorn api.main:app --reload --app-dir .
```
Then open http://127.0.0.1:8000/docs, choose `/predict` and click "Try it out": the example contract is already filled in.

Dependencies are declared only in `pyproject.toml` and pinned in `uv.lock`: the same source is used locally, in the CI and in the Docker image.

**With Docker**:
```bash
docker build -t prime-api .
docker run --rm -p 8000:8000 prime-api
curl http://localhost:8000/health
```

**Demo interface**: see [`ui/README.md`](ui/README.md).

---

## 5. The steps of the practical

### Step 1: collecting the models and sharing the work

- The two trained models are in `models/`.
- The development notebooks (`developement/`) and the batch inference (`inference_test/`) are kept for traceability.
- Everything is centralised in the GitHub repository. Each member works on their own branch, and changes reach `main` through a pull request reviewed by the partner.

### Step 2: single-row data processing

The notebooks process a whole DataFrame; the API receives **one contract at a time**. This is the role of `api/features.py`:

- `preparer_frequence(contrat)` selects the 15 raw columns expected by `proba_model.pkl`. Imputation and encoding are already in the pickle.
- `preparer_montant(contrat)` computes `maxi = (type_contrat == "Maxi")`, which is not in the amount model's pickle (see `developement/price_prediction.ipynb`), and passes `anciennete_vehicule` through.

Each returns a **one-row** DataFrame.

### Step 3: using the models

- Both models are saved as pickles.
- They are loaded **only once**, when the API starts (`lifespan` in `main.py`), not on every request.
- Technical note: `proba_model.pkl` references the `preparation` module (`inference_test/preparation.py`). This folder is therefore added to `sys.path` before loading, and copied into the Docker image.
- The Random Forest is switched to a single thread when loaded (`n_jobs=1`). With `n_jobs=-1`, the trees are summed in parallel in a varying order, which changed the last digit of the prediction from one call to the next.

### Step 4: the API

**FastAPI** framework: input validation is done by Pydantic, and the OpenAPI documentation is generated automatically at `/docs` and `/openapi.json`.

| Route | Method | Example response |
|---|---|---|
| `/health` | GET | `{"status": "ok"}` |
| `/predict_frequency` | POST | `{"frequency": 0.12}` |
| `/predict_amount` | POST | `{"amount": 1500.0}` |
| `/predict` | POST | `{"frequency": 0.12, "amount": 1500.0, "premium": 180.0}` |

**Input contract validation** (`api/schemas.py`). The `Contrat` schema contains every column of the dataset except the targets:

- all fields are required; only `sex_conducteur2` and `anciennete_vehicule` may be `null`;
- **strict types**: `"29"` is rejected for an integer, `36233` is rejected for `code_postal`;
- **allowed categories**: categorical variables only accept values present in the data (`type_contrat` ∈ Maxi, Median1, Median2, Mini, etc.);
- **plausible bounds**: ages between 0 and 120, bonus between 0 and 5, etc. They are deliberately wider than the data, and the 100,000 contracts of `train.csv` and `test.csv` all respect them;
- `NaN` and `Infinity` are rejected.

Any invalid input returns a **422 error** naming the field at fault. A dedicated error handler (`validation_exception_handler`) does not copy the received value into the response: FastAPI does so by default, and since a `NaN` or `Infinity` value cannot be written in JSON, the 422 error turned into a 500 error.

### Step 5: integration and deployment

See sections 7 (Docker), 8 (CI/CD) and 9 (hosting).

---

## 6. Testing strategy

Principle: **every rule of the practical's API contract is covered by at least one test**, then we actively look for inputs that make the API fail. The API tests use `TestClient`, which sends real HTTP requests to the application without starting a server.

The tests are grouped in the `tests/` folder at the root and cover **100% of the project's Python code** (notebooks excluded): `api/`, `inference_test/` and `ui/`. They are written as **38 functions**, 3 of them parametrised (`@pytest.mark.parametrize`): pytest runs them once per set of values, giving **49 cases**.

| Level | File | What is checked | Cases |
|---|---|---|---|
| Unit | `test_features.py` | columns produced for a contract, computation of `maxi` (Maxi and non-Maxi), `null` values and missing field | 6 |
| API, nominal | `test_api.py` | `/health`, non-negative numeric responses, frequency between 0 and 1, `premium = frequency × amount`, `null` fields accepted, `/docs` and `/openapi.json` | 6 |
| API, determinism | `test_api.py` | same input, same response (2 calls, then 30 calls) | 2 |
| API, robustness | `test_api.py` | always 4xx, never 500: missing field, wrong type, empty body, out-of-bounds values (`1e308`, `-1`), incorrect types (`"29"`, `29.5`, `36233`, `"10"`), unknown categories (`"Gold"`, `"Maybe"`), `NaN`, `Infinity`, `-Infinity`, non-JSON body on the 3 prediction routes | 17 |
| Unit | `test_preparation.py` | preprocessing embedded in `proba_model.pkl`: age and licence duration reset to 0 without a second driver, input left unchanged, pipeline built and with no missing value after imputation | 6 |
| Script | `test_inference.py` | batch inference on a small temporary CSV: model loading, output file with and without an `index` column, error when columns are missing | 5 |
| Interface | `test_ui.py` | Streamlit form (`AppTest`) with the API simulated, no network: premium display, sent contract valid against the API schema, unknown vehicle age sent as `null`, retry when the API is asleep (502), HTTP error, API unreachable after 4 attempts | 7 |

On top of these tests, the CI runs **ruff** code analysis and a **startup test** of the Docker container (section 8).

**Bugs found thanks to this approach**:

| Bug | Cause | Fix |
|---|---|---|
| Slightly different prediction from one call to the next | Random Forest with `n_jobs=-1` | `n_jobs=1` when loading |
| `"bonus": 1e308` caused a 500 error | value too large for the Random Forest (float32) | bounds on numeric fields |
| `NaN` and `Infinity` caused a 500 error | FastAPI copies the received value into the 422 error | these values rejected and dedicated 422 error handler |
| `"type_contrat": "Gold"` or `"bonus": NaN` returned a premium without error | schema too permissive | strict categories and types |

**Known limits**: the tests do not check the **quality** of the predictions, which was assessed in practical 1. Two natural additions would be a non-regression test (the example contract always gives the same premium, to detect a pickle replaced by mistake) and a test comparing the processing of a single contract with the notebooks' batch processing.

---

## 7. Docker

The image contains Python, the dependencies at their exact versions, the API code and the models. It runs identically on a development machine, in the CI and at the host. This is essential for a pickle, which must be reloaded with the same scikit-learn version as the one used for training.

Key points of the `Dockerfile`:

- `python:3.14-slim` base, with uv copied from its official image;
- dependencies are installed with `uv sync --locked --no-dev` from `pyproject.toml` and `uv.lock`: exactly the same versions as locally and in the CI, without the test and lint tools;
- they are installed **before** the code is copied: Docker keeps this step in cache and reinstalls nothing when only the code changes;
- `nvidia-nccl-cu13`, an xgboost dependency used only for multi-GPU computation, is excluded in `pyproject.toml` (`[tool.uv] override-dependencies`), since inference runs on CPU. This removes about 200 MB from the image;
- only `api/`, `models/` and `inference_test/preparation.py` are copied; `.dockerignore` excludes the notebooks, the data, the tests, the interface and virtual environments;
- the API runs as a user without root rights (`appuser`);
- a `HEALTHCHECK` calls `/health` every 30 seconds;
- the port is read from the `PORT` variable provided by the host, 8000 by default.

---

## 8. CI/CD

File: `.github/workflows/ci.yml`. It runs on every push and every pull request.

```
push / pull request
   │
   ▼
"Lint and tests" job  (fresh Ubuntu server)
   1. uv installation
   2. uv sync --locked : exact dependencies from uv.lock
   3. ruff check       : code quality (api, tests, inference_test, ui)
   4. pytest --cov     : 49 cases and code coverage
   │  if a step fails, the commit is marked as failed and the rest does not run
   ▼
"Build and publish Docker image" job  (only if the first job succeeds)
   5. docker build
   6. startup test: the container must answer on /health
   7. on main only: image published to ghcr.io
   ▼
Render: automatic redeployment, only if all checks pass
```

- **CI (continuous integration)**: every change is checked automatically **before** it is merged or deployed. Since the CI starts from a fresh server, it also proves that the project installs from the repository alone.
- **`--locked`**: if `pyproject.toml` and `uv.lock` no longer match, installation fails instead of installing other versions.
- **CD (continuous deployment)**: the validated image is published to GitHub Container Registry (`ghcr.io/mthairr/car-insurance-pricing-project`), and Render redeploys the service when `main` changes. The Render setting *Auto-Deploy: After CI Checks Pass* means it only deploys if the CI succeeded.

---

## 9. Hosting: survey and choice

The practical asks for a survey of deployment options and an open-source hosting solution.

| Solution | Open source | Needs a server | Cost | Note |
|---|---|---|---|---|
| Coolify | yes | yes (VM) | free, server excluded | web interface, deploys a Docker image or a Git repository |
| Dokku | yes | yes (VM) | free, server excluded | deployment by `git push`, command line |
| CapRover | yes | yes (VM) | free, server excluded | web interface, based on Docker Swarm |
| Render | no (managed service) | no | free tier | sleeps after 15 min without requests |
| Hugging Face Spaces (Docker) | no | no | paid | — |
| Koyeb | no | no | credit card required | — |

**Choice**: the open-source solutions require a virtual machine, which we do not have. We therefore deployed on **Render**, from the same `Dockerfile`. Since the image is standard and published on `ghcr.io`, it can be deployed as is on Coolify, Dokku or CapRover as soon as a server is available.

**Free tier limit**: after 15 minutes without requests, the service goes to sleep; the next request waits about 30 seconds while it restarts. The Streamlit interface retries automatically in that case.

---

## 10. Limits and next steps

- **Retraining**: it is currently done by hand, from the notebooks. In production, it would be a script run at each pricing review. The new pickle would then go through the same CI/CD chain.
- **Monitoring**: watch the drift of input features compared with the training data, for example with the PSI (Population Stability Index). This requires logging the requests received, which the API does not do yet. Comparing predictions with actual claims is only possible with a delay: a contract runs for a year, and the amount of a claim can take a long time to be known.
- **Models**: the frequency model predicts the probability of having at least one claim, not the average number of claims; the computed premium is an approximation of it. The amount model uses only 2 features, and its predictions stay between about €1,230 and €2,050.

---

## 11. Glossary

- **Pickle**: Python format that saves an object, here a trained model, to reload it as is.
- **API**: program that receives network requests (for example `POST /predict`) and answers in JSON.
- **FastAPI / Pydantic**: FastAPI creates the API; Pydantic describes the expected shape of the data and rejects anything that does not match.
- **Linter (ruff)**: tool that analyses the code without running it, to spot likely errors and style issues.
- **uv**: Python dependency manager; `uv.lock` pins the exact versions.
- **Docker**: tool that packages an application and its environment into an image, run identically everywhere. A running image is called a container.
- **CI**: automatic checks (lint, tests, build) on every code change.
- **CD**: automatic delivery and release of a validated version.
- **PSI**: indicator measuring the gap between two distributions of the same variable, used to detect data drift.
