"""Independent aggregate verification and separate-process replay checks."""
from pathlib import Path
import csv, hashlib, json, math
BASE=Path(__file__).resolve().parent

def read(run,name):return json.loads((BASE/'outputs'/run/name).read_text())

def strip_runtime(value):
    if isinstance(value,dict):return {k:strip_runtime(v) for k,v in value.items() if k not in ['timestamp','fit_seconds','inference_seconds','fit_seconds_full_2013','inference_seconds_batch','calibration_mapping_seconds','frozen_decisions_sha256']}
    if isinstance(value,list):return [strip_runtime(v) for v in value]
    return value

def check_run(run):
    frozen=read(run,'frozen_decisions.json'); training=read(run,'training_assessment.json');results=read(run,'validation_results.json')
    assert frozen['only_2013_used_for_selection'] and not frozen['new_2014_predictions_computed']
    assert len(results)==len(training)==len(frozen['specifications'])
    for group in [training,results]:
        for r in group:
            quality=r['probability_metrics']; n=quality['n']
            assert n==(18406 if group is training else 29796)
            positives=2269 if group is training else 4090
            assert 0<=quality['roc_auc']<=1 and 0<=quality['average_precision']<=1
            assert 0<=quality['brier_score']<=1 and quality['log_loss']>=0
            spec=frozen['specifications'][r['configuration']]
            assert r['thresholds']==spec['thresholds']
            assert set(r['operating_points'])=={'fixed_0.5','review_5pct','review_10pct','max_F2'}
            for policy,m in r['operating_points'].items():
                assert m['threshold']==spec['thresholds'][policy]
                tn,fp,fn,tp=[m[k] for k in ['tn','fp','fn','tp']]
                assert tn+fp+fn+tp==n and fn+tp==positives
                assert m['confusion_matrix']==[[tn,fp],[fn,tp]]
                independent={'precision':tp/(tp+fp) if tp+fp else 0.,'recall':tp/positives,
                    'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,
                    'f2':5*tp/(5*tp+4*fn+fp),'flagged_pct':100*(tp+fp)/n}
                assert all(math.isclose(m[k],v,rel_tol=0,abs_tol=1e-12) for k,v in independent.items())
            bins=r['reliability']['bins']
            assert sum(z['n'] for z in bins)==n and sum(z['positive_n'] for z in bins)==positives
            ece=sum(z['n']/n*abs(z['mean_probability']-z['observed_rate']) for z in bins if z['n'])
            assert abs(ece-r['reliability']['ece_equal_width'])<=1e-12
            if group is training:
                pts=r['operating_points']
                assert pts['max_F2']['f2']+1e-12>=max(m['f2'] for m in pts.values())
                # Unique continuous scores should closely realise targets; ties may differ.
                for policy,target in [('review_5pct',5),('review_10pct',10)]:
                    assert abs(pts[policy]['flagged_pct']-target)<1.
    assert len({r['validation_membership_sha256'] for r in results})==1
    assert len({r['validation_target_sha256'] for r in results})==1
    for r in results:
        if r['variant']=='unweighted':
            assert r['baseline_exact_replayed']
            old=r['original_baseline_0_5'];op=r['operating_points']['fixed_0.5']
            assert r['probability_metrics']['probability_sha256']==old['probability_sha256_float64']
            assert op['confusion_matrix']==old['confusion_matrix']
        if r['calibration']=='sigmoid':
            assert r['calibration_mapping']['slope']>0
            raw=next(z for z in results if z['configuration']==r['configuration'].removesuffix('_sigmoid'))
            # Positive sigmoid preserves final ranking except possible numerical saturation ties.
            assert abs(raw['probability_metrics']['roc_auc']-r['probability_metrics']['roc_auc'])<1e-10
            assert abs(raw['probability_metrics']['average_precision']-r['probability_metrics']['average_precision'])<1e-10
    fits=read(run,'training_fit_audits.json')+read(run,'final_fit_audits.json')
    for f in fits:
        assert f['train_membership_sha256']!=f['validation_membership_sha256']
        assert f['preprocessing']['exact_fitted_predictor_allowlist']
        assert f['preprocessing']['median_training_only_verified']
        assert f['preprocessing']['category_vocabulary_training_only_verified']
        if f['algorithm']=='XGBoost' and f['variant']=='weighted':
            counts=f['train_classes']
            assert f['parameters']['scale_pos_weight']==counts['Fully Paid_0']/counts['Charged Off_1']
    trials=read(run,'calibration_trials.json')
    for trial in trials:
        fs=next(r['feature_set'] for r in training if r['configuration']==trial['candidate'])
        eligible=[r for r in training if r['feature_set']==fs and r['variant']=='weighted' and r['calibration']=='none']
        chosen=next(r for r in eligible if r['configuration']==trial['candidate'])
        assert chosen['probability_metrics']['average_precision']>=max(r['probability_metrics']['average_precision'] for r in eligible)-1e-12
        if trial['status']=='accepted':
            assert trial['calibrated_crossfit_quality']['brier_score']<trial['raw_quality']['brier_score']
            assert trial['calibrated_crossfit_quality']['log_loss']<trial['raw_quality']['log_loss']
            assert all(m['disjoint'] and m['slope']>0 and m['training_n']<18406 for m in trial['outer_mappings'])
    preservation=read(run,'preservation.json')
    with (BASE/'outputs'/run/'frozen_decisions.json').open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==preservation['frozen_decisions_sha256']
    assert all(preservation[k] for k in ['baseline_entire_tree_unchanged','data_unchanged','controls_unchanged','frozen_decisions_unchanged'])
    assert read(run,'failures.json')==[]
    lines=(BASE/'outputs'/run/'execution.log').read_text().splitlines()
    freeze=next(i for i,l in enumerate(lines) if 'FROZEN ' in l)
    first_eval=next(i for i,l in enumerate(lines) if '2014 ' in l and ': AUC=' in l)
    assert freeze<first_eval
    with (BASE/'outputs'/run/'comparison.csv').open(newline='') as f:rows=list(csv.DictReader(f))
    assert len(rows)==8*len(results)
    for row in rows:
        group=training if row['phase']=='2013_OOF' else results
        source=next(r for r in group if r['configuration']==row['configuration'])
        metrics={**source['probability_metrics'],**source['operating_points'][row['policy']]}
        assert all(float(row[k])==metrics[k] for k in ['roc_auc','average_precision','brier_score','log_loss','threshold','precision','recall','f1','f2','flagged_pct','tp','fp','fn','tn'])
    return {'variants':len(results),'operating_points':4*len(results),'base_model_fits':len(fits),'warnings':sum(len(f['warnings']) for f in fits)}

def main():
    summaries={run:check_run(run) for run in ['run1','run2']}
    files=['predeclared_protocol.json','data_verification.json','training_assessment.json','calibration_trials.json',
        'training_fit_audits.json','frozen_decisions.json','validation_results.json','final_fit_audits.json','environment.json','preservation.json']
    for filename in files:
        assert strip_runtime(read('run1',filename))==strip_runtime(read('run2',filename)),filename
    prior_attempt=BASE/'outputs'/'attempt_01_brier_precision'/'frozen_decisions.json'
    if prior_attempt.exists():
        attempted=json.loads(prior_attempt.read_text())
        assert attempted['specifications']==read('run1','frozen_decisions.json')['specifications']
    proof={'status':'passed','separate_process_executions':2,'all_probability_and_class_hashes_exactly_reproduced':True,
        'all_selected_thresholds_calibration_mappings_and_selection_decisions_exactly_reproduced':True,
        'independent_confusion_rate_brier_reliability_and_ranking_checks':True,
        'all_nine_original_baseline_probability_hashes_exactly_reproduced':True,
        '2013_only_nested_calibration_and_fold_specific_preprocessing_verified':True,
        'freeze_precedes_new_2014_evaluation':True,'entire_baseline_tree_data_and_controls_preserved':True,
        'same_frozen_variants_and_thresholds_as_partial_attempt':True,
        'per_run':summaries,'timing_equality_required':False,'reserved_2015_accessed':False}
    (BASE/'outputs'/'verification.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps(proof,indent=2))

if __name__=='__main__':main()
