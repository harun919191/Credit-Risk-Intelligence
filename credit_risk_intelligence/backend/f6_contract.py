import integration_bootstrap
from typing import Literal
import math
from pydantic import BaseModel, ConfigDict, Field, field_validator
import pandas as pd

FEATURES = ['annual_inc', 'emp_length', 'home_ownership', 'purpose', 'loan_amnt', 'dti']
RANGES = {'annual_inc': (6000., 1300000.), 'loan_amnt': (1000., 35000.), 'dti': (0., 34.98)}
BUNDLE = 'lr-f6-academic-prototype-v1'
CONTRACT = 'f6-prefunding-academic-v1'
POLICY = 'lr-f6-oof2013-review10-experimental-v1'
EXPLAINER = 'exact-f6-probability-v1'
BACKGROUND = 'development-2013-f6-128-seed20261017-v1'
SUPPORT = 'f6-train2013-envelope-v1'
THRESHOLD = 0.17784334219737416

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

class F6Predictors(Strict):
    annual_inc: float = Field(gt=0, allow_inf_nan=False, description='Self-reported annual income; provisional historical USD.')
    emp_length: Literal['< 1 year', '1 year', '2 years', '3 years', '4 years', '5 years', '6 years', '7 years', '8 years', '9 years', '10+ years'] | None
    home_ownership: Literal['MORTGAGE', 'OWN', 'RENT']
    purpose: Literal['car', 'credit_card', 'debt_consolidation', 'home_improvement', 'house', 'major_purchase', 'medical', 'moving', 'other', 'renewable_energy', 'small_business', 'vacation', 'wedding']
    loan_amnt: float = Field(gt=0, allow_inf_nan=False, description='Final accepted amount before funding; not original request or funded amount. Provisional historical USD.')
    dti: float = Field(ge=0, allow_inf_nan=False, description='Historical-style existing monthly debt payments / self-reported monthly income, excluding mortgage and requested loan, in percentage points. 18.5 means 18.5%.')

    @field_validator('annual_inc', 'loan_amnt', 'dti', mode='before')
    @classmethod
    def finite_json_number(cls, value):
        if type(value) not in [int, float]:
            raise ValueError('A finite JSON number is required')
        try: valid = math.isfinite(float(value))
        except (ValueError, OverflowError): valid = False
        if not valid: raise ValueError('A finite JSON number is required')
        return value

    def historical_frame(self):
        values = self.model_dump()
        if values['emp_length'] is None: values['emp_length'] = '__MISSING__'
        return pd.DataFrame([values], columns=FEATURES)

class F6Request(Strict):
    mode: Literal['manual']
    bundle_id: str = Field(min_length=1, max_length=100)
    contract_id: str = Field(min_length=1, max_length=100)
    policy_id: str = Field(min_length=1, max_length=100)
    explainer_id: str = Field(min_length=1, max_length=100)
    background_id: str = Field(min_length=1, max_length=100)
    currency: Literal['USD']
    dti_unit: Literal['percentage_points']
    predictors: F6Predictors
