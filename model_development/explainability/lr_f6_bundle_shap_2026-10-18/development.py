"""Two explicit construction-verified DEVELOPMENT files, six predictors only."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from research_inference import FEATURES

ROOT = Path(r'C:/FYP_LOCAL_ONLY')
DEV = ROOT / '06_WORKING_FILES/DATA_READINESS/03_VERIFIED_CONSTRUCTION_2026-10-14/DEVELOPMENT'
MEMBER = DEV / 'membership_target.csv'
RAW = DEV / 'sample_raw_audit_only.csv.gz'
EVIDENCE = ROOT / '06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/verification_evidence.json'
MEMBER_COLUMNS = ['source_record_ordinal', 'raw_record_sha256', 'origination_year', 'loan_status_target_source', 'target', 'partition']
RAW_COLUMNS = FEATURES + ['issue_d', 'loan_status']
TARGET_MAP = {'Fully Paid': 0, 'Charged Off': 1}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

def projected_read(path, columns):
    # Check path before any dataset open. No arbitrary source or reserved input is allowed.
    path = Path(path).resolve()
    approved = {MEMBER.resolve(): MEMBER_COLUMNS, RAW.resolve(): RAW_COLUMNS}
    require(path in approved and list(columns) == approved[path], 'Unapproved dataset path or projection')
    return pd.read_csv(path, usecols=columns, dtype=str, keep_default_na=False, na_filter=False)[columns]

def validate_membership(member, raw):
    require(len(member) == len(raw) == 48202, 'Population count mismatch')
    ordinal = pd.to_numeric(member.source_record_ordinal, errors='raise').to_numpy(dtype=np.int64)
    years = pd.to_numeric(member.origination_year, errors='raise').to_numpy(dtype=np.int64)
    target = pd.to_numeric(member.target, errors='raise').to_numpy(dtype=np.int64)
    require(member.partition.eq('development').all(), 'Non-development member')
    require(len(np.unique(ordinal)) == 48202 and (ordinal > 0).all() and (np.diff(ordinal) > 0).all(), 'Invalid membership ordinals')
    require(member.raw_record_sha256.str.fullmatch('[a-f0-9]{64}').all() and member.raw_record_sha256.nunique() == 48202, 'Invalid recorded row identities')
    require(dict(zip(*np.unique(years, return_counts=True))) == {2013: 18406, 2014: 29796}, 'Unauthorised year/count')
    require(np.array_equal(pd.to_datetime(raw.issue_d, format='%b-%Y', errors='raise').dt.year.to_numpy(), years), 'Year alignment mismatch')
    require(raw.loan_status.isin(TARGET_MAP).all() and raw.loan_status.equals(member.loan_status_target_source), 'Outcome-source alignment mismatch')
    require(np.array_equal(raw.loan_status.map(TARGET_MAP).to_numpy(), target), 'Target encoding mismatch')
    return target, years, ordinal

def load_development():
    expected = json.loads(EVIDENCE.read_text(encoding='utf-8-sig'))['preservation']['development_hashes']
    actual = {p.name: sha(p) for p in [MEMBER, RAW]}
    require(actual == expected, 'Development file identities differ from Milestone A')
    member = projected_read(MEMBER, MEMBER_COLUMNS)
    raw = projected_read(RAW, RAW_COLUMNS)
    target, years, ordinal = validate_membership(member, raw)
    return raw[FEATURES].copy(), target, years, ordinal, actual
