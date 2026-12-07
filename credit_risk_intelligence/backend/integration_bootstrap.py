"""Local integration runtime; all original F4 files remain read-only dependencies."""
import os
import sys
from pathlib import Path
sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
WORKSPACE = BASE.parent.parent
APP_ROOT = BASE.parent
F4 = BASE / 'f4_runtime'
for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[name] = '1'
for path in [APP_ROOT, APP_ROOT / '.runtime/shared', APP_ROOT / '.runtime/model', APP_ROOT / '.runtime/api', F4]:
    sys.path.insert(0, str(path))
# Explicit module names f6_inference/f6_shap avoid collisions with unchanged F4 adapters.
sys.path.insert(0, str(BASE))
