"""Output-only PostgreSQL repository and optional save orchestration."""
import db_bootstrap
from integration_bootstrap import BASE
import asyncio,copy,hashlib,hmac,json,math,os,secrets,time
from pathlib import Path
from datetime import datetime,timedelta,timezone
from typing import Literal
from uuid import UUID
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel,ConfigDict,field_validator
from service import ServiceError,canonical,sha

POLICY='academic-history-24h-v1';HOURS=24;CAPACITY=500
from config.runtime_paths import DATABASE_ROOT
DB=BASE.parent/'database';CONFIG=DATABASE_ROOT/'private/runtime.json'
class StorageOptions(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    save:Literal[True]
    data_scope:Literal['fictional_manual','approved_historical']
    @field_validator('save',mode='before')
    @classmethod
    def explicit_boolean(cls,value):
        if value is not True:raise ValueError('Explicit boolean opt-in required')
        return value

class StorageUnavailable(Exception):pass
class StorageCorrupt(Exception):pass
def utc():return datetime.now(timezone.utc)
def iso(value):return value.astimezone(timezone.utc).isoformat()
def uuid(value):
    if not isinstance(value,str) or str(UUID(value))!=value:raise ValueError('Invalid UUID')
def validate_result(result,pool,saved=None):
    allowed={'request_id','assessment_id','mode','bundle_id','contract_id','policy_id','probability','predicted_class','threshold','explanation','saved','warnings','limitations','input_context','case_id','catalogue_id','catalogue_sha256','storage_status'}
    if not isinstance(result,dict) or set(result)-allowed:raise StorageCorrupt()
    try:
        uuid(result['request_id']);uuid(result['assessment_id'])
        e=pool.select(result['bundle_id']);e.ensure_ready();r=e.registry
        for k in ['contract_id','policy_id','threshold']:
            if result[k]!=r[k]:raise ValueError('Identity')
        if type(result['saved']) is not bool or (saved is not None and result['saved']!=saved):raise ValueError('Storage flag')
        p=result['probability']
        if type(p) not in [int,float] or not math.isfinite(p) or not 0<=p<=1 or type(result['predicted_class']) is not int or result['predicted_class']!=int(p>=r['threshold']):raise ValueError('Probability/class')
        x=result['explanation']
        if set(x)!={'explainer_id','background_id','output_scale','base_value','output_value','contributions','reconstruction_tolerance','contract_id','contract_sha256'}:raise ValueError('Explanation shape')
        for k,v in {'explainer_id':r['explainer_id'],'background_id':r['background_id'],'output_scale':'final_probability','contract_id':r['contract_id'],'contract_sha256':r['contract_sha256'],'reconstruction_tolerance':1e-10,'output_value':p}.items():
            if x[k]!=v:raise ValueError('Explanation identity')
        if not math.isfinite(x['base_value']) or abs(x['base_value']-r['background_base_value'])>1e-10 or [row['feature'] for row in x['contributions']]!=r['ordered_features']:raise ValueError('Source features')
        for row in x['contributions']:
            if set(row)!={'feature','value'} or type(row['value']) not in [int,float] or not math.isfinite(row['value']):raise ValueError('Attribution')
        if abs(x['base_value']+math.fsum(row['value'] for row in x['contributions'])-p)>1e-10:raise ValueError('Reconstruction')
        if result['mode']=='historical':
            if len(r['ordered_features'])!=6:raise ValueError('F6 historical only')
            case=pool.catalogue.detail(result['case_id'])
            if any(result[k]!=case[k] for k in ['catalogue_id','catalogue_sha256']):raise ValueError('Case identity')
        elif result['mode']!='manual' or any(k in result for k in ['case_id','catalogue_id','catalogue_sha256']):raise ValueError('Mode')
        if len(r['ordered_features'])==6 and result.get('input_context')!={'currency':'USD','dti_unit':'percentage_points','decision_point':'final_pre_funding','support_policy_id':r['support_policy_id']}:raise ValueError('Context')
        if not all(isinstance(result[k],list) and result[k] and all(isinstance(s,str) and len(s)<=500 for s in result[k]) for k in ['warnings','limitations']):raise ValueError('Warnings/limits')
        if result['saved']:
            storage=result['storage_status']
            if set(storage)!={'policy_id','requested','state','created_at','expires_at'} or storage['policy_id']!=POLICY or storage['requested'] is not True or storage['state']!='saved':raise ValueError('Storage identity')
            created=datetime.fromisoformat(storage['created_at']);expiry=datetime.fromisoformat(storage['expires_at'])
            if created.tzinfo is None or expiry.tzinfo is None or not timedelta(0)<expiry-created<=timedelta(hours=24):raise ValueError('Retention')
        canonical(result)
    except ServiceError:raise
    except Exception:raise StorageCorrupt()
    return result

class DisabledRepository:
    enabled=False
    def __init__(self):self.secret=secrets.token_bytes(32)
    def digest(self,value):return hmac.new(self.secret,canonical(value),hashlib.sha256).hexdigest()
    def status(self):return {'enabled':False,'available':False,'backend':'postgresql','policy_id':POLICY,'retention_hours':HOURS,'inputs_retained':False,'capacity':CAPACITY}

class PostgresRepository:
    enabled=True
    def __init__(self,pool,database=None):
        self.pool=pool
        try:
            cfg=json.loads(CONFIG.read_text(encoding='utf8'))
            if cfg['host']!='127.0.0.1' or cfg['port']!=55432 or cfg['retention_hours']!=24 or cfg['user']!='m31882_app':raise ValueError('Local configuration')
            self.cfg=cfg;self.database=database or cfg['database']
            if self.database not in ['m31882_academic_m3','m31882_test_m3']:raise ValueError('Dedicated database')
            self.secret=bytes.fromhex(cfg['digest_secret'])
        except Exception:raise StorageUnavailable()
    def digest(self,value):return hmac.new(self.secret,canonical(value),hashlib.sha256).hexdigest()
    def connect(self):
        conn=None
        try:
            from persistence_identity import verified_manifest
            verified_manifest()
            conn=psycopg.connect(host='127.0.0.1',port=55432,dbname=self.database,user='m31882_app',password=self.cfg['password'],
                connect_timeout=2,row_factory=dict_row,options='-c statement_timeout=700 -c lock_timeout=250 -c timezone=UTC -c idle_in_transaction_session_timeout=2000')
            meta=conn.execute('SELECT version,migration_sha256,cluster_identity,retention_hours FROM m31882.schema_meta').fetchone()
            if meta!={'version':1,'migration_sha256':sha(DB/'001_initial.sql'),'cluster_identity':UUID(self.cfg['cluster_identity']),'retention_hours':24}:
                conn.close();raise StorageUnavailable()
            return conn
        except Exception:
            if conn is not None:conn.close()
            raise StorageUnavailable()
    def status(self):
        ready=False
        try:
            with self.connect():ready=True
        except StorageUnavailable:pass
        return {'enabled':True,'available':ready,'backend':'postgresql','policy_id':POLICY,'retention_hours':HOURS,'inputs_retained':False,'capacity':CAPACITY}
    def _read(self,conn,assessment_id):
        row=conn.execute('SELECT * FROM m31882.assessments WHERE assessment_id=%s AND expires_at>clock_timestamp()',(assessment_id,)).fetchone()
        if not row:return None
        value=row['result_json'];validate_result(value,self.pool,True)
        attrs=conn.execute('SELECT feature_key,contribution FROM m31882.attributions WHERE assessment_id=%s ORDER BY ordinal',(assessment_id,)).fetchall()
        if sha_result(value)!=row['result_sha256'] or attrs!=[{'feature_key':c['feature'],'contribution':c['value']} for c in value['explanation']['contributions']]:raise StorageCorrupt()
        if value['assessment_id']!=str(row['assessment_id']) or value['request_id']!=str(row['request_id']) or value['storage_status']['created_at']!=iso(row['created_at']) or value['storage_status']['expires_at']!=iso(row['expires_at']):raise StorageCorrupt()
        for key in ['mode','bundle_id','contract_id','probability','threshold','predicted_class']:
            if value[key]!=row[key]:raise StorageCorrupt()
        if value['explanation']['base_value']!=row['base_value'] or value['explanation']['contract_sha256']!=row['contract_sha256']:raise StorageCorrupt()
        for key in ['case_id','catalogue_id','catalogue_sha256']:
            stored=str(row[key]) if row[key] is not None else None
            if value.get(key)!=stored:raise StorageCorrupt()
        return copy.deepcopy(value)
    def _lookup(self,conn,key,digest):
        receipt=conn.execute('SELECT * FROM m31882.retry_receipts WHERE retry_key=%s',(key,)).fetchone()
        if receipt is None:return None
        if not hmac.compare_digest(receipt['request_digest'],digest):raise ServiceError(409,'IDEMPOTENCY_CONFLICT','This retry key belongs to different request content or storage consent.')
        if receipt['state']=='deleted' or receipt['expires_at']<=utc():raise ServiceError(409,'RETRY_RETIRED','This saved result was deleted or expired. Use a fresh key for a new assessment.')
        result=self._read(conn,receipt['assessment_id'])
        if result is None:raise StorageCorrupt()
        return result
    def lookup(self,key,digest):
        try:
            with self.connect() as conn:return self._lookup(conn,key,digest)
        except (ServiceError,StorageCorrupt,StorageUnavailable):raise
        except Exception:raise StorageUnavailable()
    def save(self,key,digest,result):
        validate_result(result,self.pool,False)
        try:
            with self.connect() as conn:
                conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(key,))
                prior=self._lookup(conn,key,digest)
                if prior:return prior
                conn.execute('SELECT pg_advisory_xact_lock(31882,3)')
                count=conn.execute('SELECT count(*) AS n FROM m31882.retry_receipts WHERE expires_at>clock_timestamp()').fetchone()['n']
                if count>=CAPACITY:raise ServiceError(503,'STORAGE_CAPACITY','The local 500-receipt capacity is reached; no result was saved. Run expired-record maintenance later.')
                created=conn.execute('SELECT clock_timestamp() AS now').fetchone()['now'];expires=created+timedelta(hours=24)
                saved=copy.deepcopy(result);saved['saved']=True;saved['warnings']=['Saved locally for up to 24 hours. Manual predictor values are not retained.']
                saved['storage_status']={'policy_id':POLICY,'requested':True,'state':'saved','created_at':iso(created),'expires_at':iso(expires)}
                validate_result(saved,self.pool,True)
                x=saved['explanation']
                conn.execute('INSERT INTO m31882.assessments VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                    (saved['assessment_id'],saved['request_id'],saved['mode'],saved['bundle_id'],saved['contract_id'],x['contract_sha256'],saved.get('case_id'),saved.get('catalogue_id'),saved.get('catalogue_sha256'),
                     saved['probability'],saved['threshold'],saved['predicted_class'],x['base_value'],Jsonb(saved),sha_result(saved),created,expires))
                for i,c in enumerate(x['contributions']):conn.execute('INSERT INTO m31882.attributions VALUES(%s,%s,%s,%s)',(saved['assessment_id'],c['feature'],i,c['value']))
                conn.execute('INSERT INTO m31882.retry_receipts VALUES(%s,%s,%s,%s,%s,%s)',(key,digest,saved['assessment_id'],'active',created,expires))
            # A new transaction/connection verifies committed data before saved=true is emitted.
            verified=self.get(saved['assessment_id'])
            if verified!=saved:raise StorageCorrupt()
            return verified
        except (ServiceError,StorageCorrupt,StorageUnavailable):raise
        except Exception:raise StorageUnavailable()
    def get(self,assessment_id):
        try:
            with self.connect() as conn:return self._read(conn,assessment_id)
        except (StorageCorrupt,StorageUnavailable,ServiceError):raise
        except Exception:raise StorageUnavailable()
    def list(self,limit=20,offset=0):
        try:
            with self.connect() as conn:
                total=conn.execute('SELECT count(*) AS n FROM m31882.assessments WHERE expires_at>clock_timestamp()').fetchone()['n']
                ids=conn.execute('SELECT assessment_id FROM m31882.assessments WHERE expires_at>clock_timestamp() ORDER BY created_at DESC,assessment_id LIMIT %s OFFSET %s',(limit,offset)).fetchall()
                items=[]
                for row in ids:
                    value=self._read(conn,row['assessment_id'])
                    if value:items.append({k:value[k] for k in ['assessment_id','mode','bundle_id','contract_id','probability','predicted_class','threshold','saved','storage_status']}|({'case_id':value['case_id']} if 'case_id' in value else {}))
                return {'items':items,'total':total,'limit':limit,'offset':offset,'policy_id':POLICY,'inputs_retained':False}
        except (StorageCorrupt,StorageUnavailable,ServiceError):raise
        except Exception:raise StorageUnavailable()
    def delete(self,assessment_id):
        try:
            with self.connect() as conn:
                # Serialize deletes without granting the runtime role UPDATE on immutable results.
                conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,1))',(assessment_id,))
                exists=conn.execute('SELECT assessment_id FROM m31882.assessments WHERE assessment_id=%s AND expires_at>clock_timestamp()',(assessment_id,)).fetchone()
                if not exists:return False
                conn.execute("UPDATE m31882.retry_receipts SET state='deleted',assessment_id=NULL WHERE assessment_id=%s",(assessment_id,))
                conn.execute('DELETE FROM m31882.assessments WHERE assessment_id=%s',(assessment_id,))
            with self.connect() as check:
                if check.execute('SELECT 1 FROM m31882.assessments WHERE assessment_id=%s',(assessment_id,)).fetchone():raise StorageUnavailable()
            return True
        except StorageUnavailable:raise
        except Exception:raise StorageUnavailable()
    def purge_expired(self):
        try:
            with self.connect() as conn:
                receipts=conn.execute('DELETE FROM m31882.retry_receipts WHERE expires_at<=clock_timestamp() RETURNING retry_key').fetchall()
                rows=conn.execute('DELETE FROM m31882.assessments WHERE expires_at<=clock_timestamp() RETURNING assessment_id').fetchall()
            return {'deleted_assessments':len(rows),'deleted_receipts':len(receipts),'policy_id':POLICY,'completed':True}
        except Exception:raise StorageUnavailable()

def sha_result(value):return hashlib.sha256(canonical(value)).hexdigest()
def repository(pool):
    if os.environ.get('FYP_STORAGE_ENABLED')!='1':return DisabledRepository()
    try:return PostgresRepository(pool,os.environ.get('FYP_STORAGE_DATABASE') or None)
    except StorageUnavailable:
        # Configuration unavailable stays explicitly enabled/unavailable, never silently switches to file storage.
        obj=DisabledRepository();obj.enabled=True;obj.status=lambda:{'enabled':True,'available':False,'backend':'postgresql','policy_id':POLICY,'retention_hours':24,'inputs_retained':False,'capacity':CAPACITY}
        obj.lookup=lambda *_:(_ for _ in ()).throw(StorageUnavailable());obj.save=obj.lookup
        return obj

class AssessmentCoordinator:
    def __init__(self,pool,worker,repo):self.pool=pool;self.worker=worker;self.repo=repo;self.identities={};self.retired=set()
    async def assess(self,request,request_id,key,options):
        self.pool.check_identity(request)
        identity={'request':request.model_dump(),'storage':options.model_dump() if options else None};digest=self.repo.digest(identity);now=time.monotonic()
        self.identities={k:v for k,v in self.identities.items() if now-v[1]<300}
        if key in self.identities and self.identities[key][0]!=digest:raise ServiceError(409,'IDEMPOTENCY_CONFLICT','This retry key was used for different content or storage consent.')
        self.identities[key]=(digest,now)
        if len(self.identities)>500:self.identities.pop(next(iter(self.identities)))
        requested=options is not None;uncertain=False;storage_start=time.monotonic();prior=None
        if self.repo.enabled:
            try:prior=await asyncio.wait_for(asyncio.to_thread(self.repo.lookup,key,digest),timeout=1.0)
            except ServiceError:raise
            except (StorageUnavailable,StorageCorrupt,asyncio.TimeoutError):uncertain=True
        if prior:
            if prior['assessment_id'] in self.retired:raise ServiceError(409,'RETRY_RETIRED','This result was deleted; use a new submission key.')
            return prior
        result=copy.deepcopy(await self.worker.execute(request,request_id,key))
        validate_result(result,self.pool,False)
        if result['assessment_id'] in self.retired:raise ServiceError(409,'RETRY_RETIRED','This result was deleted; use a new submission key.')
        state='not_requested'
        if requested:
            if not self.repo.enabled:state='disabled'
            elif uncertain:state='unconfirmed'
            else:
                try:
                    answer=await asyncio.wait_for(asyncio.to_thread(self.repo.save,key,digest,result),timeout=1.5)
                    self.pool.check_identity(request);return answer
                except ServiceError as exc:
                    if exc.status==409:raise
                    state='unavailable'
                except (StorageUnavailable,StorageCorrupt,asyncio.TimeoutError):state='unconfirmed'
        result['saved']=False;result['storage_status']={'policy_id':POLICY,'requested':requested,'state':state}
        if state=='not_requested':message='Not saved: optional storage was not requested. Manual predictor values are not retained.'
        elif state=='disabled':message='Not saved: PostgreSQL storage is disabled. The probability and explanation remain valid.'
        elif state=='unavailable':message='Not saved: storage capacity or availability prevented confirmation. No history success is claimed.'
        else:message='Storage is unconfirmed; saved=false. A prior or late commit may exist. Retry this same submission/key after recovery to check; do not assume nothing was stored.'
        result['warnings']=[message];return result
