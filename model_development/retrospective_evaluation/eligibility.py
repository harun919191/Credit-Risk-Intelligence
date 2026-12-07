"""Historical representation mapping followed by the actual frozen runtime validators.
No unsupported value is imputed, clipped, category-regrouped or admitted for inference.
"""
from common import *
import numpy as np,pandas as pd
from pydantic import ValidationError
MISSING={'','n/a','na','nan','null','none','<na>'}
F6=['annual_inc','emp_length','home_ownership','purpose','loan_amnt','dti']
NUMERIC={'annual_inc','loan_amnt','dti'}
def map_row(row,features):
    payload={};reasons=[]
    for feature in features:
        value=str(row[feature]).strip()
        missing=value.lower() in MISSING
        if feature in NUMERIC:
            if missing:reasons.append(feature+':unsupported_missing');continue
            try:value=float(pd.to_numeric(value,errors='raise'))
            except (ValueError,TypeError,OverflowError):reasons.append(feature+':invalid_numeric');continue
            if not math.isfinite(value):reasons.append(feature+':nonfinite_numeric');continue
        elif missing:
            if feature=='emp_length':value=None
            else:reasons.append(feature+':unsupported_missing');continue
        payload[feature]=value
    return payload,reasons
def validate_row(row,model):
    payload,reasons=map_row(row,model['features'])
    if len(payload)==len(model['features']):
        try:model['validator'].model_validate(payload)
        except ValidationError as e:
            for error in e.errors(include_input=False):
                field=error['loc'][0];kind='unsupported_category' if error['type']=='literal_error' else 'numeric_domain' if field in NUMERIC else 'other_contract_failure'
                reasons.append(field+':'+kind)
    else:
        # Still validate available fields to retain overlapping failures, without treating
        # parser-missing fields as a second duplicate reason.
        try:model['validator'].model_validate(payload)
        except ValidationError as e:
            for error in e.errors(include_input=False):
                field=error['loc'][0]
                if error['type']=='missing':continue
                kind='unsupported_category' if error['type']=='literal_error' else 'numeric_domain' if field in NUMERIC else 'other_contract_failure'
                reasons.append(field+':'+kind)
    if model['registry']['bundle_id'].startswith('lr-f6'):
        for field,(low,high) in model['registry']['supported_ranges'].items():
            if field in payload and math.isfinite(payload[field]) and not low<=payload[field]<=high:reasons.append(field+':outside_frozen_support')
    return payload,sorted(set(reasons))
def runtime_frame(payloads,features):
    frame=pd.DataFrame(payloads,columns=features)
    frame['emp_length']=frame['emp_length'].where(frame['emp_length'].notna(),'__MISSING__')
    return frame
