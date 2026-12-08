"""Tests for the batch inference script (inference_test/inference.py), on a small temporary CSV."""
import importlib
import sys

import pandas as pd
import pytest

from inference_test import inference
from tests.test_api import CONTRAT_VALIDE


@pytest.fixture()
def chemins(tmp_path, monkeypatch):
    test_path = tmp_path / "test.csv"
    sortie_path = tmp_path / "predictions.csv"
    monkeypatch.setattr(inference, "TEST_PATH", test_path)
    monkeypatch.setattr(inference, "SORTIE_PATH", sortie_path)
    return test_path, sortie_path


def _ecrire_test(chemin, avec_index):
    lignes = pd.DataFrame([CONTRAT_VALIDE, {**CONTRAT_VALIDE, "type_contrat": "Mini"}])
    if avec_index:
        lignes.insert(0, "index", [101, 102])
    lignes.to_csv(chemin, index=False)


def test_import_ajoute_api_au_sys_path(monkeypatch):
    chemin = str(inference.API_DIR)
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != chemin])
    importlib.reload(inference)
    assert sys.path[0] == chemin


def test_charger_modele():
    modele = inference.charger_modele(inference.MODELE_PATH)
    assert hasattr(modele, "predict_proba")
    assert len(modele.feature_names_in_) == 15


def test_main_avec_colonne_index(chemins):
    test_path, sortie_path = chemins
    _ecrire_test(test_path, avec_index=True)
    inference.main()
    resultat = pd.read_csv(sortie_path)
    assert list(resultat.columns) == ["index", "proba"]
    assert resultat["index"].tolist() == [101, 102]
    assert resultat["proba"].between(0, 1).all()


def test_main_sans_colonne_index(chemins):
    test_path, sortie_path = chemins
    _ecrire_test(test_path, avec_index=False)
    inference.main()
    resultat = pd.read_csv(sortie_path)
    assert resultat["index"].tolist() == [0, 1]


def test_main_colonnes_manquantes(chemins):
    test_path, sortie_path = chemins
    pd.DataFrame({"bonus": [0.5]}).to_csv(test_path, index=False)
    with pytest.raises(ValueError, match="Colonnes manquantes"):
        inference.main()
    assert not sortie_path.exists()