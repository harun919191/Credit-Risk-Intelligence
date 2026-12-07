import integration_bootstrap
from integration_bootstrap import BASE
import copy,hashlib,json,shutil,tempfile,time,unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from app import create_app
from engines import EnginePool
from case_catalogue import CaseCatalogue
from f6_service import F6Engine
from f6_contract import BUNDLE,CONTRACT,POLICY,EXPLAINER,BACKGROUND
from select_cases import validate_membership,projected,MEMBER,RAW,MEMBER_COLS,RAW_COLS
from service import canonical

def headers():return {'Idempotency-Key':str(uuid4())}
def historical(case):
    return {'mode':'historical','bundle_id':BUNDLE,'contract_id':CONTRACT,'policy_id':POLICY,'explainer_id':EXPLAINER,'background_id':BACKGROUND,
            'currency':'USD','dti_unit':'percentage_points','catalogue_id':case['catalogue_id'],'catalogue_sha256':case['catalogue_sha256'],'case_id':case['case_id']}
def manual(case):
    p=historical(case)
    for k in ['case_id','catalogue_id','catalogue_sha256']:del p[k]
    p.update(mode='manual',predictors=case['predictors']);return p
def client(pool=None,timeout=5):return TestClient(create_app(pool or EnginePool(),timeout),base_url='http://127.0.0.1:8000')

class HistoricalTests(unittest.TestCase):
    def test_all_thirteen_cases_replay_identically_through_shared_pipeline(self):
        evidence=[]
        with client() as c:
            catalogue=c.get('/api/v1/cases');self.assertEqual(catalogue.status_code,200)
            summaries=catalogue.json()['cases'];self.assertEqual(len(summaries),13)
            schema=c.get('/openapi.json').json();components={'components':schema['components']}
            Draft202012Validator({'$ref':'#/components/schemas/CaseCatalogue',**components}).validate(catalogue.json())
            for item in summaries:
                detail=c.get('/api/v1/cases/'+item['case_id']).json()
                Draft202012Validator({'$ref':'#/components/schemas/CaseDetail',**components}).validate(detail)
                p=historical(detail);key=headers();t=time.perf_counter()
                h=c.post('/api/v1/assessments',json=p,headers=key);elapsed=time.perf_counter()-t
                self.assertEqual(h.status_code,200,h.text);a=h.json()
                historical_timing=copy.deepcopy(c.app.state.worker.last_timing)
                m=c.post('/api/v1/assessments',json=manual(detail),headers=headers());self.assertEqual(m.status_code,200);b=m.json()
                for k in ['probability','predicted_class','threshold','explanation','input_context','bundle_id','contract_id','policy_id','saved']:
                    self.assertEqual(a[k],b[k],(item['case_id'],k))
                self.assertEqual(a['mode'],'historical');self.assertEqual(a['case_id'],item['case_id'])
                self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).json(),a)
                Draft202012Validator({'$ref':'#/components/schemas/AssessmentRequest',**components}).validate(p)
                Draft202012Validator({'$ref':'#/components/schemas/AssessmentResult',**components}).validate(a)
                error=abs(a['explanation']['base_value']+sum(v['value'] for v in a['explanation']['contributions'])-a['probability'])
                self.assertLessEqual(error,1e-10)
                evidence.append({'case_id':item['case_id'],'probability_difference':0.0,'attribution_max_difference':0.0,'reconstruction_error':error,'historical_http_seconds':elapsed,'shared_worker_timing_seconds':historical_timing,'same_key_replay_identical':True})
        (BASE/'evidence/migration_2026-10-21/equivalence.json').write_text(json.dumps({'cases':evidence,'count':13,'exact_equal':True,'max_reconstruction_error':max(x['reconstruction_error'] for x in evidence)},indent=2))

    def test_public_surfaces_never_expose_labels_ordinals_or_source_ids(self):
        with client() as c:
            data=c.get('/api/v1/cases').json();self.assertEqual(set(data),{'catalogue_id','catalogue_sha256','bundle_id','contract_id','cases'})
            for item in data['cases']:
                self.assertEqual(set(item),{'case_id','display_name','purpose'})
                d=c.get('/api/v1/cases/'+item['case_id']).json()
                text=json.dumps(d)
                for forbidden in ['source_record_ordinal','loan_status','issue_d','target','member_id','Fully Paid']:
                    self.assertNotIn(forbidden,text)
                self.assertEqual(set(d['predictors']),set(['annual_inc','emp_length','home_ownership','purpose','loan_amnt','dti']))

    def test_no_runtime_source_reads(self):
        pool=EnginePool();real_open=Path.open
        def guarded(path,*a,**kw):
            self.assertNotIn('DEVELOPMENT',str(path));return real_open(path,*a,**kw)
        with patch.object(Path,'open',guarded),client(pool) as c:
            item=c.get('/api/v1/cases').json()['cases'][0]
            d=c.get('/api/v1/cases/'+item['case_id']).json()
            self.assertEqual(c.post('/api/v1/assessments',json=historical(d),headers=headers()).status_code,200)

    def test_unavailable_case_bad_uuid_forbidden_payload_and_version_conflicts(self):
        with client() as c:
            item=c.get('/api/v1/cases').json()['cases'][0];d=c.get('/api/v1/cases/'+item['case_id']).json();p=historical(d)
            for id in ['not-a-uuid',str(uuid4())]:self.assertEqual(c.get('/api/v1/cases/'+id).status_code,404)
            q=copy.deepcopy(p);q['case_id']=str(uuid4());self.assertEqual(c.post('/api/v1/assessments',json=q,headers=headers()).status_code,404)
            for field,value in [('predictors',d['predictors']),('loan_status','Fully Paid'),('source_record_ordinal',1),('threshold',0.5),('path','loan.csv')]:
                q={**p,field:value};r=c.post('/api/v1/assessments',json=q,headers=headers());self.assertEqual(r.status_code,422);self.assertNotIn('probability',r.json())
            for field in ['catalogue_id','catalogue_sha256','contract_id','policy_id','explainer_id','background_id','bundle_id']:
                q={**p,field:'wrong'};self.assertEqual(c.post('/api/v1/assessments',json=q,headers=headers()).status_code,409)
            q={**p,'bundle_id':'lr-f4-academic-prototype-v1','contract_id':'f4-academic-prototype-v1'}
            self.assertEqual(c.post('/api/v1/assessments',json=q,headers=headers()).status_code,409)
            q=manual(d);q['case_id']=d['case_id'];self.assertEqual(c.post('/api/v1/assessments',json=q,headers=headers()).status_code,422)
            q={**p,'dti_unit':'fraction'};self.assertEqual(c.post('/api/v1/assessments',json=q,headers=headers()).status_code,422)
            key=headers();self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).status_code,200)
            p['case_id']=c.get('/api/v1/cases').json()['cases'][1]['case_id'];self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).status_code,409)

    def test_catalogue_tamper_missing_and_cache_cannot_bypass_integrity(self):
        for filename in ['catalogue.json','manifest.json','api_schema.json']:
            with tempfile.TemporaryDirectory() as folder:
                dest=Path(folder)/'cases';shutil.copytree(BASE/'case_assets',dest)
                pool=EnginePool(catalogue=CaseCatalogue(dest))
                with client(pool) as c:
                    d=pool.catalogue.detail(pool.catalogue.discover()['cases'][0]['case_id']);p=historical(d);key=headers()
                    self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).status_code,200)
                    (dest/filename).write_text('tampered')
                    self.assertEqual(c.get('/api/v1/cases').status_code,503)
                    r=c.post('/api/v1/assessments',json=p,headers=key);self.assertEqual(r.status_code,503);self.assertNotIn('probability',r.json())
                    self.assertEqual(c.post('/api/v1/assessments',json=manual(d),headers=headers()).status_code,200)
                    (dest/filename).unlink();self.assertEqual(c.get('/api/v1/cases').status_code,503)

    def test_unsupported_or_extra_case_fields_fail_even_with_test_resigned_manifest(self):
        for field,value in [('dti',39.99),('home_ownership','OTHER'),('loan_status','Fully Paid')]:
            with tempfile.TemporaryDirectory() as folder:
                dest=Path(folder)/'cases';shutil.copytree(BASE/'case_assets',dest)
                cat=json.loads((dest/'catalogue.json').read_text());cat['cases'][0]['predictors'][field]=value
                (dest/'catalogue.json').write_bytes(canonical(cat));manifest=json.loads((dest/'manifest.json').read_text())
                digest=hashlib.sha256((dest/'catalogue.json').read_bytes()).hexdigest();manifest['asset_hashes']['catalogue.json']=digest;manifest['catalogue_sha256']=digest
                (dest/'manifest.json').write_bytes(canonical(manifest));anchor=hashlib.sha256((dest/'manifest.json').read_bytes()).hexdigest()
                with client(EnginePool(catalogue=CaseCatalogue(dest,anchor))) as c:self.assertEqual(c.get('/api/v1/cases').status_code,503)

    def test_explanation_failure_reconstruction_timeout_cannot_return_historical_success(self):
        for fault in ['missing','nan','reconstruction','timeout']:
            engine=F6Engine();original=engine.explainer
            def broken(*args):
                if fault=='timeout':time.sleep(.1);return original(*args)
                values,phi,detail=original(*args)
                if fault=='nan':phi[0,0]=np.nan
                if fault=='reconstruction':phi[0,0]+=.01
                return values,phi,detail
            engine.explainer=None if fault=='missing' else broken
            pool=EnginePool(f6=engine)
            with client(pool,.02 if fault=='timeout' else 5) as c:
                d=pool.catalogue.detail(pool.catalogue.discover()['cases'][0]['case_id'])
                r=c.post('/api/v1/assessments',json=historical(d),headers=headers())
                self.assertIn(r.status_code,[500,503,504]);self.assertNotIn('probability',r.json())

    def test_source_projection_and_membership_guards_before_selection(self):
        for path,cols in [(RAW,RAW_COLS+['loan_status']),(MEMBER,MEMBER_COLS+['target']),(RAW.parent/'2015.csv',RAW_COLS)]:
            with patch('pandas.read_csv',side_effect=AssertionError('Must fail before opening')):
                with self.assertRaises(ValueError):projected(path,cols)
        n=48202;years=[2013]*18406+[2014]*29796
        member=pd.DataFrame({'source_record_ordinal':range(1,n+1),'origination_year':years,'partition':['development']*n})
        raw=pd.DataFrame({'issue_d':['Jan-2013']*18406+['Jan-2014']*29796})
        validate_membership(member,raw)
        for field,value in [('partition','reserved'),('origination_year',2015),('source_record_ordinal',0)]:
            bad=member.copy();bad.loc[0,field]=value
            with self.assertRaises(ValueError):validate_membership(bad,raw)
        bad=raw.copy();bad.loc[0,'issue_d']='Jan-2014'
        with self.assertRaises(ValueError):validate_membership(member,bad)

if __name__=='__main__':unittest.main(verbosity=2)
