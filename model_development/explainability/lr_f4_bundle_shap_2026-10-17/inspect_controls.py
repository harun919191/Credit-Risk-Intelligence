"""Bounded read-only documentary/source inspection; never enumerate data directories."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from inspect_sources import ROOT
import csv,hashlib,json
from docx import Document
from openpyxl import load_workbook
BASE=Path(__file__).resolve().parent
DESIGN=ROOT/'06_WORKING_FILES/CHAPTER_5_IT_DESIGN_2026-10-15'
PATHS={
 'state_master':ROOT/'00_CURRENT_STATE/FYP_CURRENT_STATE_MASTER_2026-10-16.docx',
 'stage_decisions':ROOT/'99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_FINAL_DECISION_REGISTER.csv',
 'stage_gates':ROOT/'99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_OPEN_GATES_REGISTER.csv',
 'milestone_a':ROOT/'06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/MILESTONE_A_CHECKPOINT_2026-10-15.md',
 'milestone_evidence':ROOT/'06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/verification_evidence.json',
 'srs_v2':ROOT/'06_WORKING_FILES/CHAPTER_4_REQUIREMENTS/M31882_FYP_SRS_CHAPTER4_REVIEW_V2_14102026.docx',
 'rtm_v2':ROOT/'06_WORKING_FILES/CHAPTER_4_REQUIREMENTS/M31882_FYP_RTM_CHAPTER4_REVIEW_V2_14102026.xlsx',
 'dictionary':ROOT/'03_DATA/LCDataDictionary.xlsx',
 'chapter5_v3':DESIGN/'FINAL_REVIEW_V3_2026-10-16/M31882_CHAPTER5_FINAL_REVIEW_V3_16102026.docx',
 'api_v2':DESIGN/'POLISHED_REVIEW_V2_2026-10-16/PROPOSED_API_OPENAPI_3_1_V2_16102026.json',
 'baseline_report':ROOT/'07_CODE_AND_NOTEBOOKS/baseline_2026-10-15/TECHNICAL_REPORT.md',
 'improvement_report':ROOT/'07_CODE_AND_NOTEBOOKS/improvement_2026-10-15/TECHNICAL_REPORT.md'
}
def sha(p):
    try:
        with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f'Missing controlled research prerequisite: {p}') from exc
def main():
    receipts={}
    for key,p in PATHS.items():
        rec={'path':str(p),'sha256':sha(p)}
        if p.suffix=='.docx':
            d=Document(p);content=[x.text for x in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells]
            rec['text_units']=len(content)
            if key=='srs_v2':print('SRS', '\n'.join(t for i,t in enumerate(content) if any(x in t for x in ['FR-008','FR-009','NFR-003','NFR-008','NFR-001','reconstruct'])))
        elif p.suffix=='.xlsx':
            w=load_workbook(p,read_only=True,data_only=False);sheets={s.title:list(s.iter_rows(values_only=True)) for s in w};w.close()
            rec['sheet_rows']={k:len(v) for k,v in sheets.items()}
            if key=='dictionary':
                rec['f4_definitions']=[list(r[:2]) for r in sheets['LoanStats'] if str(r[0]).strip() in ['annual_inc','emp_length','home_ownership','purpose']]
                print('F4 DEFINITIONS',rec['f4_definitions'])
            if key=='rtm_v2': print('RTM relevant', [list(r) for rows in sheets.values() for r in rows if any(str(c) in ['FR-008','FR-009','NFR-003','NFR-008'] for c in r)])
        elif p.suffix=='.csv':
            with p.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
            rec['rows']=len(rows)
            if key=='stage_decisions':rec['f4_records']=[r for r in rows if r.get('Field') in ['annual_inc','emp_length','home_ownership','purpose']]
        elif p.suffix=='.json':
            obj=json.loads(p.read_text(encoding='utf-8-sig'));rec['keys']=list(obj)
            if key=='api_v2':
                print('API F4',json.dumps({k:v for k,v in obj['components']['schemas'].items() if any(s in k.lower() for s in ['f4','predictor','explanation','contract'])}))
        else:rec['text_characters']=len(p.read_text(encoding='utf-8-sig'))
        receipts[key]=rec
    (BASE/'control_inspection.json').write_text(json.dumps(receipts,indent=2,default=str),encoding='utf-8')
    print('All named controls and original reports read. Receipts saved.')
if __name__=='__main__':main()
