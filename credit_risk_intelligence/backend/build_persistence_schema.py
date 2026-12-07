"""Derived persistence API schema; no model/contract/global/case asset modification."""
import integration_bootstrap
from integration_bootstrap import BASE
import copy,json
from service import sha
from persistence import StorageOptions
root=json.loads((BASE/'global_assets/api_schema.json').read_text(encoding='utf8'))
root['info'].update(title='M31882 optional local assessment history',version='3.0.0-academic')
schemas=root['components']['schemas'];schemas['StorageOptions']=StorageOptions.model_json_schema()
for name in ['ManualRequest','F6Request','F6HistoricalRequest']:schemas[name]['properties']['storage']={'$ref':'#/components/schemas/StorageOptions'}
status={'type':'object','additionalProperties':False,'required':['policy_id','requested','state'],'properties':{
    'policy_id':{'const':'academic-history-24h-v1'},'requested':{'type':'boolean'},'state':{'enum':['not_requested','disabled','unavailable','unconfirmed','saved']},'created_at':{'type':'string','format':'date-time'},'expires_at':{'type':'string','format':'date-time'}}}
schemas['AssessmentResult']['properties']['storage_status']=status
schemas['AssessmentResult']['properties']['saved']={'type':'boolean'}
schemas['AssessmentResult']['allOf'].append({'if':{'properties':{'saved':{'const':True}}},'then':{'required':['storage_status'],'properties':{'storage_status':{'required':['created_at','expires_at'],'properties':{'state':{'const':'saved'},'requested':{'const':True}}}}}})
error={'description':'Controlled disabled, unavailable, invalid, expired or integrity error; no successful history result.'}
root['paths']['/api/v1/assessments']['get']={'summary':'List unexpired saved assessments without inputs','parameters':[{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':50}},{'name':'offset','in':'query','schema':{'type':'integer','minimum':0,'maximum':500}}],'responses':{'200':{'description':'Bounded output-only saved summaries'},'503':error}}
root['paths']['/api/v1/storage']={'get':{'summary':'Optional PostgreSQL availability and approved retention policy','responses':{'200':{'description':'Storage status; no credentials or paths'}}}}
root['paths']['/api/v1/assessments/{assessment_id}']['get']['responses']['200']={'description':'Verified complete saved result before expiry','content':{'application/json':{'schema':{'$ref':'#/components/schemas/AssessmentResult'}}}}
root['paths']['/api/v1/assessments/{assessment_id}']['delete']={'summary':'Delete result and attributions, retain only retry suppression until original expiry','parameters':[{'name':'assessment_id','in':'path','required':True,'schema':{'type':'string','format':'uuid'}},{'name':'Delete-Confirmation','in':'header','required':True,'schema':{'type':'string','format':'uuid'}}],'responses':{'200':{'description':'Confirmed deletion'},'404':error,'422':error,'503':error}}
root['paths']['/api/v1/history/maintenance']={'post':{'summary':'Explicitly purge expired results, attributions and retry receipts','parameters':[{'name':'X-History-Action','in':'header','required':True,'schema':{'const':'purge-expired'}}],'responses':{'200':{'description':'Confirmed expired-record maintenance'},'422':error,'503':error}}}
(BASE/'persistence_assets').mkdir(exist_ok=True)
(BASE/'persistence_assets/api_schema.json').write_text(json.dumps(root,indent=2),encoding='utf8')
files=['persistence_assets/api_schema.json','assets/registry.json','case_assets/manifest.json','global_assets/manifest.json']
manifest={'milestone_id':'m31882-postgresql-m3-v1','api_version':'3.0.0-academic','storage_policy_id':'academic-history-24h-v1','retention_hours':24,'schema_version':1,
    'migration_sha256':sha(BASE.parent/'database/001_initial.sql'),'asset_hashes':{name:sha(BASE/name) for name in files},'prediction_changed':False,'manual_inputs_stored':False}
(BASE/'persistence_assets/manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
(BASE/'persistence_trust_anchor.py').write_text('MANIFEST_SHA256 = '+repr(sha(BASE/'persistence_assets/manifest.json'))+'\n',encoding='utf8')
print('Derived optional-persistence schema saved')
