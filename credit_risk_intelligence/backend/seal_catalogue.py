"""Offline packaging; seals the new catalogue and derived API schema only."""
import integration_bootstrap
from integration_bootstrap import BASE
import hashlib,json
from case_contract import CATALOGUE,F6HistoricalRequest
from f6_contract import BUNDLE,CONTRACT

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assets=BASE/'case_assets'
schema=json.loads((BASE/'assets/api_schema.json').read_text())
components=schema['components']['schemas']
components['F6HistoricalRequest']=F6HistoricalRequest.model_json_schema()
# Replace the old, unimplemented F4 historical envelope; keep both manual envelopes unchanged.
components['AssessmentRequest']={'oneOf':[{'$ref':'#/components/schemas/ManualAssessmentRequest'}, {'$ref':'#/components/schemas/F6Request'}, {'$ref':'#/components/schemas/F6HistoricalRequest'}]}
# Original F4 manual schema component has a different design name; recover it from the accepted oneOf.
prior=json.loads((BASE/'assets/api_schema.json').read_text())['components']['schemas']['AssessmentRequest']['oneOf']
components['AssessmentRequest']['oneOf'][0]=next(ref for ref in prior if 'Manual' in ref['$ref'])
result=components['AssessmentResult']; result['properties']['case_id']={'type':'string','format':'uuid'}; result['properties']['catalogue_id']={'const':CATALOGUE}
result['properties']['catalogue_sha256']={'type':'string','pattern':'^[a-f0-9]{64}$'}
result['allOf']=result.get('allOf',[])+[{'if':{'properties':{'mode':{'const':'historical'}}},'then':{'required':['case_id','catalogue_id','catalogue_sha256'],'properties':{'bundle_id':{'const':BUNDLE},'contract_id':{'const':CONTRACT}}},'else':{'not':{'anyOf':[{'required':['case_id']},{'required':['catalogue_id']},{'required':['catalogue_sha256']}]}}}]
summary={'type':'object','additionalProperties':False,'required':['case_id','display_name','purpose'],'properties':{'case_id':{'type':'string','format':'uuid'},'display_name':{'type':'string'},'purpose':{'type':'string'}}}
common={'catalogue_id':{'const':CATALOGUE},'catalogue_sha256':{'type':'string','pattern':'^[a-f0-9]{64}$'},'bundle_id':{'const':BUNDLE},'contract_id':{'const':CONTRACT}}
components['CaseCatalogue']={'type':'object','additionalProperties':False,'required':list(common)+['cases'],'properties':{**common,'cases':{'type':'array','minItems':13,'maxItems':13,'items':summary}}}
components['CaseDetail']={'type':'object','additionalProperties':False,'required':list(common)+['case_id','display_name','predictors','currency','dti_unit','scope'],'properties':{**common,**summary['properties'],'predictors':{'$ref':'#/components/schemas/F6Predictors'},'currency':{'const':'USD'},'dti_unit':{'const':'percentage_points'},'scope':{'type':'string'}}}
components['CaseDetail']['properties'].pop('purpose')
schema['paths']['/api/v1/cases']['get']['responses']['200']={'description':'Approved fixed 2013 DEVELOPMENT catalogue summaries, without labels or source identifiers.','content':{'application/json':{'schema':{'$ref':'#/components/schemas/CaseCatalogue'}}}}
schema['paths']['/api/v1/cases/{case_id}']={'get':{'summary':'Inspect an approved read-only six-predictor demonstration','parameters':[{'name':'case_id','in':'path','required':True,'schema':{'type':'string','format':'uuid'}}],'responses':{'200':{'description':'Supported case detail','content':{'application/json':{'schema':{'$ref':'#/components/schemas/CaseDetail'}}}},'404':{'description':'Unavailable case'},'503':{'description':'Unavailable or untrusted catalogue'}}}}
schema['info'].update(title='M31882 two-mode F6 assessment with protected F4 fallback',version='2.1.0-academic',description='Fixed label-blind 2013 DEVELOPMENT cases and manual inputs share the accepted F6 probability/SHAP pathway. No persistence, outcomes, global explanation or lending decisions.')
(assets/'api_schema.json').write_text(json.dumps(schema,indent=2))
receipt=json.loads((BASE/'evidence/selection_run1.json').read_text())
manifest={'catalogue_id':CATALOGUE,'catalogue_sha256':receipt['catalogue_sha256'],'bundle_id':BUNDLE,'contract_id':CONTRACT,'source_year':2013,'count':13,
          'accepted_model_registry_sha256':sha(BASE/'assets/registry.json'),'selection_code_sha256':sha(BASE/'select_cases.py'),
          'development_source_hashes':receipt['source_hashes'],
          'policy_sha256':receipt['policy_sha256'],'private_membership_audit_sha256':receipt['private_audit_sha256'],
          'selection_label_blind':True,'observed_outcomes_exported':False,'runtime_source_access':False,'distribution':'Local academic demonstration only; external sharing not approved.',
          'asset_hashes':{p.name:sha(p) for p in assets.iterdir() if p.name in ['catalogue.json','api_schema.json']}}
(assets/'manifest.json').write_text(json.dumps(manifest,indent=2))
(BASE/'case_trust_anchor.py').write_text('MANIFEST_SHA256 = '+repr(sha(assets/'manifest.json'))+'\n')
print(json.dumps({'manifest_sha256':sha(assets/'manifest.json'),'catalogue_sha256':receipt['catalogue_sha256']}))
