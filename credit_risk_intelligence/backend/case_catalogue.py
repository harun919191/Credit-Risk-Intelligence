"""Sealed local catalogue only; no dataset or private membership receipt access."""
import integration_bootstrap
from integration_bootstrap import BASE
import copy, hashlib, json
from pathlib import Path
from uuid import UUID
from service import ServiceError, canonical, sha
from f6_contract import BUNDLE, CONTRACT, POLICY, EXPLAINER, BACKGROUND, FEATURES, RANGES, F6Predictors, F6Request
from case_contract import CATALOGUE
from case_trust_anchor import MANIFEST_SHA256

class CaseCatalogue:
    def __init__(self, assets=None, expected_manifest=MANIFEST_SHA256):
        self.assets=Path(assets or BASE/'case_assets'); self.expected_manifest=expected_manifest

    def verified(self):
        try:
            if sha(self.assets/'manifest.json') != self.expected_manifest: raise ValueError('Manifest')
            manifest=json.loads((self.assets/'manifest.json').read_text())
            if manifest['catalogue_id']!=CATALOGUE or manifest['bundle_id']!=BUNDLE or manifest['contract_id']!=CONTRACT or manifest['source_year']!=2013 or manifest['count']!=13: raise ValueError('Identity')
            if manifest['accepted_model_registry_sha256']!=sha(BASE/'assets/registry.json'): raise ValueError('Model registry compatibility')
            for name,digest in manifest['asset_hashes'].items():
                if Path(name).name!=name or sha(self.assets/name)!=digest: raise ValueError('Asset')
            content=(self.assets/'catalogue.json').read_bytes()
            if hashlib.sha256(content).hexdigest()!=manifest['catalogue_sha256']: raise ValueError('Catalogue')
            catalogue=json.loads(content)
            if set(catalogue)!= {'catalogue_id','bundle_id','contract_id','source_year','cases'}: raise ValueError('Shape')
            for key in ['catalogue_id','bundle_id','contract_id','source_year']:
                if catalogue[key]!=manifest[key]: raise ValueError('Catalogue versions')
            cases=catalogue['cases']; ids=set()
            if len(cases)!=13: raise ValueError('Count')
            for case in cases:
                if set(case)!= {'case_id','display_name','predictors'} or str(UUID(case['case_id']))!=case['case_id'] or case['case_id'] in ids: raise ValueError('Case identity')
                ids.add(case['case_id'])
                if not isinstance(case['display_name'],str) or len(case['display_name'])>40: raise ValueError('Label')
                predictors=F6Predictors.model_validate(case['predictors'])
                if list(case['predictors'])!=FEATURES and set(case['predictors'])!=set(FEATURES): raise ValueError('Allowlist')
                if not all(lo<=getattr(predictors,k)<=hi for k,(lo,hi) in RANGES.items()): raise ValueError('Support')
            return manifest,cases
        except Exception:
            raise ServiceError(503,'CASE_CATALOGUE_UNAVAILABLE','The approved historical catalogue is unavailable or failed integrity/contract verification. No historical assessment can run.')

    def discover(self):
        manifest,cases=self.verified()
        return {'catalogue_id':CATALOGUE,'catalogue_sha256':manifest['catalogue_sha256'],'bundle_id':BUNDLE,'contract_id':CONTRACT,
                'cases':[{'case_id':c['case_id'],'display_name':c['display_name'],'purpose':c['predictors']['purpose']} for c in cases]}

    def detail(self,case_id):
        manifest,cases=self.verified()
        case=next((c for c in cases if c['case_id']==case_id),None)
        if case is None: raise ServiceError(404,'CASE_UNAVAILABLE','This demonstration case is not in the approved catalogue.')
        return {'catalogue_id':CATALOGUE,'catalogue_sha256':manifest['catalogue_sha256'],'bundle_id':BUNDLE,'contract_id':CONTRACT,
                **copy.deepcopy(case),'currency':'USD','dti_unit':'percentage_points','scope':'Fixed 2013 DEVELOPMENT demonstration; no observed outcome is provided.'}

    def resolve(self,request):
        expected={'bundle_id':BUNDLE,'contract_id':CONTRACT,'policy_id':POLICY,'explainer_id':EXPLAINER,'background_id':BACKGROUND}
        if any(getattr(request,key,None)!=value for key,value in expected.items()):
            raise ServiceError(409,'VERSION_MISMATCH','Historical demonstrations require the registered F6 model, contract, policy and explainer. F4 supports manual mode only.')
        case=self.detail(request.case_id)
        if request.catalogue_id!=CATALOGUE or request.catalogue_sha256!=case['catalogue_sha256']:
            raise ServiceError(409,'CATALOGUE_VERSION_MISMATCH','The selected historical catalogue version does not match the registered asset. Refresh the catalogue.')
        manual={k:v for k,v in request.model_dump().items() if k not in ['case_id','catalogue_id','catalogue_sha256']}
        manual.update(mode='manual',predictors=case['predictors'])
        return F6Request.model_validate(manual)
