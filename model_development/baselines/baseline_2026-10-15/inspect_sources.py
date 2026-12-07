"""Read only the seven authorised controls; print documentary evidence, no loan rows."""
from pathlib import Path
import csv, hashlib, json, zipfile
from docx import Document
from openpyxl import load_workbook

ROOT = Path(r'C:/FYP_LOCAL_ONLY')
REFERENCES = {
    'srs': '06_WORKING_FILES/CHAPTER_4_REQUIREMENTS/M31882_FYP_SRS_CHAPTER4_REVIEW_V2_14102026.docx',
    'milestone_evidence': '06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/verification_evidence.json',
    'checkpoint': '06_WORKING_FILES/DATA_READINESS/04_MILESTONE_A_2026-10-15/MILESTONE_A_CHECKPOINT_2026-10-15.md',
    'master': '00_CURRENT_STATE/FYP_CURRENT_STATE_MASTER_2026-10-15.docx',
    'dictionary': '03_DATA/LCDataDictionary.xlsx',
    'gates': '99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_OPEN_GATES_REGISTER.csv',
    'decisions': '99_ARCHIVE/04_VALIDATED_CHECKPOINTS/stage4c_final/STAGE_4C_FINAL_DECISION_REGISTER.csv',
}
FEATURES = ['annual_inc','emp_length','home_ownership','purpose','loan_amnt','dti','earliest_cr_line','delinq_2yrs','inq_last_6mths','open_acc','pub_rec','revol_bal','revol_util','total_acc']

def sha(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def inspect():
    evidence = {}
    for name, rel in REFERENCES.items():
        p = ROOT / rel
        entry = {'path': str(p), 'sha256': sha(p)}
        if p.suffix == '.docx':
            with zipfile.ZipFile(p) as z:
                assert z.testzip() is None
                xml = z.read('word/document.xml')
                entry['tracked_change_tags'] = {tag: xml.count(tag) for tag in (b'<w:ins ', b'<w:del ')}
                entry['tracked_change_tags'] = {k.decode():v for k,v in entry['tracked_change_tags'].items()}
            d = Document(p)
            entry['paragraphs'] = [x.text for x in d.paragraphs if x.text.strip()]
            entry['tables'] = [[[c.text for c in row.cells] for row in table.rows] for table in d.tables]
        elif p.suffix == '.xlsx':
            wb = load_workbook(p, read_only=True, data_only=False)
            entry['sheets'] = {}
            for sheet in wb:
                rows = list(sheet.iter_rows(values_only=True))
                entry['sheets'][sheet.title] = {'rows':len(rows), 'relevant_definitions':[list(r) for r in rows if r and str(r[0]).strip() in FEATURES]}
            wb.close()
        elif p.suffix == '.csv':
            with p.open(encoding='utf-8-sig', newline='') as f:
                rows = list(csv.DictReader(f))
            entry['rows'] = len(rows)
            entry['records'] = rows if name == 'gates' else [r for r in rows if r.get('Field') in FEATURES + ['issue_d','loan_status']]
        elif p.suffix == '.json':
            value = json.loads(p.read_text(encoding='utf-8-sig'))
            entry['content'] = value
        else:
            entry['text'] = p.read_text(encoding='utf-8-sig')
        evidence[name] = entry
    out = Path(__file__).parent / 'source_review.json'
    out.write_text(json.dumps(evidence,indent=2,default=str),encoding='utf-8')
    print('Read all seven controls; documentary extraction saved to', out)
    for key in ('master','srs'):
        print('\nDOCUMENT', key)
        print('\n'.join(evidence[key]['paragraphs']))
        for i, table in enumerate(evidence[key]['tables']):
            print('TABLE',i, json.dumps(table,ensure_ascii=True))
    milestone=evidence['milestone_evidence']['content']
    print('\nMILESTONE_KEYS', list(milestone))
    for k,v in milestone.items():
        if k not in ('field_evidence','fields','stage4c_records','dictionary','field_profiles','profiles'):
            summary=json.dumps(v,default=str)
            if len(summary)<7000: print(k,summary)
    print('DICTIONARY', json.dumps(evidence['dictionary']['sheets']))
    print('DECISION_SUMMARY',json.dumps([{k:r.get(k) for k in ('Field','Final_Stage_4C_action','Remaining_gate','Transformation_note')} for r in evidence['decisions']['records']]))

if __name__ == '__main__':
    inspect()
