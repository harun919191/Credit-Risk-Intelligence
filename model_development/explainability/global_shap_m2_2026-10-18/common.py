"""Offline bounded DEVELOPMENT projection. Never imported by the HTTP service."""
from pathlib import Path
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
BACKEND=ROOT.parents[2]/'credit_risk_intelligence/backend'
sys.path.insert(0,str(BACKEND))
import integration_bootstrap
from integration_bootstrap import WORKSPACE
import hashlib,json,platform,time,ctypes
import numpy as np
import pandas as pd
from select_cases import MEMBER,RAW,MEMBER_COLS,RAW_COLS,projected,validate_membership,convert
from f6_contract import FEATURES
from f6_service import F6Engine

ID='f6-global-development2013-v1'
SEED=20261018
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def write(p,v):Path(p).write_text(json.dumps(v,indent=2,allow_nan=False),encoding='utf8')
def array_hash(a):return hashlib.sha256(np.asarray(a,dtype='<f8').tobytes()).hexdigest()
def memory():
    class Counters(ctypes.Structure):
        _fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong)]+[(k,ctypes.c_size_t) for k in ['PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage']]
    counters=Counters();counters.cb=ctypes.sizeof(counters)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);psapi=ctypes.WinDLL('psapi',use_last_error=True)
    kernel.GetCurrentProcess.restype=ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes=[ctypes.c_void_p,ctypes.POINTER(Counters),ctypes.c_ulong]
    require(psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(counters),counters.cb),'Memory measurement unavailable')
    return {'process_peak_working_set_mib':counters.PeakWorkingSetSize/2**20,'process_working_set_mib':counters.WorkingSetSize/2**20,'process_peak_commit_mib':counters.PeakPagefileUsage/2**20}
def load_2013():
    expected=json.loads((WORKSPACE.parent/'06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/verification_evidence.json').read_text(encoding='utf-8-sig'))['preservation']['development_hashes']
    hashes={p.name:sha(p) for p in [MEMBER,RAW]};require(hashes==expected,'Development source identity')
    member=projected(MEMBER,MEMBER_COLS);parts=[];dates=[];offset=0
    # Fixed approved path and exact projection; non-2013 predictors are discarded per chunk before conversion.
    require(RAW.resolve()==(WORKSPACE.parent/'06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT/sample_raw_audit_only.csv.gz').resolve(),'Source path')
    for chunk in pd.read_csv(RAW,usecols=RAW_COLS,dtype=str,keep_default_na=False,na_filter=False,chunksize=1024):
        chunk=chunk[RAW_COLS].reset_index(drop=True);end=offset+len(chunk)
        require(end<=len(member),'Raw overflow')
        dates.append(chunk[['issue_d']]);mask=member.iloc[offset:end].origination_year.eq('2013').to_numpy()
        part=chunk.loc[mask,FEATURES].copy();part.index=np.flatnonzero(mask)+offset;parts.append(part);offset=end
    require(offset==48202,'Raw length')
    ords,years=validate_membership(member,pd.concat(dates,ignore_index=True))
    selected=pd.concat(parts);require(len(selected)==18406 and (years.loc[selected.index]==2013).all(),'2013-only population')
    # Fail, never drop/replace an unsupported population record.
    for _,row in selected.iterrows():convert(row)
    require(list(selected.columns)==FEATURES,'Predictor allowlist')
    return selected.reset_index(drop=True),ords.loc[selected.index].to_numpy(dtype=np.int64),hashes
def draw(n=512):return np.random.default_rng(SEED).choice(18406,size=512,replace=False)[:n]
def engine():
    e=F6Engine();e.ensure_ready();require(len(e.background)==128 and list(e.background.columns)==FEATURES,'Accepted background');return e
def queries(population,positions):
    from f6_contract import F6Predictors
    # Identical strict manual converter and explicit historical missing mapping.
    return pd.concat([F6Predictors.model_validate(convert(population.iloc[int(i)])).historical_frame() for i in positions],ignore_index=True)[FEATURES]
