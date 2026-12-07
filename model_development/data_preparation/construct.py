"""Approved row construction only. Original strings retained; no feature processing."""
from pathlib import Path
import csv,json,hashlib,heapq,gzip,io,sys,time,platform
from contextlib import ExitStack
from collections import Counter
O=Path(__file__).resolve().parent;C=json.loads((O/'config.json').read_text());source=Path(C['source_path']);out=Path(sys.argv[1]);start=time.perf_counter()
assert not out.exists(),'Never overwrite an existing run.'
out.mkdir();(out/'AUDIT_ONLY').mkdir();(out/'DEVELOPMENT').mkdir();(out/'RESERVED_FINAL_EVALUATION').mkdir()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8388608),b''):h.update(b)
 return h.hexdigest()
assert sha(source)==C['source_sha256']
def fingerprint(row):return hashlib.sha256(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()
def rank(pos):return hashlib.sha256(f"M31882|seed={C['sampling_seed']}|sha256={C['source_sha256']}|record={pos}".encode('ascii')).hexdigest()
strata=[tuple(x) for x in C['stratum_order']];counts=Counter();entries=[];dup=Counter();status_before_individual=Counter();excluded=Counter();ids=Counter();header=[]
def gziptext(stack,path):
 b=stack.enter_context(path.open('xb'));g=stack.enter_context(gzip.GzipFile(filename='',mode='wb',fileobj=b,mtime=0,compresslevel=6));return stack.enter_context(io.TextIOWrapper(g,encoding='utf-8',newline=''))
with ExitStack() as stack:
 f=stack.enter_context(source.open(encoding='utf-8-sig',newline=''));reader=csv.reader(f);header=next(reader);idx={f:i for i,f in enumerate(header)};assert len(header)==145
 raw=csv.writer(gziptext(stack,out/'AUDIT_ONLY/full_eligible_cohort_raw.csv.gz'),lineterminator='\n');raw.writerow(header)
 mfile=stack.enter_context((out/'AUDIT_ONLY/full_eligible_membership.csv').open('x',encoding='utf-8',newline=''));mw=csv.writer(mfile,lineterminator='\n');mw.writerow(['source_record_ordinal','raw_record_sha256','origination_year','loan_status_target_source','target','partition'])
 for pos,row in enumerate(reader,1):
  assert len(row)==145,(pos,'malformed record')
  issue=row[idx['issue_d']]
  if issue[-4:] not in {'2013','2014','2015'}:excluded['outside_years']+=1;continue
  if row[idx['term']].strip()!=C['term_after_whitespace_trim']:excluded['other_term']+=1;continue
  status=row[idx['loan_status']]
  if status not in C['target_status_map']:excluded['nonterminal_exact_status']+=1;continue
  status_before_individual[status]+=1
  if row[idx['application_type']]!='Individual':excluded['non_individual_resolved']+=1;continue
  year=int(issue[-4:]);partition='development' if year<2015 else 'reserved_final_evaluation';digest=fingerprint(row)
  counts[(year,status)]+=1;dup[digest]+=1
  for name in ['id','member_id','url']:
   if row[idx[name]] not in {'','NA','N/A','n/a','nan','NaN','NULL','null'}:ids[name]+=1
  entries.append((pos,year,status,digest));raw.writerow(row);mw.writerow([pos,digest,year,status,C['target_status_map'][status],partition])
source_rows=pos;N=len(entries);assert source_rows==2260668 and N==545607
numerators=[counts[s]*C['sample_size'] for s in strata];quotas=[n//N for n in numerators];remainders=[n%N for n in numerators]
for i in sorted(range(6),key=lambda i:(-remainders[i],i))[:C['sample_size']-sum(quotas)]:quotas[i]+=1
q=dict(zip(strata,quotas));heaps={s:[] for s in strata}
for pos,year,status,digest in entries:
 h=heaps[(year,status)];item=(-int(rank(pos),16),-pos)
 if len(h)<q[(year,status)]:heapq.heappush(h,item)
 elif item>h[0]:heapq.heapreplace(h,item)
selected={-item[1] for h in heaps.values() for item in h};assert len(selected)==100000
with ExitStack() as stack:
 f=stack.enter_context(source.open(encoding='utf-8-sig',newline=''));reader=csv.reader(f);assert next(reader)==header
 writers={}
 for part,folder in [('development','DEVELOPMENT'),('reserved_final_evaluation','RESERVED_FINAL_EVALUATION')]:
  raw=csv.writer(gziptext(stack,out/folder/'sample_raw_audit_only.csv.gz'),lineterminator='\n');raw.writerow(header)
  mf=stack.enter_context((out/folder/'membership_target.csv').open('x',encoding='utf-8',newline=''));mw=csv.writer(mf,lineterminator='\n');mw.writerow(['source_record_ordinal','raw_record_sha256','origination_year','loan_status_target_source','target','partition','selection_rank_sha256'])
  writers[part]=(raw,mw)
 sm=stack.enter_context((out/'sample_membership_100000.csv').open('x',encoding='utf-8',newline=''));sw=csv.writer(sm,lineterminator='\n');sw.writerow(['source_record_ordinal','raw_record_sha256','origination_year','loan_status_target_source','target','partition','selection_rank_sha256'])
 for pos,row in enumerate(reader,1):
  if pos not in selected:continue
  y=int(row[idx['issue_d']][-4:]);s=row[idx['loan_status']];part='development' if y<2015 else 'reserved_final_evaluation';values=[pos,fingerprint(row),y,s,C['target_status_map'][s],part,rank(pos)]
  writers[part][0].writerow(row);writers[part][1].writerow(values);sw.writerow(values)
summary={'date':'2026-10-14','runtime':{'python':platform.python_version()},'source_sha256':C['source_sha256'],'source_rows':source_rows,'eligible_rows':N,'sample_rows':len(selected),'strata':[{'year':s[0],'status':s[1],'population':counts[s],'sample':q[s],'quota_numerator':counts[s]*100000,'quota_denominator':N,'remainder':counts[s]*100000%N} for s in strata],'restriction_waterfall':{'2013_2015_36m_all':sum(status_before_individual.values())+excluded['nonterminal_exact_status'],'exact_resolved_before_individual':sum(status_before_individual.values()),'nonterminal_excluded':excluded['nonterminal_exact_status'],'non_individual_resolved_excluded':excluded['non_individual_resolved'],'final_eligible':N},'exact_raw_duplicate_groups':sum(v>1 for v in dup.values()),'exact_raw_duplicate_excess':sum(v-1 for v in dup.values()),'identifier_nonmissing':{f:ids[f] for f in ['id','member_id','url']},'partition_policy':C['holdout_policy'],'training_ready':False,'elapsed_seconds':round(time.perf_counter()-start,3),'output_hashes':{str(p.relative_to(out)):sha(p) for p in out.rglob('*') if p.is_file()}}
(out/'construction_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps({k:summary[k] for k in ['eligible_rows','sample_rows','strata','restriction_waterfall','elapsed_seconds']},indent=2))
