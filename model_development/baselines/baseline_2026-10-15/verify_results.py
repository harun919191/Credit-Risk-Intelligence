"""Verify two independent executions using aggregate outputs and recomputed CM rates."""
import csv, json, math
from pathlib import Path
BASE=Path(__file__).resolve().parent
METRICS=['roc_auc','pr_auc_average_precision','pr_auc_trapezoidal','precision','recall','f1']

def load(run,name): return json.loads((BASE/'outputs'/run/name).read_text())

def verify():
    a,b=[load(run,'results.json') for run in ['run1','run2']]
    assert len(a)==len(b)==9
    cfg=load('run1','config_snapshot.json')
    tolerance=cfg['reproducibility_metric_tolerance']
    assert load('run1','implementation_hashes.json')==load('run2','implementation_hashes.json')
    assert cfg==load('run2','config_snapshot.json')
    assert load('run1','environment.json')==load('run2','environment.json')
    assert load('run1','data_verification.json')==load('run2','data_verification.json')
    checks=[]; exact_probabilities=True
    for left,right in zip(a,b):
        assert left['configuration']==right['configuration']
        assert left['status']==right['status']=='passed'
        assert left['predictors']==right['predictors']==cfg['feature_sets'][left['feature_set']]
        assert len(left['predictors'])==int(left['feature_set'][1:])
        assert set(left['phases'])==set(right['phases'])=={'internal_2013','development_2014'}
        for phase in left['phases']:
            u,v=left['phases'][phase],right['phases'][phase]
            m,n=u['metrics'],v['metrics']
            assert all(math.isclose(m[k],n[k],abs_tol=tolerance,rel_tol=0) for k in METRICS)
            assert m['confusion_matrix']==n['confusion_matrix']
            exact_probabilities &= m['probability_sha256_float64']==n['probability_sha256_float64']
            assert m['probability_sha256_rounded12']==n['probability_sha256_rounded12']
            assert m['class_sha256']==n['class_sha256']
            for key in ['preprocessing_verification','train_classes','validation_classes','train_membership_sha256',
                        'validation_membership_sha256','train_target_sha256','validation_target_sha256','hyperparameters','unseen_categorical_counts','warnings']:
                assert u[key]==v[key]
            for pair in [u,v]:
                z=pair['metrics']; tn,fp,fn,tp=z['tn'],z['fp'],z['fn'],z['tp']
                assert z['n']==tn+fp+fn+tp
                assert pair['validation_classes']['Charged Off_1']==fn+tp
                assert pair['validation_classes']['Fully Paid_0']==tn+fp
                assert z['confusion_matrix']==[[tn,fp],[fn,tp]]
                expected={'precision':tp/(tp+fp) if tp+fp else 0.,'recall':tp/(tp+fn),
                          'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.}
                assert all(math.isclose(z[k],e,abs_tol=1e-15) for k,e in expected.items())
                assert all(0<=z[k]<=1 for k in METRICS)
                assert z['threshold']==.5
                assert pair['fit_seconds_including_preprocessing']>0 and pair['inference_seconds_including_preprocessing']>0
            checks.append({'configuration':left['configuration'],'phase':phase,'metrics_reproduced':True,
                'probability_sha256_exact_match':m['probability_sha256_float64']==n['probability_sha256_float64'],
                'confusion_rates_independently_recomputed':True})
    for run in ['run1','run2']:
        assert load(run,'preservation.json')['passed']
        assert load(run,'failures.json')==[]
        for phase in ['internal_2013','development_2014']:
            records=[r['phases'][phase] for r in load(run,'results.json')]
            assert len({r['validation_membership_sha256'] for r in records})==1
            assert len({r['validation_target_sha256'] for r in records})==1
            assert len({r['train_membership_sha256'] for r in records})==1
        with (BASE/'outputs'/run/'comparison.csv').open(newline='') as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==18
        for row in rows:
            original=next(r for r in load(run,'results.json') if r['configuration']==row['configuration'])['phases'][row['phase']]['metrics']
            assert all(float(row[k])==original[k] for k in METRICS)
    sources=json.loads((BASE/'source_review.json').read_text())
    current_controls=load('run1','preservation.json')['controls_before']
    assert current_controls=={k:v['sha256'] for k,v in sources.items()}
    milestone=sources['milestone_evidence']['content']
    for k in ['srs','master','dictionary','gates','decisions']:
        rel=Path(sources[k]['path']).relative_to(Path(r'C:/FYP_LOCAL_ONLY')).as_posix()
        assert current_controls[k]==milestone['preservation']['controls_after'][rel]
    assert current_controls['checkpoint']==milestone['deliverables']['checkpoint_sha256']
    proof={'status':'passed','independent_clean_process_runs':2,'configurations_per_run':9,'phases_per_configuration':2,
        'completed_model_fits_in_two_accepted_runs':36,'unchanged_code_configuration_environment_and_data':True,
        'metric_absolute_tolerance':tolerance,'all_probability_hashes_exactly_equal':bool(exact_probabilities),
        'all_18_model_phase_outputs_verified':True,'runtime_equality_required':False,
        'source_preservation_passed_both_runs':True,'checks':checks}
    (BASE/'outputs'/'reproducibility.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in proof.items() if k!='checks'},indent=2))

if __name__=='__main__': verify()
