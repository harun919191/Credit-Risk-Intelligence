"""Standard scikit-learn point/record-bootstrap metrics. No fitting or optimisation."""
from common import *
import numpy as np
from sklearn.metrics import roc_auc_score,average_precision_score,confusion_matrix,precision_recall_fscore_support,brier_score_loss,log_loss
PRINCIPAL=['roc_auc','average_precision','recall','precision','f1','brier']
def principal(y,p,threshold):
    pred=(p>=threshold).astype(int)
    precision,recall,f1,_=precision_recall_fscore_support(y,pred,average='binary',pos_label=1,zero_division=0)
    return {'roc_auc':float(roc_auc_score(y,p)),'average_precision':float(average_precision_score(y,p)),'recall':float(recall),'precision':float(precision),'f1':float(f1),'brier':float(brier_score_loss(y,p,pos_label=1,scale_by_half=True))}
def compute(y,p,threshold):
    assert len(y)==len(p)>0 and np.isfinite(p).all() and ((p>=0)&(p<=1)).all()
    pred=(p>=threshold).astype(int);tn,fp,fn,tp=[int(x) for x in confusion_matrix(y,pred,labels=[0,1]).ravel()]
    assert tn+fp+fn+tp==len(y) and fn+tp==int(y.sum())
    result={'n':len(y),'fully_paid':tn+fp,'charged_off':fn+tp,'prevalence':float(y.mean()),'threshold':threshold,**principal(y,p,threshold),'tn':tn,'fp':fp,'fn':fn,'tp':tp,'specificity':tn/(tn+fp) if tn+fp else None,'accuracy':float((pred==y).mean()),'flagged_count':fp+tp,'flagged_proportion':float(pred.mean()),'log_loss':float(log_loss(y,np.clip(p,np.finfo(np.float64).eps,1-np.finfo(np.float64).eps),labels=[0,1])),'precision_denominator_zero':not bool(fp+tp),'recall_denominator_zero':not bool(fn+tp)}
    return result
def verify(y,p,r):
    from scipy.stats import rankdata
    positive=int(y.sum());negative=len(y)-positive
    auc=(float(rankdata(p)[y==1].sum())-positive*(positive+1)/2)/(positive*negative)
    order=np.argsort(-p,kind='stable');labels=y[order];scores=p[order];ends=np.r_[np.flatnonzero(np.diff(scores)!=0),len(scores)-1]
    tp=np.cumsum(labels)[ends];recall=tp/positive;precision=tp/(ends+1)
    ap=float(np.sum(np.diff(np.r_[0,recall])*precision))
    checks={'roc_auc_rank_sum_error':abs(auc-r['roc_auc']),'average_precision_group_sum_error':abs(ap-r['average_precision']),'brier_direct_error':abs(float(np.mean((p-y)**2))-r['brier']),'recall_count_error':abs(r['tp']/positive-r['recall']),'precision_count_error':abs((r['tp']/r['flagged_count'] if r['flagged_count'] else 0)-r['precision'])}
    assert max(checks.values())<=1e-12
    return checks
def reliability(y,p,analysis,model):
    index=np.minimum(np.searchsorted(np.linspace(0,1,11),p,side='right')-1,9)
    rows=[]
    for b in range(10):
        selected=index==b;n=int(selected.sum())
        rows.append({'analysis':analysis,'model':model,'bin':b+1,'lower':b/10,'upper':(b+1)/10,'upper_inclusive':b==9,'n':n,'charged_off':int(y[selected].sum()),'mean_probability':float(p[selected].mean()) if n else None,'observed_charge_off_rate':float(y[selected].mean()) if n else None})
    assert sum(r['n'] for r in rows)==len(y)
    return rows
def bootstrap(y,probabilities,thresholds,rng,analysis,resamples=2000,progress=True):
    negative=np.flatnonzero(y==0);positive=np.flatnonzero(y==1)
    assert len(negative)>0 and len(positive)>0
    rows=[];start=time.perf_counter()
    for b in range(resamples):
        selected=np.concatenate([rng.choice(negative,len(negative),replace=True),rng.choice(positive,len(positive),replace=True)])
        labels=y[selected];row={'analysis':analysis,'resample':b+1}
        for key,p in probabilities.items():
            values=principal(labels,p[selected],thresholds[key])
            row.update({key+'_'+name:value for name,value in values.items()})
        if len(probabilities)==2:
            for name in ['roc_auc','average_precision']:row['difference_F6_minus_F4_'+name]=row['F6_'+name]-row['F4_'+name]
        rows.append(row)
        if progress and (b+1)%100==0:log('bootstrap_progress',analysis=analysis,completed=b+1,required=resamples,elapsed_seconds=time.perf_counter()-start)
    intervals=[]
    for key in rows[0]:
        if key in ['analysis','resample']:continue
        values=[r[key] for r in rows];low,high=np.quantile(values,[.025,.975],method='linear')
        intervals.append({'analysis':analysis,'metric':key,'lower_95':float(low),'upper_95':float(high),'resamples':resamples,'seed':42,'method':'outcome-stratified percentile; paired within common population'})
    return rows,intervals
