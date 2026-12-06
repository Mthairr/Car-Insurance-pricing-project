"""Preparing a single observation (a contract, in dict/JSON format) for both models.

The two pickle files (`models/proba_model.pkl`, `models/montant_model.pkl`) 
are `sklearn.Pipeline` objects that already incorporate their own preprocessing
steps (imputation, encoding). Consequently, these functions simply need to select 
or derive the appropriate raw columns—in the correct format—from the contract received 
via the API.
"""
import pandas as pd

COLONNES_FREQUENCE_NUM = [
    "bonus", "anciennete_vehicule", "din_vehicule", "anciennete_permis1",
    "age_conducteur1", "cylindre_vehicule", "age_conducteur2", "anciennete_permis2",
    "prix_vehicule", "poids_vehicule", "vitesse_vehicule",
    "debut_vente_vehicule", "fin_vente_vehicule",
]
COLONNES_FREQUENCE_CAT = ["type_contrat", "conducteur2"]
COLONNES_FREQUENCE = COLONNES_FREQUENCE_NUM + COLONNES_FREQUENCE_CAT


def preparer_frequence(contrat: dict) -> pd.DataFrame:
    """Row expected by proba_model.pkl (15 raw columns; preprocessing is included within the pickle file)."""
    ligne = {col: contrat.get(col) for col in COLONNES_FREQUENCE}
    return pd.DataFrame([ligne])


def preparer_montant(contrat: dict) -> pd.DataFrame:
    """Line expected by montant_model.pkl: maximum derivative with respect to type_contrat (outside of the pickle file;
    see price_prediction.ipynb)."""
    ligne = {
        "maxi": int(contrat.get("type_contrat") == "Maxi"),
        "anciennete_vehicule": contrat.get("anciennete_vehicule"),
    }
    return pd.DataFrame([ligne])
