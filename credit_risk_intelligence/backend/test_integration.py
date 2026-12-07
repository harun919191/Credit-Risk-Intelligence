import integration_bootstrap
from integration_bootstrap import BASE
import copy
import json
import shutil
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
import numpy as np
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from app import create_app
from engines import EnginePool, F4_BUNDLE
from f6_service import F6Engine
from f6_contract import BUNDLE, CONTRACT, POLICY, EXPLAINER, BACKGROUND, RANGES, F6Request, THRESHOLD

def payload():
    return {'mode': 'manual', 'bundle_id': BUNDLE, 'contract_id': CONTRACT, 'policy_id': POLICY, 'explainer_id': EXPLAINER,
        'background_id': BACKGROUND, 'currency': 'USD', 'dti_unit': 'percentage_points',
        'predictors': {'annual_inc': 50000, 'emp_length': None, 'home_ownership': 'RENT', 'purpose': 'debt_consolidation', 'loan_amnt': 12000, 'dti': 18.5}}
def f4_payload():
    return {'mode': 'manual', 'bundle_id': F4_BUNDLE, 'contract_id': 'f4-academic-prototype-v1', 'predictors': {k: v for k, v in payload()['predictors'].items() if k not in ['loan_amnt', 'dti']}}
def headers(): return {'Idempotency-Key': str(uuid4())}
def client(f6=None, timeout=5): return TestClient(create_app(EnginePool(f6=f6), timeout), base_url='http://127.0.0.1:8000')

class IntegrationTests(unittest.TestCase):
    def test_valid_f6_exact_single_probability_and_six_shap_schema(self):
        engine = F6Engine()
        with client(engine) as c:
            r = c.post('/api/v1/assessments', json=payload(), headers=headers()); self.assertEqual(r.status_code, 200)
            a = r.json(); self.assertEqual(a['probability'], 0.1883090242721512)
            self.assertEqual(a['threshold'], THRESHOLD); self.assertEqual(a['predicted_class'], 1)
            self.assertEqual([x['feature'] for x in a['explanation']['contributions']], list(payload()['predictors']))
            self.assertEqual(len(a['explanation']['contributions']), 6)
            self.assertLessEqual(abs(a['explanation']['base_value'] + sum(x['value'] for x in a['explanation']['contributions']) - a['probability']), 1e-10)
            self.assertEqual(r.headers['X-Request-ID'], a['request_id']); self.assertFalse(a['saved'])
            schema = c.get('/openapi.json').json(); resolved = {'$ref': '#/components/schemas/AssessmentResult', **{'components': schema['components']}}
            Draft202012Validator(resolved).validate(a)
            Draft202012Validator({'$ref': '#/components/schemas/AssessmentRequest', 'components': schema['components']}).validate(payload())
            self.assertNotIn('discriminator', schema['components']['schemas']['AssessmentRequest'])

    def test_f4_unchanged_probability_explanation_and_versions(self):
        with client() as c:
            a = c.post('/api/v1/assessments', json=f4_payload(), headers=headers()).json()
            self.assertEqual(a['probability'], 0.1866475536520829); self.assertEqual(a['threshold'], 0.1689259366005255)
            self.assertEqual(len(a['explanation']['contributions']), 4); self.assertNotIn('input_context', a)
            self.assertEqual(a['bundle_id'], F4_BUNDLE)

    def test_units_invalid_currencies_and_fractional_unit_rejected(self):
        with client() as c:
            for key, values in [('currency', ['EUR', 'GBP', 'usd', None, 1]), ('dti_unit', ['fraction', 'percent', '', None])]:
                for value in values:
                    p = payload(); p[key] = value
                    r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertEqual(r.status_code, 422); self.assertNotIn('probability', r.json())
            for key in ['currency', 'dti_unit']:
                p = payload(); del p[key]; self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 422)

    def test_small_percent_is_not_automatically_rescaled_and_zero_dti_valid(self):
        with client() as c:
            results = []
            for value in [0, .185, 18.5]:
                p = payload(); p['predictors']['dti'] = value
                r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertEqual(r.status_code, 200); results.append(r.json()['probability'])
            self.assertEqual(len(set(results)), 3)
            self.assertNotEqual(results[1], results[2])

    def test_support_boundaries_inclusive_no_lending_rejection(self):
        with client() as c:
            for field, (lo, hi) in RANGES.items():
                for value in [lo, hi]:
                    p = payload(); p['predictors'][field] = value
                    self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 200)
                for value in [lo - .01, hi + .01]:
                    p = payload(); p['predictors'][field] = value
                    r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertEqual(r.status_code, 422)
                    if value >= 0 and (value > 0 or field == 'dti'):
                        self.assertEqual(r.json()['code'], 'UNSUPPORTED_INPUT'); self.assertIn('not a lending rejection', r.json()['message'])
                    self.assertNotIn('probability', r.json())

    def test_historical_2014_dti_max_is_unsupported_not_silently_clipped(self):
        with client() as c:
            p = payload(); p['predictors']['dti'] = 39.99
            r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertEqual(r.json()['code'], 'UNSUPPORTED_INPUT')

    def test_numeric_types_nonfinite_and_strings_rejected(self):
        with client() as c:
            for field in ['annual_inc', 'loan_amnt', 'dti']:
                for value in ['50000', True, None, '18.5%', '50,000', 'NaN']:
                    p = payload(); p['predictors'][field] = value
                    self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 422)
            raw = json.dumps(payload()).replace('18.5', 'Infinity')
            self.assertEqual(c.post('/api/v1/assessments', content=raw, headers={**headers(), 'Content-Type': 'application/json'}).status_code, 400)

    def test_amount_fractional_inside_support_no_multiple_25_invention(self):
        with client() as c:
            p = payload(); p['predictors']['loan_amnt'] = 12000.5
            self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 200)

    def test_null_unknown_mapping_and_supported_categories(self):
        request = F6Request.model_validate(payload()); self.assertEqual(request.predictors.historical_frame().emp_length.iloc[0], '__MISSING__')
        with client() as c:
            for field, value in [('emp_length', 'unknown'), ('emp_length', '__MISSING__'), ('emp_length', 'n/a'), ('home_ownership', 'OTHER'), ('purpose', 'unlisted')]:
                p = payload(); p['predictors'][field] = value
                self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 422)

    def test_missing_extra_and_excluded_fields_rejected(self):
        with client() as c:
            for key in payload()['predictors']:
                p = payload(); del p['predictors'][key]
                self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 422)
            for key in ['loan_status', 'issue_d', 'currency', 'threshold', 'debt_balance']:
                p = payload(); p['predictors'][key] = 'PRIVATE_VALUE'
                r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertEqual(r.status_code, 422); self.assertNotIn('PRIVATE_VALUE', r.text)
            p = payload(); p['threshold'] = .99
            self.assertEqual(c.post('/api/v1/assessments', json=p, headers=headers()).status_code, 422)

    def test_model_contract_policy_explainer_background_mismatch(self):
        with client() as c:
            for key in ['bundle_id', 'contract_id', 'policy_id', 'explainer_id', 'background_id']:
                p = payload(); p[key] = 'different'
                r = c.post('/api/v1/assessments', json=p, headers=headers()); self.assertIn(r.status_code, [409, 422]); self.assertNotIn('probability', r.json())

    def test_malformed_duplicate_oversize_media_and_retry_key(self):
        with client() as c:
            for value in ['{', '{"mode":"manual","mode":"historical"}', '{"dti":NaN}']:
                self.assertEqual(c.post('/api/v1/assessments', content=value, headers={**headers(), 'Content-Type': 'application/json'}).status_code, 400)
            self.assertEqual(c.post('/api/v1/assessments', json=payload()).status_code, 422)
            self.assertEqual(c.post('/api/v1/assessments', content='x', headers=headers()).status_code, 415)
            self.assertEqual(c.post('/api/v1/assessments', content='x'*20000, headers={**headers(), 'Content-Type': 'application/json'}).status_code, 413)

    def test_missing_f6_assets_preserves_f4_fallback(self):
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            engine = F6Engine(tmp)
            with client(engine) as c:
                self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=headers()).status_code, 503)
                self.assertEqual(c.post('/api/v1/assessments', json=f4_payload(), headers=headers()).status_code, 200)

    def test_tampered_model_registry_contract_background_fail_before_loading(self):
        for name in ['pipeline.joblib', 'registry.json', 'contract.json', 'background_f6.csv']:
            with tempfile.TemporaryDirectory(dir=BASE) as tmp:
                shutil.copytree(BASE/'assets', tmp, dirs_exist_ok=True); (Path(tmp)/name).write_bytes(b'corrupt')
                with patch('f6_service.joblib.load') as load:
                    engine = F6Engine(tmp); self.assertFalse(engine.available); load.assert_not_called()

    def test_asset_changed_after_load_and_memory_policy_mismatch_fail_closed(self):
        engine = F6Engine(); engine.registry['threshold'] = .99
        with client(engine) as c:
            self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=headers()).status_code, 503)
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            shutil.copytree(BASE/'assets', tmp, dirs_exist_ok=True); engine = F6Engine(tmp); self.assertTrue(engine.available)
            (Path(tmp)/'background_f6.csv').write_text('changed')
            with client(engine) as c: self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=headers()).status_code, 503)

    def test_missing_incomplete_nonfinite_wrong_output_explanations_fail_closed(self):
        for explain in [None, lambda *a: (np.zeros((1,64)), np.zeros((1,5)), np.zeros(1)),
                        lambda *a: (np.zeros((1,64)), np.full((1,6), np.nan), np.zeros(1)),
                        lambda *a: (np.zeros((1,64)), np.ones((1,6)), np.zeros(1))]:
            engine = F6Engine(); engine.explainer = explain
            with client(engine) as c:
                r = c.post('/api/v1/assessments', json=payload(), headers=headers()); self.assertIn(r.status_code, [500,503]); self.assertNotIn('probability',r.json())

    def test_running_retry_and_cross_model_worker_busy(self):
        engine = F6Engine(); entered = threading.Event(); release = threading.Event(); original = engine.assess
        def held(*a): entered.set(); release.wait(2); return original(*a)
        engine.assess = held
        with client(engine) as c, ThreadPoolExecutor(max_workers=1) as pool:
            h = headers(); future = pool.submit(c.post, '/api/v1/assessments', json=payload(), headers=h)
            self.assertTrue(entered.wait(1))
            try:
                r = c.post('/api/v1/assessments', json=payload(), headers=h); self.assertEqual(r.status_code,409); self.assertTrue(r.json()['retryable'])
                self.assertEqual(c.post('/api/v1/assessments', json=f4_payload(), headers=headers()).status_code,429)
            finally: release.set()
            self.assertEqual(future.result(2).status_code,200)

    def test_timeout_busy_and_no_late_recovery(self):
        engine = F6Engine(); release = threading.Event(); original = engine.assess
        def held(*a): release.wait(2); return original(*a)
        engine.assess = held
        with client(engine, timeout=.01) as c:
            h = headers(); self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=h).status_code,504)
            self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=headers()).status_code,429)
            release.set()
            until = time.monotonic()+2
            while c.app.state.worker.busy and time.monotonic()<until: time.sleep(.01)
            self.assertEqual(c.post('/api/v1/assessments', json=payload(), headers=h).status_code,409)
            self.assertNotIn('result',next(iter(c.app.state.worker.entries.values())))

    def test_idempotent_retry_and_changed_content_or_model_conflict(self):
        with client() as c:
            h=headers(); first=c.post('/api/v1/assessments',json=payload(),headers=h); second=c.post('/api/v1/assessments',json=payload(),headers=h)
            self.assertEqual(first.status_code,200); self.assertEqual(first.json(),second.json())
            p=payload();p['predictors']['dti']=0
            self.assertEqual(c.post('/api/v1/assessments',json=p,headers=h).status_code,409)
            self.assertEqual(c.post('/api/v1/assessments',json=f4_payload(),headers=h).status_code,409)

    def test_no_fit_no_source_loader_no_background_or_vocabulary_mutation(self):
        engine=F6Engine(); bg=engine.background.to_csv(index=False); names=engine.pipeline.named_steps['preprocess'].get_feature_names_out().tolist()
        with patch.object(engine.pipeline,'fit',side_effect=AssertionError('No fitting')), patch('pandas.read_csv',side_effect=AssertionError('No source loader')):
            with client(engine) as c: self.assertEqual(c.post('/api/v1/assessments',json=payload(),headers=headers()).status_code,200)
        self.assertEqual(engine.background.to_csv(index=False),bg);self.assertEqual(engine.pipeline.named_steps['preprocess'].get_feature_names_out().tolist(),names)

    def test_cors_host_origin_and_unavailable_optional_features(self):
        with client() as c:
            r=c.options('/api/v1/assessments',headers={'Origin':'http://127.0.0.1:5173','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type,idempotency-key'})
            self.assertEqual(r.status_code,200);self.assertEqual(r.headers['access-control-allow-origin'],'http://127.0.0.1:5173')
            self.assertEqual(c.post('/api/v1/assessments',json=payload(),headers={**headers(),'Origin':'https://not-allowed.example'}).status_code,403)
            self.assertEqual(c.get('/api/v1/health/live',headers={'Host':'public.example'}).status_code,400)
            self.assertEqual(len(c.get('/api/v1/cases').json()['cases']),13)
            self.assertEqual(c.get('/api/v1/assessments/none').status_code,404)
            self.assertEqual(c.get('/api/v1/models/none/global-explanation').status_code,404)

if __name__=='__main__': unittest.main(verbosity=2)
