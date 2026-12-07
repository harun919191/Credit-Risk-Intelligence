"""Independent arithmetic/membership checks and deterministic aggregate packaging."""
import common as c
from common import ROOT
import json,math,hashlib,numpy as np,pandas as pd

def quantile(values,p):
    ordered=sorted(map(float,values));index=(len(ordered)-1)*p;low=math.floor(index);high=math.ceil(index)
    return ordered[low]+(index-low)*(ordered[high]-ordered[low])
def schema_for(value):
    if isinstance(value,dict):return {'type':'object','additionalProperties':False,'required':list(value),'properties':{k:schema_for(v) for k,v in value.items()}}
    if isinstance(value,list):return {'type':'array','minItems':len(value),'maxItems':len(value),'items':schema_for(value[0])}
    if isinstance(value,bool):return {'type':'boolean'}
    if isinstance(value,int):return {'type':'integer'}
    if isinstance(value,float):return {'type':'number'}
    return {'type':'string'}
def main():
    folders=[ROOT/'analysis/evidence'/run for run in ['run1','run2']]
    receipts=[json.loads((p/'receipt.json').read_text(encoding='utf8')) for p in folders]
    identical=['probabilities_sha256','contributions_sha256','coalitions_sha256','summary_sha256','membership_sha256','predictor_sha256','protocol_sha256','source_hashes','model_assets_sha256']
    c.require(all(receipts[0][k]==receipts[1][k] for k in identical),'Independent replay differs')
    for filename in ['probabilities.npy','contributions.npy','coalitions.npy']:
        c.require(np.array_equal(*[np.load(p/filename,allow_pickle=False) for p in folders]),'Numerical replay not exact')
    first=folders[0];summary=json.loads((first/'summary.json').read_text(encoding='utf8'));phi=np.load(first/'contributions.npy',allow_pickle=False);prob=np.load(first/'probabilities.npy',allow_pickle=False)
    membership=json.loads((first/'private_membership.json').read_text(encoding='utf8'))
    # Independent membership check from the approved membership projection only; no outcome access.
    c.require(c.sha(c.MEMBER)==receipts[0]['source_hashes'][c.MEMBER.name],'Membership identity changed')
    member=pd.read_csv(c.MEMBER,usecols=['source_record_ordinal','origination_year','partition'],dtype=str)
    years=member.loc[member.partition.eq('development') & member.origination_year.eq('2013'),'source_record_ordinal'].astype('int64').to_numpy()
    chosen=np.sort(np.random.Generator(np.random.PCG64(c.SEED)).choice(len(years),size=512,replace=False)[:summary['sample']['n']])
    c.require(years[chosen].tolist()==membership['source_record_ordinals'] and len(set(membership['source_record_ordinals']))==len(prob),'Independent 2013 membership/draw mismatch')
    arithmetic=[]
    for i,feature in enumerate(summary['features']):
        values=list(map(float,phi[:,i]*100));n=len(values)
        expected={'mean_abs_pp':math.fsum(abs(v) for v in values)/n,'mean_signed_pp':math.fsum(values)/n,
            **dict(zip(['min_pp','p05_pp','p25_pp','median_pp','p75_pp','p95_pp','max_pp'],[quantile(values,p) for p in [0,.05,.25,.5,.75,.95,1]]))}
        errors={k:abs(feature[k]-v) for k,v in expected.items()};c.require(max(errors.values())<1e-12,'Aggregate calculation mismatch in percentage points')
        c.require(feature['feature']==c.FEATURES[i] and feature['negative_count']+feature['zero_count']+feature['positive_count']==n,'Feature/count identity')
        arithmetic.append({'feature':feature['feature'],'max_pp_error':max(errors.values())})
    # Check all 512 reconstructions independently with compensated sums of six contributions.
    reconstruction=max(abs(summary['base_value']+math.fsum(map(float,row))-float(p)) for row,p in zip(phi,prob))
    c.require(reconstruction<=1e-10,'Independent reconstruction')
    e=c.engine();state=json.loads((e.assets/'fitted_state.json').read_text(encoding='utf8'));names=state['transformed_feature_names']
    groups={f:[name for name in names if name=='numeric__'+f or name.startswith('categorical__'+f+'_')] for f in c.FEATURES}
    c.require(sorted(x for group in groups.values() for x in group)==sorted(names) and all(groups.values()),'Original-source grouping incomplete')
    report={'status':'passed','n':len(prob),'independent_fresh_processes':2,'bitwise_equal_hash_fields':identical,'all_512_arrays_exact_equal':True,
        'independent_membership_and_rng_equal':True,'independent_reconstruction_max_error':reconstruction,'aggregate_independent_max_errors_pp':arithmetic,'source_grouping':groups,
        'max_separate_coalition_error':max(x['separate_coalitions_max_abs_error'] for r in receipts for x in r['independent_eight_query_checks']),
        'max_permutation_attribution_error':max(x['permutation_phi_max_abs_error'] for r in receipts for x in r['independent_eight_query_checks']),
        'summary_sha256':c.sha(first/'summary.json'),'protocol_sha256':c.sha(ROOT/'ANALYSIS_PROTOCOL.md')}
    c.write(ROOT/'analysis/evidence/verification.json',report)
    assets=ROOT/'backend/global_assets';assets.mkdir(exist_ok=False)
    (assets/'summary.json').write_bytes((first/'summary.json').read_bytes())
    api=json.loads((ROOT/'backend/case_assets/api_schema.json').read_text(encoding='utf8'))
    api['info'].update(title='M31882 F6 assessments and global sample explanations',version='2.2.0-academic')
    api['components']['schemas']['GlobalSummary']=schema_for(summary)
    api['paths']['/api/v1/models/{bundle_id}/global-explanation']['get']['responses']['200']={'description':'Sealed 512-record 2013 in-sample F6 probability-Shapley aggregates only','content':{'application/json':{'schema':{'$ref':'#/components/schemas/GlobalSummary'}}}}
    api['paths']['/api/v1/models/{bundle_id}/global-explanation']['get']['responses']['503']={'description':'Unavailable, tampered or incompatible aggregate/model assets; no partial summary'}
    c.write(assets/'api_schema.json',api)
    manifest={'analysis_id':c.ID,'summary_sha256':report['summary_sha256'],'accepted_model_registry_sha256':summary['model_registry_sha256'],
        'bundle_id':summary['bundle_id'],'contract_id':summary['contract_id'],'background_id':summary['background_id'],'background_sha256':summary['background_sha256'],
        'protocol_sha256':report['protocol_sha256'],'sample_n':len(prob),'year':2013,'two_fresh_processes_exact_equal':True,
        'asset_hashes':{n:c.sha(assets/n) for n in ['summary.json','api_schema.json']},'analysis_code_hashes':{n:c.sha(ROOT/'analysis'/n) for n in ['common.py','pilot.py','run.py','verify.py']}}
    c.write(assets/'manifest.json',manifest)
    (ROOT/'backend/global_trust_anchor.py').write_text('MANIFEST_SHA256 = '+repr(c.sha(assets/'manifest.json'))+'\nSUMMARY_SHA256 = '+repr(report['summary_sha256'])+'\n',encoding='utf8')
    # CSV contains aggregate features only, suitable for the report alongside charts.
    pd.DataFrame(summary['features']).to_csv(ROOT/'figures/global_summary_pp.csv',index=False)
    print(c.canonical(report).decode())
if __name__=='__main__':main()
