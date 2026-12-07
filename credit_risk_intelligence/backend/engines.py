import integration_bootstrap
from service import AssessmentEngine as F4Engine, ServiceError
from f6_service import F6Engine
from case_catalogue import CaseCatalogue
from case_contract import F6HistoricalRequest
import copy
from f6_contract import BUNDLE as F6_BUNDLE
F4_BUNDLE = 'lr-f4-academic-prototype-v1'

class EnginePool:
    def __init__(self, f6=None, f4=None, catalogue=None):
        self.catalogue = catalogue if catalogue is not None else CaseCatalogue()
        self.engines = {F4_BUNDLE: f4 if f4 is not None else F4Engine(), F6_BUNDLE: f6 if f6 is not None else F6Engine()}

    def select(self, bundle_id):
        if bundle_id not in self.engines: raise ServiceError(409, 'VERSION_MISMATCH', 'The requested model version is not registered.')
        return self.engines[bundle_id]

    def ensure_ready(self):
        for engine in self.engines.values():
            try: engine.ensure_ready(); return
            except ServiceError: pass
        raise ServiceError(503, 'MODEL_UNAVAILABLE', 'No local assessment model is available.', True)

    def resolved(self, request):
        return self.catalogue.resolve(request) if isinstance(request, F6HistoricalRequest) else request

    def check_identity(self, request):
        resolved=self.resolved(request)
        self.select(resolved.bundle_id).check_identity(resolved)

    def assess(self, request, request_id):
        resolved=self.resolved(request)
        result,timing=self.select(resolved.bundle_id).assess(resolved, request_id)
        if isinstance(request, F6HistoricalRequest):
            self.check_identity(request)
            result=copy.deepcopy(result)
            result.update(mode='historical',case_id=request.case_id,catalogue_id=request.catalogue_id,catalogue_sha256=request.catalogue_sha256)
            result['limitations'][0]='Fixed approved 2013 DEVELOPMENT historical demonstration for provisional final pre-funding research review; no production or bank-suitability claim.'
        return result,timing
