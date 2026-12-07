"""Independent aggregate-output reconciliation. Does not reopen reserved files."""
from common import *
import numpy as np
from collections import Counter
assert read('RESERVED_ACCESS_STATUS.json')['completed'] and read('execution_summary.json')['completed']
coverage=read('coverage.json');results=read('metric_results.json');ci=read('confidence_intervals.json')
for row in coverage['models']:
    assert row['eligible']+row['unsupported_unique']==row['total_reserved']==51798
    assert row['eligible_fully_paid']+row['unsupported_fully_paid']==44099
    assert row['eligible_charged_off']+row['unsupported_charged_off']==7699
    assert row['successful_predictions']+row['prediction_failures']==row['eligible']
    assert row['input_coverage']==row['eligible']/51798 and row['successful_prediction_coverage']==row['successful_predictions']/51798
for row in results:
    n=row['tn']+row['fp']+row['fn']+row['tp'];assert n==row['n']
    assert row['tp']+row['fn']==row['charged_off'] and row['tn']+row['fp']==row['fully_paid']
    assert row['flagged_count']==row['tp']+row['fp'] and row['flagged_proportion']==row['flagged_count']/n
    assert abs(row['recall']-row['tp']/row['charged_off'])<1e-15
    assert abs(row['precision']-row['tp']/row['flagged_count'])<1e-15
    assert abs(row['f1']-2*row['tp']/(2*row['tp']+row['fp']+row['fn']))<1e-15
    assert row['proportion_all_reserved_adverse_flagged']==row['tp']/7699
assert len(results)==4 and len(ci)==26
bootstrap_rows=0
for analysis in ['A_F6','B_F4','C_common']:
    with (OUT/('bootstrap_'+analysis+'.csv')).open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==2000 and [int(r['resample']) for r in rows]==list(range(1,2001))
    for interval in [r for r in ci if r['analysis']==analysis]:
        lower,upper=np.quantile([float(r[interval['metric']]) for r in rows],[.025,.975],method='linear')
        assert lower==interval['lower_95'] and upper==interval['upper_95']
    if analysis=='C_common':
        for row in rows:
            for metric in ['roc_auc','average_precision']:
                assert abs(float(row['difference_F6_minus_F4_'+metric])-(float(row['F6_'+metric])-float(row['F4_'+metric])))<1e-15
    bootstrap_rows+=len(rows)
with (OUT/'table_reliability_bins.csv').open() as f:bins=list(csv.DictReader(f))
for row in results:
    group=[b for b in bins if b['analysis']==row['analysis'] and b['model']==row['model']]
    assert len(group)==10 and sum(int(b['n']) for b in group)==row['n'] and sum(int(b['charged_off']) for b in group)==row['charged_off']
    assert all(b['mean_probability']=='' and b['observed_charge_off_rate']=='' for b in group if int(b['n'])==0)
before=read('SOURCE_MODEL_IDENTITY_BEFORE.json');preserved=read('preservation_after.json')
assert preserved['current_public_files_unchanged'] and all(preserved['all_accessed_reserved_sources_unchanged'].values()) and all(preserved['authority_files_unchanged'].values())
assert not preserved['denied_attempts'] and len(preserved['accessed_reserved_sources'])==2
assert sha(OUT/'PRE_EVALUATION_PROTOCOL.json')==(OUT/'PROTOCOL_SHA256.txt').read_text().strip()
protocol=protocol_record();assert all(sha(OUT/name)==digest for name,digest in protocol['code_sha256'].items())
for p in OUT.glob('figure_*.png'):
    assert p.read_bytes()[:8]==b'\x89PNG\r\n\x1a\n'
for p in OUT.glob('figure_*.pdf'):assert p.read_bytes().startswith(b'%PDF-')
assert len(list(OUT.glob('figure_*.png')))==len(list(OUT.glob('figure_*.pdf')))==3
dump('aggregate_verification.json',{'passed':True,'at':now(),'reserved_files_reopened':False,'coverage_and_class_totals_reconcile':True,'four_confusion_matrices_and_derived_rates_reconcile':True,'bootstrap_populations':3,'resamples_per_population':2000,'aggregate_bootstrap_rows':bootstrap_rows,'all_26_intervals_recomputed_exactly':True,'paired_differences_checked_all_resamples':True,'fixed_reliability_bin_counts_and_empty_handling_passed':True,'original_and_active_protocol_hashes_match':True,'frozen_evaluation_code_hashes_match':True,'three_png_and_three_pdf_signatures_passed':True,'source_and_authority_preservation_receipt_passed':True,'no_unauthorised_data_open_attempts':not DENIED})
log('aggregate_verification_passed_without_reserved_reread',bootstrap_rows=bootstrap_rows,intervals=26)
