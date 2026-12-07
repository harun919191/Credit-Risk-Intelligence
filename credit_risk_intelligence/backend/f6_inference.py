"""Historical F6 adapter for trusted local research; not a strict runtime validator."""
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

FEATURES = ['annual_inc', 'emp_length', 'home_ownership', 'purpose', 'loan_amnt', 'dti']
NUMERIC = ['annual_inc', 'loan_amnt', 'dti']
CATEGORICAL = ['emp_length', 'home_ownership', 'purpose']
MISSING = {'', 'n/a', 'na', 'nan', 'null', 'none', '<na>'}

def normalise(frame):
    if list(frame.columns) != FEATURES:
        raise ValueError('Exact ordered F6 predictors required; targets, dates, metadata and extra fields forbidden')
    out = frame.copy()
    for col in FEATURES:
        value = out[col].astype(str).str.strip()
        missing = value.str.lower().isin(MISSING)
        if col in NUMERIC:
            out[col] = pd.to_numeric(value.mask(missing), errors='raise').astype(float)
            if not np.isfinite(out[col].dropna()).all():
                raise ValueError('Nonfinite numeric predictor')
        else:
            out[col] = value.mask(missing, '__MISSING__')
    return out

def predict(pipe, frame):
    if pipe.named_steps['model'].classes_.tolist() != [0, 1]:
        raise ValueError('Unexpected positive-class order')
    if pipe.named_steps['preprocess'].feature_names_in_.tolist() != FEATURES:
        raise ValueError('Model feature identity mismatch')
    probability = pipe.predict_proba(normalise(frame))[:, 1]
    if not np.isfinite(probability).all() or not ((probability >= 0) & (probability <= 1)).all():
        raise ValueError('Invalid positive-class probability')
    return probability

def load_trusted_bundle(directory, expected_manifest_sha256):
    """Caller must trust the locally supplied hash anchor. Never load uploads/client paths."""
    directory = Path(directory).resolve()
    raw = (directory / 'manifest.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_manifest_sha256:
        raise ValueError('Manifest integrity mismatch')
    manifest = json.loads(raw)
    if manifest['ordered_source_features'] != FEATURES or manifest['release_approved'] or manifest['servable']:
        raise ValueError('Unexpected research bundle identity/status')
    for name, expected in manifest['asset_hashes'].items():
        if Path(name).name != name:
            raise ValueError('Nonlocal bundle asset name')
        with (directory / name).open('rb') as handle:
            if hashlib.file_digest(handle, 'sha256').hexdigest() != expected:
                raise ValueError('Bundle asset integrity mismatch')
    return joblib.load(directory / 'pipeline.joblib'), manifest
