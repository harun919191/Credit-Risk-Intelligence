"""Independent chunked projection + SQLite calculations. Original records stay in RAM."""
from bootstrap import ROOT,PROJECT
import json,sqlite3,hashlib,csv,time,itertools
import pandas as pd

def main():
    begin=time.perf_counter();dev=PROJECT/'06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT'
    authority=json.loads((ROOT/'evidence/authority.json').read_text(encoding='utf8'));expected=authority['milestoneA']['content']['preservation']['development_hashes']
    for name in ['membership_target.csv','sample_raw_audit_only.csv.gz']:
        with (dev/name).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==expected[name]
    columns=['loan_amnt','annual_inc','dti','home_ownership','purpose','issue_d','loan_status']
    db=sqlite3.connect(':memory:');db.execute('CREATE TABLE source(month integer, year integer, purpose text, ownership text, amount real,income real,dti real,co integer)')
    months={name:i+1 for i,name in enumerate(['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'])}
    loaded=0
    # Separate chunked source reader, different transformations and SQL grouping from pandas production.
    for chunk in pd.read_csv(dev/'sample_raw_audit_only.csv.gz',usecols=columns,dtype=str,keep_default_na=False,na_filter=False,chunksize=4096):
        rows=[]
        for row in chunk[columns].itertuples(index=False,name=None):
            amount,income,dti,home,purpose,date,outcome=row;mon,year=date.split('-');year=int(year)
            assert year in [2013,2014] and outcome in ['Fully Paid','Charged Off']
            numbers=[None if x.strip().lower() in ['','n/a','na','nan','null','none','<na>'] else float(x) for x in [amount,income,dti]]
            rows.append((year*100+months[mon],year,purpose,home,*numbers,int(outcome=='Charged Off')))
        db.executemany('INSERT INTO source VALUES(?,?,?,?,?,?,?,?)',rows);loaded+=len(rows)
    assert loaded==48202
    sqlbands={
      'Amount':"CASE WHEN amount IS NULL THEN 0 WHEN amount<5000 THEN 1 WHEN amount<10000 THEN 2 WHEN amount<15000 THEN 3 WHEN amount<20000 THEN 4 WHEN amount<25000 THEN 5 ELSE 6 END",
      'Income':"CASE WHEN income IS NULL THEN 0 WHEN income<25000 THEN 1 WHEN income<50000 THEN 2 WHEN income<75000 THEN 3 WHEN income<100000 THEN 4 WHEN income<150000 THEN 5 ELSE 6 END",
      'DTI':"CASE WHEN dti IS NULL THEN 0 WHEN dti<10 THEN 1 WHEN dti<15 THEN 2 WHEN dti<20 THEN 3 WHEN dti<25 THEN 4 WHEN dti<30 THEN 5 ELSE 6 END"}
    queries={};cells=0
    for kind in ['Portfolio','Amount','Income','DTI']:
        expression=sqlbands.get(kind);extra=','+expression if expression else '';group='month,purpose,ownership'+extra
        query=f'SELECT month,purpose,ownership{extra},COUNT(*),COUNT(*)-SUM(co),SUM(co) FROM source GROUP BY {group} ORDER BY {group}'
        reference=db.execute(query).fetchall();actual=pd.read_csv(ROOT/'data'/('Fact'+kind+'.csv')).values.tolist()
        assert [tuple(r) for r in actual]==reference,kind+' independent SQL mismatch';cells+=len(reference);queries[kind]=query
    totals=db.execute('SELECT count(*),count(*)-sum(co),sum(co) FROM source').fetchone();assert totals==(48202,41843,6359)
    cases=[{'case_id':'all'}]
    purposes=[r[0] for r in db.execute('SELECT DISTINCT purpose FROM source ORDER BY purpose')]
    homes=['MORTGAGE','OWN','RENT']
    cases += [{'case_id':'year_'+str(y),'year':y} for y in [2013,2014]]
    cases += [{'case_id':'home_'+h,'ownership':h} for h in homes]
    cases += [{'case_id':'purpose_'+p,'purpose':p} for p in purposes]
    cases += [{'case_id':f'intersection_{y}_{p}_{h}','year':y,'purpose':p,'ownership':h} for y,p,h in itertools.product([2013,2014],purposes,homes)]
    cases += [{'case_id':'month_'+str(m),'month':m} for m, in db.execute('SELECT DISTINCT month FROM source ORDER BY month')]
    cases += [{'case_id':'empty_context','purpose':'__NO_SUCH_PURPOSE__'}]
    for c in cases:
        selected={k:c[k] for k in ['year','month','purpose','ownership'] if k in c};where=' AND '.join(k+'=?' for k in selected) or '1=1'
        n,co=db.execute('SELECT count(*),coalesce(sum(co),0) FROM source WHERE '+where,list(selected.values())).fetchone()
        c.update(loans=n,fully_paid=n-co,charged_off=co,rate=co/n if n else None)
    # Verify additive aggregation under each intersecting slice, without borrowing source SQL results.
    fact=pd.read_csv(ROOT/'data/FactPortfolio.csv')
    for c in cases:
        frame=fact
        if 'year' in c:frame=frame[frame.MonthKey//100==c['year']]
        if 'month' in c:frame=frame[frame.MonthKey==c['month']]
        if 'purpose' in c:frame=frame[frame.Purpose==c['purpose']]
        if 'ownership' in c:frame=frame[frame.Ownership==c['ownership']]
        assert tuple(int(frame[k].sum()) for k in ['LoanCount','FullyPaidCount','ChargedOffCount'])==(c['loans'],c['fully_paid'],c['charged_off'])
    run1=json.loads((ROOT/'evidence/preparation_run1.json').read_text());run2=json.loads((ROOT/'evidence/preparation_run2.json').read_text());assert run1['data_hashes']==run2['data_hashes']
    zero_dti=db.execute('SELECT count(*) FROM source WHERE dti=0').fetchone()[0];assert zero_dti==25
    missing=db.execute('SELECT sum(amount IS NULL),sum(income IS NULL),sum(dti IS NULL) FROM source').fetchone();assert missing==(0,0,0)
    reference={'totals':dict(zip(['loans','fully_paid','charged_off'],totals)),'rate':totals[2]/totals[0],'filter_cases':cases,'zero_dti':zero_dti,'missing_numeric':missing}
    (ROOT/'reference/expected.json').write_text(json.dumps(reference,indent=2),encoding='utf8')
    (ROOT/'reference/queries.sql').write_text('-- source is a projected in-memory SQLite table; never persisted loan-level data\n\n'+';\n\n'.join(queries.values())+';\n',encoding='utf8')
    result={'passed':True,'independent_engine':'SQLite in-memory SQL over separate projected chunked read','record_count':loaded,'aggregate_cells_compared':cells,'filter_cases':len(cases),'all_outcome_totals_reconciled':True,'fresh_process_data_hashes_exact':True,'zero_dti':zero_dti,'missing_numeric':list(missing),'stored_individual_records':False,'powerbi_execution_claimed':False,'seconds':time.perf_counter()-begin}
    (ROOT/'evidence/independent_sql.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result));db.close()
if __name__=='__main__':main()
