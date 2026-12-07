"""Fixed DEVELOPMENT inputs; projected ingestion; aggregate-only deterministic exports."""
from bootstrap import ROOT,PROJECT
from pathlib import Path
import sys,json,hashlib,time,argparse,math
import numpy as np
import pandas as pd

DEV=PROJECT/'06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT'
MEMBER=DEV/'membership_target.csv';RAW=DEV/'sample_raw_audit_only.csv.gz'
MEMBER_COLS=['source_record_ordinal','raw_record_sha256','origination_year','loan_status_target_source','target','partition']
RAW_COLS=['loan_amnt','annual_inc','dti','home_ownership','purpose','issue_d','loan_status']
KEYS=['MonthKey','Purpose','Ownership'];COUNTS=['LoanCount','FullyPaidCount','ChargedOffCount']
BANDS={'Amount':{'field':'loan_amnt','edges':[5000,10000,15000,20000,25000],'labels':['<5,000','5,000–<10,000','10,000–<15,000','15,000–<20,000','20,000–<25,000','≥25,000'],'unit':'USD (provisional historical)'},
       'Income':{'field':'annual_inc','edges':[25000,50000,75000,100000,150000],'labels':['<25,000','25,000–<50,000','50,000–<75,000','75,000–<100,000','100,000–<150,000','≥150,000'],'unit':'USD annual (provisional historical)'},
       'DTI':{'field':'dti','edges':[10,15,20,25,30],'labels':['0–<10','10–<15','15–<20','20–<25','25–<30','≥30'],'unit':'percentage points'}}
MISSING={'','n/a','na','nan','null','none','<na>'}
def require(condition,message):
    if not condition:raise ValueError(message)
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def projection(path,columns):
    path=Path(path).resolve();approved={MEMBER.resolve():MEMBER_COLS,RAW.resolve():RAW_COLS}
    require(path in approved and list(columns)==approved[path],'Unapproved data path or field projection; no access performed')
    return pd.read_csv(path,usecols=columns,dtype=str,keep_default_na=False,na_filter=False)[columns]
def validate(member,raw,authority):
    require(len(member)==len(raw)==48202,'Unexpected development population')
    require(member.partition.eq('development').all(),'Non-development partition')
    ordinal=pd.to_numeric(member.source_record_ordinal,errors='raise').to_numpy(dtype=np.int64)
    require(len(np.unique(ordinal))==48202 and np.all(ordinal>0) and np.all(np.diff(ordinal)>0),'Invalid membership ordinals')
    require(member.raw_record_sha256.str.fullmatch('[a-f0-9]{64}').all() and member.raw_record_sha256.nunique()==48202,'Invalid recorded row identities')
    years=pd.to_numeric(member.origination_year,errors='raise').astype(int)
    require(years.value_counts().to_dict()=={2014:29796,2013:18406},'Year/count boundary violated')
    dates=pd.to_datetime(raw.issue_d,format='%b-%Y',errors='raise')
    require(np.array_equal(dates.dt.year,years),'Membership/year misalignment')
    require(raw.loan_status.isin(['Fully Paid','Charged Off']).all(),'Unsupported historical outcome')
    require(raw.loan_status.equals(member.loan_status_target_source),'Outcome membership misalignment')
    target=raw.loan_status.map({'Fully Paid':0,'Charged Off':1})
    require(np.array_equal(target,pd.to_numeric(member.target,errors='raise')),'Target encoding mismatch')
    outcomes={}
    for year,partition in [(2013,'full_train_2013'),(2014,'development_validation_2014')]:
        expected=authority['baseline']['content']['partitions'][partition]['classes'];chosen=target[years==year]
        require((len(chosen),int((chosen==0).sum()),int((chosen==1).sum()))==(expected['n'],expected['Fully Paid_0'],expected['Charged Off_1']),'Historical baseline outcome totals differ')
        outcomes[str(year)]={'loans':len(chosen),'fully_paid':int((chosen==0).sum()),'charged_off':int((chosen==1).sum())}
    ma=authority['milestoneA']['content']['profiles']
    for field in ['purpose','home_ownership']:
        require(raw[field].value_counts().to_dict()==ma[field]['categories'],'Categorical totals/domain mismatch: '+field)
    return dates,target,outcomes
def band_id(series,edges):
    return pd.Series(np.searchsorted(edges,series.fillna(0).to_numpy(),side='right')+1,index=series.index).where(series.notna(),0).astype(int)
def aggregate(frame,keys):
    out=frame.groupby(keys,dropna=False,sort=True).agg(LoanCount=('target','size'),ChargedOffCount=('target','sum')).reset_index()
    out['FullyPaidCount']=out.LoanCount-out.ChargedOffCount
    return out[keys+COUNTS].astype({c:'int64' for c in COUNTS}).sort_values(keys,kind='stable').reset_index(drop=True)
def save(name,frame):frame.to_csv(ROOT/'data'/name,index=False,encoding='utf8',lineterminator='\n')
def main(run_id):
    begin=time.perf_counter();authority=json.loads((ROOT/'evidence/authority.json').read_text(encoding='utf8'))
    expected=authority['milestoneA']['content']['preservation']['development_hashes'];before={p.name:sha(p) for p in [MEMBER,RAW]}
    require(before==expected,'Development file hash mismatch; stop before ingestion')
    member=projection(MEMBER,MEMBER_COLS);raw=projection(RAW,RAW_COLS);dates,target,outcomes=validate(member,raw,authority)
    frame=pd.DataFrame({'MonthKey':dates.dt.year*100+dates.dt.month,'Purpose':raw.purpose,'Ownership':raw.home_ownership,'target':target})
    numeric={}
    for kind,spec in BANDS.items():
        field=spec['field'];s=raw[field].str.strip();missing=s.str.lower().isin(MISSING);numbers=pd.to_numeric(s.mask(missing),errors='raise')
        require(np.isfinite(numbers.dropna()).all(),'Nonfinite numeric value')
        require((numbers.dropna()>=0).all() and (field=='dti' or (numbers.dropna()>0).all()),'Unexpected numeric domain')
        source=authority['milestoneA']['content']['profiles'][field]
        require(int(missing.sum())==source['missing_n'] and numbers.min()==source['min'] and numbers.max()==source['max'],'Numeric identity/missingness mismatch: '+field)
        frame[kind+'Band']=band_id(numbers,spec['edges']);numeric[field]={'missing':int(missing.sum()),'zero':int(numbers.eq(0).sum()),'min':float(numbers.min()),'max':float(numbers.max()),'unit':spec['unit']}
        dimension=pd.DataFrame({'BandKey':list(range(1,7))+[0],'Band':spec['labels']+['Missing'],'SortOrder':list(range(1,7))+[99]})
        save('Dim'+kind+'.csv',dimension)
        distribution=aggregate(frame,KEYS+[kind+'Band']);require(int(distribution.LoanCount.sum())==48202,'Distribution reconciliation failure');save('Fact'+kind+'.csv',distribution)
    base=aggregate(frame,KEYS);save('FactPortfolio.csv',base)
    save('DimPurpose.csv',pd.DataFrame({'Purpose':sorted(raw.purpose.unique()),'PurposeLabel':[v.replace('_',' ').capitalize() for v in sorted(raw.purpose.unique())]}))
    save('DimOwnership.csv',pd.DataFrame({'Ownership':['MORTGAGE','OWN','RENT'],'OwnershipLabel':['Mortgage','Own','Rent']}))
    months=pd.date_range('2013-01-01','2014-12-01',freq='MS');save('DimCalendar.csv',pd.DataFrame({'MonthKey':months.year*100+months.month,'Year':months.year,'MonthNumber':months.month,'Month':months.strftime('%b'),'YearMonth':months.strftime('%Y-%m')}))
    totals={'loans':int(base.LoanCount.sum()),'fully_paid':int(base.FullyPaidCount.sum()),'charged_off':int(base.ChargedOffCount.sum())}
    require(totals=={'loans':48202,'fully_paid':41843,'charged_off':6359},'Locked Chapter5 totals mismatch')
    after={p.name:sha(p) for p in [MEMBER,RAW]};require(before==after,'Development source changed during preparation')
    hashes={p.name:sha(p) for p in sorted((ROOT/'data').glob('*.csv'))}
    evidence={'run_id':run_id,'input_paths':[str(MEMBER),str(RAW)],'source_hashes_before':before,'source_hashes_after':after,'source_binding':'Milestone A construction-verified whole-file pair plus fresh positional membership/year/outcome checks; no 145-field row-hash reconstruction',
        'read_raw_columns':RAW_COLS,'read_membership_columns':MEMBER_COLS,'n':48202,'by_year':outcomes,'totals':totals,'charge_off_rate':totals['charged_off']/totals['loans'],'financial_fields':numeric,
        'fact_rows':{p.stem:len(pd.read_csv(p)) for p in (ROOT/'data').glob('Fact*.csv')},'data_hashes':hashes,'seconds':time.perf_counter()-begin,'individual_rows_exported':False,'original_ids_exported':False,'predictions_included':False,'postgresql_accessed':False,'reserved_accessed':False}
    (ROOT/'evidence'/('preparation_'+run_id+'.json')).write_text(json.dumps(evidence,indent=2,allow_nan=False),encoding='utf8')
    (ROOT/'definitions/bands.json').write_text(json.dumps(BANDS,indent=2),encoding='utf8')
    print(json.dumps({k:evidence[k] for k in ['run_id','totals','by_year','fact_rows','seconds']}))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run-id',choices=['run1','run2'],required=True);main(parser.parse_args().run_id)
