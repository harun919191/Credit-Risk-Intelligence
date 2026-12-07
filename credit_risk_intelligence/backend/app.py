"""Versioned F6/F4 HTTP boundary with optional output-only local persistence."""
import integration_bootstrap
from integration_bootstrap import BASE
import asyncio,concurrent.futures,copy,json,threading,time
from contextlib import asynccontextmanager
from contextlib import suppress
from uuid import UUID,uuid4
from fastapi import FastAPI,Request,Query
from fastapi.responses import JSONResponse,Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from contract import ManualRequest
from case_contract import F6HistoricalRequest
from case_catalogue import CaseCatalogue
from service import ServiceError,canonical
from engines import EnginePool
from f6_contract import F6Request,BUNDLE as F6_BUNDLE
from worker import AssessmentWorker
from global_summary import GlobalSummaryStore
from persistence import StorageOptions,AssessmentCoordinator,repository as make_repository,StorageUnavailable,StorageCorrupt
import hashlib

BODY_LIMIT=16384
ORIGINS=['http://127.0.0.1:5173','http://localhost:5173']

def error_response(error,request_id):
    return JSONResponse(status_code=error.status,content={'request_id':request_id,'code':error.code,'message':error.message,
        'field_errors':error.field_errors,'retryable':error.retryable},headers={'X-Request-ID':request_id,'Cache-Control':'no-store'})


def json_object(pairs):
    value={}
    for key,item in pairs:
        if key in value:raise ValueError('Duplicate key')
        value[key]=item
    return value

def create_app(engine=None,timeout_seconds=5.0,global_store=None,storage_repository=None,retention_interval=60.0):
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine=engine if engine is not None else EnginePool()
        app.state.worker=AssessmentWorker(app.state.engine,timeout_seconds)
        app.state.global_summary=global_store if global_store is not None else GlobalSummaryStore()
        app.state.repository=storage_repository if storage_repository is not None else make_repository(app.state.engine)
        app.state.coordinator=AssessmentCoordinator(app.state.engine,app.state.worker,app.state.repository)
        async def cleanup():
            while True:
                await asyncio.sleep(retention_interval)
                try:await asyncio.wait_for(asyncio.to_thread(app.state.repository.purge_expired),2.0)
                except Exception:pass
        cleanup_task=None
        if app.state.repository.enabled:
            try:await asyncio.wait_for(asyncio.to_thread(app.state.repository.purge_expired),2.0)
            except Exception:pass  # Storage readiness is reported separately; inference remains available.
            cleanup_task=asyncio.create_task(cleanup())
        try:yield
        finally:
            if cleanup_task is not None:
                cleanup_task.cancel()
                with suppress(asyncio.CancelledError):await cleanup_task
            app.state.worker.close()
    app=FastAPI(title='M31882 provisional academic F6 assessment with protected F4 fallback',version='3.0.0-academic',lifespan=lifespan)
    app.add_middleware(CORSMiddleware,allow_origins=ORIGINS,allow_methods=['GET','POST','DELETE'],allow_headers=['Content-Type','Idempotency-Key','X-History-Action','Delete-Confirmation'],expose_headers=['X-Request-ID'])

    @app.middleware('http')
    async def boundary(request,call_next):
        request.state.request_id=str(uuid4())
        host=request.headers.get('host','').split(':',1)[0].lower()
        if host not in ['127.0.0.1','localhost']:
            return error_response(ServiceError(400,'HOST_NOT_ALLOWED','Only the local prototype host is allowed.'),request.state.request_id)
        origin=request.headers.get('origin')
        same_origin='http://'+request.headers.get('host','').lower()
        if origin and origin not in ORIGINS and origin!=same_origin:
            return error_response(ServiceError(403,'ORIGIN_NOT_ALLOWED','This origin is not permitted by the local prototype.'),request.state.request_id)
        try:
            response=await call_next(request)
        except Exception:
            return error_response(ServiceError(500,'PROCESSING_FAILED','The request could not be processed safely.'),request.state.request_id)
        if 'X-Request-ID' not in response.headers:response.headers['X-Request-ID']=request.state.request_id
        response.headers['Cache-Control']='no-store'
        return response

    @app.exception_handler(ServiceError)
    async def service_error(request,exc):return error_response(exc,request.state.request_id)
    @app.exception_handler(RequestValidationError)
    async def request_error(request,exc):return error_response(ServiceError(422,'VALIDATION_ERROR','Request fields are invalid.'),request.state.request_id)
    @app.exception_handler(HTTPException)
    async def http_error(request,exc):return error_response(ServiceError(exc.status_code,'HTTP_ERROR','The requested operation is unavailable.'),request.state.request_id)

    @app.get('/api/v1/health/live')
    async def live():return {'live':True}

    @app.get('/api/v1/health/ready')
    async def ready(request:Request):
        try:request.app.state.engine.ensure_ready();return {'ready':True,'gates':[]}
        except ServiceError:return JSONResponse(status_code=503,content={'ready':False,'gates':['PROVISIONAL_ASSETS_UNAVAILABLE']})

    @app.get('/api/v1/models')
    async def models(request:Request):
        result=[]
        for key,e in request.app.state.engine.engines.items():
            if e.registry is None:continue
            try:e.ensure_ready();ready=True
            except ServiceError:ready=False
            reg=e.registry
            result.append({'bundle_id':reg['bundle_id'],'contract_id':reg['contract_id'],'feature_set':'F6' if key==F6_BUNDLE else 'F4','algorithm':'LogisticRegression',
                'serving_approved':ready,'qualification':'Explicit provisional localhost academic serving only; no production or banking-validity approval.',
                'policy_id':reg['policy_id'],'threshold':reg['threshold'],'explainer_id':reg['explainer_id']})
        return result

    @app.get('/api/v1/contracts/{contract_id}')
    async def contract(contract_id:str,request:Request):
        for e in request.app.state.engine.engines.values():
            if e.registry is not None and e.registry['contract_id']==contract_id:
                e.ensure_ready()
                return {'contract_id':contract_id,'approval_status':'approved','schema':e.contract,
                    'limitations':['Provisional academic scope only; historical USD, source/licence/snapshot and DTI limitations remain.'],
                    'schema_sha256':e.registry['contract_sha256'],'predictor_keys':e.registry['ordered_features']}
        raise ServiceError(503,'CONTRACT_UNAVAILABLE','The requested model/contract is unavailable or unregistered.')

    @app.get('/api/v1/cases')
    async def cases(request:Request):
        return request.app.state.engine.catalogue.discover()

    @app.get('/api/v1/cases/{case_id}')
    async def case_detail(case_id:str,request:Request):
        try: valid=str(UUID(case_id))==case_id
        except ValueError: valid=False
        if not valid: raise ServiceError(404,'CASE_UNAVAILABLE','This demonstration case is not available.')
        return request.app.state.engine.catalogue.detail(case_id)

    @app.get('/api/v1/models/{bundle_id}/global-explanation')
    async def global_explanation(bundle_id:str,request:Request):
        return Response(content=canonical(request.app.state.global_summary.get(bundle_id,request.app.state.engine)),media_type='application/json')

    async def storage_call(request,operation,*args):
        repo=request.app.state.repository
        if not repo.enabled:raise ServiceError(503,'STORAGE_DISABLED','Optional PostgreSQL storage is disabled. No history operation was performed.')
        try:return await asyncio.wait_for(asyncio.to_thread(getattr(repo,operation),*args),timeout=2.)
        except ServiceError:raise
        except StorageCorrupt:raise ServiceError(503,'HISTORY_INTEGRITY_FAILED','The saved result could not be verified; no history result is shown.')
        except Exception:raise ServiceError(503,'STORAGE_UNAVAILABLE','Local PostgreSQL storage is unavailable or unconfirmed. No history success is claimed.',True)

    @app.get('/api/v1/storage')
    async def storage_status(request:Request):
        try:return await asyncio.wait_for(asyncio.to_thread(request.app.state.repository.status),timeout=2.)
        except Exception:return {'enabled':request.app.state.repository.enabled,'available':False,'backend':'postgresql','policy_id':'academic-history-24h-v1','retention_hours':24,'inputs_retained':False,'capacity':500}

    @app.get('/api/v1/assessments')
    async def history_list(request:Request,limit:int=Query(20,ge=1,le=50),offset:int=Query(0,ge=0,le=500)):
        return await storage_call(request,'list',limit,offset)

    def valid_assessment_id(value):
        try:valid=str(UUID(value))==value
        except ValueError:valid=False
        if not valid:raise ServiceError(404,'ASSESSMENT_NOT_SAVED','No saved assessment is available for this identifier.')

    @app.get('/api/v1/assessments/{assessment_id}')
    async def history(assessment_id:str,request:Request):
        valid_assessment_id(assessment_id);value=await storage_call(request,'get',assessment_id)
        if value is None:raise ServiceError(404,'ASSESSMENT_NOT_SAVED','The result is missing, deleted or expired; no saved assessment is available.')
        return JSONResponse(content=value,headers={'X-Request-ID':value['request_id']})

    @app.delete('/api/v1/assessments/{assessment_id}')
    async def delete_history(assessment_id:str,request:Request):
        valid_assessment_id(assessment_id)
        if request.headers.get('delete-confirmation')!=assessment_id:raise ServiceError(422,'DELETE_CONFIRMATION_REQUIRED','Confirm the exact assessment identifier before deleting.')
        deleted=await storage_call(request,'delete',assessment_id)
        if not deleted:raise ServiceError(404,'ASSESSMENT_NOT_SAVED','The result is missing, deleted or expired.')
        request.app.state.coordinator.retired.add(assessment_id)
        return {'assessment_id':assessment_id,'deleted':True,'retry_suppressed_until_original_expiry':True}

    @app.post('/api/v1/history/maintenance')
    async def maintain_history(request:Request):
        if request.headers.get('x-history-action')!='purge-expired':raise ServiceError(422,'MAINTENANCE_CONFIRMATION_REQUIRED','Explicit expired-record maintenance confirmation is required.')
        return await storage_call(request,'purge_expired')

    @app.post('/api/v1/assessments')
    async def assess(request:Request):
        e=request.app.state.engine;e.ensure_ready()
        if request.headers.get('content-type','').split(';')[0].strip().lower()!='application/json':raise ServiceError(415,'MEDIA_TYPE','Use application/json.')
        try:
            raw_key=request.headers.get('idempotency-key');key=str(UUID(raw_key))
        except (TypeError,ValueError,AttributeError):raise ServiceError(422,'IDEMPOTENCY_KEY_REQUIRED','Idempotency-Key must be a UUID.')
        async def read_body():
            chunks=[];size=0
            async for chunk in request.stream():
                size+=len(chunk)
                if size>BODY_LIMIT:raise ServiceError(413,'BODY_TOO_LARGE','The request exceeds the local prototype body limit.')
                chunks.append(chunk)
            return b''.join(chunks)
        try:body=await asyncio.wait_for(read_body(),timeout=5.)
        except asyncio.TimeoutError:raise ServiceError(504,'REQUEST_TIMEOUT','Request body deadline exceeded.',True)
        try:payload=json.loads(body,object_pairs_hook=json_object,parse_constant=lambda value:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))
        except (ValueError,UnicodeDecodeError,RecursionError):raise ServiceError(400,'INVALID_JSON','Malformed, duplicate-key or nonfinite JSON is not accepted.')
        try:
            storage_options=StorageOptions.model_validate(payload.pop('storage')) if isinstance(payload,dict) and 'storage' in payload else None
            if isinstance(payload,dict) and payload.get('mode')=='historical':
                validated=F6HistoricalRequest.model_validate(payload)
            else: validated=F6Request.model_validate(payload) if isinstance(payload,dict) and payload.get('bundle_id')==F6_BUNDLE else ManualRequest.model_validate(payload)
        except ValidationError as exc:
            fields=[]
            for err in exc.errors(include_input=False,include_context=False,include_url=False):
                loc=[str(x) for x in err['loc'] if x in ['mode','bundle_id','contract_id','predictors','annual_inc','emp_length','home_ownership','purpose','loan_amnt','dti','currency','dti_unit','policy_id','explainer_id','background_id','case_id','catalogue_id','catalogue_sha256','storage','save','data_scope']]
                fields.append({'path':'.'.join(loc) or 'request','message':'Missing, unsupported or invalid field representation.'})
            raise ServiceError(422,'VALIDATION_ERROR','Request fields do not satisfy the selected strict input contract.',field_errors=fields)
        if storage_options and storage_options.data_scope!=('fictional_manual' if validated.mode=='manual' else 'approved_historical'):
            raise ServiceError(422,'STORAGE_SCOPE_MISMATCH','Saving requires the matching fictional manual or approved historical data-scope attestation.')
        result=await request.app.state.coordinator.assess(validated,request.state.request_id,key,storage_options)
        return JSONResponse(content=result,headers={'X-Request-ID':result['request_id']})

    def openapi():
        from persistence_identity import verified_manifest
        verified_manifest()
        # Derived specification includes opt-in persistence without changing inference contracts.
        if app.openapi_schema is None:
            CaseCatalogue().verified()
            GlobalSummaryStore().verified()
            app.openapi_schema=json.loads((BASE/'persistence_assets/api_schema.json').read_text(encoding='utf8'))
            app.openapi_schema['servers']=[{'url':'/'}]  # Same local origin, including an operator-selected port.
        return app.openapi_schema
    app.openapi=openapi
    return app

app=create_app()

if __name__=='__main__':
    import argparse,uvicorn
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8000);args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error('Use an unprivileged local port between 1024 and 65535')
    uvicorn.run(app,host='127.0.0.1',port=args.port,workers=1,access_log=False,log_level='warning')
