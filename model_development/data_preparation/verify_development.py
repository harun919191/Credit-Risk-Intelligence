"""Milestone A: read-only diagnostics; no target access or predictor admission.
Only explicit DEVELOPMENT files are available to this program. Raw audit CSV
is projected to 14 candidate fields plus issue_d partition metadata at ingestion.
No prepared matrix, transformed records or fitted object is exported.
"""
from pathlib import Path
import pandas as pd, numpy as np, csv, json,hashlib,sys,platform
from decimal import Decimal,InvalidOperation
from datetime import datetime
from collections import Counter
import openpyxl
R=Path(r'C:/FYP_LOCAL_ONLY')
O=Path(__file__).resolve().parent
C=R/'06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14'
D=C/'DEVELOPMENT'
APP=['loan_amnt','annual_inc','emp_length','home_ownership','purpose','dti']
CREDIT=['earliest_cr_line','delinq_2yrs','inq_last_6mths','open_acc','pub_rec','revol_bal','revol_util','total_acc']
FIELDS=APP+CREDIT
CONTROL=['00_CURRENT_STATE/FYP_CURRENT_STATE_MASTER_2026-10-15.docx','08_REPORT/STUDENT_ID_OMITTED_M31882_FYP_REPORT_CH1_CH2_CH3_CH4_LOCKED_14102026.docx','06_WORKING_FILES/CHAPTER_4_REQUIREMENTS/M31882_FYP_SRS_CHAPTER4_REVIEW_V2_14102026.docx','06_WORKING_FILES/CHAPTER_4_REQUIREMENTS/M31882_FYP_RTM_CHAPTER4_REVIEW_V2_14102026.xlsx','03_DATA/LCDataDictionary.xlsx','99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_FINAL_DECISION_REGISTER.csv','99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_OPEN_GATES_REGISTER.csv']
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
before={x:sha(R/x) for x in CONTROL}
manifest=json.loads((C/'OUTPUT_SHA256.json').read_text())
for name in ['membership_target.csv','sample_raw_audit_only.csv.gz']:
 assert sha(D/name)==manifest['DEVELOPMENT\\'+name],name
membership=pd.read_csv(D/'membership_target.csv',usecols=['source_record_ordinal','origination_year','partition'],dtype=str,keep_default_na=False,na_filter=False)
assert len(membership)==48202 and membership.source_record_ordinal.nunique()==48202
assert set(membership.origination_year)=={'2013','2014'}
assert set(membership.partition)=={'development'},membership.partition.value_counts().to_dict()
raw=pd.read_csv(D/'sample_raw_audit_only.csv.gz',usecols=FIELDS+['issue_d'],dtype=str,keep_default_na=False,na_filter=False)
assert len(raw)==48202 and set(raw.columns)==set(FIELDS+['issue_d'])
dates=pd.to_datetime(raw.issue_d,format='%b-%Y',errors='raise')
assert set(dates.dt.year)=={2013,2014}
assert list(dates.dt.year.astype(str))==list(membership.origination_year),'membership/source-order year mismatch'
with (R/CONTROL[-2]).open(encoding='utf-8-sig',newline='') as f:roles={x['Field']:x for x in csv.DictReader(f)}
assert len(roles)==145 and all(roles[f]['Final_Stage_4C_action'] in ['CONDITIONAL CANDIDATE','TRANSFORM / CANDIDATE'] for f in FIELDS)
dictionary={}
w=openpyxl.load_workbook(R/'03_DATA/LCDataDictionary.xlsx',read_only=True,data_only=True)
for sheet in w:
 if sheet.title=='LoanStats':
  for i,row in enumerate(sheet.iter_rows(values_only=True),1):
   if len(row)>1 and str(row[0]).strip() in FIELDS:dictionary[str(row[0]).strip()]={'definition':row[1],'locator':f'LoanStats!A{i}:B{i}'}
assert set(dictionary)==set(FIELDS)
for f in FIELDS:assert ' '.join(dictionary[f]['definition'].split())==' '.join(roles[f]['Dictionary_definition'].split()),('dictionary/frozen definition mismatch',f)
missing_tokens={'','n/a','na','nan','null','none'}
profiles={};numeric={}
for field in FIELDS:
 s=raw[field];clean=s.str.strip();miss=clean.str.lower().isin(missing_tokens)
 result={'n':len(s),'missing_n':int(miss.sum()),'missing_pct':round(float(miss.mean()*100),6),'missing_tokens':dict(Counter(s[miss])),'whitespace_changed_n':int((s!=clean).sum()),'distinct_nonmissing':int(clean[~miss].nunique()),'by_year':{}}
 for year in [2013,2014]:
  mask=dates.dt.year==year;result['by_year'][str(year)]={'n':int(mask.sum()),'missing_n':int((miss&mask).sum()),'missing_pct':round(float(miss[mask].mean()*100),6)}
 if field in ['emp_length','home_ownership','purpose']:
  result['categories']=dict(sorted(Counter(s).items()))
  if field=='emp_length':allowed={'< 1 year','1 year',*(f'{i} years' for i in range(2,10)),'10+ years'}
  elif field=='home_ownership':allowed={'RENT','OWN','MORTGAGE','OTHER'}
  else:allowed=set(clean[~miss]) # dictionary supplies no enumerated purpose vocabulary
  result['not_in_dictionary_or_expected_semantic_domain']={k:v for k,v in Counter(clean[~miss]).items() if k not in allowed}
 elif field=='earliest_cr_line':
  parsed=pd.to_datetime(clean.where(~miss),format='%b-%Y',errors='coerce');invalid=parsed.isna()&~miss
  result.update({'invalid_nonmissing_n':int(invalid.sum()),'invalid_tokens':dict(Counter(s[invalid])),'earliest_month':str(parsed.min().date()),'latest_month':str(parsed.max().date()),'after_issue_month_n':int((parsed>dates).sum())})
 else:
  vals=[];invalid=Counter();nonfinite=Counter();fractional=negative=zero=above100=0;maxplaces=0
  for v in clean[~miss]:
   try:d=Decimal(v)
   except InvalidOperation:invalid[v]+=1;continue
   if not d.is_finite():nonfinite[v]+=1;continue
   vals.append(float(d));fractional+=int(d!=d.to_integral_value());negative+=int(d<0);zero+=int(d==0);above100+=int(d>100);maxplaces=max(maxplaces,max(0,-d.as_tuple().exponent))
  numeric[field]=pd.to_numeric(clean.where(~miss),errors='coerce')
  result.update({'invalid_nonmissing_n':sum(invalid.values()),'invalid_tokens':dict(invalid),'nonfinite_n':sum(nonfinite.values()),'nonfinite_tokens':dict(nonfinite),'negative_n':negative,'zero_n':zero,'fractional_n':fractional,'max_decimal_places':maxplaces,'min':min(vals) if vals else None,'max':max(vals) if vals else None,'quantiles':{str(q):float(np.quantile(vals,q)) for q in [.01,.5,.95,.99]},'above100_n':above100 if field in ['dti','revol_util'] else None})
 profiles[field]=result
for f in ['delinq_2yrs','inq_last_6mths','open_acc','pub_rec','total_acc']:assert profiles[f]['fractional_n']==0
checks={'open_acc_greater_than_total_acc_n':int((numeric['open_acc']>numeric['total_acc']).sum()),'dti_100_plus_with_positive_income_n':int(((numeric['dti']>100)&(numeric['annual_inc']>0)).sum()),'loan_amnt_non_25_increment_n':int((numeric['loan_amnt']%25!=0).sum())}
# Separate chunked reconciliation using float parsing, Counter categories and
# native datetime parsing rather than the primary Decimal/vector profile.
ind={f:{'n':0,'missing':0,'categories':Counter(),'min':None,'max':None,'invalid':0,'nonfinite':0} for f in FIELDS}
for block in pd.read_csv(D/'sample_raw_audit_only.csv.gz',usecols=FIELDS+['issue_d'],dtype=str,keep_default_na=False,na_filter=False,chunksize=4096):
 for f in FIELDS:
  a=ind[f]
  for v in block[f]:
   a['n']+=1;v=v.strip()
   if v.lower() in missing_tokens:a['missing']+=1;continue
   if f in ['emp_length','home_ownership','purpose']:a['categories'][v]+=1;continue
   try:z=datetime.strptime(v,'%b-%Y') if f=='earliest_cr_line' else float(v)
   except ValueError:a['invalid']+=1;continue
   if f!='earliest_cr_line' and not np.isfinite(z):a['nonfinite']+=1;continue
   a['min']=z if a['min'] is None else min(a['min'],z);a['max']=z if a['max'] is None else max(a['max'],z)
 for v in block.issue_d:assert datetime.strptime(v,'%b-%Y').year in {2013,2014}
for f,a in ind.items():
 p=profiles[f];assert a['n']==p['n'] and a['missing']==p['missing_n']
 if f in ['emp_length','home_ownership','purpose']:
  assert dict(a['categories'])=={k:v for k,v in p['categories'].items() if k.lower() not in missing_tokens}
 elif f=='earliest_cr_line':assert a['invalid']==p['invalid_nonmissing_n'] and str(a['min'].date())==p['earliest_month'] and str(a['max'].date())==p['latest_month']
 else:assert (a['min'],a['max'],a['invalid'],a['nonfinite'])==(p['min'],p['max'],p['invalid_nonmissing_n'],p['nonfinite_n'])
after={x:sha(R/x) for x in CONTROL};assert before==after
for name in ['membership_target.csv','sample_raw_audit_only.csv.gz']:assert sha(D/name)==manifest['DEVELOPMENT\\'+name]
evidence={'date':'2026-10-15','policy':'User-approved Option A STRICT EVIDENCE-FIRST; no final fields approved','scope':{'population':'Approved selected 2013–2014 DEVELOPMENT only','n':48202,'years':dict(sorted(Counter(membership.origination_year).items())),'candidate_allowlist':FIELDS,'metadata_only':['issue_d','source_record_ordinal','origination_year','partition'],'target_accessed':False,'sampled_or_unsampled_2015_accessed':False,'membership_alignment':'Development file hashes match recorded construction manifest; lengths, unique membership ordinals and positional origination years match. Not a new 145-field per-record membership reconstruction.'},'profiles':profiles,'cross_field_checks':checks,'independent_reconciliation':{'status':'passed','method':'Separate chunked pass, float parsing, Counter categories and native datetime parsing','checks':'All 14 row/missing counts; category frequencies; numeric min/max, invalid/nonfinite counts; date range; only 2013–2014 issue months'},'dictionary':dictionary,'stage4c':{f:roles[f] for f in FIELDS},'preservation':{'controls_before':before,'controls_after':after,'passed':before==after,'development_hashes':{n:sha(D/n) for n in ['membership_target.csv','sample_raw_audit_only.csv.gz']},'full_source_data':'Not accessed; no global dataset preservation hash claimed','holdout':'Not opened, hashed, parsed or inspected'},'environment':{'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,'platform':platform.platform()},'notes':['Numeric/date parsing is temporary diagnostic work, not fitted preprocessing or exported feature engineering.','Blank/NA-family tokens counted explicitly; emp_length n/a is missing, not zero years.','No target relationship, model, split, scaling, encoding, imputation, age predictor, cases or prediction matrix produced.']}
(O/'verification_evidence.json').write_text(json.dumps(evidence,indent=2,allow_nan=False),encoding='utf-8')
for f,v in profiles.items():print(f,json.dumps({k:v[k] for k in ['missing_n','missing_pct','min','max','invalid_nonmissing_n','nonfinite_n','categories','not_in_dictionary_or_expected_semantic_domain'] if k in v}))
print('Years',evidence['scope']['years'],'checks',checks,'preservation passed')
