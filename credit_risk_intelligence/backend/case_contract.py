"""Historical selector envelope. Predictors/labels/paths are forbidden here."""
import integration_bootstrap
from typing import Literal
from uuid import UUID
from pydantic import field_validator
from contract import StrictModel

CATALOGUE = 'f6-development2013-demo-v1'

class F6HistoricalRequest(StrictModel):
    mode: Literal['historical']
    bundle_id: str
    contract_id: str
    policy_id: str
    explainer_id: str
    background_id: str
    currency: Literal['USD']
    dti_unit: Literal['percentage_points']
    catalogue_id: str
    catalogue_sha256: str
    case_id: str

    @field_validator('case_id')
    @classmethod
    def case_uuid(cls, value):
        if str(UUID(value)) != value: raise ValueError('Canonical demonstration UUID required')
        return value
