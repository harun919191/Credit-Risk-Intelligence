import integration_bootstrap
from integration_bootstrap import BASE
import hashlib,json,shutil,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from app import create_app
from engines import EnginePool
from global_summary import GlobalSummaryStore
from global_trust_anchor import SUMMARY_SHA256
from f6_contract import BUNDLE,FEATURES
from test_integration import payload,headers,f4_payload

ENDPOINT='/api/v1/models/'+BUNDLE+'/global-explanation'
def client(pool=None,store=None):return TestClient(create_app(pool or EnginePool(),global_store=store),base_url='http://127.0.0.1:8000')

class GlobalTests(unittest.TestCase):
    def test_exact_precomputed_global_response_schema_units_and_public_minimisation(self):
        with client() as c:
            start=time.perf_counter();r=c.get(ENDPOINT);elapsed=time.perf_counter()-start
            self.assertEqual(r.status_code,200);self.assertEqual(hashlib.sha256(r.content).hexdigest(),SUMMARY_SHA256)
            value=r.json();self.assertEqual(value['sample']['n'],512);self.assertTrue(value['sample']['in_sample'])
            self.assertEqual(value['sample']['year'],2013);self.assertFalse(value['sample']['labels_used'])
            self.assertEqual(value['ordered_features'],FEATURES);self.assertEqual([x['feature'] for x in value['features']],FEATURES)
            self.assertEqual(value['contribution_unit'],'probability_percentage_points');self.assertEqual(value['method']['background_n'],128)
            schema=c.get('/openapi.json').json();Draft202012Validator({'$ref':'#/components/schemas/GlobalSummary','components':schema['components']}).validate(value)
            for forbidden in ['source_record_ordinal','loan_status','private_predictors','case_id','probabilities','contributions.npy']:
                self.assertNotIn(forbidden,r.text)
            self.assertAlmostEqual(value['base_value']+sum(x['mean_signed_pp'] for x in value['features'])/100,value['sample_mean_probability'],places=14)
            (BASE/'evidence/migration_2026-10-21/global-api.json').write_text(json.dumps({'status':200,'body_sha256':SUMMARY_SHA256,'precomputed_http_seconds':elapsed,'individual_analysis_records_returned':False,'schema_passed':True},indent=2))

    def test_global_does_not_call_predict_shap_worker_or_source_loader(self):
        pool=EnginePool();engine=pool.select(BUNDLE);engine.explainer=lambda *_:(_ for _ in ()).throw(AssertionError('No online SHAP'))
        real_open=Path.open
        def safe_open(path,*args,**kwargs):
            self.assertNotIn('DEVELOPMENT',str(path));self.assertNotIn('analysis/evidence',str(path).replace('\\','/'))
            return real_open(path,*args,**kwargs)
        with patch('f6_inference.predict',side_effect=AssertionError('No online prediction')),patch.object(Path,'open',safe_open),client(pool) as c:
            self.assertEqual(c.get(ENDPOINT).status_code,200);self.assertEqual(c.app.state.worker.entries,{})

    def test_missing_or_tampered_global_assets_fail_closed_and_assessments_survive(self):
        for filename in ['summary.json','manifest.json','api_schema.json']:
            with tempfile.TemporaryDirectory() as folder:
                dest=Path(folder)/'global';shutil.copytree(BASE/'global_assets',dest)
                with client(store=GlobalSummaryStore(dest)) as c:
                    self.assertEqual(c.get(ENDPOINT).status_code,200)
                    (dest/filename).write_text('tampered');r=c.get(ENDPOINT);self.assertEqual(r.status_code,503);self.assertNotIn('features',r.json())
                    self.assertEqual(c.post('/api/v1/assessments',json=payload(),headers=headers()).status_code,200)
                    self.assertEqual(c.post('/api/v1/assessments',json=f4_payload(),headers=headers()).status_code,200)
                    (dest/filename).unlink();self.assertEqual(c.get(ENDPOINT).status_code,503)

    def test_global_cannot_be_shown_for_f4_or_unknown_model(self):
        with client() as c:
            for bundle in ['lr-f4-academic-prototype-v1','unknown']:
                r=c.get('/api/v1/models/'+bundle+'/global-explanation');self.assertEqual(r.status_code,404);self.assertNotIn('features',r.json())

    def test_model_identity_failure_prevents_incompatible_global_summary(self):
        pool=EnginePool();pool.select(BUNDLE).registry['threshold']=.5
        with client(pool) as c:
            self.assertEqual(c.get(ENDPOINT).status_code,503)
            self.assertEqual(c.post('/api/v1/assessments',json=f4_payload(),headers=headers()).status_code,200)

    def test_repeated_global_reads_are_byte_identical_and_never_recompute(self):
        with client() as c:
            one=c.get(ENDPOINT);two=c.get(ENDPOINT);self.assertEqual(one.content,two.content)
            self.assertEqual(one.headers['cache-control'],'no-store');self.assertNotEqual(one.headers['x-request-id'],two.headers['x-request-id'])

if __name__=='__main__':unittest.main(verbosity=2)
