"""
Inference: probability of a claim on test.csv using proba_model.pkl
Execution:
- From the root directory: python inference_test/inference.py
- From the inference_test directory: python inference.py
"""
import pickle
import sys
from pathlib import Path

import pandas as pd

# Resolving file compatibility issues, regardless of the launch file used
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
API_DIR = PROJECT_ROOT / "api"

# Required to reload the pipeline containing construire_preprocesseur (api/preparation.py)
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
from preparation import construire_preprocesseur  # noqa: F401

MODELE_PATH = PROJECT_ROOT / "models" / "proba_model.pkl"
TEST_PATH = PROJECT_ROOT / "data" / "test.csv"
SORTIE_PATH = BASE_DIR / "predictions_proba_test.csv"


def charger_modele(chemin):
    with open(chemin, "rb") as f:
        return pickle.load(f)


def main():
    # 1. Loading the model
    modele = charger_modele(MODELE_PATH)
    test = pd.read_csv(TEST_PATH, sep=",")
    print("Test chargé :", test.shape)

    # 2. Verification of the columns expected by the model
    colonnes_attendues = list(modele.feature_names_in_)
    manquantes = set(colonnes_attendues) - set(test.columns)
    if manquantes:
        raise ValueError(f"Colonnes manquantes dans {TEST_PATH} : {manquantes}")

    X_test = test[colonnes_attendues]

    # 3. Prediction
    proba = modele.predict_proba(X_test)

    resultat = pd.DataFrame({
        "index": test["index"] if "index" in test.columns else test.index,
        
        "proba": proba[:, 1],
    })

    # 4. Save
    resultat.to_csv(SORTIE_PATH, index=False)
    print(resultat.head())
    print(resultat["proba"].describe().round(4))
    print(f"Prédictions enregistrées dans {SORTIE_PATH}")


if __name__ == "__main__":
    main()