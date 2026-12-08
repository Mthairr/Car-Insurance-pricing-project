"""Tests for the Streamlit demo interface (ui/app.py), with the API call simulated (no network)."""
from pathlib import Path

import pytest
import requests
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "ui" / "app.py")
RESULTAT = {"frequency": 0.1234, "amount": 1500.0, "premium": 185.1}


class FausseReponse:
    def __init__(self, status_code, contenu=None):
        self.status_code = status_code
        self._contenu = contenu
        self.text = str(contenu)

    def json(self):
        return self._contenu


@pytest.fixture(scope="module", autouse=True)
def prechauffage_streamlit():
    AppTest.from_file(APP, default_timeout=600).run()
    

@pytest.fixture()
def appels(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    return []


def _simuler_api(monkeypatch, appels, reponses):
    def faux_post(url, json, timeout):
        appels.append({"url": url, "json": json})
        reponse = reponses[min(len(appels), len(reponses)) - 1]
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    monkeypatch.setattr(requests, "post", faux_post)


def _lancer():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    return at


def _soumettre(at):
    at.button[0].click().run()
    assert not at.exception
    return at


def test_affichage_initial_sans_appel(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [FausseReponse(200, RESULTAT)])
    at = _lancer()
    assert at.title[0].value == "Simulateur de prime d'assurance auto"
    assert len(at.selectbox) == 2
    assert len(at.metric) == 0
    assert appels == []


def test_soumission_affiche_la_prime(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [FausseReponse(200, RESULTAT)])
    at = _soumettre(_lancer())
    assert len(appels) == 1
    assert appels[0]["url"].endswith("/predict")
    assert [m.value for m in at.metric] == ["12.34 %", "1500 €", "185.10 €"]


def test_contrat_envoye_respecte_le_schema_de_l_api(monkeypatch, appels):
    from api.schemas import Contrat

    _simuler_api(monkeypatch, appels, [FausseReponse(200, RESULTAT)])
    _soumettre(_lancer())
    contrat = Contrat.model_validate(appels[0]["json"])
    assert contrat.type_contrat == "Maxi"
    assert contrat.anciennete_vehicule == 10


def test_anciennete_inconnue_envoie_null(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [FausseReponse(200, RESULTAT)])
    at = _lancer()
    at.checkbox[0].check()
    _soumettre(at)
    assert appels[0]["json"]["anciennete_vehicule"] is None


def test_reessaie_si_api_en_veille(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [FausseReponse(502), FausseReponse(200, RESULTAT)])
    at = _soumettre(_lancer())
    assert len(appels) == 2
    assert len(at.metric) == 3


def test_erreur_http_affichee(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [FausseReponse(422, {"detail": "invalide"})])
    at = _soumettre(_lancer())
    assert len(appels) == 1
    assert "Erreur 422" in at.error[0].value


def test_api_injoignable_apres_4_tentatives(monkeypatch, appels):
    _simuler_api(monkeypatch, appels, [requests.exceptions.ConnectionError("hors ligne")])
    at = _soumettre(_lancer())
    assert len(appels) == 4
    assert "Impossible de contacter l'API" in at.error[0].value