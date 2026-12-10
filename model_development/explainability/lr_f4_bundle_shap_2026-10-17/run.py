"""Bounded research export and probability-SHAP checks; no reserved-data input path."""
import sys
sys.dont_write_bytecode=True
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
import argparse,hashlib,importlib.metadata,json,platform,shutil,time,tracemalloc,warnings,itertools
from pathlib import Path
BASE=Path(__file__).resolve().parent
BASELINE_SOURCE=BASE.parents[1]/'baselines/baseline_2026-10-15'
sys.path.insert(0,str(BASELINE_SOURCE/'.runtime'));sys.path.insert(0,str(BASELINE_SOURCE))
import baseline as b
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits
import research_inference as inference
import exact_probability_shap as shap_exact
from inspect_controls import PATHS,sha
# Frozen evidence uses the original milestone layout outside this clone.
HISTORY=b.ROOT/'07_CODE_AND_NOTEBOOKS'
PRIOR=HISTORY/'baseline_2026-10-15';IMPROVEMENT=HISTORY/'improvement_2026-10-15'
FEATURES=inference.FEATURES
PROTOCOL=json.loads((BASE/'protocol.json').read_text())

def save(path,value):b.write_json(path,value)
def json_hash(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def tree_hashes():
    return {str(p.relative_to(HISTORY)):sha(p) for folder in [PRIOR,IMPROVEMENT] for p in sorted(folder.rglob('*')) if p.is_file()}

def projected_read(path,columns):
    expected={b.MEMBER.resolve():b.MEMBER_COLUMNS,b.RAW.resolve():FEATURES+['issue_d','loan_status']}
    resolved=Path(path).resolve()
    b.require(resolved in expected and columns==expected[resolved],'Unapproved dataset path or projection')
    return pd.read_csv(resolved,usecols=columns,dtype=str,keep_default_na=False,na_filter=False)[columns]

def load_development():
    evidence=json.loads(PATHS['milestone_evidence'].read_text())
    hashes={p.name:sha(p) for p in [b.MEMBER,b.RAW]}
    b.require(hashes==evidence['preservation']['development_hashes'],'Development identity mismatch')
    m=projected_read(b.MEMBER,b.MEMBER_COLUMNS);raw=projected_read(b.RAW,FEATURES+['issue_d','loan_status'])
    b.require(len(m)==len(raw)==48202,'Population mismatch')
    ordinal=pd.to_numeric(m.source_record_ordinal,errors='raise').to_numpy(dtype=np.int64)
    years=pd.to_numeric(m.origination_year,errors='raise').to_numpy(dtype=np.int64)
    y=pd.to_numeric(m.target,errors='raise').to_numpy(dtype=np.int64)
    b.require(m.partition.eq('development').all(),'Non-development membership')
    b.require(len(np.unique(ordinal))==48202 and np.all(np.diff(ordinal)>0),'Invalid source ordinal membership')
    b.require(m.raw_record_sha256.str.fullmatch('[0-9a-f]{64}').all() and m.raw_record_sha256.nunique()==48202,'Invalid recorded row identities')
    b.require(dict(zip(*np.unique(years,return_counts=True)))=={2013:18406,2014:29796},'Unauthorised origination years/counts')
    b.require(np.array_equal(pd.to_datetime(raw.issue_d,format='%b-%Y',errors='raise').dt.year.to_numpy(),years),'Year alignment mismatch')
    b.require(raw.loan_status.equals(m.loan_status_target_source) and raw.loan_status.isin(b.TARGET_MAP).all(),'Target-source alignment mismatch')
    b.require(np.array_equal(raw.loan_status.map(b.TARGET_MAP).to_numpy(),y),'Target mapping mismatch')
    return raw[FEATURES].copy(),y,years,ordinal,hashes

def fitted_state(pipe):
    prep=pipe.named_steps['preprocess'];num=prep.named_transformers_['numeric'];cat=prep.named_transformers_['categorical'];model=pipe.named_steps['model']
    names=prep.get_feature_names_out().tolist()
    groups={f:[] for f in FEATURES}
    for name in names:
        candidates=[f for f in FEATURES if name=='numeric__'+f or name.startswith('categorical__'+f+'_') or name=='numeric__missingindicator_'+f]
        b.require(len(candidates)==1,'Unmapped or multiply grouped transformed column');groups[candidates[0]].append(name)
    return {'ordered_source_features':FEATURES,'transformed_feature_names':names,'source_feature_groups':groups,
        'numeric_imputer_statistics':num.named_steps['imputer'].statistics_.tolist(),
        'numeric_missing_indicators':num.named_steps['imputer'].indicator_.features_.tolist(),
        'scaler_mean':num.named_steps['scaler'].mean_.tolist(),'scaler_scale':num.named_steps['scaler'].scale_.tolist(),
        'scaler_variance':num.named_steps['scaler'].var_.tolist(),'scaler_training_n':int(num.named_steps['scaler'].n_samples_seen_),
        'categorical_vocabularies':{f:values.tolist() for f,values in zip(FEATURES[1:],cat.categories_)},
        'coefficient':model.coef_.tolist(),'intercept':model.intercept_.tolist(),'iterations':model.n_iter_.tolist(),
        'class_order':model.classes_.tolist(),'model_parameters':model.get_params()}

def process_memory():
    if os.name!='nt':return {'available':False}
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
    c=Counters();c.cb=ctypes.sizeof(c)
    kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
    get_memory=ctypes.windll.psapi.GetProcessMemoryInfo
    get_memory.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
    get_memory.restype=wintypes.BOOL
    ok=get_memory(kernel.GetCurrentProcess(),ctypes.byref(c),ctypes.sizeof(c))
    return {'available':bool(ok),'resident_bytes':c.WorkingSetSize,'process_lifetime_peak_resident_bytes':c.PeakWorkingSetSize}

def main(run):
    for path in [BASE/'control_inspection.json', PRIOR/'outputs/run1/results.json',
                 PRIOR/'outputs/run2/results.json', PRIOR/'outputs/run1/environment.json',
                 PRIOR/'baseline.py', PRIOR/'requirements.lock.txt', IMPROVEMENT]:
        if not path.exists():
            raise FileNotFoundError(f'Missing controlled research prerequisite: {path}')
    out=BASE/'outputs'/run;out.mkdir(parents=True,exist_ok=False)
    def emit(msg):print(msg,flush=True);log.write(msg+'\n');log.flush()
    log=(out/'execution.log').open('w',encoding='utf-8')
    original_tree=tree_hashes();controls={k:sha(p) for k,p in PATHS.items()}
    receipt=json.loads((BASE/'control_inspection.json').read_text())
    b.require(controls=={k:v['sha256'] for k,v in receipt.items()},'Controls changed after inspection')
    cfg=b.read_config();baseline_records=json.loads((PRIOR/'outputs/run1/results.json').read_text())
    historic=next(r for r in baseline_records if r['configuration']=='LogisticRegression_F4')
    historic2=next(r for r in json.loads((PRIOR/'outputs/run2/results.json').read_text()) if r['configuration']=='LogisticRegression_F4')
    env_expected=json.loads((PRIOR/'outputs/run1/environment.json').read_text())
    versions={p:importlib.metadata.version(p) for p in env_expected['versions']}
    b.require(versions==env_expected['versions'],'Historical dependency environment differs; cannot silently substitute')
    b.require(historic['predictors']==FEATURES==cfg['feature_sets']['F4'],'Historical feature identity mismatch')
    b.require(historic['phases']['development_2014']['hyperparameters']==historic2['phases']['development_2014']['hyperparameters'],'Ambiguous original configuration')
    save(out/'execution_identity.json',{'code_hashes':{p.name:sha(p) for p in [BASE/'run.py',BASE/'research_inference.py',BASE/'exact_probability_shap.py',BASE/'protocol.json',BASE/'test_candidate.py']},
        'versions':versions,'python':sys.version,'platform':platform.platform(),'processor':platform.processor(),'logical_cpu_n':os.cpu_count(),
        'baseline_code_sha256':sha(PRIOR/'baseline.py'),'control_hashes':controls})
    x,y,years,ordinals,hashes=load_development();tr=np.flatnonzero(years==2013);va=np.flatnonzero(years==2014)
    normal=b.normalise(x,FEATURES);b.require(inference.normalise(x).equals(normal),'Packaged historical adapter differs from original')
    evidence={'data_hashes':hashes,'raw_loaded_columns':FEATURES+['issue_d','loan_status'],'membership_loaded_columns':b.MEMBER_COLUMNS,
        'training_membership_sha256':b.membership_digest(ordinals[tr]),'validation_membership_sha256':b.membership_digest(ordinals[va]),
        'train_classes':b.class_distribution(y[tr]),'validation_classes':b.class_distribution(y[va]),
        'binding':'Known construction-verified file pair, unique membership and positional year/target alignment; no 145-field per-record hash reconstruction.'}
    with threadpool_limits(limits=1),warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        # Reproduce internal historical diagnostic as provenance, not as candidate selection.
        inner_tr,inner_va=train_test_split(tr,test_size=cfg['internal_validation_fraction'],stratify=y[tr],random_state=cfg['seed'])
        internal=b.make_pipeline('LogisticRegression',FEATURES,cfg);internal.fit(normal.iloc[inner_tr],y[inner_tr])
        im=b.metric_values(y[inner_va],internal.predict_proba(normal.iloc[inner_va])[:,1],.5)
        b.require(im==historic['phases']['internal_2013']['metrics'],'Internal diagnostic does not exactly reproduce historical evidence')
        pipe=b.make_pipeline('LogisticRegression',FEATURES,cfg)
        start=time.perf_counter();pipe.fit(normal.iloc[tr],y[tr]);fit_seconds=time.perf_counter()-start
        audit=b.audit_preprocessing(pipe,normal.iloc[tr],FEATURES)
        b.require(pipe.named_steps['model'].get_params()==historic['phases']['development_2014']['hyperparameters'],'Fitted estimator parameters differ')
        start=time.perf_counter();p=inference.predict(pipe,x.iloc[va]);inference_seconds=time.perf_counter()-start
    metrics=b.metric_values(y[va],p,.5)
    b.require(metrics==historic['phases']['development_2014']['metrics'],'2014 probabilities/classes/metrics fail exact historical replay')
    state=fitted_state(pipe);evidence.update(metrics=metrics,internal_metrics=im,preprocessing_audit=audit,fitted_state_sha256=json_hash(state),
        fit_seconds=fit_seconds,development_inference_seconds=inference_seconds,warnings=[str(w.message) for w in caught])
    save(out/'reproduction.json',evidence);emit('PASS exact historical internal and full-2013-to-2014 LR+F4 reproduction')
    bundle=BASE/'candidate_bundle'
    if run=='run1':
        bundle.mkdir(exist_ok=False)
        joblib.dump(pipe,bundle/'pipeline.joblib',compress=3)
        shutil.copyfile(BASE/'research_inference.py',bundle/'research_inference.py')
        shutil.copyfile(BASE/'exact_probability_shap.py',bundle/'exact_probability_shap.py')
        shutil.copyfile(PRIOR/'requirements.lock.txt',bundle/'requirements.lock.txt')
        save(bundle/'fitted_state.json',state)
        manifest={'bundle_id':'lr-f4-unweighted-research-20261017','status':'initial_integration_research_candidate_only','release_approved':False,'servable':False,
            'ordered_features':FEATURES,'positive_class':1,'class_order':[0,1],'training_population':'verified 2013 only, 18406 rows',
            'training_membership_sha256':evidence['training_membership_sha256'],'data_hashes':hashes,'model_parameters':state['model_parameters'],
            'calibration':'none (historical unweighted model)','historical_reproduction_threshold':.5,'approved_operating_threshold':None,
            'approved_contract_id':None,'proposed_contract_id':'f4-proposed-v0','proposed_api_document_sha256':controls['api_v2'],
            'candidate_authority':'16 October State Master and explicit user authorisation 17 October 2026; candidate only',
            'output_function':'predict_proba(historical_normalise(raw_F4))[:, class_1]; identity probability scale',
            'explanation_protocol':PROTOCOL,'environment':{'python':sys.version,'versions':versions},'fitted_state_sha256':json_hash(state),
            'asset_hashes':{p.name:sha(p) for p in sorted(bundle.iterdir()) if p.is_file()},
            'limitations':'Historical adapter preserves legacy coercions/unseen encoding. No approved strict runtime contract, operating policy, registry, case catalogue or release.'}
        save(bundle/'manifest.json',manifest)
    loaded,manifest=inference.load_trusted_bundle(bundle)
    b.require(json_hash(fitted_state(loaded))==json_hash(state),'Persisted and fresh-fit model states differ')
    b.require(np.array_equal(inference.predict(loaded,x.iloc[va]),p),'Bundle round-trip predictions differ')
    emit('PASS trusted bundle integrity, fitted state and complete 2014 prediction round trip')
    rng=np.random.default_rng(PROTOCOL['background_seed']);bg=np.sort(rng.choice(tr,size=PROTOCOL['background_n'],replace=False))
    rng=np.random.default_rng(PROTOCOL['verification_seed']);queries=np.r_[np.sort(rng.choice(np.setdiff1d(tr,bg),size=16,replace=False)),np.sort(rng.choice(va,size=16,replace=False))]
    b.require(not np.intersect1d(bg,queries).size and np.all(years[bg]==2013),'SHAP background/query membership violated')
    background=x.iloc[bg].reset_index(drop=True);query=x.iloc[queries].reset_index(drop=True)
    cpu_start=time.process_time();memory_before=process_memory();tracemalloc.start()
    with threadpool_limits(limits=1):
        values,phi,durations=shap_exact.explain(loaded,background,query)
        values2,phi2,warm=shap_exact.explain(loaded,background,query)
        separate=np.array([shap_exact.coalition_values(loaded,background,row,separate=True) for _,row in query.iloc[:4].iterrows()])
    _,python_peak=tracemalloc.get_traced_memory();tracemalloc.stop();memory_after=process_memory()
    outputs=inference.predict(loaded,query);base=float(inference.predict(loaded,background).mean())
    reconstruction=np.abs(base+phi.sum(axis=1)-outputs)
    permutation=np.array([shap_exact.permutation_attributions(v) for v in values])
    errors={'max_reconstruction_absolute_error':float(reconstruction.max()),'max_permutation_formula_difference':float(np.abs(permutation-phi).max()),
        'max_coalition_batch_difference':float(np.abs(separate-values[:4]).max()),'max_direct_output_difference':float(np.abs(values[:,15]-outputs).max()),
        'max_empty_coalition_base_difference':float(np.abs(values[:,0]-base).max()),'repeat_max_attribution_difference':float(np.abs(phi-phi2).max())}
    b.require(np.isfinite(phi).all() and phi.shape==(32,4),'Incomplete/nonfinite source attributions')
    b.require(max(errors.values())<=PROTOCOL['proposed_reconstruction_absolute_tolerance'],'Probability explanation numerical verification failed')
    timings={'first_batch_per_query_seconds':durations.tolist(),'warm_batch_per_query_seconds':warm.tolist(),
        'first_query_seconds':float(durations[0]),'first_pass_median_seconds':float(np.median(durations)),'first_pass_p95_seconds':float(np.quantile(durations,.95)),
        'warm_median_seconds':float(np.median(warm)),'warm_p95_seconds':float(np.quantile(warm,.95)),'warm_max_seconds':float(warm.max())}
    explanation={'method':'Custom explicit exact 4-source-feature empirical interventional SHAP enumeration; identity link; no SHAP library invocation',
        'output_scale':'Charged Off probability, uncalibrated historical model','source_features':FEATURES,'background_n':len(bg),'verification_n':len(queries),
        'verification_year_counts':{'2013':16,'2014':16},'background_membership_sha256':b.membership_digest(ordinals[bg]),
        'verification_membership_sha256':b.membership_digest(ordinals[queries]),'background_predictor_sha256':hashlib.sha256(background.to_csv(index=False).encode()).hexdigest(),
        'coalition_count_per_query':16,'hybrid_rows_per_query':16*len(bg),'base_value':base,
        'coalition_values_sha256':b.digest_array(values),'attribution_sha256':b.digest_array(phi),'output_sha256':b.digest_array(outputs),
        'grouping_complete':set(state['source_feature_groups'])==set(FEATURES),'numerical_errors':errors,'timings':timings,
        'resource_use':{'python_tracemalloc_peak_bytes':python_peak,'process_before':memory_before,'process_after':memory_after,
            'explanation_verification_cpu_seconds':time.process_time()-cpu_start,'threads':1},
        'proposed_absolute_tolerance':1e-10,'tolerance_approved':False,
        'no_record_values_or_individual_attributions_exported':True,'demonstration_catalogue_created':False,
        'limitations':'Exact for this finite background coalition game, not the full population/conditional distribution. Marginal replacement can break dependence. This sample is numerical feasibility, not global interpretation or release latency acceptance.'}
    save(out/'shap_feasibility.json',explanation);emit('PASS probability SHAP reconstruction, all four source groups, 24-permutation and independent coalition-batching checks')
    preserve={'original_evidence_before':original_tree,'original_evidence_after':tree_hashes(),
        'control_before':controls,'control_after':{k:sha(p) for k,p in PATHS.items()},'data_before':hashes,'data_after':{p.name:sha(p) for p in [b.MEMBER,b.RAW]},
        'reserved_data_accessed':False}
    preserve['passed']=preserve['original_evidence_before']==preserve['original_evidence_after'] and preserve['control_before']==preserve['control_after'] and preserve['data_before']==preserve['data_after']
    save(out/'preservation.json',preserve);b.require(preserve['passed'],'Preservation check failed')
    save(out/'failures.json',[]);emit('COMPLETE bounded candidate export and SHAP feasibility; original evidence/data/controls unchanged');log.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',choices=['run1','run2'],required=True);args=parser.parse_args()
    try:main(args.run)
    except Exception as exc:
        import traceback
        print(traceback.format_exc(),flush=True)
        raise
