"""Use isolated backend dependencies and the unchanged pinned modelling runtime."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
BASE=Path(__file__).resolve().parent
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='1'
sys.path.insert(0,str(BASE.parent.parent/'.runtime/shared'))
sys.path.insert(0,str(BASE.parent.parent/'.runtime/model'))
sys.path.insert(0,str(BASE.parent.parent/'.runtime/api'))
