"""Shared immutable-assets probability/SHAP pathway. No dataset loader or fitting."""
import bootstrap
from bootstrap import BASE
import hashlib,json,math,importlib.metadata,time
from pathlib import Path
from uuid import uuid4
import joblib,numpy as np,pandas as pd
from threadpoolctl import threadpool_limits
import research_inference as historical
import exact_probability_shap as shap_exact
from trust_anchor import REGISTRY_SHA256

FEATURES=['annual_inc','emp_length','home_ownership','purpose']
LIMITATIONS=[
 'Provisional localhost academic prototype using historical Lending Club outcomes; not production or real-customer processing.',
 'Human review support only. Class 1 means flagged for analyst review, not lending rejection; class 0 is not lending approval.',
 'Currency is provisional historical USD pending source/licence/snapshot verification.',
 'The 2013-derived nominal 10% policy is a fixed threshold, not a guarantee of future review volume.',
 'Uncalibrated historical probability and empirical marginal-background Shapley attribution; no causal or fairness claim.'
]

class ServiceError(Exception):
    def __init__(self,status,code,message,retryable=False,field_errors=None):
        self.status=status;self.code=code;self.message=message;self.retryable=retryable;self.field_errors=field_errors or []
        super().__init__(code)

def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

class AssessmentEngine:
    def __init__(self,assets=None,expected_registry=REGISTRY_SHA256):
        self.assets=Path(assets or BASE/'assets');self.expected_registry=expected_registry
        self.available=False;self.explainer=shap_exact.explain;self.registry=None;self.background=None;self.pipeline=None
        self.load_error=None
        try:self._load()
        except Exception:self.available=False;self.load_error='ASSET_VALIDATION_FAILED'

    def _verify_files(self):
        if sha(self.assets/'registry.json')!=self.expected_registry:raise ValueError('Registry identity mismatch')
        registry=json.loads((self.assets/'registry.json').read_text())
        for name,digest in registry['asset_hashes'].items():
            if Path(name).name!=name or sha(self.assets/name)!=digest:raise ValueError('Asset identity mismatch')
        for name,digest in registry['adapter_hashes'].items():
            if Path(name).name!=name or sha(BASE/name)!=digest:raise ValueError('Adapter identity mismatch')
        return registry

    def _load(self):
        registry=self._verify_files()
        if not registry['prototype_serving_authorised'] or registry['production_release_approved']:raise ValueError('Unexpected approval scope')
        if registry['ordered_features']!=FEATURES or registry['calibration']!='none' or registry['positive_class']!=1:raise ValueError('Information-set mismatch')
        contract=json.loads((self.assets/'contract.json').read_text())
        if hashlib.sha256(canonical(contract)).hexdigest()!=registry['contract_sha256'] or contract['x-contract-id']!=registry['contract_id']:raise ValueError('Contract binding mismatch')
        if list(contract['properties'])!=FEATURES or set(contract['required'])!=set(FEATURES):raise ValueError('Contract allowlist mismatch')
        for package,version in registry['model_environment']['versions'].items():
            if importlib.metadata.version(package)!=version:raise ValueError('Model environment mismatch')
        # Deserialise only after registry, assets, adapter and environment verification.
        pipe=joblib.load(self.assets/'pipeline.joblib')
        if list(pipe.named_steps['model'].classes_)!=[0,1] or list(pipe.named_steps['preprocess'].feature_names_in_)!=FEATURES:raise ValueError('Fitted model mismatch')
        state=json.loads((self.assets/'fitted_state.json').read_text())
        if pipe.named_steps['model'].get_params()!=state['model_parameters'] or pipe.named_steps['model'].class_weight is not None:raise ValueError('Estimator mismatch')
        for col,values in zip(FEATURES[1:],pipe.named_steps['preprocess'].named_transformers_['categorical'].categories_):
            expected=set(contract['properties'][col]['enum'])
            if col=='emp_length':expected.discard(None);expected.add('__MISSING__')
            if set(values)!=expected:raise ValueError('Trained/runtime categorical vocabulary mismatch')
        bg=pd.read_csv(self.assets/'background_f4.csv',dtype=str,keep_default_na=False,na_filter=False)
        if list(bg.columns)!=FEATURES or len(bg)!=registry['background_n'] or len(bg)!=128:raise ValueError('Background shape mismatch')
        provenance=json.loads((self.assets/'provenance.json').read_text())
        if provenance['background_year']!=2013 or provenance['background_predictor_sha256']!=registry['asset_hashes']['background_f4.csv']:raise ValueError('Background provenance mismatch')
        with threadpool_limits(limits=1):base=float(historical.predict(pipe,bg).mean())
        if abs(base-registry['background_base_value'])>registry['reconstruction_tolerance']:raise ValueError('Background/model base mismatch')
        self.registry=registry;self.contract=contract;self.pipeline=pipe;self.background=bg;self.base=base;self.available=True

    def ensure_ready(self):
        if not self.available:raise ServiceError(503,'MODEL_UNAVAILABLE','The provisional assessment assets are unavailable.',True)
        try:self._verify_files()
        except Exception:
            self.available=False
            raise ServiceError(503,'ASSET_INTEGRITY_FAILED','Asset integrity verification failed; restart after operator review.',False)
        if not callable(self.explainer):raise ServiceError(503,'EXPLANATION_UNAVAILABLE','The required explainer is unavailable.',True)

    def check_identity(self,request):
        self.ensure_ready()
        if request.bundle_id!=self.registry['bundle_id'] or request.contract_id!=self.registry['contract_id']:
            raise ServiceError(409,'VERSION_MISMATCH','The requested bundle and contract must match the registered provisional version.')

    def assess(self,request,request_id):
        self.check_identity(request);start=time.perf_counter()
        frame=request.predictors.historical_frame()
        try:
            with threadpool_limits(limits=1):
                probability=float(historical.predict(self.pipeline,frame)[0]);infer_seconds=time.perf_counter()-start
                t=time.perf_counter();values,phi,_=self.explainer(self.pipeline,self.background,frame);explain_seconds=time.perf_counter()-t
            tol=self.registry['reconstruction_tolerance']
            if phi.shape!=(1,4) or values.shape!=(1,16) or not np.isfinite(phi).all() or not np.isfinite(values).all():raise ValueError('Incomplete explanation')
            if not math.isfinite(probability) or not 0<=probability<=1:raise ValueError('Invalid probability')
            if max(abs(self.base+float(phi[0].sum())-probability),abs(float(values[0,15])-probability),abs(float(values[0,0])-self.base))>tol:raise ValueError('Explanation reconstruction failed')
            contributions=[{'feature':key,'value':float(v)} for key,v in zip(FEATURES,phi[0])]
            if [c['feature'] for c in contributions]!=FEATURES:raise ValueError('Source-key mismatch')
            # Recheck assets after computation, so a changed background/manifest cannot emit success.
            self.ensure_ready()
            result={'request_id':request_id,'assessment_id':str(uuid4()),'mode':'manual','bundle_id':self.registry['bundle_id'],
                'contract_id':self.registry['contract_id'],'policy_id':self.registry['policy_id'],'probability':probability,
                'predicted_class':int(probability>=self.registry['threshold']),'threshold':self.registry['threshold'],
                'explanation':{'explainer_id':self.registry['explainer_id'],'background_id':self.registry['background_id'],
                    'output_scale':'final_probability','base_value':self.base,'output_value':probability,'contributions':contributions,
                    'reconstruction_tolerance':tol,'contract_id':self.registry['contract_id'],'contract_sha256':self.registry['contract_sha256']},
                'saved':False,'warnings':['Persistence is disabled; no saved assessment or restart-safe retry recovery.'], 'limitations':LIMITATIONS}
            json.dumps(result,allow_nan=False)
            return result,{'inference_seconds':infer_seconds,'explanation_seconds':explain_seconds,'total_seconds':time.perf_counter()-start}
        except ServiceError:raise
        except Exception:raise ServiceError(500,'ASSESSMENT_FAILED','Prediction and explanation could not be verified; no successful assessment was produced.')
