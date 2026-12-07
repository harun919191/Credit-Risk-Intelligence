"""Independent source parse + full sorted ranking; never fits or admits features."""
from pathlib import Path
import csv,json,hashlib,gzip,sys,time
from fractions import Fraction
from collections import Counter,defaultdict
import pandas as pd
import platform,zlib
O=Path(__file__).resolve().parent;out=Path(sys.argv[1]);C=json.loads((O/'config.json').read_text());start=time.perf_counter()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8388608),b''):h.update(b)
 return h.hexdigest()
assert sha(Path(C['source_path']))==C['source_sha256']
with (out/'AUDIT_ONLY/full_eligible_membership.csv').open(newline='',encoding='utf-8') as f:full={int(r['source_record_ordinal']):r for r in csv.DictReader(f)}
with (out/'sample_membership_100000.csv').open(newline='',encoding='utf-8') as f:sample_list=list(csv.DictReader(f))
sample={int(r['source_record_ordinal']):r for r in sample_list};assert len(sample)==len(sample_list)==100000
independent_counts=Counter();ranks=defaultdict(list);seen=set();digests=Counter();offset=0;columns=[];observed_id=Counter()
for d in pd.read_csv(C['source_path'],dtype=str,keep_default_na=False,na_filter=False,chunksize=30000):
 columns=list(d.columns);col_index={f:i for i,f in enumerate(columns)};dates=pd.to_datetime(d['issue_d'],format='%b-%Y',errors='coerce')
 eligible=dates.dt.year.isin([2013,2014,2015]) & d['term'].str.strip().eq('36 months') & d['loan_status'].isin(['Fully Paid','Charged Off']) & d['application_type'].eq('Individual')
 for index,row in zip(d.index[eligible],d.loc[eligible].itertuples(index=False,name=None)):
  pos=int(index)+1;y=int(row[col_index['issue_d']][-4:]);s=row[col_index['loan_status']];independent_counts[(y,s)]+=1
  digest=hashlib.sha256(json.dumps(list(row),ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()
  assert pos in full and full[pos]['raw_record_sha256']==digest
  assert int(full[pos]['origination_year'])==y and full[pos]['loan_status_target_source']==s
  assert int(full[pos]['target'])==(1 if s=='Charged Off' else 0)
  assert full[pos]['partition']==('development' if y in [2013,2014] else 'reserved_final_evaluation')
  seen.add(pos);digests[digest]+=1
  # Independent byte-sort implementation, rather than constructor heap/unsigned integer ranking.
  message='M31882|seed='+str(C['sampling_seed'])+'|sha256='+C['source_sha256']+'|record='+str(pos)
  rank=hashlib.sha256(message.encode('ascii')).digest();ranks[(y,s)].append((rank,pos))
  for fld in ['id','member_id','url']:
   if row[col_index[fld]] not in {'','NA','N/A','n/a','nan','NaN','NULL','null'}:observed_id[fld]+=1
 offset+=len(d)
assert offset==2260668 and seen==set(full) and len(full)==545607
strata=[tuple(x) for x in C['stratum_order']];exact=[Fraction(independent_counts[s]*100000,len(full)) for s in strata];q=[int(x) for x in exact]
for i in sorted(range(6),key=lambda i:(-(exact[i]-q[i]),i))[:100000-sum(q)]:q[i]+=1
independently_selected=set()
for s,quota in zip(strata,q):
 for rank,pos in sorted(ranks[s])[:quota]:
  independently_selected.add(pos);assert sample[pos]['selection_rank_sha256']==rank.hex()
assert independently_selected==set(sample)
partition_sets={};partition_counts={};sample_distributions=Counter()
for folder,part in [('DEVELOPMENT','development'),('RESERVED_FINAL_EVALUATION','reserved_final_evaluation')]:
 with (out/folder/'membership_target.csv').open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 positions=[int(r['source_record_ordinal']) for r in rows];assert len(positions)==len(set(positions)) and positions==sorted(positions)
 for r in rows:
  pos=int(r['source_record_ordinal']);assert r==sample[pos] and r['partition']==part
  assert int(r['origination_year']) in ([2013,2014] if part=='development' else [2015])
  sample_distributions[(int(r['origination_year']),r['loan_status_target_source'])]+=1
 with gzip.open(out/folder/'sample_raw_audit_only.csv.gz','rt',encoding='utf-8',newline='') as f:
  rd=csv.reader(f);assert next(rd)==columns;n=0;raw_seen=set()
  for pos,raw in zip(positions,rd,strict=True):
   digest=hashlib.sha256(json.dumps(raw,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();assert digest==sample[pos]['raw_record_sha256'];raw_seen.add(digest);n+=1
  assert n==len(positions) and len(raw_seen)==n
 partition_sets[part]=set(positions);partition_counts[part]=len(positions)
assert partition_sets['development'].isdisjoint(partition_sets['reserved_final_evaluation'])
assert partition_sets['development']|partition_sets['reserved_final_evaluation']==set(sample)
assert sample_distributions==Counter(dict(zip(strata,q)))
# Full retained cohort is checked record-for-record against independent source membership/hashes.
with gzip.open(out/'AUDIT_ONLY/full_eligible_cohort_raw.csv.gz','rt',encoding='utf-8',newline='') as f:
 rd=csv.reader(f);assert next(rd)==columns;n=0
 for pos,raw in zip(sorted(full),rd,strict=True):
  digest=hashlib.sha256(json.dumps(raw,ensure_ascii=False,separators=(',',':')).encode()).hexdigest();assert digest==full[pos]['raw_record_sha256'];n+=1
 assert n==len(full)
summary=json.loads((out/'construction_summary.json').read_text());assert summary['eligible_rows']==len(full)
assert all(sha(out/k)==v for k,v in summary['output_hashes'].items())
roles=json.loads((O/'frozen_roles.json').read_text());assert len(roles)==145 and len({r['Field'] for r in roles})==145
assert next(r for r in roles if r['Field']=='issue_d')['Final_Stage_4C_action']=='METADATA — NOT PREDICTOR'
assert next(r for r in roles if r['Field']=='loan_status')['Final_Stage_4C_action']=='TARGET ONLY'
assert not C['approved_predictor_fields'] and C['predictor_admission_status']=='NOT_APPROVED'
result={'status':'PASS within construction scope only; NOT training readiness or final requirements acceptance','runtime':{'python':platform.python_version(),'pandas':pd.__version__,'zlib':zlib.ZLIB_RUNTIME_VERSION},'independent_parser':'Pandas strings with NA conversion disabled; parsed datetime eligibility','independent_sampler':'Fraction-based largest remainder + full byte-digest sort; no constructor helpers imported','eligible':len(full),'sample':len(sample),'partition_counts':partition_counts,'strata':[{'year':s[0],'status':s[1],'eligible':independent_counts[s],'sample':sample_distributions[s]} for s in strata],'source_rows':offset,'data_membership':'All eligible and sampled records matched the independent source parse, including every raw field string','partition_overlap':0,'duplicate_full_raw_excess':sum(v-1 for v in digests.values()),'duplicate_sample_raw_excess':0,'identifier_nonmissing':{f:observed_id[f] for f in ['id','member_id','url']},'all_output_hashes_match':True,'frozen_role_contract_preserved':True,'year_outcome_proportion_rounding':'Every sample stratum within one row of exact quota','elapsed_seconds':round(time.perf_counter()-start,3)}
(out/'independent_verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
