"""Historical research adapter, deliberately not the proposed strict application validator."""
import hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
FEATURES=['annual_inc','emp_length','home_ownership','purpose']
MISSING={'','n/a','na','nan','null','none','<na>'}

def normalise(frame):
    if list(frame.columns)!=FEATURES:raise ValueError('Exact ordered F4 predictor columns required; metadata/targets/extras forbidden')
    out=frame.copy()
    for col in FEATURES:
        s=out[col].astype(str).str.strip();missing=s.str.lower().isin(MISSING)
        if col=='annual_inc':
            out[col]=pd.to_numeric(s.mask(missing),errors='raise').astype(float)
            if not np.isfinite(out[col].dropna()).all():raise ValueError('Nonfinite income')
        else:out[col]=s.mask(missing,'__MISSING__')
    return out

def predict(pipe,frame):
    if list(pipe.named_steps['model'].classes_)!=[0,1]:raise ValueError('Unexpected class order')
    return pipe.predict_proba(normalise(frame))[:,1]

def load_trusted_bundle(directory):
    """Only call for these locally produced trusted assets; hashes are integrity, not trust."""
    directory=Path(directory);manifest=json.loads((directory/'manifest.json').read_text())
    for name,expected in manifest['asset_hashes'].items():
        with (directory/name).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected:raise ValueError('Bundle integrity mismatch: '+name)
    return joblib.load(directory/'pipeline.joblib'),manifest
