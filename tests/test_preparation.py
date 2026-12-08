"""Unit tests for the preprocessing used inside proba_model.pkl (api/preparation.py)."""
import pandas as pd
from sklearn.pipeline import Pipeline

from api.preparation import construire_preprocesseur, manquants_structurels

COLONNES_NUM = ["bonus", "age_conducteur2", "anciennete_permis2"]
COLONNES_CAT = ["type_contrat", "conducteur2"]


def _donnees():
    return pd.DataFrame({
        "bonus": [0.5, None, 1.0],
        "age_conducteur2": [None, 40.0, 35.0],
        "anciennete_permis2": [None, 20.0, 15.0],
        "type_contrat": ["Maxi", None, "Mini"],
        "conducteur2": ["No", "Yes", "Yes"],
    })


def test_manquants_structurels_sans_conducteur2_met_a_zero():
    X = manquants_structurels(_donnees())
    assert X.loc[0, "age_conducteur2"] == 0
    assert X.loc[0, "anciennete_permis2"] == 0


def test_manquants_structurels_avec_conducteur2_inchange():
    X = manquants_structurels(_donnees())
    assert X.loc[1, "age_conducteur2"] == 40
    assert X.loc[2, "anciennete_permis2"] == 15


def test_manquants_structurels_ne_modifie_pas_l_entree():
    donnees = _donnees()
    manquants_structurels(donnees)
    assert pd.isna(donnees.loc[0, "age_conducteur2"])


def test_manquants_structurels_sans_colonne_conducteur2():
    donnees = pd.DataFrame({"bonus": [0.5, 1.0]})
    X = manquants_structurels(donnees)
    pd.testing.assert_frame_equal(X, donnees)


def test_construire_preprocesseur_renvoie_un_pipeline():
    preprocesseur = construire_preprocesseur(COLONNES_NUM, COLONNES_CAT)
    assert isinstance(preprocesseur, Pipeline)
    assert [nom for nom, _ in preprocesseur.steps] == ["structurels", "colonnes"]


def test_construire_preprocesseur_impute_sans_valeur_manquante():
    preprocesseur = construire_preprocesseur(COLONNES_NUM, COLONNES_CAT)
    X = preprocesseur.fit_transform(_donnees())
    assert X.shape[0] == 3
    assert not pd.isna(X).any()
