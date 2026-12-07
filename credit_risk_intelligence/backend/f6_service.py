"""F6 immutable fitted-artifact inference. No source loader, training or calibration."""
import integration_bootstrap
from integration_bootstrap import BASE
import hashlib
import importlib.metadata
import json
import math
import sys
import time
from pathlib import Path
from uuid import uuid4
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from service import ServiceError, canonical, sha  # Unchanged F4 shared safe-error utility.
from f6_contract import FEATURES, RANGES, BUNDLE, CONTRACT, POLICY, EXPLAINER, BACKGROUND, SUPPORT, THRESHOLD
from f6_trust_anchor import REGISTRY_SHA256
import f6_inference as historical
import f6_shap as exact

LIMITATIONS = [
    'Provisional localhost academic prototype for synthetic manual inputs and final pre-funding review; no production or bank-suitability claim.',
    'Uncalibrated historical Charged Off probability; experimental research-derived flag is human review support, not lending approval or rejection.',
    'Loan amount means final accepted amount before funding; historical listed-amount capture timing is not proven and it is not automatically original requested or funded amount.',
    'Currency is provisional historical USD. Source acquisition/version/licence, snapshot timing and DTI component/percentage equivalence remain unresolved.',
    'DTI is existing eligible monthly debt-payment-to-self-reported-monthly-income in percentage points, excluding mortgage and requested loan; not debt balance.',
    'The 2013 nominal 10% threshold does not guarantee 10% future workload or establish an optimal lending policy.',
    'Conservative 2013 training-support gate rejects unsupported inputs without making a lending decision; historical 2014 validation used the full development population.',
    'Exact finite-background marginal/interventional Shapley values explain associations, may break dependence and imply no causal or fairness guarantee.'
]

class F6Engine:
    def __init__(self, assets=None, expected_registry=REGISTRY_SHA256):
        self.assets = Path(assets or BASE / 'assets')
        self.expected_registry = expected_registry
        self.available = False; self.registry = None; self.background = None; self.pipeline = None
        self.explainer = exact.explain
        try: self._load()
        except Exception: self.available = False

    def _verify_files(self):
        if sha(self.assets / 'registry.json') != self.expected_registry: raise ValueError('Registry integrity')
        registry = json.loads((self.assets / 'registry.json').read_text(encoding='utf-8'))
        for name, digest in registry['asset_hashes'].items():
            if Path(name).name != name or sha(self.assets / name) != digest: raise ValueError('Asset integrity')
        for name, digest in registry['adapter_hashes'].items():
            if Path(name).name != name or sha(BASE / name) != digest: raise ValueError('Adapter integrity')
        return registry

    def _load(self):
        reg = self._verify_files()
        for field, expected in {'bundle_id': BUNDLE, 'contract_id': CONTRACT, 'policy_id': POLICY, 'explainer_id': EXPLAINER, 'background_id': BACKGROUND,
                                'support_policy_id': SUPPORT, 'threshold': THRESHOLD, 'ordered_features': FEATURES, 'supported_ranges': {k: list(v) for k, v in RANGES.items()},
                                'calibration': 'none', 'positive_class': 1, 'reconstruction_tolerance': 1e-10}.items():
            if reg[field] != expected: raise ValueError('Version/policy mismatch')
        if not reg['prototype_serving_authorised'] or reg['production_release_approved']: raise ValueError('Approval mismatch')
        if sys.version != reg['model_environment']['python']: raise ValueError('Python environment mismatch')
        for package, version in reg['model_environment']['versions'].items():
            if importlib.metadata.version(package) != version: raise ValueError('Model environment mismatch')
        contract = json.loads((self.assets / 'contract.json').read_text())
        if hashlib.sha256(canonical(contract)).hexdigest() != reg['contract_sha256'] or contract['x-contract-id'] != CONTRACT: raise ValueError('Contract identity')
        if list(contract['properties']) != FEATURES or contract['required'] != FEATURES or contract['additionalProperties']: raise ValueError('Contract predictors')
        pipe = joblib.load(self.assets / 'pipeline.joblib')  # Only after trusted hashes/environment checks.
        state = json.loads((self.assets / 'fitted_state.json').read_text())
        prep = pipe.named_steps['preprocess']; model = pipe.named_steps['model']
        if model.classes_.tolist() != [0, 1] or prep.feature_names_in_.tolist() != FEATURES or model.get_params() != state['model_parameters']: raise ValueError('Fitted identity')
        if model.class_weight is not None or model.coef_.tolist() != state['coefficient'] or model.intercept_.tolist() != state['intercept']: raise ValueError('Estimator identity')
        if prep.get_feature_names_out().tolist() != state['transformed_feature_names']: raise ValueError('Preparation identity')
        for col, values in zip(historical.CATEGORICAL, prep.named_transformers_['categorical'].categories_):
            definition = contract['properties'][col]
            expected = set(definition['anyOf'][0]['enum'] if col == 'emp_length' else definition['enum'])
            if col == 'emp_length': expected.add('__MISSING__')
            if values.tolist() != state['categorical_vocabularies'][col] or set(values) != expected: raise ValueError('Category identity')
        background = pd.read_csv(self.assets / 'background_f6.csv', dtype=str, keep_default_na=False, na_filter=False)
        prov = json.loads((self.assets / 'provenance.json').read_text())
        if list(background.columns) != FEATURES or len(background) != 128 or prov['background_year'] != 2013 or prov['background_predictor_sha256'] != reg['asset_hashes']['background_f6.csv']: raise ValueError('Background provenance')
        with threadpool_limits(limits=1): base = float(historical.predict(pipe, background).mean())
        if abs(base - reg['background_base_value']) > 1e-10: raise ValueError('Background/model base mismatch')
        self.pipeline = pipe; self.background = background; self.base = base; self.registry = reg; self.contract = contract; self.available = True

    def ensure_ready(self):
        if not self.available: raise ServiceError(503, 'MODEL_UNAVAILABLE', 'The F6 model or explanation assets are unavailable.', True)
        try:
            verified = self._verify_files()
            if canonical(verified) != canonical(self.registry) or hashlib.sha256(canonical(self.contract)).hexdigest() != verified['contract_sha256']:
                raise ValueError('In-memory identity mismatch')
        except Exception:
            self.available = False
            raise ServiceError(503, 'ASSET_INTEGRITY_FAILED', 'F6 integrity verification failed; operator review is required.')
        if not callable(self.explainer): raise ServiceError(503, 'EXPLANATION_UNAVAILABLE', 'The required six-source explanation is unavailable.', True)

    def check_identity(self, request):
        self.ensure_ready()
        expected = {'bundle_id': BUNDLE, 'contract_id': CONTRACT, 'policy_id': POLICY, 'explainer_id': EXPLAINER, 'background_id': BACKGROUND}
        if any(getattr(request, key, None) != value for key, value in expected.items()):
            raise ServiceError(409, 'VERSION_MISMATCH', 'Model, contract, policy and explanation versions must match the selected F6 service.')
        fields = []
        for field, (low, high) in RANGES.items():
            if not low <= getattr(request.predictors, field) <= high:
                fields.append({'path': 'predictors.' + field, 'message': f'Outside the provisional 2013 training-support interval [{low:g}, {high:g}]. Unsupported input, not a lending decision.'})
        if fields: raise ServiceError(422, 'UNSUPPORTED_INPUT', 'The input is outside the conservative F6 training-support gate. No assessment was produced; this is not a lending rejection.', False, fields)

    def assess(self, request, request_id):
        self.check_identity(request); start = time.perf_counter()
        frame = request.predictors.historical_frame()
        try:
            with threadpool_limits(limits=1):
                probability = float(historical.predict(self.pipeline, frame)[0]); inference_seconds = time.perf_counter() - start
                t = time.perf_counter(); values, phi, _ = self.explainer(self.pipeline, self.background, frame); explanation_seconds = time.perf_counter() - t
            if phi.shape != (1, 6) or values.shape != (1, 64) or not np.isfinite(phi).all() or not np.isfinite(values).all(): raise ValueError('Incomplete explanation')
            if not math.isfinite(probability) or not 0 <= probability <= 1: raise ValueError('Invalid probability')
            tol = self.registry['reconstruction_tolerance']
            if max(abs(self.base + float(phi[0].sum()) - probability), abs(float(values[0, -1]) - probability), abs(float(values[0, 0]) - self.base)) > tol: raise ValueError('Reconstruction failed')
            self.check_identity(request)
            result = {'request_id': request_id, 'assessment_id': str(uuid4()), 'mode': 'manual', 'bundle_id': BUNDLE, 'contract_id': CONTRACT, 'policy_id': POLICY,
                'probability': probability, 'predicted_class': int(probability >= THRESHOLD), 'threshold': THRESHOLD,
                'explanation': {'explainer_id': EXPLAINER, 'background_id': BACKGROUND, 'output_scale': 'final_probability', 'base_value': self.base,
                    'output_value': probability, 'contributions': [{'feature': f, 'value': float(v)} for f, v in zip(FEATURES, phi[0])],
                    'reconstruction_tolerance': tol, 'contract_id': CONTRACT, 'contract_sha256': self.registry['contract_sha256']},
                'input_context': {'currency': 'USD', 'dti_unit': 'percentage_points', 'decision_point': 'final_pre_funding', 'support_policy_id': SUPPORT},
                'saved': False, 'warnings': ['Persistence is disabled; no saved assessment or restart-safe retry recovery.'], 'limitations': LIMITATIONS}
            json.dumps(result, allow_nan=False)
            return result, {'inference_seconds': inference_seconds, 'explanation_seconds': explanation_seconds, 'total_seconds': time.perf_counter() - start}
        except ServiceError: raise
        except Exception: raise ServiceError(500, 'ASSESSMENT_FAILED', 'F6 probability and complete explanation could not be verified; no successful assessment was returned.')
