"""Integrity-checked precomputed aggregate serving; no analysis or dataset imports."""
import integration_bootstrap
from integration_bootstrap import BASE
from pathlib import Path
import hashlib,json,math
from service import ServiceError,sha
from f6_contract import FEATURES,BUNDLE,CONTRACT,EXPLAINER,BACKGROUND
from global_trust_anchor import MANIFEST_SHA256,SUMMARY_SHA256

class GlobalSummaryStore:
    def __init__(self,assets=None,expected_manifest=MANIFEST_SHA256,expected_summary=SUMMARY_SHA256):
        self.assets=Path(assets or BASE/'global_assets');self.expected_manifest=expected_manifest;self.expected_summary=expected_summary

    def verified(self):
        try:
            if sha(self.assets/'manifest.json')!=self.expected_manifest:raise ValueError('Manifest')
            manifest=json.loads((self.assets/'manifest.json').read_text(encoding='utf8'))
            if manifest['analysis_id']!='f6-global-development2013-v1' or manifest['sample_n']!=512 or manifest['year']!=2013 or not manifest['two_fresh_processes_exact_equal']:raise ValueError('Analysis scope')
            for name,digest in manifest['asset_hashes'].items():
                if Path(name).name!=name or sha(self.assets/name)!=digest:raise ValueError('Integrity')
            if manifest['summary_sha256']!=self.expected_summary or sha(self.assets/'summary.json')!=self.expected_summary:raise ValueError('Summary identity')
            if manifest['accepted_model_registry_sha256']!=sha(BASE/'assets/registry.json'):raise ValueError('Model registry mismatch')
            value=json.loads((self.assets/'summary.json').read_text(encoding='utf8'))
            for key,expected in {'analysis_id':'f6-global-development2013-v1','bundle_id':BUNDLE,'contract_id':CONTRACT,'explainer_id':EXPLAINER,'background_id':BACKGROUND,
                'ordered_features':FEATURES,'output_scale':'final_probability','contribution_unit':'probability_percentage_points','reconstruction_tolerance':1e-10}.items():
                if value[key]!=expected:raise ValueError('Version/scale')
            if value['sample']['n']!=512 or value['sample']['population_n']!=18406 or value['sample']['year']!=2013 or not value['sample']['in_sample'] or value['sample']['labels_used'] or value['sample']['demonstration_catalogue_used_for_selection']:raise ValueError('Sample scope')
            if value['method']['background_n']!=128 or value['method']['coalitions']!=64 or value['method']['calibration']!='none':raise ValueError('Method')
            if value['background_sha256']!=sha(BASE/'assets/background_f6.csv') or value['pipeline_sha256']!=sha(BASE/'assets/pipeline.joblib'):raise ValueError('Function/background identity')
            if len(value['features'])!=6 or [row['feature'] for row in value['features']]!=FEATURES:raise ValueError('Feature completeness/order')
            def finite(obj):
                if isinstance(obj,float) and not math.isfinite(obj):raise ValueError('Nonfinite aggregate')
                if isinstance(obj,dict):
                    for v in obj.values():finite(v)
                if isinstance(obj,list):
                    for v in obj:finite(v)
            finite(value)
            for row in value['features']:
                if row['mean_abs_pp']<0 or abs(row['mean_signed_pp'])>row['mean_abs_pp']+1e-12 or sum(row[k] for k in ['negative_count','zero_count','positive_count'])!=512:raise ValueError('Invalid statistics')
                quant=[row[k] for k in ['min_pp','p05_pp','p25_pp','median_pp','p75_pp','p95_pp','max_pp']]
                if quant!=sorted(quant):raise ValueError('Invalid quantiles')
            if not 0<=value['base_value']<=1 or not 0<=value['sample_mean_probability']<=1 or value['max_reconstruction_error']>1e-10:raise ValueError('Probability/reconstruction')
            if abs(value['base_value']+sum(row['mean_signed_pp'] for row in value['features'])/100-value['sample_mean_probability'])>1e-10:raise ValueError('Aggregate reconstruction')
            return value
        except Exception:
            raise ServiceError(503,'GLOBAL_EXPLANATION_UNAVAILABLE','The global explanation asset is unavailable, incompatible or failed integrity verification. No partial summary is returned.')

    def get(self,bundle_id,engine):
        if bundle_id!=BUNDLE:raise ServiceError(404,'GLOBAL_EXPLANATION_UNAVAILABLE','No global summary is registered for this model. The F6 summary must not be shown as F4.')
        engine.select(BUNDLE).ensure_ready()
        return self.verified()
