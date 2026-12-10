"""Bounded 2013-2014 modelling. No arbitrary input paths, loan exports or model persistence."""
from __future__ import annotations
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse, csv, gzip, hashlib, importlib.metadata, json, platform, sys, time, traceback, warnings
from datetime import datetime, timezone
from pathlib import Path
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / '.runtime'))
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (roc_auc_score, average_precision_score, precision_recall_curve,
    auc, precision_score, recall_score, f1_score, confusion_matrix)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits, threadpool_info
from inspect_sources import ROOT, REFERENCES, FEATURES, sha

DEV = ROOT / '06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT'
MEMBER = DEV / 'membership_target.csv'
RAW = DEV / 'sample_raw_audit_only.csv.gz'
ALLOWED_INPUTS = frozenset([MEMBER.resolve(), RAW.resolve()])
CATEGORICAL = ['emp_length', 'home_ownership', 'purpose']
MISSING = {'', 'n/a', 'na', 'nan', 'null', 'none', '<na>'}
EXACT_SETS = {'F4': FEATURES[:4], 'F6': FEATURES[:6], 'F14': FEATURES}
TARGET_MAP = {'Fully Paid':0, 'Charged Off':1}
MEMBER_COLUMNS = ['source_record_ordinal','raw_record_sha256','origination_year','loan_status_target_source','target','partition']
RAW_COLUMNS = FEATURES + ['issue_d','loan_status']

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest_array(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def membership_digest(ordinals):
    return digest_array(np.asarray(ordinals, dtype='<i8'))

def write_json(path, obj):
    path.write_text(json.dumps(obj,indent=2,allow_nan=False,default=str),encoding='utf-8')

def export_parameters(params):
    # Preserve a library's nonfinite default explicitly without relaxing metric JSON checks.
    return {k:('NaN (library default missing-value marker)' if isinstance(v,float) and np.isnan(v) else v) for k,v in params.items()}

def read_config():
    c = json.loads((BASE/'config.json').read_text())
    require(c['feature_sets'] == EXACT_SETS, 'Feature configuration deviates from the exact authorised sets')
    require(set(c['models']) == {'LogisticRegression','RandomForest','XGBoost'}, 'Unauthorised model configuration')
    require(c['threshold'] == 0.5, 'Fixed baseline threshold must remain 0.5')
    return c

def allowed_read(path, columns):
    path = Path(path).resolve()
    require(path in ALLOWED_INPUTS, 'Input path is outside the two explicit DEVELOPMENT inputs')
    expected = MEMBER_COLUMNS if path == MEMBER.resolve() else RAW_COLUMNS
    require(list(columns) == expected, 'Input projection differs from authorised columns')
    # No inferred NA semantics: retain raw strings until explicit conversion.
    return pd.read_csv(path, usecols=columns, dtype=str, keep_default_na=False, na_filter=False)[columns]

def load_verified():
    evidence_path = ROOT / REFERENCES['milestone_evidence']
    if not evidence_path.is_file():
        raise FileNotFoundError(f'Missing controlled research prerequisite: {evidence_path}')
    evidence = json.loads(evidence_path.read_text(encoding='utf-8-sig'))
    expected = evidence['preservation']['development_hashes']
    before = {p.name:sha(p) for p in (MEMBER, RAW)}
    require(before == expected, 'DEVELOPMENT hashes do not match Milestone A verified construction identity')
    m = allowed_read(MEMBER, MEMBER_COLUMNS)
    raw = allowed_read(RAW, RAW_COLUMNS)
    require(len(m)==len(raw)==48202, 'Development population count mismatch')
    ordinals = pd.to_numeric(m.source_record_ordinal, errors='raise').to_numpy(dtype=np.int64)
    require(len(np.unique(ordinals))==48202 and np.all(ordinals>0) and np.all(np.diff(ordinals)>0), 'Invalid source membership ordinals')
    require(m.raw_record_sha256.str.fullmatch('[0-9a-f]{64}').all(), 'Malformed recorded raw-row identities')
    require(m.raw_record_sha256.nunique()==48202, 'Duplicate recorded raw-row identities')
    require(m.partition.eq('development').all(), 'Non-development membership encountered')
    years = pd.to_numeric(m.origination_year,errors='raise').to_numpy(dtype=np.int64)
    require(set(years)=={2013,2014}, 'Non-authorised year in development membership')
    require(dict(zip(*np.unique(years,return_counts=True)))=={2013:18406,2014:29796}, 'Year counts mismatch')
    dates = pd.to_datetime(raw.issue_d,format='%b-%Y',errors='raise')
    require(np.array_equal(dates.dt.year.to_numpy(),years), 'Positional issue-year/membership mismatch')
    require(raw.loan_status.isin(TARGET_MAP).all(), 'Non-resolved target encountered')
    require(raw.loan_status.equals(m.loan_status_target_source), 'Raw and membership outcome sources disagree')
    targets = pd.to_numeric(m.target,errors='raise').to_numpy(dtype=np.int64)
    require(np.array_equal(raw.loan_status.map(TARGET_MAP).to_numpy(),targets), 'Target encoding/alignment mismatch')
    x = raw[FEATURES].copy()
    require(list(x.columns)==FEATURES, 'Predictor projection mismatch')
    proof = {
        'development_directory':str(DEV), 'input_hashes':before,
        'loaded_raw_columns':RAW_COLUMNS,'loaded_membership_columns':MEMBER_COLUMNS,
        'raw_audit_total_columns':145,'raw_columns_loaded':len(RAW_COLUMNS),
        'records':len(x), 'years':{str(y):int((years==y).sum()) for y in (2013,2014)},
        'year_alignment':True,'outcome_source_alignment':True,'binary_target_alignment':True,
        'distinct_membership_ordinals':48202,'distinct_recorded_raw_row_hashes':48202,
        'membership_binding':'Whole-file identities match Milestone A construction-verified pair; positional years and targets independently reconciled. No new 145-field row-hash reconstruction.',
        'full_predictor_matrix_persisted':False,'individual_records_exported':False,
        'reserved_data_accessed':False,
    }
    return x,targets,years,ordinals,proof

def normalise(frame, features):
    require(list(frame.columns)==list(features), 'Extra, missing, reordered or target/metadata predictor column')
    require(set(features).issubset(FEATURES), 'Unauthorised predictors')
    out=frame.copy()
    for col in features:
        s=out[col].astype(str).str.strip()
        missing=s.str.lower().isin(MISSING)
        if col in CATEGORICAL:
            out[col]=s.mask(missing,'__MISSING__')
        elif col=='earliest_cr_line':
            date=pd.to_datetime(s.mask(missing),format='%b-%Y',errors='raise')
            # Absolute opening month index, not a credit age or an issue-date difference.
            out[col]=(date.dt.year*12 + date.dt.month-1).astype(float)
        else:
            out[col]=pd.to_numeric(s.mask(missing),errors='raise').astype(float)
            require(np.isfinite(out[col].dropna()).all(), f'Nonfinite numeric field {col}')
    return out

def make_pipeline(model_name, features, cfg):
    num=[c for c in features if c not in CATEGORICAL]
    cat=[c for c in features if c in CATEGORICAL]
    numeric=[('imputer',SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True))]
    if model_name=='LogisticRegression': numeric.append(('scaler',StandardScaler()))
    prep=ColumnTransformer([
        ('numeric',Pipeline(numeric),num),
        ('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False,dtype=np.float64),cat)
    ],remainder='drop',verbose_feature_names_out=True,sparse_threshold=0)
    params=dict(cfg['models'][model_name],random_state=cfg['seed'])
    if model_name=='LogisticRegression': model=LogisticRegression(**params)
    elif model_name=='RandomForest': model=RandomForestClassifier(**params)
    else: model=xgboost.XGBClassifier(**params)
    return Pipeline([('preprocess',prep),('model',model)])

def audit_preprocessing(pipe, train, features):
    prep=pipe.named_steps['preprocess']
    require(list(prep.feature_names_in_)==features, 'Actual fitted predictor names differ from exact allowlist')
    numeric=[c for c in features if c not in CATEGORICAL]
    categorical=[c for c in features if c in CATEGORICAL]
    fitted_num=prep.named_transformers_['numeric']
    imputer=fitted_num.named_steps['imputer']
    expected=train[numeric].median().to_numpy()
    expected=np.nan_to_num(expected,nan=0.0)
    require(np.allclose(imputer.statistics_,expected,rtol=0,atol=1e-12), 'Imputer not training-partition fitted')
    encoder=prep.named_transformers_['categorical']
    for i,c in enumerate(categorical):
        require(np.array_equal(encoder.categories_[i],np.sort(train[c].unique())), 'Category vocabulary differs from training partition')
    if 'scaler' in fitted_num.named_steps:
        arr=imputer.transform(train[numeric])
        scaler=fitted_num.named_steps['scaler']
        require(int(scaler.n_samples_seen_)==len(train), 'Scaler fitted row count differs from training size')
        require(np.allclose(scaler.mean_,arr.mean(axis=0),rtol=0,atol=1e-10), 'Scaler training mean mismatch')
    return {'exact_fitted_predictor_allowlist':True,'median_training_only_verified':True,
        'category_vocabulary_training_only_verified':True,'training_rows':len(train),
        'transformed_columns':len(prep.get_feature_names_out()),
        'categorical_vocabulary_sizes':{c:len(encoder.categories_[i]) for i,c in enumerate(categorical)},
        'numeric_missing_indicator_fields':[numeric[i] for i in imputer.indicator_.features_]}

def metric_values(y, p, threshold):
    require(np.isfinite(p).all() and np.all((p>=0)&(p<=1)), 'Invalid predicted probability')
    pred=(p>=threshold).astype(np.int64)
    pr,re,_=precision_recall_curve(y,p)
    cm=confusion_matrix(y,pred,labels=[0,1])
    tn,fp,fn,tp=map(int,cm.ravel())
    return {'roc_auc':float(roc_auc_score(y,p)),
        'pr_auc_average_precision':float(average_precision_score(y,p)),
        'pr_auc_trapezoidal':float(auc(re,pr)),
        'precision':float(precision_score(y,pred,zero_division=0)),
        'recall':float(recall_score(y,pred,zero_division=0)),
        'f1':float(f1_score(y,pred,zero_division=0)),
        'confusion_matrix':cm.tolist(),'tn':tn,'fp':fp,'fn':fn,'tp':tp,
        'predicted_positive_count':int(pred.sum()),'n':len(y),'threshold':threshold,
        'probability_sha256_float64':digest_array(np.asarray(p,dtype='<f8')),
        'probability_sha256_rounded12':digest_array(np.asarray(np.round(p,12),dtype='<f8')),
        'class_sha256':digest_array(pred.astype('<i8'))}

def class_distribution(y):
    return {'n':len(y),'Fully Paid_0':int((y==0).sum()),'Charged Off_1':int((y==1).sum()),'positive_rate':float(np.mean(y))}

def execute(cfg, output, preflight_only=False):
    output.mkdir(parents=True,exist_ok=False)
    log=(output/'execution.log').open('w',encoding='utf-8')
    def emit(msg):
        stamp=datetime.now(timezone.utc).isoformat()
        line=f'{stamp} {msg}'
        print(line,flush=True); log.write(line+'\n'); log.flush()
    controls_before={key:sha(ROOT/rel) for key,rel in REFERENCES.items()}
    x,y,years,ordinals,proof=load_verified()
    train=np.flatnonzero(years==2013); validation=np.flatnonzero(years==2014)
    inner_train,inner_validation=train_test_split(train,test_size=cfg['internal_validation_fraction'],stratify=y[train],random_state=cfg['seed'])
    parts={'internal_train_2013':inner_train,'internal_validation_2013':inner_validation,'full_train_2013':train,'development_validation_2014':validation}
    proof['partitions']={key:{'membership_sha256':membership_digest(ordinals[idx]),'target_sha256':digest_array(y[idx].astype('<i8')),'classes':class_distribution(y[idx])} for key,idx in parts.items()}
    require(not np.intersect1d(ordinals[train],ordinals[validation]).size,'Train/validation membership overlap')
    require(not np.intersect1d(inner_train,inner_validation).size and set(inner_train)|set(inner_validation)==set(train),'Internal split overlap/coverage failure')
    proof['missing_counts']={str(year):{c:int(x.loc[years==year,c].str.strip().str.lower().isin(MISSING).sum()) for c in FEATURES} for year in (2013,2014)}
    write_json(output/'data_verification.json',proof)
    emit('PASS development hashes, schema, population, membership, years and target alignment')
    if preflight_only:
        log.close(); return
    env={'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
        'machine':platform.machine(),'processor':platform.processor(),'logical_cpu_count':os.cpu_count(),
        'versions':{p:importlib.metadata.version(p) for p in ['numpy','pandas','scikit-learn','xgboost','scipy','joblib','threadpoolctl','cloudpickle','narwhals','python-docx','openpyxl']},
        'thread_environment':{k:os.environ[k] for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS')},
        'threadpools':threadpool_info(),'seed':cfg['seed'],'gpu_used':False}
    write_json(output/'environment.json',env)
    write_json(output/'implementation_hashes.json',{name:sha(BASE/name) for name in ['baseline.py','config.json','inspect_sources.py','test_baseline.py']})
    write_json(output/'config_snapshot.json',cfg)
    results=[]; failures=[]
    for feature_set,features in cfg['feature_sets'].items():
        for model_name in cfg['models']:
            name=f'{model_name}_{feature_set}'
            result={'configuration':name,'model':model_name,'feature_set':feature_set,'predictors':features,'seed':cfg['seed'],'phases':{}}
            emit(f'START {name}')
            try:
                for phase,tr,va in [('internal_2013',inner_train,inner_validation),('development_2014',train,validation)]:
                    tx=normalise(x.iloc[tr][features],features)
                    vx=normalise(x.iloc[va][features],features)
                    pipe=make_pipeline(model_name,features,cfg)
                    with warnings.catch_warnings(record=True) as caught, threadpool_limits(limits=1):
                        warnings.simplefilter('always')
                        t=time.perf_counter(); pipe.fit(tx,y[tr]); fit_seconds=time.perf_counter()-t
                        prep_audit=audit_preprocessing(pipe,tx,features)
                        t=time.perf_counter(); probs=pipe.predict_proba(vx)[:,1]; infer_seconds=time.perf_counter()-t
                    metrics=metric_values(y[va],probs,cfg['threshold'])
                    warning_text=sorted(set(f'{w.category.__name__}: {w.message}' for w in caught))
                    if metrics['predicted_positive_count']==0:
                        warning_text.append('No predicted positives at threshold 0.5; precision/F1 recorded as 0 via zero_division=0.')
                    unseen={c:int((~vx[c].isin(tx[c].unique())).sum()) for c in features if c in CATEGORICAL}
                    result['phases'][phase]={'metrics':metrics,'train_classes':class_distribution(y[tr]),'validation_classes':class_distribution(y[va]),
                        'train_membership_sha256':membership_digest(ordinals[tr]),'validation_membership_sha256':membership_digest(ordinals[va]),
                        'train_target_sha256':digest_array(y[tr].astype('<i8')),'validation_target_sha256':digest_array(y[va].astype('<i8')),
                        'fit_seconds_including_preprocessing':fit_seconds,'inference_seconds_including_preprocessing':infer_seconds,
                        'inference_rows':len(va),'inference_seconds_per_record_batch_average':infer_seconds/len(va),
                        'input_normalisation_timed':False,'preprocessing_verification':prep_audit,'unseen_categorical_counts':unseen,
                        'warnings':warning_text,'hyperparameters':export_parameters(pipe.named_steps['model'].get_params(deep=False))}
                    emit(f'PASS {name} {phase}: ROC-AUC={metrics["roc_auc"]:.6f} AP={metrics["pr_auc_average_precision"]:.6f} recall={metrics["recall"]:.6f}; fit={fit_seconds:.3f}s')
                    del pipe,tx,vx,probs
                result['status']='passed'
            except Exception as exc:
                result['status']='failed'; result['error']=f'{type(exc).__name__}: {exc}'
                failures.append({'configuration':name,'error':result['error'],'traceback':traceback.format_exc()})
                emit(f'FAIL {name}: {result["error"]}')
            results.append(result)
            write_json(output/'results.json',results)
    after={p.name:sha(p) for p in (MEMBER, RAW)}
    controls_after={key:sha(ROOT/rel) for key,rel in REFERENCES.items()}
    preservation={'data_before':proof['input_hashes'],'data_after':after,'controls_before':controls_before,'controls_after':controls_after,
        'passed':after==proof['input_hashes'] and controls_before==controls_after,'reserved_data_accessed':False,
        'scope':'Seven consulted controls and the two DEVELOPMENT inputs only. No fresh hash claim for other untouched files.'}
    write_json(output/'preservation.json',preservation)
    write_json(output/'failures.json',failures)
    require(preservation['passed'],'Source preservation verification failed')
    rows=[]
    for r in results:
        for phase,v in r['phases'].items():
            row={'configuration':r['configuration'],'feature_set':r['feature_set'],'model':r['model'],'phase':phase}
            row.update({k:v['metrics'][k] for k in ['roc_auc','pr_auc_average_precision','pr_auc_trapezoidal','precision','recall','f1','tn','fp','fn','tp','n','threshold']})
            row.update({k:v[k] for k in ['fit_seconds_including_preprocessing','inference_seconds_including_preprocessing']})
            rows.append(row)
    if rows:
        with (output/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    emit(f'COMPLETE: {sum(r["status"]=="passed" for r in results)}/9 configurations; {len(failures)} failures; preservation passed')
    log.close()
    require(not failures,'One or more model configurations failed; see failures.json')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',choices=['preflight','run1','run2'],required=True)
    args=parser.parse_args()
    cfg=read_config()
    execute(cfg,BASE/'outputs'/args.run,preflight_only=args.run=='preflight')

if __name__=='__main__':
    main()
