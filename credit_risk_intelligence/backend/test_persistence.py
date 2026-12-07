import db_bootstrap
from integration_bootstrap import BASE
import copy,json,sys,time,unittest
from uuid import uuid4,UUID
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator
from app import create_app
from engines import EnginePool
from persistence import PostgresRepository,DisabledRepository,StorageUnavailable,sha_result,iso,utc,POLICY
from test_integration import payload,f4_payload
from test_cases import historical
sys.path.insert(0,str(BASE.parent/'database'));import cluster

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.pool=EnginePool();self.repo=PostgresRepository(self.pool,'m31882_test_m3');self.keys=[];self.ids=set()
    def client(self,pool=None,repo=None):return TestClient(create_app(pool or self.pool,storage_repository=repo or self.repo),base_url='http://127.0.0.1:8000')
    def key(self):
        key=str(uuid4());self.keys.append(key);return {'Idempotency-Key':key}
    def post(self,c,p=None,key=None):
        p=copy.deepcopy(p or payload());p['storage']={'save':True,'data_scope':'fictional_manual' if p['mode']=='manual' else 'approved_historical'}
        r=c.post('/api/v1/assessments',json=p,headers=key or self.key())
        if 'assessment_id' in r.json():self.ids.add(r.json()['assessment_id'])
        return r,p
    def tearDown(self):
        # Only UUIDs created by this test in the dedicated test DB; no application history reset.
        with cluster.connect('m31882_test_m3') as conn:
            if self.keys:conn.execute('DELETE FROM m31882.retry_receipts WHERE retry_key=ANY(%s)',([UUID(x) for x in self.keys],))
            if self.ids:conn.execute('DELETE FROM m31882.assessments WHERE assessment_id=ANY(%s)',([UUID(x) for x in self.ids],))
    def test_real_save_commit_readback_output_minimisation_and_schema(self):
        with self.client() as c:
            r,p=self.post(c);self.assertEqual(r.status_code,200,r.text);value=r.json();self.assertTrue(value['saved'])
            self.assertEqual(value['probability'],0.1883090242721512);self.assertEqual(value['storage_status']['state'],'saved')
            schema=c.get('/openapi.json').json();Draft202012Validator({'$ref':'#/components/schemas/AssessmentResult','components':schema['components']}).validate(value)
            self.assertEqual(c.get('/api/v1/assessments/'+value['assessment_id']).json(),value)
            listing=c.get('/api/v1/assessments').json();self.assertTrue(any(x['assessment_id']==value['assessment_id'] for x in listing['items']))
            with cluster.connect('m31882_test_m3') as conn:
                row=conn.execute('SELECT result_json,expires_at-created_at FROM m31882.assessments WHERE assessment_id=%s',(value['assessment_id'],)).fetchone()
                self.assertEqual(row[1],timedelta(hours=24));self.assertNotIn('predictors',row[0])
                self.assertEqual(conn.execute('SELECT count(*) FROM m31882.attributions WHERE assessment_id=%s',(value['assessment_id'],)).fetchone()[0],6)
            (BASE/'evidence/migration_2026-10-21/persistence-live.json').write_text(json.dumps({'postgresql_real':True,'saved_only_after_commit_and_readback':True,'retention_hours':24,'manual_predictors_retained':False,'same_probability':True,'schema_passed':True},indent=2))
    def test_default_no_optin_and_disabled_save_never_insert(self):
        with self.client() as c:
            key=self.key();r=c.post('/api/v1/assessments',json=payload(),headers=key);self.assertEqual(r.status_code,200);self.assertFalse(r.json()['saved']);self.assertEqual(r.json()['storage_status']['state'],'not_requested')
            with cluster.connect('m31882_test_m3') as conn:self.assertIsNone(conn.execute('SELECT 1 FROM m31882.retry_receipts WHERE retry_key=%s',(key['Idempotency-Key'],)).fetchone())
        with self.client(repo=DisabledRepository()) as c:
            r,_=self.post(c);self.assertFalse(r.json()['saved']);self.assertEqual(r.json()['storage_status']['state'],'disabled')
            self.assertEqual(c.get('/api/v1/assessments').status_code,503)
    def test_historical_and_f4_saved_results_keep_exact_explanation_and_version_identity(self):
        with self.client() as c:
            listing=c.get('/api/v1/cases').json();case=self.pool.catalogue.detail(listing['cases'][0]['case_id'])
            for p,features in [(historical(case),6),(f4_payload(),4)]:
                r,_=self.post(c,p);self.assertEqual(r.status_code,200,r.text);self.assertTrue(r.json()['saved']);self.assertEqual(len(r.json()['explanation']['contributions']),features)
                read=c.get('/api/v1/assessments/'+r.json()['assessment_id']);self.assertEqual(read.json(),r.json())
    def test_retry_restart_content_and_consent_conflicts(self):
        key=self.key()
        with self.client() as c:
            one,p=self.post(c,key=key);self.assertTrue(one.json()['saved']);two=c.post('/api/v1/assessments',json=p,headers=key);self.assertEqual(one.json(),two.json())
            changed=copy.deepcopy(p);changed['predictors']['annual_inc']=60000;self.assertEqual(c.post('/api/v1/assessments',json=changed,headers=key).status_code,409)
            changed=copy.deepcopy(p);del changed['storage'];self.assertEqual(c.post('/api/v1/assessments',json=changed,headers=key).status_code,409)
        pool=EnginePool();repo=PostgresRepository(pool,'m31882_test_m3')
        with self.client(pool,repo) as c:self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).json(),one.json())
    def test_delete_cascade_confirmation_and_retry_suppression_across_api_restart(self):
        key=self.key()
        with self.client() as c:
            r,p=self.post(c,key=key);aid=r.json()['assessment_id']
            self.assertEqual(c.delete('/api/v1/assessments/'+aid).status_code,422)
            self.assertEqual(c.delete('/api/v1/assessments/'+aid,headers={'Delete-Confirmation':aid}).status_code,200)
            self.assertEqual(c.get('/api/v1/assessments/'+aid).status_code,404)
            self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).status_code,409)
            with cluster.connect('m31882_test_m3') as conn:self.assertEqual(conn.execute('SELECT count(*) FROM m31882.attributions WHERE assessment_id=%s',(aid,)).fetchone()[0],0)
        pool=EnginePool()
        with self.client(pool,PostgresRepository(pool,'m31882_test_m3')) as c:self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).status_code,409)
    def test_expiry_hidden_before_physical_maintenance_and_explicit_purge(self):
        with self.client() as c:
            r,_=self.post(c);v=r.json();aid=v['assessment_id'];created=utc()-timedelta(hours=25);expiry=created+timedelta(hours=24)
            v['storage_status'].update(created_at=iso(created),expires_at=iso(expiry))
            with cluster.connect('m31882_test_m3') as conn:
                from psycopg.types.json import Jsonb
                conn.execute('UPDATE m31882.assessments SET created_at=%s,expires_at=%s,result_json=%s,result_sha256=%s WHERE assessment_id=%s',(created,expiry,Jsonb(v),sha_result(v),aid))
                conn.execute('UPDATE m31882.retry_receipts SET created_at=%s,expires_at=%s WHERE assessment_id=%s',(created,expiry,aid))
            self.assertEqual(c.get('/api/v1/assessments/'+aid).status_code,404);self.assertFalse(any(x['assessment_id']==aid for x in c.get('/api/v1/assessments').json()['items']))
            self.assertEqual(c.post('/api/v1/history/maintenance').status_code,422)
            m=c.post('/api/v1/history/maintenance',headers={'X-History-Action':'purge-expired'});self.assertEqual(m.status_code,200);self.assertGreaterEqual(m.json()['deleted_assessments'],1)
            with cluster.connect('m31882_test_m3') as conn:self.assertIsNone(conn.execute('SELECT 1 FROM m31882.assessments WHERE assessment_id=%s',(aid,)).fetchone())
    def test_real_database_restart_and_outage_preserve_safe_inference(self):
        key=self.key()
        with self.client() as c:
            saved,p=self.post(c,key=key);aid=saved.json()['assessment_id'];t=time.perf_counter()
            cluster.stop()
            try:
                r,_=self.post(c);self.assertEqual(r.status_code,200);self.assertFalse(r.json()['saved']);self.assertEqual(r.json()['storage_status']['state'],'unconfirmed')
                self.assertEqual(c.get('/api/v1/assessments').status_code,503)
            finally:cluster.start()
            self.assertEqual(c.get('/api/v1/assessments/'+aid).json(),saved.json())
            self.assertEqual(c.post('/api/v1/assessments',json=p,headers=key).json(),saved.json())
            (BASE/'evidence/migration_2026-10-21/database-restart.json').write_text(json.dumps({'real_postgres_stop_start':True,'outage_inference_completed_saved_false':True,'history_unavailable_during_outage':True,'prior_saved_result_preserved':True,'same_key_retry_exact':True,'stop_outage_start_verify_seconds':time.perf_counter()-t},indent=2))
    def test_atomic_rollback_and_commit_confirmation_failure(self):
        original=self.repo._read
        def broken_read(conn,aid):raise StorageUnavailable()
        with self.client() as c:
            key=self.key()
            with patch.object(self.repo,'get',side_effect=StorageUnavailable()):r,p=self.post(c,key=key)
            self.assertEqual(r.status_code,200);self.assertFalse(r.json()['saved']);self.assertEqual(r.json()['storage_status']['state'],'unconfirmed')
            resolved=c.post('/api/v1/assessments',json=p,headers=key);self.assertTrue(resolved.json()['saved']);self.ids.add(resolved.json()['assessment_id'])
            # Invalid/incomplete explanation cannot enter a repository transaction.
            bad=copy.deepcopy(resolved.json());bad['saved']=False;bad['explanation']['contributions'].pop()
            with self.assertRaises(Exception):self.repo.save(str(uuid4()),'a'*64,bad)
    def test_storage_scope_and_extra_fields_are_strict(self):
        with self.client() as c:
            for storage in [None,{'save':1,'data_scope':'fictional_manual'},{'save':'true','data_scope':'fictional_manual'},{'save':True,'data_scope':'customer'}, {'save':True,'data_scope':'approved_historical'}, {'save':True,'data_scope':'fictional_manual','predictors':{}}, {'save':False,'data_scope':'fictional_manual'}]:
                p=payload();p['storage']=storage;self.assertEqual(c.post('/api/v1/assessments',json=p,headers=self.key()).status_code,422)
            self.assertEqual(c.get('/api/v1/assessments?limit=51').status_code,422)
            self.assertEqual(c.get('/api/v1/assessments?offset=-1').status_code,422)
    def test_runtime_role_cannot_modify_release_metadata_or_other_databases(self):
        with self.repo.connect() as c:
            role=c.execute('SELECT rolsuper,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user').fetchone();self.assertEqual(list(role.values()),[False,False,False])
        with self.assertRaises(Exception):
            with self.repo.connect() as c:c.execute("UPDATE m31882.bundles SET threshold=.5")
        with self.assertRaises(Exception):
            with self.repo.connect() as c:c.execute('CREATE DATABASE unrelated')
    def test_corrupt_history_is_never_returned(self):
        with self.client() as c:
            r,_=self.post(c);aid=r.json()['assessment_id']
            with cluster.connect('m31882_test_m3') as conn:conn.execute('UPDATE m31882.assessments SET result_sha256=%s WHERE assessment_id=%s',('0'*64,aid))
            response=c.get('/api/v1/assessments/'+aid);self.assertEqual(response.status_code,503);self.assertNotIn('probability',response.json())

    def test_database_deferred_completeness_failure_rolls_back_entire_transaction(self):
        with self.client() as c:
            response,_=self.post(c);value=response.json();aid=value['assessment_id']
            # Exercise the actual deferred PostgreSQL constraint, bypassing Python validation.
            with self.assertRaises(Exception):
                with self.repo.connect() as conn:
                    conn.execute("DELETE FROM m31882.attributions WHERE assessment_id=%s AND feature_key='dti'",(aid,))
            self.assertEqual(self.repo.get(aid),value)
            with self.repo.connect() as conn:self.assertEqual(conn.execute('SELECT count(*) AS n FROM m31882.attributions WHERE assessment_id=%s',(aid,)).fetchone()['n'],6)

    def test_concurrent_identical_retry_transactions_commit_one_complete_result(self):
        with self.client() as c:
            base=c.post('/api/v1/assessments',json=payload(),headers=self.key()).json()
        key=self.key()['Idempotency-Key'];digest=self.repo.digest({'synthetic_concurrency':key})
        candidates=[]
        for _ in range(2):
            value=copy.deepcopy(base);value['assessment_id']=str(uuid4());self.ids.add(value['assessment_id']);candidates.append(value)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures=[executor.submit(self.repo.save,key,digest,value) for value in candidates]
            values=[f.result() for f in futures]
        self.assertEqual(values[0],values[1]);self.assertTrue(values[0]['saved'])
        with self.repo.connect() as conn:self.assertEqual(conn.execute('SELECT count(*) AS n FROM m31882.retry_receipts WHERE retry_key=%s',(key,)).fetchone()['n'],1)

    def test_failed_explanation_cannot_insert_and_database_identity_fails_closed(self):
        from service import ServiceError
        with self.client() as c:
            key=self.key()
            with patch.object(self.pool,'assess',side_effect=ServiceError(503,'EXPLANATION_UNAVAILABLE','Explanation unavailable.')):
                response,_=self.post(c,key=key)
            self.assertEqual(response.status_code,503);self.assertNotIn('probability',response.json())
            with self.repo.connect() as conn:self.assertIsNone(conn.execute('SELECT 1 FROM m31882.retry_receipts WHERE retry_key=%s',(key['Idempotency-Key'],)).fetchone())
        old=self.repo.cfg['cluster_identity'];self.repo.cfg['cluster_identity']=str(uuid4())
        try:
            with self.assertRaises(StorageUnavailable):self.repo.connect()
        finally:self.repo.cfg['cluster_identity']=old
        with self.assertRaises(StorageUnavailable):PostgresRepository(self.pool,'postgres')

    def test_changed_persistence_contract_fails_even_after_openapi_cache_is_warm(self):
        import persistence_identity
        actual=persistence_identity.sha
        with self.client() as c:
            self.assertEqual(c.get('/openapi.json').status_code,200)
            with patch.object(persistence_identity,'sha',side_effect=lambda path:'0'*64 if path.name=='api_schema.json' and path.parent.name=='persistence_assets' else actual(path)):
                response=c.get('/openapi.json');self.assertEqual(response.status_code,503)
                with self.assertRaises(StorageUnavailable):self.repo.connect()

    def test_in_process_retention_cleanup_physically_removes_expired_result(self):
        from psycopg.types.json import Jsonb
        with TestClient(create_app(self.pool,storage_repository=self.repo,retention_interval=.05),base_url='http://127.0.0.1:8000') as c:
            response,_=self.post(c);v=response.json();aid=v['assessment_id'];created=utc()-timedelta(hours=25);expiry=created+timedelta(hours=24)
            v['storage_status'].update(created_at=iso(created),expires_at=iso(expiry))
            with cluster.connect('m31882_test_m3') as conn:
                conn.execute('UPDATE m31882.assessments SET created_at=%s,expires_at=%s,result_json=%s,result_sha256=%s WHERE assessment_id=%s',(created,expiry,Jsonb(v),sha_result(v),aid))
                conn.execute('UPDATE m31882.retry_receipts SET created_at=%s,expires_at=%s WHERE assessment_id=%s',(created,expiry,aid))
            for _ in range(30):
                with cluster.connect('m31882_test_m3') as conn:exists=conn.execute('SELECT 1 FROM m31882.assessments WHERE assessment_id=%s',(aid,)).fetchone()
                if not exists:break
                time.sleep(.05)
            self.assertIsNone(exists);self.assertEqual(c.get('/api/v1/assessments/'+aid).status_code,404)

    def test_history_case_reference_column_mismatch_is_never_returned(self):
        with self.client() as c:
            cases=self.pool.catalogue.discover()['cases'];case=self.pool.catalogue.detail(cases[0]['case_id'])
            response,_=self.post(c,historical(case));aid=response.json()['assessment_id']
            with cluster.connect('m31882_test_m3') as conn:conn.execute('UPDATE m31882.assessments SET case_id=%s WHERE assessment_id=%s',(cases[1]['case_id'],aid))
            self.assertEqual(c.get('/api/v1/assessments/'+aid).status_code,503)

if __name__=='__main__':unittest.main(verbosity=2)
