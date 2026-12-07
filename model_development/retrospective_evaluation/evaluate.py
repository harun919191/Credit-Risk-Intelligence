"""Approved final reserved-only retrospective evaluation; no training or record exports.
Run preflight and synthetic_checks first. No web application or database is imported.
"""
from common import *
from collections import Counter,defaultdict
from contextlib import ExitStack
from unittest.mock import patch
import numpy as np,pandas as pd
from threadpoolctl import threadpool_limits,threadpool_info
from eligibility import validate_row,runtime_frame
from metrics import compute,verify,reliability,bootstrap
from figures import create

def run():
    assert not (OUT/'RESERVED_ACCESS_STATUS.json').exists(),'An access attempt exists: establish its state; do not overwrite/restart blindly'
    models=load_models();protocol=protocol_record()
    assert all(sha(OUT/name)==digest for name,digest in protocol['code_sha256'].items()),'Pre-evaluation code identity changed'
    assert read('synthetic_checks.json')['passed'];release()
    started=time.perf_counter();cpu=time.process_time()
    dump('RESERVED_ACCESS_STATUS.json',{'started_at':now(),'reserved_access_attempt_started':True,'completed':False,'protocol_sha256':sha(OUT/'PRE_EVALUATION_PROTOCOL_v2.json')},True)
    log('reserved_only_access_started',protocol_sha256=sha(OUT/'PRE_EVALUATION_PROTOCOL_v2.json'))
    verified={}
    for name,digest in protocol['expected_sources'].items():
        verified[name]=sha(Path(name));assert verified[name]==digest,'Reserved source identity mismatch'
    log('reserved_file_hashes_match_documentary_manifest')
    member=pd.read_csv(MEMBERS,usecols=protocol['member_columns'],dtype=str,keep_default_na=False,na_filter=False)
    data=pd.read_csv(RAW,usecols=protocol['raw_columns'],dtype=str,keep_default_na=False,na_filter=False)
    n=protocol['expected_n'];assert len(member)==len(data)==n and data.shape[1]==10
    ordinals=pd.to_numeric(member['source_record_ordinal'],errors='raise').to_numpy(dtype=np.int64)
    assert np.all(np.diff(ordinals)>0) and ordinals.min()>=1 and ordinals.max()<=2260668
    assert member['raw_record_sha256'].str.fullmatch('[0-9a-f]{64}').all() and member['raw_record_sha256'].nunique()==n
    assert member['selection_rank_sha256'].str.fullmatch('[0-9a-f]{64}').all() and member['selection_rank_sha256'].nunique()==n
    expected_ranks=[hashlib.sha256(f'M31882|seed=20261014|sha256=23783ef320e4df24ac113d6e5b830edb909912b7783d49b89aacd5690dc9120c|record={ordinal}'.encode('ascii')).hexdigest() for ordinal in ordinals]
    assert np.array_equal(member['selection_rank_sha256'].to_numpy(),expected_ranks)
    assert (member['partition']=='reserved_final_evaluation').all() and (member['origination_year']=='2015').all()
    assert data['issue_d'].str.fullmatch('(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-2015').all()
    assert (data['term'].str.strip()=='36 months').all() and (data['application_type']=='Individual').all()
    assert data['loan_status'].isin(['Fully Paid','Charged Off']).all() and member['target'].isin(['0','1']).all()
    assert np.array_equal(data['loan_status'].to_numpy(),member['loan_status_target_source'].to_numpy())
    y=(data['loan_status']=='Charged Off').to_numpy(dtype=np.int64)
    assert np.array_equal(y,member['target'].to_numpy(dtype=np.int64)) and int(y.sum())==7699 and int((y==0).sum())==44099
    membership={'passed':True,'n':n,'fully_paid':44099,'charged_off':7699,'year':2015,'population':'selected Individual, 36-month, exact resolved historical loans','both_file_hashes_match':True,'positional_label_target_year_alignment':True,'distinct_monotonic_ordinals':True,'all_selection_ranks_match_frozen_formula':True,'record_fingerprints_unique':True,'membership_order_sha256':hashlib.sha256(ordinals.astype('<i8').tobytes()).hexdigest(),'all_145_field_raw_row_hash_reconstruction':'Inherited construction independent verification, not repeated. Whole-file hash binding plus narrow current membership checks.','retained_raw_columns':protocol['raw_columns'],'source_sha256':verified}
    dump('membership_verification.json',membership);log('membership_and_partition_verified',records=n,fully_paid=44099,charged_off=7699)
    eligible={};scores={};coverage=[];reason_rows=[];failure_rows=[];eligibility_payloads={};equivalence_errors={}
    from sklearn.pipeline import Pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.linear_model import LogisticRegression
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler,OneHotEncoder
    with ExitStack() as stack,threadpool_limits(limits=1):
        for cls in [Pipeline,ColumnTransformer,LogisticRegression,SimpleImputer,StandardScaler,OneHotEncoder]:stack.enter_context(patch.object(cls,'fit',side_effect=AssertionError('No fitting authorised')))
        for key,model in models.items():
            mask=np.zeros(n,dtype=bool);mapped=[None]*n;reasons=Counter();reason_positive=Counter()
            source=data[model['features']]
            assert list(source.columns)==model['features'] and not any(c in source.columns for c in ['issue_d','loan_status','target','source_record_ordinal'])
            for i,row in enumerate(source.to_dict(orient='records')):
                payload,fail=validate_row(row,model)
                if not fail:mask[i]=True;mapped[i]=payload
                for reason in fail:reasons[reason]+=1;reason_positive[reason]+=int(y[i])
            eligible[key]=mask;eligibility_payloads[key]=mapped;scores[key]=np.full(n,np.nan,dtype=np.float64)
            candidates=np.flatnonzero(mask);failures=Counter();max_error=0.
            def predict(indices):
                frame=runtime_frame([mapped[i] for i in indices],model['features'])
                output=np.asarray(model['adapter'].predict(model['pipeline'],frame),dtype=np.float64)
                assert output.shape==(len(indices),) and np.isfinite(output).all() and ((output>=0)&(output<=1)).all()
                return output
            for offset in range(0,len(candidates),protocol['prediction_batch_size']):
                indices=candidates[offset:offset+protocol['prediction_batch_size']]
                try:scores[key][indices]=predict(indices)
                except Exception as e:
                    log('eligible_batch_prediction_failure_isolating',model=key,batch_size=len(indices),exception_type=type(e).__name__)
                    for i in indices:
                        try:scores[key][i]=predict([i])[0]
                        except Exception as single:failures[type(single).__name__]+=1
                successful=indices[np.isfinite(scores[key][indices])]
                if len(successful):
                    original=model['adapter'].predict(model['pipeline'],data.loc[successful,model['features']])
                    delta=float(np.max(np.abs(original-scores[key][successful])));max_error=max(max_error,delta)
                    assert delta<=protocol['numerical_consistency_tolerance'],'Historical/runtime representation changes probability'
            success=mask&np.isfinite(scores[key]);unsupported=~mask;failed=mask&~success
            eligible_n=int(mask.sum());unsupported_n=int(unsupported.sum());success_n=int(success.sum())
            assert eligible_n+unsupported_n==n and success_n+int(failed.sum())==eligible_n
            for reason,count in sorted(reasons.items()):reason_rows.append({'model':key,'reason':reason,'overlapping_record_count':count,'charged_off':reason_positive[reason],'fully_paid':count-reason_positive[reason]})
            for error,count in failures.items():failure_rows.append({'model':key,'exception_type':error,'count':count})
            coverage.append({'model':key,'total_reserved':n,'eligible':eligible_n,'unsupported_unique':unsupported_n,'input_coverage':eligible_n/n,'eligible_fully_paid':int((mask&(y==0)).sum()),'eligible_charged_off':int((mask&(y==1)).sum()),'unsupported_fully_paid':int((unsupported&(y==0)).sum()),'unsupported_charged_off':int((unsupported&(y==1)).sum()),'prediction_failures':int(failed.sum()),'prediction_failure_fully_paid':int((failed&(y==0)).sum()),'prediction_failure_charged_off':int((failed&(y==1)).sum()),'successful_predictions':success_n,'successful_prediction_coverage':success_n/n,'reason_assignments_overlap':sum(reasons.values()),'max_historical_runtime_probability_difference':max_error})
            equivalence_errors[key]=max_error
            log('frozen_inference_complete',model=key,eligible=eligible_n,unsupported=unsupported_n,prediction_failures=int(failed.sum()))
    assert np.all(~eligible['F6']|eligible['F4']),'Unexpected contract-intersection inconsistency'
    common_eligible=eligible['F6']&eligible['F4'];common_success=common_eligible&np.isfinite(scores['F6'])&np.isfinite(scores['F4'])
    common={'eligible_n':int(common_eligible.sum()),'eligible_fully_paid':int((common_eligible&(y==0)).sum()),'eligible_charged_off':int((common_eligible&(y==1)).sum()),'jointly_successful_n':int(common_success.sum()),'jointly_successful_fully_paid':int((common_success&(y==0)).sum()),'jointly_successful_charged_off':int((common_success&(y==1)).sum()),'eligible_without_both_successful':int((common_eligible&~common_success).sum()),'membership_sha256':hashlib.sha256(ordinals[common_success].astype('<i8').tobytes()).hexdigest(),'membership_and_target_alignment':True,'comparison':'Same positional membership and same y vector for both frozen models; no independent-population substitution'}
    dump('coverage.json',{'models':coverage,'common':common,'reason_count_semantics':'Overlapping per-record reason assignments; unsupported_unique counts each record once','prediction_failures':failure_rows});table('table_population_coverage.csv',coverage);table('table_unsupported_reasons.csv',reason_rows)
    results=[];metric_checks={};calibration=[];analysis_data={}
    for analysis,keys,mask in [('A_F6',['F6'],eligible['F6']&np.isfinite(scores['F6'])),('B_F4',['F4'],eligible['F4']&np.isfinite(scores['F4'])),('C_common',['F6','F4'],common_success)]:
        analysis_data[analysis]=(y[mask],{k:scores[k][mask] for k in keys})
        for key in keys:
            result=compute(y[mask],scores[key][mask],models[key]['threshold']);metric_checks[analysis+'_'+key]=verify(y[mask],scores[key][mask],result)
            result.update(analysis=analysis,model=key,proportion_all_reserved_adverse_flagged=result['tp']/7699,all_reserved_adverse_denominator=7699)
            results.append(result);calibration.extend(reliability(y[mask],scores[key][mask],analysis,key))
    dump('metric_results.json',results);table('table_individual_metrics.csv',[r for r in results if r['analysis']!='C_common']);table('table_common_metrics.csv',[r for r in results if r['analysis']=='C_common']);table('table_reliability_bins.csv',calibration);dump('metric_cross_checks.json',metric_checks)
    log('point_metrics_verified_before_uncertainty',analyses=4,failed_predictions=sum(r['prediction_failures'] for r in coverage))
    rng=np.random.default_rng(protocol['bootstrap']['seed']);intervals=[]
    for analysis,(labels,probabilities) in analysis_data.items():
        log('bootstrap_phase_started',analysis=analysis,records=len(labels),resamples=2000,paired=len(probabilities)==2)
        boot,ci=bootstrap(labels,probabilities,{k:models[k]['threshold'] for k in probabilities},rng,analysis,resamples=protocol['bootstrap']['resamples'])
        table('bootstrap_'+analysis+'.csv',boot);intervals.extend(ci)
    lookup={(r['analysis'],r['model']):r for r in results}
    for row in intervals:
        if row['metric'].startswith('difference_'):
            metric=row['metric'].replace('difference_F6_minus_F4_','');row['estimate']=lookup[('C_common','F6')][metric]-lookup[('C_common','F4')][metric]
        else:
            key,metric=row['metric'].split('_',1);row['estimate']=lookup[(row['analysis'],key)][metric]
    dump('confidence_intervals.json',intervals);table('table_confidence_intervals.csv',intervals)
    common_results={k:lookup[('C_common',k)] for k in ['F6','F4']}
    create(analysis_data['C_common'][0],analysis_data['C_common'][1],common_results)
    unchanged={name:sha(Path(name))==digest for name,digest in verified.items()};assert all(unchanged.values())
    before=read('SOURCE_MODEL_IDENTITY_BEFORE.json');changed=[p for p,digest in before['current_public_files'].items() if sha(APP/p)!=digest]
    authority={p:sha(Path(p))==digest for p,digest in before['authority_sha256'].items()}
    assert not changed,'Application/model public files changed during evaluation'
    dump('preservation_after.json',{'all_accessed_reserved_sources_unchanged':unchanged,'current_public_files_unchanged':not changed,'public_files_checked':len(before['current_public_files']),'changed_public_files':changed,'authority_files_unchanged':authority,'no_claim_for_unopened_original_or_development_sources':'These were not accessed, hashed or written; no global byte-preservation claim','denied_attempts':DENIED,'accessed_reserved_sources':sorted(ACCESSED)})
    import platform,importlib.metadata as md
    dump('execution_summary.json',{'completed':True,'at':now(),'wall_seconds':time.perf_counter()-started,'process_cpu_seconds':time.process_time()-cpu,'python':sys.version,'platform':platform.platform(),'threadpools':threadpool_info(),'packages':{k:md.version(k) for k in ['numpy','pandas','scikit-learn','scipy','joblib','matplotlib','pydantic','threadpoolctl']},'fits':0,'bootstrap_resamples_per_population':2000,'bootstrap_seed':42,'models':list(models),'mass_shap_calls':0,'web_or_database_operations':0,'record_level_exports':0})
    dump('RESERVED_ACCESS_STATUS.json',{'started_at':read('RESERVED_ACCESS_STATUS.json')['started_at'],'completed_at':now(),'reserved_access_occurred':True,'completed':True,'population_n':n,'sources':verified,'protocol_sha256':sha(OUT/'PRE_EVALUATION_PROTOCOL_v2.json'),'future_untouched_claim_permitted':False})
    log('evaluation_completed_no_tuning_or_record_exports',wall_seconds=time.perf_counter()-started)

if __name__=='__main__':
    try:run()
    except Exception as error:
        log('evaluation_stopped',exception_type=type(error).__name__,reserved_access_status_exists=(OUT/'RESERVED_ACCESS_STATUS.json').exists())
        raise
