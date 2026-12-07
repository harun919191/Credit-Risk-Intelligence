"""Offline label-blind selection; runtime never imports this source-data module."""
import integration_bootstrap
from integration_bootstrap import BASE, WORKSPACE
from pathlib import Path
import hashlib, json, sys
from uuid import uuid5, NAMESPACE_DNS
import pandas as pd
from f6_contract import FEATURES, RANGES, BUNDLE, CONTRACT, F6Predictors
from case_contract import CATALOGUE

ROOT = WORKSPACE.parent
DEV = ROOT / '06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT'
MEMBER = DEV / 'membership_target.csv'
RAW = DEV / 'sample_raw_audit_only.csv.gz'
MEMBER_COLS = ['source_record_ordinal', 'origination_year', 'partition']
RAW_COLS = FEATURES + ['issue_d']
def sha(p):
    with Path(p).open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()
def canonical(v): return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def require(ok, message):
    if not ok: raise ValueError(message)
def projected(path, cols):
    approved = {MEMBER.resolve(): MEMBER_COLS, RAW.resolve(): RAW_COLS}
    require(Path(path).resolve() in approved and cols == approved[Path(path).resolve()], 'Unapproved source/projection')
    return pd.read_csv(path,usecols=cols,dtype=str,keep_default_na=False,na_filter=False)[cols]
def validate_membership(member, raw):
    require(len(member)==len(raw)==48202, 'Membership length mismatch')
    ords=pd.to_numeric(member.source_record_ordinal,errors='raise').astype('int64')
    years=pd.to_numeric(member.origination_year,errors='raise').astype('int64')
    require(member.partition.eq('development').all(), 'Non-development member')
    require(ords.is_unique and ords.gt(0).all() and ords.is_monotonic_increasing, 'Invalid membership identity')
    require(years.value_counts().to_dict()=={2014:29796,2013:18406}, 'Non-development years/counts')
    require(pd.to_datetime(raw.issue_d,format='%b-%Y',errors='raise').dt.year.astype('int64').equals(years), 'Raw/member year alignment')
    return ords,years
def convert(row):
    values={k: row[k] for k in FEATURES}
    for k in RANGES: values[k]=float(values[k])
    if values['emp_length']=='n/a': values['emp_length']=None
    model=F6Predictors.model_validate(values)
    require(all(lo<=getattr(model,k)<=hi for k,(lo,hi) in RANGES.items()), 'Unsupported source input')
    return model.model_dump()
def select(member, raw):
    ords,years=validate_membership(member,raw)
    candidates=[]; invalid=0
    # Year filter before conversion; no 2014 predictor enters selection.
    for i in years.index[years.eq(2013)]:
        try: p=convert(raw.loc[i])
        except (ValueError,TypeError,OverflowError): invalid+=1; continue
        encoded=canonical(p)
        candidates.append((hashlib.sha256(b'm31882-demo-selection-v1|'+encoded).hexdigest(),encoded,int(ords[i]),p))
    candidates.sort(key=lambda x:x[:3]); unique={}
    for c in candidates: unique.setdefault(c[1],c)
    candidates=list(unique.values()); selected=[]; audit=[]; fallbacks=[]
    contract=json.loads((BASE/'assets/contract.json').read_text())
    purposes=contract['properties']['purpose']['enum']; ownership=['RENT','MORTGAGE','OWN']
    for i,purpose in enumerate(purposes):
        available=[c for c in candidates if c[3]['purpose']==purpose]
        require(bool(available),'Predeclared purpose absent; stop for review')
        stratum=[c for c in available if c[3]['home_ownership']==ownership[i%3]]
        if not stratum: fallbacks.append({'purpose':purpose,'unavailable_ownership':ownership[i%3]}); stratum=available
        chosen=min(stratum,key=lambda x:x[:3]); case_id=str(uuid5(NAMESPACE_DNS,CATALOGUE+':'+str(i+1)))
        selected.append({'case_id':case_id,'display_name':f'Demonstration {i+1:02d}', 'predictors':chosen[3]})
        audit.append({'case_id':case_id,'source_record_ordinal':chosen[2],'origination_year':2013,'partition':'development','predictor_sha256':hashlib.sha256(chosen[1]).hexdigest()})
    return selected,audit,{'eligible_2013':len(candidates),'excluded_invalid_or_unsupported':invalid,'deduplicated':len(years[years.eq(2013)])-invalid-len(candidates),'fallbacks':fallbacks}
def main():
    run=sys.argv[1] if len(sys.argv)>1 else 'run1'
    require(run in ['run1','run2'],'Fixed independent run names only')
    out=BASE/'evidence'/('selection_'+run+'.json'); require(not out.exists(),'Preserve existing run evidence')
    policy=BASE.parent/'SELECTION_POLICY.md'; require(policy.exists(),'Selection policy must exist before source access')
    expected=json.loads((ROOT/'06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/verification_evidence.json').read_text(encoding='utf-8-sig'))['preservation']['development_hashes']
    actual={p.name:sha(p) for p in [MEMBER,RAW]}; require(actual==expected,'Development file digest mismatch')
    member=projected(MEMBER,MEMBER_COLS); raw=projected(RAW,RAW_COLS)
    cases,audit,counts=select(member,raw)
    catalogue={'catalogue_id':CATALOGUE,'bundle_id':BUNDLE,'contract_id':CONTRACT,'source_year':2013,'cases':cases}
    content=canonical(catalogue); digest=hashlib.sha256(content).hexdigest()
    private={'catalogue_sha256':digest,'policy_sha256':sha(policy),'development_hashes':actual,'records':audit}
    receipt={'catalogue_sha256':digest,'private_audit_sha256':hashlib.sha256(canonical(private)).hexdigest(),'policy_sha256':sha(policy),'projection':{'membership':MEMBER_COLS,'raw':RAW_COLS},'source_hashes':actual,'count':len(cases),'counts':counts,'labels_ingested':False,'scores_used_for_selection':False,'year':2013}
    assets=BASE/'case_assets'
    if run=='run1':
        assets.mkdir(exist_ok=False); (assets/'catalogue.json').write_bytes(content)
        (BASE/'evidence/private_membership_audit.json').write_bytes(canonical(private))
    else:
        require((assets/'catalogue.json').read_bytes()==content,'Independent catalogue replay differs')
        require((BASE/'evidence/private_membership_audit.json').read_bytes()==canonical(private),'Membership replay differs')
    require({p.name:sha(p) for p in [MEMBER,RAW]}==actual,'Source changed during selection')
    out.write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
if __name__=='__main__': main()

