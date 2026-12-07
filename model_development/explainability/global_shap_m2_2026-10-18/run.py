"""Two fresh-process, unchanged exact probability-Shapley runs; no fitting."""
import common as c
from common import ROOT
import sys,time,hashlib,json,numpy as np
from threadpoolctl import threadpool_limits
import f6_shap as exact
import f6_inference as model

def main():
    name=sys.argv[1] if len(sys.argv)>1 else ''
    c.require(name in ['run1','run2'],'Fixed independent run IDs required')
    folder=ROOT/'analysis/evidence'/name;c.require(not folder.exists(),'Preserve existing numerical evidence');folder.mkdir()
    t=time.perf_counter();cpu=time.process_time()
    pilot=json.loads((ROOT/'analysis/evidence/pilot.json').read_text(encoding='utf8'))
    c.require(pilot['protocol_sha256']==c.sha(ROOT/'ANALYSIS_PROTOCOL.md'),'Protocol identity')
    pop,ordinal,source_hashes=c.load_2013();positions=np.sort(c.draw(pilot['chosen_n']));q=c.queries(pop,positions)
    e=c.engine();reg=e.registry;model_hashes={k:c.sha(e.assets/k) for k in reg['asset_hashes']}
    with threadpool_limits(limits=1):
        start=time.perf_counter();result=exact.explain_verified(e.pipeline,e.background,q,tolerance=1e-10);main_seconds=time.perf_counter()-start
        require_errors=[float(np.max(np.abs(result['coalition_values'][:,0]-result['base_value']))),float(np.max(np.abs(result['coalition_values'][:,-1]-result['probabilities'])))]
        independent=[]
        # Same eight predeclared pilot positions; sorted final order does not change membership.
        for p in c.draw()[:8]:
            i=int(np.flatnonzero(positions==p)[0]);separate=exact.coalition_values(e.pipeline,e.background,q.iloc[i],separate=True)
            permutation=exact.permutation_attributions(separate)
            independent.append({'sample_position':i,'separate_coalitions_max_abs_error':float(np.max(np.abs(separate-result['coalition_values'][i]))),
                'permutation_phi_max_abs_error':float(np.max(np.abs(permutation-result['contributions'][i]))),
                'direct_probability_error':abs(float(model.predict(e.pipeline,q.iloc[[i]])[0])-result['probabilities'][i])})
    c.require(result['source_features']==c.FEATURES and result['contributions'].shape==(len(q),6),'Feature completeness/order')
    c.require(all(np.isfinite(result[k]).all() for k in ['probabilities','contributions','coalition_values','reconstruction_errors']),'Numerical finiteness')
    c.require(max(require_errors)<=1e-10 and max(x['permutation_phi_max_abs_error'] for x in independent)<=1e-10,'Independent arithmetic mismatch')
    for key,file in [('probabilities','probabilities.npy'),('contributions','contributions.npy'),('coalition_values','coalitions.npy')]:np.save(folder/file,result[key],allow_pickle=False)
    q.to_csv(folder/'private_predictors.csv',index=False)
    sample={'positions':positions.tolist(),'source_record_ordinals':ordinal[positions].tolist(),'year':2013,'partition':'development','features':c.FEATURES,'source_hashes':source_hashes}
    (folder/'private_membership.json').write_bytes(c.canonical(sample))
    phi=result['contributions'];features=[]
    for i,key in enumerate(c.FEATURES):
        v=phi[:,i]*100;quant=np.quantile(v,[0,.05,.25,.5,.75,.95,1],method='linear')
        features.append({'feature':key,'mean_abs_pp':float(np.abs(v).mean()),'mean_signed_pp':float(v.mean()),'std_pp':float(v.std(ddof=0)),
            **dict(zip(['min_pp','p05_pp','p25_pp','median_pp','p75_pp','p95_pp','max_pp'],map(float,quant))),
            'negative_count':int((v<0).sum()),'zero_count':int((v==0).sum()),'positive_count':int((v>0).sum())})
    mean_probability=float(result['probabilities'].mean());mean_signed_sum=sum(f['mean_signed_pp'] for f in features)
    c.require(abs(result['base_value']+mean_signed_sum/100-mean_probability)<=1e-10,'Aggregate reconstruction')
    summary={'analysis_id':c.ID,'bundle_id':reg['bundle_id'],'contract_id':reg['contract_id'],'contract_sha256':reg['contract_sha256'],
        'explainer_id':reg['explainer_id'],'background_id':reg['background_id'],'model_registry_sha256':c.sha(e.assets/'registry.json'),
        'pipeline_sha256':model_hashes['pipeline.joblib'],'background_sha256':model_hashes['background_f6.csv'],'output_scale':'final_probability',
        'contribution_unit':'probability_percentage_points','ordered_features':c.FEATURES,'base_value':result['base_value'],'sample_mean_probability':mean_probability,'reconstruction_tolerance':1e-10,
        'sample':{'population':'Verified 2013 DEVELOPMENT training population; resolved historical loans, not independent evaluation','population_n':18406,'n':len(q),'year':2013,'seed':c.SEED,'selection':'Unweighted deterministic random sample without replacement; numpy PCG64/default_rng','in_sample':True,
            'membership_sha256':c.sha(folder/'private_membership.json'),'predictor_sha256':c.sha(folder/'private_predictors.csv'),'demonstration_catalogue_used_for_selection':False,'labels_used':False},
        'method':{'name':'Exact six-source finite-background marginal/interventional Shapley','coalitions':64,'background_n':128,'link':'identity probability','quantile_method':'numpy linear','std_ddof':0,'calibration':'none','protocol_sha256':pilot['protocol_sha256']},
        'features':features,'max_reconstruction_error':float(result['reconstruction_errors'].max()),
        'limitations':['In-sample descriptive explanation of a fixed 2013 DEVELOPMENT sample, not independent model validation or contemporary banking representation.',
            'Mean absolute contribution measures magnitude in probability percentage points; mean signed effects can cancel and do not establish raw-feature monotonicity.',
            'Finite-background marginal/interventional coalitions may break feature dependence; contributions are model associations, not causal effects or fairness evidence.',
            'Sampling variability and unrepresented rare groups remain; no population ranking stability or confidence interval is claimed.',
            'Source acquisition/version/licence, historical capture timing, provisional USD and DTI equivalence remain qualified; no production readiness claim.']}
    (folder/'summary.json').write_bytes(c.canonical(summary))
    e.ensure_ready();c.require({k:c.sha(e.assets/k) for k in reg['asset_hashes']}==model_hashes,'Model assets changed')
    c.require({p.name:c.sha(p) for p in [c.MEMBER,c.RAW]}==source_hashes,'Source changed')
    receipt={'analysis_id':c.ID,'n':len(q),'probabilities_sha256':c.array_hash(result['probabilities']),'contributions_sha256':c.array_hash(phi),'coalitions_sha256':c.array_hash(result['coalition_values']),
        'summary_sha256':c.sha(folder/'summary.json'),'membership_sha256':c.sha(folder/'private_membership.json'),'predictor_sha256':c.sha(folder/'private_predictors.csv'),
        'main_explanation_seconds':main_seconds,'per_record_seconds':{'median':float(np.median(result['coalition_and_attribution_seconds'])),'max':float(result['coalition_and_attribution_seconds'].max())},
        'wall_seconds_including_load_verification_and_independent_checks':time.perf_counter()-t,'cpu_seconds':time.process_time()-cpu,'memory':c.memory(),
        'max_reconstruction_error':summary['max_reconstruction_error'],'coalition_endpoint_max_errors':require_errors,'independent_eight_query_checks':independent,
        'accepted_environment':reg['model_environment'],'model_assets_sha256':model_hashes,'protocol_sha256':pilot['protocol_sha256'],'source_hashes':source_hashes,'no_fitting_or_labels':True}
    c.write(folder/'receipt.json',receipt)
    print(c.canonical({k:receipt[k] for k in ['n','summary_sha256','main_explanation_seconds','wall_seconds_including_load_verification_and_independent_checks','max_reconstruction_error','memory']}).decode())
if __name__=='__main__':main()
