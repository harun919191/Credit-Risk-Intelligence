"""Resolve only the approved external infrastructure location, never credentials."""
from pathlib import Path
import json
APP_ROOT = Path(__file__).resolve().parent.parent
settings = json.loads((APP_ROOT/'config/runtime_paths.json').read_text(encoding='utf-8'))
if settings['version'] != 'consolidated-local-paths-v1' or settings['database_state_relocation_authorised'] is not False:
    raise RuntimeError('Unapproved runtime path configuration')
DATABASE_ROOT = (APP_ROOT/settings['external_database_root']).resolve()
if DATABASE_ROOT != (APP_ROOT.parent/'persistence_m3_2026-10-18/database').resolve():
    raise RuntimeError('Only the existing approved project-local database is supported')
