from pathlib import Path
import sys,os
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent;PROJECT=Path(r'C:/FYP_LOCAL_ONLY')
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[name]='1'
sys.path.insert(0,str(ROOT.parent/'model_development/baselines/baseline_2026-10-15/.runtime'))
