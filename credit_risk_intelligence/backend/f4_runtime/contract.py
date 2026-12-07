"""Versioned strict manual contract; unknown employment is JSON null only."""
import bootstrap
import math
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,field_validator

Employment=Literal['< 1 year','1 year','2 years','3 years','4 years','5 years','6 years','7 years','8 years','9 years','10+ years']
Purpose=Literal['car','credit_card','debt_consolidation','home_improvement','house','major_purchase','medical','moving','other','renewable_energy','small_business','vacation','wedding']

class StrictModel(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)

class F4Predictors(StrictModel):
    annual_inc:float=Field(gt=0,allow_inf_nan=False,description='Finite positive JSON number; provisional historical USD. No universal maximum.')
    emp_length:Employment|None
    home_ownership:Literal['MORTGAGE','OWN','RENT']
    purpose:Purpose

    @field_validator('annual_inc',mode='before')
    @classmethod
    def exact_number(cls,v):
        if type(v) not in [int,float]:raise ValueError('A finite positive JSON number is required')
        try:valid=math.isfinite(float(v)) and v>0
        except (OverflowError,ValueError):valid=False
        if not valid:raise ValueError('A finite positive JSON number is required')
        return v

    def historical_frame(self):
        import pandas as pd
        # The explicit mapping keeps null distinct from zero/short tenure.
        values=self.model_dump();values['emp_length']='__MISSING__' if self.emp_length is None else self.emp_length
        return pd.DataFrame([values],columns=['annual_inc','emp_length','home_ownership','purpose'])

Identifier=str
class ManualRequest(StrictModel):
    mode:Literal['manual']
    bundle_id:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9_.-]+$')
    contract_id:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9_.-]+$')
    predictors:F4Predictors

class HistoricalRequest(StrictModel):
    mode:Literal['historical']
    bundle_id:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9_.-]+$')
    contract_id:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9_.-]+$')
    case_id:str

    @field_validator('case_id')
    @classmethod
    def valid_uuid(cls,v):
        from uuid import UUID
        UUID(v);return v
