"""Check the versioned persistence contract and its unchanged accepted asset identities."""
import json
from integration_bootstrap import BASE
from service import sha,ServiceError
from persistence_trust_anchor import MANIFEST_SHA256

def verified_manifest():
    try:
        if sha(BASE/'persistence_assets/manifest.json')!=MANIFEST_SHA256:raise ValueError('Manifest')
        manifest=json.loads((BASE/'persistence_assets/manifest.json').read_text(encoding='utf8'))
        if manifest['milestone_id']!='m31882-postgresql-m3-v1' or manifest['storage_policy_id']!='academic-history-24h-v1' or manifest['retention_hours']!=24 or manifest['schema_version']!=1:raise ValueError('Identity')
        if manifest['migration_sha256']!=sha(BASE.parent/'database/001_initial.sql'):raise ValueError('Migration')
        paths=['persistence_assets/api_schema.json','assets/registry.json','case_assets/manifest.json','global_assets/manifest.json']
        if set(manifest['asset_hashes'])!=set(paths):raise ValueError('Assets')
        if any(sha(BASE/name)!=manifest['asset_hashes'][name] for name in paths):raise ValueError('Integrity')
        return manifest
    except Exception:raise ServiceError(503,'PERSISTENCE_CONTRACT_UNAVAILABLE','The versioned persistence contract is unavailable or inconsistent.')
