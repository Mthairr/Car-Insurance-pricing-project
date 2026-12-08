"""Pydantic schemas: the precise structure of the input contract and the API responses.

The fields correspond to the columns in `data/train.csv` (excluding the index and 
the targets `nombre_sinistres` / `montant_sinistre`), in accordance with the API contract 
for the practical assignment (TD).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Contrat(BaseModel):
    id_client: str
    id_vehicule: str
    id_contrat: str
    bonus: float = Field(ge=0, le=5)
    type_contrat: Literal["Maxi", "Median1", "Median2", "Mini"]
    duree_contrat: int = Field(ge=0, le=100)
    anciennete_info: int = Field(ge=0, le=100)
    freq_paiement: Literal["Biannual", "Monthly", "Quarterly", "Yearly"]
    paiement: Literal["No", "Yes"]
    utilisation: Literal["AllTrips", "Professional", "Retired", "WorkPrivate"]
    code_postal: str
    conducteur2: Literal["No", "Yes"]
    age_conducteur1: int = Field(ge=0, le=120)
    age_conducteur2: int = Field(ge=0, le=120)
    sex_conducteur1: Literal["F", "M"]
    sex_conducteur2: Literal["F", "M"] | None
    anciennete_permis1: int = Field(ge=0, le=120)
    anciennete_permis2: int = Field(ge=0, le=120)
    anciennete_vehicule: float | None = Field(ge=0, le=150)
    cylindre_vehicule: int = Field(ge=0, le=20000)
    din_vehicule: int = Field(ge=0, le=2000)
    essence_vehicule: Literal["Diesel", "Gasoline", "Hybrid"]
    marque_vehicule: str
    modele_vehicule: str
    debut_vente_vehicule: int = Field(ge=0, le=200)
    fin_vente_vehicule: int = Field(ge=0, le=200)
    vitesse_vehicule: int = Field(ge=0, le=500)
    type_vehicule: Literal["Commercial", "Tourism"]
    prix_vehicule: float = Field(ge=0, le=10_000_000)
    poids_vehicule: float = Field(ge=0, le=100_000)

    model_config = ConfigDict(
        strict=True,
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [
                {
                    "id_client": "A00000001", "id_vehicule": "V01", "id_contrat": "A00000001-V01",
                    "bonus": 0.5, "type_contrat": "Maxi", "duree_contrat": 29,
                    "anciennete_info": 9, "freq_paiement": "Biannual", "paiement": "No",
                    "utilisation": "Retired", "code_postal": "36233", "conducteur2": "No",
                    "age_conducteur1": 85, "age_conducteur2": 0,
                    "sex_conducteur1": "M", "sex_conducteur2": None,
                    "anciennete_permis1": 62, "anciennete_permis2": 0,
                    "anciennete_vehicule": 10, "cylindre_vehicule": 1587, "din_vehicule": 98,
                    "essence_vehicule": "Gasoline", "marque_vehicule": "PEUGEOT",
                    "modele_vehicule": "306", "debut_vente_vehicule": 10,
                    "fin_vente_vehicule": 9, "vitesse_vehicule": 182,
                    "type_vehicule": "Tourism", "prix_vehicule": 20700, "poids_vehicule": 1210,
                }
            ]
        },
    )


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["ok"])


class FrequencyResponse(BaseModel):
    frequency: float = Field(..., ge=0, examples=[0.12])


class AmountResponse(BaseModel):
    amount: float = Field(..., ge=0, examples=[1500.0])


class PredictResponse(BaseModel):
    frequency: float = Field(..., ge=0, examples=[0.12])
    amount: float = Field(..., ge=0, examples=[1500.0])
    premium: float = Field(..., ge=0, examples=[180.0])
