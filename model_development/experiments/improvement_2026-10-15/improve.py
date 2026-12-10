"""Reuse verified baseline code read-only; all decisions frozen before new 2014 evaluation."""
from __future__ import annotations
import sys
sys.dont_write_bytecode=True
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'
import argparse, copy, csv, hashlib, importlib.metadata, json, platform, time, warnings
from datetime import datetime, timezone
from pathlib import Path
BASE=Path(__file__).resolve().parent
BASELINE_SOURCE=BASE.parents[1]/'baselines/baseline_2026-10-15'
sys.path.insert(0,str(BASELINE_SOURCE)); sys.path.insert(0,str(BASELINE_SOURCE/'.runtime'))
import baseline as b
# Original receipts and baseline byte identities are external prerequisites.
PRIOR=b.ROOT/'07_CODE_AND_NOTEBOOKS/baseline_2026-10-15'
import numpy as np
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, log_loss
from sklearn.linear_model import LogisticRegression
from scipy.special import expit
from threadpoolctl import threadpool_limits

def save(path,obj):b.write_json(path,obj)
def now():return datetime.now(timezone.utc).isoformat()
def read_config():
    cfg=json.loads((BASE/'config.json').read_text())
    b.require(cfg['outer_folds']==3 and cfg['variants']==['unweighted','weighted'],'Protocol mismatch')
    return cfg

def curve(y,p):
    order=np.argsort(-p,kind='stable'); scores=p[order]; labels=y[order]
    ends=np.r_[np.flatnonzero(scores[:-1]!=scores[1:]),len(scores)-1]
    count=ends+1; tp=np.cumsum(labels)[ends]; fp=count-tp
    return scores[ends],count,tp,fp

def thresholds(y,p,cfg):
    scores,count,tp,fp=curve(y,p)
    policy={'fixed_0.5':.5}
    for target in cfg['capacity_targets']:
        delta=np.abs(count/len(y)-target)
        i=np.flatnonzero(np.isclose(delta,delta.min(),rtol=0,atol=1e-15))[0]
        policy[f'review_{int(target*100)}pct']=float(scores[i])
    f2=5*tp/(4*y.sum()+count)
    i=np.flatnonzero(np.isclose(f2,f2.max(),rtol=0,atol=1e-12))[0]
    policy['max_F2']=float(scores[i])
    return policy

def probability_metrics(y,p):
    # Match numerical precision across libraries, including XGBoost's float32 output.
    p=np.asarray(p,dtype=np.float64)
    b.require(np.isfinite(p).all() and ((p>=0)&(p<=1)).all(),'Invalid probabilities')
    scores,count,tp,fp=curve(y,p)
    # Independently reconcile sklearn ranking metrics on the actual probability vector.
    rank_ap=float(np.sum(np.diff(np.r_[0,tp/y.sum()])*(tp/count)))
    rank_auc=float(np.trapezoid(np.r_[0,tp/y.sum()],np.r_[0,fp/(len(y)-y.sum())]))
    roc=float(roc_auc_score(y,p)); ap=float(average_precision_score(y,p))
    b.require(abs(roc-rank_auc)<=1e-12 and abs(ap-rank_ap)<=1e-12,'Independent ROC/AP reconciliation failed')
    bs=float(brier_score_loss(y,p)); ll=float(log_loss(y,p,labels=[0,1]))
    b.require(abs(bs-float(np.mean((p-y)**2)))<=1e-12,'Brier reconciliation failed')
    return {'roc_auc':roc,'average_precision':ap,'brier_score':bs,'log_loss':ll,
        'probability_sha256':b.digest_array(np.asarray(p,dtype='<f8')),'n':len(y)}

def operating_metrics(y,p,t):
    predicted=p>=t
    tp=int(np.sum(predicted&(y==1))); fp=int(np.sum(predicted&(y==0)))
    fn=int(y.sum())-tp; tn=int((y==0).sum())-fp
    return {'threshold':float(t),'tn':tn,'fp':fp,'fn':fn,'tp':tp,'confusion_matrix':[[tn,fp],[fn,tp]],
        'precision':tp/(tp+fp) if tp+fp else 0.,'recall':tp/(tp+fn),
        'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,
        'f2':5*tp/(5*tp+4*fn+fp) if 5*tp+4*fn+fp else 0.,
        'flagged_n':tp+fp,'flagged_pct':100*(tp+fp)/len(y),
        'class_sha256':b.digest_array(predicted.astype('<i8'))}

def reliability(y,p,bins=10):
    ids=np.minimum((p*bins).astype(int),bins-1); rows=[]; ece=0.
    for i in range(bins):
        mask=ids==i; n=int(mask.sum())
        mean=float(p[mask].mean()) if n else None; rate=float(y[mask].mean()) if n else None
        rows.append({'bin':i,'lower':i/bins,'upper':(i+1)/bins,'n':n,
            'positive_n':int(y[mask].sum()),'mean_probability':mean,'observed_rate':rate})
        if n:ece+=n/len(y)*abs(mean-rate)
    return {'bins':rows,'ece_equal_width':ece,'mean_probability':float(p.mean()),'observed_rate':float(y.mean())}

def logits(p,cfg):
    eps=cfg['probability_logit_epsilon']; p=np.clip(p,eps,1-eps)
    return np.log(p/(1-p)).reshape(-1,1)

def fit_sigmoid(p,y,cfg):
    model=LogisticRegression(C=1000000,solver='lbfgs',max_iter=1000,tol=1e-8,random_state=cfg['seed'])
    model.fit(logits(p,cfg),y)
    return {'slope':float(model.coef_[0,0]),'intercept':float(model.intercept_[0]),'training_probability_sha256':b.digest_array(np.asarray(p,dtype='<f8')),'training_n':len(y)}

def apply_sigmoid(p,mapping,cfg):return expit(mapping['slope']*logits(p,cfg).ravel()+mapping['intercept'])

def model_cfg(name,variant,y):
    cfg=copy.deepcopy(b.read_config())
    if variant=='weighted':
        if name=='LogisticRegression':cfg['models'][name]['class_weight']='balanced'
        elif name=='RandomForest':cfg['models'][name]['class_weight']='balanced_subsample'
        else:cfg['models'][name]['scale_pos_weight']=int((y==0).sum())/int((y==1).sum())
    return cfg

def fit_predict(name,variant,features,x,y,tr,va,ordinals,fit_log,purpose):
    b.require(not np.intersect1d(tr,va).size,'Fit/assessment overlap')
    cfg=model_cfg(name,variant,y[tr]); pipe=b.make_pipeline(name,features,cfg)
    with warnings.catch_warnings(record=True) as caught,threadpool_limits(limits=1):
        warnings.simplefilter('always')
        start=time.perf_counter(); pipe.fit(x.iloc[tr],y[tr]); seconds=time.perf_counter()-start
        audit=b.audit_preprocessing(pipe,x.iloc[tr],features)
        start=time.perf_counter(); p=pipe.predict_proba(x.iloc[va])[:,1]; inference=time.perf_counter()-start
    fit_log.append({'purpose':purpose,'algorithm':name,'variant':variant,'train_n':len(tr),'validation_n':len(va),
        'train_classes':b.class_distribution(y[tr]),'validation_classes':b.class_distribution(y[va]),
        'train_membership_sha256':b.membership_digest(ordinals[tr]),'validation_membership_sha256':b.membership_digest(ordinals[va]),
        'preprocessing':audit,'parameters':b.export_parameters(pipe.named_steps['model'].get_params()),
        'fit_seconds':seconds,'inference_seconds':inference,'warnings':[f'{w.category.__name__}: {w.message}' for w in caught]})
    return p

def snapshot_tree():
    # Restricted to existing baseline directory. Never touches any external dataset.
    return {p.relative_to(PRIOR).as_posix():b.sha(p) for p in sorted(PRIOR.rglob('*')) if p.is_file()}

def source_receipt():
    archived=json.loads((PRIOR/'source_review.json').read_text())
    refs={}
    from docx import Document
    from openpyxl import load_workbook
    for key,entry in archived.items():
        p=Path(entry['path']); digest=b.sha(p)
        b.require(digest==entry['sha256'],f'Control reference changed: {key}')
        # Re-read the named controls, retaining only a content-read receipt and hashes.
        if p.suffix=='.docx':
            d=Document(p); text=[x.text for x in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells]
            units=len(text)
        elif p.suffix=='.xlsx':
            w=load_workbook(p,read_only=True,data_only=False); units=sum(sum(1 for _ in s.iter_rows(values_only=True)) for s in w); w.close()
        else: units=len(p.read_text(encoding='utf-8-sig'))
        refs[key]={'path':str(p),'sha256':digest,'read_units':units}
    return refs

def execute(run):
    for name in ['source_review.json', 'baseline.py', 'config.json', 'test_baseline.py', 'TECHNICAL_REPORT.md',
                 'outputs/run1/results.json', 'outputs/run1/environment.json', 'requirements.lock.txt']:
        if not (PRIOR/name).is_file():
            raise FileNotFoundError(f'Missing controlled research prerequisite: {PRIOR/name}')
    out=BASE/'outputs'/run; out.mkdir(parents=True,exist_ok=False)
    log=(out/'execution.log').open('w',encoding='utf-8')
    def emit(msg):
        line=f'{now()} {msg}'; print(line,flush=True); log.write(line+'\n'); log.flush()
    cfg=read_config(); prior_before=snapshot_tree(); references=source_receipt()
    protocol={'timestamp':now(),'config':cfg,'config_sha256':b.sha(BASE/'config.json'),
        'code_hashes':{p.name:b.sha(p) for p in [BASE/'improve.py',BASE/'test_improvement.py']},
        'baseline_core_hashes':{name:b.sha(PRIOR/name) for name in ['baseline.py','config.json','test_baseline.py','TECHNICAL_REPORT.md','source_review.json']},
        'baseline_history':'Original 2014 baseline metrics were observed before this milestone; 2014 is development-validation, never an untouched final test.',
        'references':references}
    save(out/'predeclared_protocol.json',protocol)
    emit('Predeclared variants, 2013-only selection rules, thresholds and nested calibration protocol committed')
    raw,y_all,years,ord_all,data=b.load_verified()
    train=np.flatnonzero(years==2013); validation=np.flatnonzero(years==2014)
    y=y_all[train]; ordinals=ord_all[train]
    b.require(len(train)==18406 and len(validation)==29796,'Population mismatch')
    data['2013_membership_sha256']=b.membership_digest(ordinals)
    data['2014_membership_sha256']=b.membership_digest(ord_all[validation])
    data['2014_target_sha256']=b.digest_array(y_all[validation].astype('<i8'))
    save(out/'data_verification.json',data)
    cv=StratifiedKFold(n_splits=3,shuffle=True,random_state=cfg['seed'])
    folds=list(cv.split(np.zeros(len(y)),y)); coverage=np.zeros(len(y),int)
    for tr,va in folds:
        b.require(not np.intersect1d(tr,va).size,'CV overlap');coverage[va]+=1
    b.require((coverage==1).all(),'OOF coverage mismatch')
    models=b.read_config()['models']; fits=[]; raw_oof={}; cache={}; specs={}; training=[]
    for fs,features in b.EXACT_SETS.items():
        x=b.normalise(raw.iloc[train][features].reset_index(drop=True),features); cache[fs]=x
        for name in models:
            for variant in cfg['variants']:
                key=f'{name}_{fs}_{variant}'; p=np.full(len(y),np.nan)
                for fold,(tr,va) in enumerate(folds):
                    p[va]=fit_predict(name,variant,features,x,y,tr,va,ordinals,fits,f'{key}/outer{fold}')
                raw_oof[key]=p
                metrics=probability_metrics(y,p); policies=thresholds(y,p,cfg)
                spec={'configuration':key,'algorithm':name,'feature_set':fs,'variant':variant,
                    'calibration':'none','thresholds':policies,'oof_probability_sha256':metrics['probability_sha256']}
                specs[key]=spec
                training.append(dict(spec,probability_metrics=metrics,reliability=reliability(y,p),
                    operating_points={k:operating_metrics(y,p,t) for k,t in policies.items()}))
                emit(f'2013 OOF {key}: AP={metrics["average_precision"]:.6f}, Brier={metrics["brier_score"]:.6f}')
    trials=[]
    for fs,features in b.EXACT_SETS.items():
        eligible=[r for r in training if r['feature_set']==fs and r['variant']=='weighted']
        best=max(r['probability_metrics']['average_precision'] for r in eligible)
        chosen=next(r for r in eligible if abs(r['probability_metrics']['average_precision']-best)<=1e-12)
        key=chosen['configuration']; trial={'candidate':key,'selection_basis':'2013 raw weighted OOF AP only'}
        prevalence_brier=float(np.mean((y-y.mean())**2))
        if chosen['probability_metrics']['brier_score']<=prevalence_brier:
            trial.update(status='not_triggered',reason='Candidate Brier does not exceed constant prevalence baseline'); trials.append(trial); continue
        name=chosen['algorithm'];x=cache[fs]; p=raw_oof[key]; cp=np.full(len(y),np.nan); mappings=[]
        for outer,(tr,va) in enumerate(folds):
            inner_cv=StratifiedKFold(n_splits=3,shuffle=True,random_state=cfg['inner_seed']+outer)
            inner_p=np.full(len(tr),np.nan); inner_coverage=np.zeros(len(tr),int)
            for inner,(it,iv) in enumerate(inner_cv.split(np.zeros(len(tr)),y[tr])):
                b.require(not np.intersect1d(tr[it],va).size and not np.intersect1d(tr[iv],va).size,'Outer validation entered nested calibration fit')
                inner_p[iv]=fit_predict(name,'weighted',features,x,y,tr[it],tr[iv],ordinals,fits,f'{key}/cal_outer{outer}/inner{inner}')
                inner_coverage[iv]+=1
            b.require((inner_coverage==1).all(),'Inner OOF coverage mismatch')
            mapping=fit_sigmoid(inner_p,y[tr],cfg);cp[va]=apply_sigmoid(p[va],mapping,cfg)
            mappings.append(dict(mapping,outer_fold=outer,calibration_membership_sha256=b.membership_digest(ordinals[tr]),assessment_membership_sha256=b.membership_digest(ordinals[va]),disjoint=True))
        final_mapping=fit_sigmoid(p,y,cfg); quality=probability_metrics(y,cp)
        accepted=(quality['brier_score']<chosen['probability_metrics']['brier_score'] and quality['log_loss']<chosen['probability_metrics']['log_loss'] and final_mapping['slope']>0 and all(m['slope']>0 for m in mappings))
        trial.update(status='accepted' if accepted else 'rejected',raw_quality=chosen['probability_metrics'],
            calibrated_crossfit_quality=quality,outer_mappings=mappings,final_mapping=final_mapping,
            raw_reliability=chosen['reliability'],crossfit_reliability=reliability(y,cp),
            limitation='Calibration algorithm assessment is nested and disjoint, but its parent candidate was selected using the same complete 2013 OOF evidence; not unbiased performance of an entire selection procedure.')
        trials.append(trial)
        if accepted:
            newkey=key+'_sigmoid'; policies=thresholds(y,cp,cfg)
            spec=dict(specs[key],configuration=newkey,calibration='sigmoid',calibration_mapping=final_mapping,
                thresholds=policies,oof_probability_sha256=quality['probability_sha256'])
            specs[newkey]=spec
            training.append(dict(spec,probability_metrics=quality,reliability=reliability(y,cp),
                operating_points={k:operating_metrics(y,cp,t) for k,t in policies.items()}))
        emit(f'2013 calibration {key}: {trial["status"]}; raw Brier={chosen["probability_metrics"]["brier_score"]:.6f}, calibrated={quality["brier_score"]:.6f}')
    save(out/'training_assessment.json',training);save(out/'calibration_trials.json',trials)
    save(out/'training_fit_audits.json',fits)
    frozen={'timestamp':now(),'config_sha256':b.sha(BASE/'config.json'),'specifications':specs,
        'training_membership_sha256':b.membership_digest(ordinals),'training_target_sha256':b.digest_array(y.astype('<i8')),
        'only_2013_used_for_selection':True,'new_2014_predictions_computed':False}
    save(out/'frozen_decisions.json',frozen); freeze_hash=b.sha(out/'frozen_decisions.json')
    emit(f'FROZEN {len(specs)} variants and all thresholds/calibration mappings; beginning 2014 evaluation')
    final_results=[]; final_fits=[]; full_predictions={}; baseline_results=json.loads((PRIOR/'outputs/run1/results.json').read_text())
    for key,spec in specs.items():
        fs=spec['feature_set'];features=b.EXACT_SETS[fs];name=spec['algorithm'];variant=spec['variant']
        rawkey=f'{name}_{fs}_{variant}'
        if rawkey not in full_predictions:
            # Normalisation is deterministic; learned preprocessing fit sees only full 2013.
            tx=b.normalise(raw[features],features)
            full_predictions[rawkey]=fit_predict(name,variant,features,tx,y_all,train,validation,ord_all,final_fits,f'{rawkey}/full_2013_to_2014')
        p=full_predictions[rawkey]
        mapping_seconds=0.
        if spec['calibration']=='sigmoid':
            start=time.perf_counter();p=apply_sigmoid(p,spec['calibration_mapping'],cfg);mapping_seconds=time.perf_counter()-start
        quality=probability_metrics(y_all[validation],p)
        original=next(r for r in baseline_results if r['configuration']==f'{name}_{fs}')['phases']['development_2014']['metrics']
        if variant=='unweighted':
            b.require(quality['probability_sha256']==original['probability_sha256_float64'],'Unweighted full refit fails exact original baseline replay')
        points={policy:operating_metrics(y_all[validation],p,t) for policy,t in spec['thresholds'].items()}
        fit=next(r for r in final_fits if r['purpose']==f'{rawkey}/full_2013_to_2014')
        final_results.append(dict(spec,probability_metrics=quality,operating_points=points,reliability=reliability(y_all[validation],p),
            original_baseline_0_5=original,baseline_exact_replayed=variant=='unweighted',
            fit_seconds_full_2013=fit['fit_seconds'],inference_seconds_batch=fit['inference_seconds']+mapping_seconds,
            calibration_mapping_seconds=mapping_seconds,validation_membership_sha256=data['2014_membership_sha256'],
            validation_target_sha256=data['2014_target_sha256']))
        save(out/'validation_results.json',final_results)
        emit(f'2014 {key}: AUC={quality["roc_auc"]:.6f} AP={quality["average_precision"]:.6f} Brier={quality["brier_score"]:.6f}')
    save(out/'final_fit_audits.json',final_fits)
    rows=[]
    for phase,items in [('2013_OOF',training),('2014_development_validation',final_results)]:
        for item in items:
            for policy,op in item['operating_points'].items():
                rows.append({'phase':phase,'configuration':item['configuration'],'algorithm':item['algorithm'],'feature_set':item['feature_set'],
                    'variant':item['variant'],'calibration':item['calibration'],'policy':policy,
                    **{k:v for k,v in item['probability_metrics'].items() if 'sha256' not in k},
                    **{k:v for k,v in op.items() if k not in ['confusion_matrix','class_sha256']}})
    with (out/'comparison.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    prior_after=snapshot_tree()
    controls_after={key:b.sha(Path(ref['path'])) for key,ref in references.items()}
    data_after={p.name:b.sha(p) for p in [b.MEMBER,b.RAW]}
    preservation={'baseline_before':prior_before,'baseline_after':prior_after,'baseline_entire_tree_unchanged':prior_before==prior_after,
        'controls_unchanged':controls_after=={k:r['sha256'] for k,r in references.items()},
        'data_unchanged':data_after==data['input_hashes'],'frozen_decisions_unchanged':freeze_hash==b.sha(out/'frozen_decisions.json'),
        'frozen_decisions_sha256':freeze_hash,'reserved_data_accessed':False}
    save(out/'preservation.json',preservation)
    b.require(all(preservation[k] for k in ['baseline_entire_tree_unchanged','controls_unchanged','data_unchanged','frozen_decisions_unchanged']),'Preservation failed')
    previous_env=json.loads((PRIOR/'outputs/run1/environment.json').read_text())
    environment={'python':sys.version,'platform':platform.platform(),'processor':platform.processor(),'logical_cpu_count':os.cpu_count(),
        'packages':{p:importlib.metadata.version(p) for p in previous_env['versions']},'seed':cfg['seed'],
        'baseline_requirements_lock_sha256':b.sha(PRIOR/'requirements.lock.txt'),'single_thread_cpu':True,'bytecode_writes_disabled':sys.dont_write_bytecode}
    save(out/'environment.json',environment)
    save(out/'failures.json',[])
    emit(f'COMPLETE {len(specs)} variants, {len(rows)//2} validation operating points, {len(fits)+len(final_fits)} base-model fits; preservation passed')
    log.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',choices=['run1','run2'],required=True)
    args=parser.parse_args()
    try:
        execute(args.run)
    except Exception as exc:
        import traceback
        target=BASE/'outputs'/args.run
        if target.exists() and not (target/'preservation.json').exists():
            save(target/'failures.json',[{'error':f'{type(exc).__name__}: {exc}','traceback':traceback.format_exc()}])
        raise
