"""Offline final-evaluation controls. Only two explicitly released reserved-only data files."""
from pathlib import Path
import os,sys,json,hashlib,time,math,csv
from datetime import datetime
from zoneinfo import ZoneInfo
OUT=Path(__file__).resolve().parent
APP=OUT.parents[1]/'credit_risk_intelligence'
ROOT=Path(r'C:/FYP_LOCAL_ONLY')
CONSTRUCTION=ROOT/'06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14'
RESERVED=CONSTRUCTION/'RESERVED_FINAL_EVALUATION'
RAW=RESERVED/'sample_raw_audit_only.csv.gz'
MEMBERS=RESERVED/'membership_target.csv'
RELEASED=False
ACCESSED=set();DENIED=[]
sys.dont_write_bytecode=True
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
os.environ['MPLCONFIGDIR']=str(OUT/'plot_cache')
(OUT/'runtime_tmp').mkdir(exist_ok=True)
for key in ['TEMP','TMP','TMPDIR']:os.environ[key]=str(OUT/'runtime_tmp')
def audit(event,args):
    if event!='open' or not isinstance(args[0],(str,bytes)):return
    # Windows' null device is a non-persistent diagnostics sink, not a project file.
    if os.fsdecode(args[0]).upper() in ['NUL','\\\\.\\NUL']:return
    p=Path(os.fsdecode(args[0])).resolve();s=p.as_posix().lower();flags=args[2];mode=args[1] or ''
    writing=any(x in mode for x in ['w','a','x','+']) or bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
    if writing and not p.is_relative_to(OUT):
        DENIED.append('write_outside_evaluation');raise PermissionError('Evaluation writes must stay in output directory')
    if p in [RAW,MEMBERS]:
        if writing or not RELEASED:
            DENIED.append('reserved_access_before_protocol_or_write');raise PermissionError('Reserved access not released')
        ACCESSED.add(str(p));return
    prohibited=('/03_data/' in s or '/development/' in s or '/audit_only/' in s or '/reserved_final_evaluation/' in s or p.name.lower() in ['sample_membership_100000.csv','loan.csv'] or '/private/' in s or '/pgdata/' in s)
    if prohibited:
        DENIED.append('prohibited_source');raise PermissionError('Outside authorised evaluation source boundary')
sys.addaudithook(audit)
sys.path.insert(0,str(APP/'backend'))
import integration_bootstrap
def now():return datetime.now(ZoneInfo('Asia/Singapore')).isoformat()
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(name,value,exclusive=False):
    with (OUT/name).open('x' if exclusive else 'w',encoding='utf8') as f:json.dump(value,f,indent=2,allow_nan=False)
def read(name):return json.loads((OUT/name).read_text(encoding='utf8'))
def log(event,**values):
    record={'at':now(),'event':event,**values}
    with (OUT/'execution.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(record,allow_nan=False)+'\n')
    print(event,flush=True)
def table(name,rows):
    if not rows:return
    with (OUT/name).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def protocol_record():
    protocol=read('PRE_EVALUATION_PROTOCOL_v2.json')
    assert sha(OUT/'PRE_EVALUATION_PROTOCOL_v2.json')==(OUT/'PROTOCOL_v2_SHA256.txt').read_text().strip(),'Frozen protocol changed'
    return protocol
def release():
    global RELEASED
    protocol=protocol_record()
    assert protocol['documentary_preflight_passed'] and read('synthetic_checks.json')['passed']
    RELEASED=True
def load_models():
    import importlib.metadata as md
    import joblib,numpy as np
    import f6_contract,contract,f6_inference,research_inference
    import f6_trust_anchor,trust_anchor
    models={}
    for key,assets,anchor,adapter,validator,features,threshold in [
      ('F6',APP/'backend/assets',f6_trust_anchor.REGISTRY_SHA256,f6_inference,f6_contract.F6Predictors,f6_contract.FEATURES,0.17784334219737416),
      ('F4',APP/'backend/f4_runtime/assets',trust_anchor.REGISTRY_SHA256,research_inference,contract.F4Predictors,research_inference.FEATURES,0.1689259366005255)]:
        assert sha(assets/'registry.json')==anchor,'Registry trust anchor mismatch'
        registry=json.loads((assets/'registry.json').read_text());state=json.loads((assets/'fitted_state.json').read_text());schema=json.loads((assets/'contract.json').read_text())
        assert registry['threshold']==threshold and registry['ordered_features']==features and registry['positive_class']==1 and registry['calibration']=='none'
        assert registry['prototype_serving_authorised'] and not registry['production_release_approved']
        assert sys.version==registry['model_environment']['python'],'Python mismatch'
        for p,v in registry['model_environment']['versions'].items():assert md.version(p)==v,'Dependency mismatch: '+p
        for name,digest in registry['asset_hashes'].items():assert Path(name).name==name and sha(assets/name)==digest,'Asset mismatch: '+name
        for name,digest in registry['adapter_hashes'].items():assert sha(assets.parent/name)==digest,'Adapter mismatch: '+name
        canonical=json.dumps(schema,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        assert hashlib.sha256(canonical).hexdigest()==registry['contract_sha256']
        assert list(schema['properties'])==features and schema['x-contract-id']==registry['contract_id'] and not schema['additionalProperties']
        pipeline=joblib.load(assets/'pipeline.joblib') # Only after all trusted hashes/environment checks.
        prep=pipeline.named_steps['preprocess'];model=pipeline.named_steps['model']
        assert model.get_params()==state['model_parameters'] and model.class_weight is None
        assert model.classes_.tolist()==state['class_order']==[0,1] and prep.feature_names_in_.tolist()==features
        for attr,field in [('coef_','coefficient'),('intercept_','intercept'),('n_iter_','iterations')]:assert getattr(model,attr).tolist()==state[field]
        assert prep.get_feature_names_out().tolist()==state['transformed_feature_names']
        numeric=prep.named_transformers_['numeric']
        imputer=numeric.named_steps['imputer'];scaler=numeric.named_steps['scaler']
        assert imputer.statistics_.tolist()==state['numeric_imputer_statistics']
        assert imputer.indicator_.features_.tolist()==state['numeric_missing_indicators']
        for attr,field in [('mean_','scaler_mean'),('scale_','scaler_scale'),('var_','scaler_variance')]:assert getattr(scaler,attr).tolist()==state[field]
        assert int(scaler.n_samples_seen_)==state['scaler_training_n']==18406
        for col,values in zip(['emp_length','home_ownership','purpose'],prep.named_transformers_['categorical'].categories_):assert values.tolist()==state['categorical_vocabularies'][col]
        models[key]={'pipeline':pipeline,'registry':registry,'schema':schema,'state':state,'adapter':adapter,'validator':validator,'features':features,'threshold':threshold,'assets':assets}
    return models
