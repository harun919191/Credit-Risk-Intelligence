"""Only exact historical LR+F6 replay and predeclared development SHAP checks."""
import sys
sys.dont_write_bytecode = True
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '1'
from pathlib import Path
BASE = Path(__file__).resolve().parent
BASELINE_SOURCE = BASE.parents[1] / 'baselines/baseline_2026-10-15'
sys.path.insert(0, str(BASELINE_SOURCE / '.runtime'))
sys.path.insert(0, str(BASELINE_SOURCE))
import argparse
import hashlib
import importlib.metadata
import json
import platform
import shutil
import time
import tracemalloc
import warnings
import joblib
import numpy as np
import baseline as b
from sklearn.model_selection import train_test_split
from sklearn.metrics import brier_score_loss, log_loss
from threadpoolctl import threadpool_limits, threadpool_info
import development as dev
import research_inference as inference
import exact_probability_shap as exact

FEATURES = inference.FEATURES
PROTOCOL = json.loads((BASE / 'protocol.json').read_text())
save = b.write_json
# Use the original archives for evidence comparisons and recorded hashes.
HISTORY = b.ROOT / '07_CODE_AND_NOTEBOOKS'
PRIOR = HISTORY / 'baseline_2026-10-15'

def json_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def fitted_state(pipe):
    prep = pipe.named_steps['preprocess']; num = prep.named_transformers_['numeric']; cat = prep.named_transformers_['categorical']; model = pipe.named_steps['model']
    names = prep.get_feature_names_out().tolist()
    groups = {f: [] for f in FEATURES}
    for name in names:
        candidates = [f for f in FEATURES if name == 'numeric__' + f or name.startswith('categorical__' + f + '_') or name == 'numeric__missingindicator_' + f]
        dev.require(len(candidates) == 1, 'Incomplete/ambiguous source-feature grouping')
        groups[candidates[0]].append(name)
    dev.require(all(groups.values()) and sum(map(len, groups.values())) == len(names), 'Missing transformed source group')
    return {'ordered_source_features': FEATURES, 'ordered_numeric_features': inference.NUMERIC, 'ordered_categorical_features': inference.CATEGORICAL,
        'transformed_feature_names': names, 'source_feature_groups': groups, 'numeric_imputer_statistics': num.named_steps['imputer'].statistics_.tolist(),
        'numeric_missing_indicators': num.named_steps['imputer'].indicator_.features_.tolist(), 'scaler_mean': num.named_steps['scaler'].mean_.tolist(),
        'scaler_scale': num.named_steps['scaler'].scale_.tolist(), 'scaler_variance': num.named_steps['scaler'].var_.tolist(),
        'scaler_training_n': int(num.named_steps['scaler'].n_samples_seen_),
        'categorical_vocabularies': {f: values.tolist() for f, values in zip(inference.CATEGORICAL, cat.categories_)},
        'coefficient': model.coef_.tolist(), 'intercept': model.intercept_.tolist(), 'iterations': model.n_iter_.tolist(),
        'class_order': model.classes_.tolist(), 'model_parameters': model.get_params()}

def process_memory():
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in ['PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage']]
    count = Counters(); count.cb = ctypes.sizeof(count)
    kernel = ctypes.windll.kernel32; kernel.GetCurrentProcess.restype = wintypes.HANDLE
    get = ctypes.windll.psapi.GetProcessMemoryInfo; get.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]; get.restype = wintypes.BOOL
    ok = get(kernel.GetCurrentProcess(), ctypes.byref(count), ctypes.sizeof(count))
    return {'available': bool(ok), 'resident_bytes': count.WorkingSetSize, 'process_lifetime_peak_resident_bytes': count.PeakWorkingSetSize}

def compare_metrics(observed, recorded):
    # Original per-row probabilities were deliberately not retained; no invented vector error.
    floats = ['roc_auc', 'pr_auc_average_precision', 'pr_auc_trapezoidal', 'precision', 'recall', 'f1']
    differences = {k: abs(observed[k] - recorded[k]) for k in floats}
    exact_probability = observed['probability_sha256_float64'] == recorded['probability_sha256_float64']
    rounded = observed['probability_sha256_rounded12'] == recorded['probability_sha256_rounded12']
    classes = observed['class_sha256'] == recorded['class_sha256']
    metrics_ok = max(differences.values()) <= PROTOCOL['metric_absolute_tolerance']
    dev.require(classes and metrics_ok and (exact_probability or rounded), 'Historical replay failed; unavailable original vectors prevent a looser probability-tolerance claim')
    return {'probability_float64_hash_exact': exact_probability, 'rounded12_hash_exact': rounded, 'class_hash_exact': classes,
        'metric_absolute_differences': differences, 'verdict': 'exact_byte_probability_replay' if exact_probability else 'rounded12_probability_and_metric_tolerance_only',
        'original_individual_probabilities_available': False}

def operating(y, p, threshold):
    label = p >= threshold
    tp = int(((y == 1) & label).sum()); fp = int(((y == 0) & label).sum()); fn = int(((y == 1) & ~label).sum()); tn = int(((y == 0) & ~label).sum())
    return {'threshold': threshold, 'tn': tn, 'fp': fp, 'fn': fn, 'tp': tp, 'precision': tp / (tp + fp) if tp + fp else 0.,
        'recall': tp / (tp + fn), 'false_positive_rate': fp / (fp + tn), 'flagged_n': int(label.sum()), 'flagged_pct': float(label.mean() * 100),
        'class_sha256': b.digest_array(label.astype('<i8'))}

def main(run):
    prerequisites = [BASE / 'control_inspection.json', PRIOR / 'baseline.py', PRIOR / 'config.json',
                     PRIOR / 'outputs/run1/environment.json', PRIOR / 'requirements.lock.txt']
    for name in ['run1', 'run2']:
        prerequisites.append(PRIOR / f'outputs/{name}/results.json')
        for filename in ['frozen_decisions.json', 'validation_results.json']:
            prerequisites.append(HISTORY / f'improvement_2026-10-15/outputs/{name}/{filename}')
    for path in prerequisites:
        if not path.is_file():
            raise FileNotFoundError(f'Missing controlled research prerequisite: {path}')
    out = BASE / 'outputs' / run; out.mkdir(exist_ok=False)
    def emit(message):
        print(message, flush=True)
        with (out / 'execution.log').open('a', encoding='utf-8') as handle: handle.write(message + '\n')
    receipt = json.loads((BASE / 'control_inspection.json').read_text())
    controls = {k: dev.sha(v['path']) for k, v in receipt.items()}
    dev.require(controls == {k: v['sha256'] for k, v in receipt.items()}, 'Authoritative controls changed')
    config = b.read_config(); dev.require(FEATURES == config['feature_sets']['F6'] == PROTOCOL['features'], 'F6 configuration mismatch')
    originals = [next(r for r in json.loads((PRIOR / f'outputs/{r}/results.json').read_text()) if r['configuration'] == 'LogisticRegression_F6') for r in ['run1', 'run2']]
    for phase in ['internal_2013', 'development_2014']:
        dev.require(originals[0]['phases'][phase]['metrics'] == originals[1]['phases'][phase]['metrics'], 'Original evidence ambiguous')
        dev.require(originals[0]['phases'][phase]['hyperparameters'] == originals[1]['phases'][phase]['hyperparameters'], 'Historical parameter ambiguity')
    old_env = json.loads((PRIOR / 'outputs/run1/environment.json').read_text())
    versions = {p: importlib.metadata.version(p) for p in old_env['versions']}
    dev.require(versions == old_env['versions'] and sys.version == old_env['python'], 'Historical software environment differs')
    identity = {'python': sys.version, 'versions': versions, 'platform': platform.platform(), 'processor': platform.processor(), 'logical_cpu_count': os.cpu_count(),
        'thread_environment': {k: os.environ[k] for k in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS']},
        'source_sha256': {p.name: dev.sha(p) for p in BASE.glob('*.py')}, 'protocol_sha256': dev.sha(BASE / 'protocol.json'),
        'baseline_implementation_sha256': dev.sha(PRIOR / 'baseline.py'), 'baseline_config_sha256': dev.sha(PRIOR / 'config.json'), 'controls_sha256': controls}
    save(out / 'execution_identity.json', identity)
    raw, y, years, ordinal, hashes = dev.load_development()
    train = np.flatnonzero(years == 2013); validation = np.flatnonzero(years == 2014)
    normal = inference.normalise(raw)
    dev.require(normal.equals(b.normalise(raw, FEATURES)), 'Packaged normalisation differs from original baseline')
    phases = {}; pipe = None
    inner_train, inner_validation = train_test_split(train, test_size=config['internal_validation_fraction'], stratify=y[train], random_state=config['seed'])
    for phase, tr, va in [('internal_2013', inner_train, inner_validation), ('development_2014', train, validation)]:
        old = originals[0]['phases'][phase]
        membership = {'train_membership_sha256': b.membership_digest(ordinal[tr]), 'validation_membership_sha256': b.membership_digest(ordinal[va]),
            'train_target_sha256': b.digest_array(y[tr].astype('<i8')), 'validation_target_sha256': b.digest_array(y[va].astype('<i8'))}
        dev.require(all(membership[k] == old[k] for k in membership), 'Historical split or target identity mismatch')
        with threadpool_limits(limits=1), warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always'); pipe = b.make_pipeline('LogisticRegression', FEATURES, config)
            start = time.perf_counter(); pipe.fit(normal.iloc[tr], y[tr]); fit_seconds = time.perf_counter() - start
            audit = b.audit_preprocessing(pipe, normal.iloc[tr], FEATURES)
            dev.require(audit == old['preprocessing_verification'], 'Fitted preprocessing audit differs from original')
            dev.require(pipe.named_steps['model'].get_params() == old['hyperparameters'], 'Estimator parameters differ from original')
            start = time.perf_counter(); p = inference.predict(pipe, raw.iloc[va]); prediction_seconds = time.perf_counter() - start
        metrics = b.metric_values(y[va], p, .5)
        phases[phase] = {'metrics': metrics, 'historical_comparison': compare_metrics(metrics, old['metrics']), 'membership': membership,
            'preprocessing_audit': audit, 'fitted_state_sha256': json_hash(fitted_state(pipe)), 'fit_seconds': fit_seconds,
            'prediction_seconds': prediction_seconds, 'warnings': [str(w.message) for w in caught], 'unseen_categories': {c: int((~normal.iloc[va][c].isin(normal.iloc[tr][c].unique())).sum()) for c in inference.CATEGORICAL}}
        dev.require(phases[phase]['unseen_categories'] == old['unseen_categorical_counts'], 'Historical category coverage differs')
        emit('PASS ' + phase + ' historical probability, class, membership, preprocessing and category audit')
    state = fitted_state(pipe)
    domains = {str(year): {f: {'min': float(normal.loc[years == year, f].min()), 'max': float(normal.loc[years == year, f].max()),
        'missing': int(normal.loc[years == year, f].isna().sum()), 'zero': int(normal.loc[years == year, f].eq(0).sum())} for f in inference.NUMERIC} for year in [2013, 2014]}
    proof = {'status': 'passed', 'predictors': FEATURES, 'raw_columns_loaded': dev.RAW_COLUMNS, 'membership_columns_loaded': dev.MEMBER_COLUMNS,
        'development_file_hashes': hashes, 'partition_counts': {'2013': len(train), '2014': len(validation)}, 'phases': phases, 'numeric_domain_checks': domains,
        'historical_state_limit': 'Original baseline retained output digests and preprocessing audit, not full learned category arrays, scaler parameters or model coefficients. New state is independently checked against 2013 training inputs and repeated fits, not claimed byte-compared to an unavailable original fitted object.',
        'membership_binding': 'Milestone A verified whole-file pair plus unique membership and independently checked positional years/labels; no full 145-field row reconstruction.',
        'training_fit_count': 2, 'fitting_on_2014': False, 'source_records_exported': False}
    save(out / 'reproduction.json', proof)
    state_hash = json_hash(state)
    bundle = BASE / 'research_bundle'
    if run == 'run1':
        bundle.mkdir(exist_ok=False); joblib.dump(pipe, bundle / 'pipeline.joblib', compress=3)
        for name in ['research_inference.py', 'exact_probability_shap.py', 'protocol.json', 'proposed_input_contract.schema.json']:
            shutil.copyfile(BASE / name, bundle / name)
        shutil.copyfile(PRIOR / 'requirements.lock.txt', bundle / 'requirements.lock.txt')
        save(bundle / 'fitted_state.json', state); save(bundle / 'ordered_feature_names.json', {'source': FEATURES, 'transformed': state['transformed_feature_names']})
        manifest = {'bundle_id': 'lr-f6-unweighted-research-20261018-v1', 'status': 'provisional_methodological_research_information_set',
            'release_approved': False, 'servable': False, 'production_ready': False, 'ordered_source_features': FEATURES, 'class_order': [0, 1], 'positive_class': 1,
            'training': {'year': 2013, 'n': len(train), 'membership_sha256': b.membership_digest(ordinal[train]), 'target_sha256': b.digest_array(y[train].astype('<i8'))},
            'development_validation': {'year': 2014, 'n': len(validation), 'probability_sha256': phases['development_2014']['metrics']['probability_sha256_float64']},
            'historical_reproduction_threshold': .5, 'approved_operating_threshold': None, 'calibration': 'none', 'model_parameters': state['model_parameters'],
            'fitted_state_sha256': state_hash, 'data_hashes': hashes, 'environment': identity, 'explanation_protocol': PROTOCOL,
            'input_contract_status': 'proposal_only_not_approved_not_runtime', 'background_asset_included': False,
            'source_limits': 'Provisional final pre-funding accepted amount and historical-style DTI. CSV capture time, source acquisition/version/licence and currency/DTI units remain qualified; frozen records are not amended.',
            'asset_hashes': {p.name: dev.sha(p) for p in sorted(bundle.iterdir()) if p.is_file()}}
        save(bundle / 'manifest.json', manifest)
        (BASE / 'MANIFEST_SHA256.txt').write_text(dev.sha(bundle / 'manifest.json') + '\n', encoding='ascii')
    anchor = (BASE / 'MANIFEST_SHA256.txt').read_text().strip()
    loaded, manifest = inference.load_trusted_bundle(bundle, anchor)
    dev.require(json_hash(fitted_state(loaded)) == state_hash, 'Fresh-fit and packaged fitted-state differ')
    with threadpool_limits(limits=1):
        loaded_probability = inference.predict(loaded, raw.iloc[validation])
    dev.require(np.array_equal(loaded_probability, p), 'Bundle probability round-trip differs')
    save(out / 'bundle_roundtrip.json', {'manifest_sha256': anchor, 'fresh_state_sha256': state_hash, 'loaded_state_sha256': json_hash(fitted_state(loaded)), 'validation_probabilities_exact': True})
    # Selection uses source positions only, never target values or desired attribution results.
    bg_index = np.sort(np.random.default_rng(PROTOCOL['background_seed']).choice(train, size=128, replace=False))
    rng = np.random.default_rng(PROTOCOL['verification_seed'])
    q_index = np.r_[np.sort(rng.choice(np.setdiff1d(train, bg_index), size=16, replace=False)), np.sort(rng.choice(validation, size=16, replace=False))]
    dev.require((years[bg_index] == 2013).all() and not np.intersect1d(bg_index, q_index).size, 'Invalid SHAP development membership')
    bg = raw.iloc[bg_index].reset_index(drop=True); query = raw.iloc[q_index].reset_index(drop=True)
    memory_before = process_memory(); cpu_start = time.process_time()
    with threadpool_limits(limits=1):
        complete_start = time.perf_counter()
        result = exact.explain_verified(loaded, bg, query)
        first_complete_wall = time.perf_counter() - complete_start
        complete_start = time.perf_counter()
        repeat = exact.explain_verified(loaded, bg, query)
        repeat_complete_wall = time.perf_counter() - complete_start
        separate = np.array([exact.coalition_values(loaded, bg, row, separate=True) for _, row in query.iloc[:4].iterrows()])
        permutations = np.array([exact.permutation_attributions(game) for game in result['coalition_values']])
        # Independent call-shape comparison keeps legitimate floating-point differences explicit.
        historical_single = np.array([loaded.predict_proba(b.normalise(query.iloc[[i]], FEATURES))[0, 1] for i in range(len(query))])
        start = time.perf_counter(); inference.predict(loaded, query); inference_batch_seconds = time.perf_counter() - start
        tracemalloc.start(); exact.explain_verified(loaded, bg, query.iloc[:4]); _, memory_peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        pools = threadpool_info()
    cpu_seconds = time.process_time() - cpu_start; memory_after = process_memory()
    games = result['coalition_values']; phi = result['contributions']; outputs = result['probabilities']; base = result['base_value']
    errors = {'max_reconstruction_absolute_error': float(result['reconstruction_errors'].max()),
        'max_permutation_formula_difference': float(np.abs(permutations - phi).max()), 'max_separate_coalition_call_difference': float(np.abs(separate - games[:4]).max()),
        'max_full_coalition_vs_single_probability': float(np.abs(games[:, -1] - outputs).max()), 'max_empty_coalition_vs_base': float(np.abs(games[:, 0] - base).max()),
        'max_repeated_attribution_difference': float(np.abs(phi - repeat['contributions']).max()), 'max_historical_same_shape_probability_difference': float(np.abs(historical_single - outputs).max()),
        'max_single_vs_historical_validation_batch_probability': float(np.abs(outputs[16:] - p[np.searchsorted(validation, q_index[16:])]).max())}
    dev.require(phi.shape == (32, 6) and max(errors.values()) <= 1e-10, 'Probability-scale SHAP feasibility numerical check failed')
    def timing(seconds):
        return {'per_query_seconds': seconds.tolist(), 'first_seconds': float(seconds[0]), 'median_seconds': float(np.median(seconds)), 'p95_seconds': float(np.quantile(seconds, .95)), 'max_seconds': float(seconds.max())}
    shap = {'method': 'Custom exact six-source empirical marginal/interventional Shapley; identity final probability, not log-odds; no SHAP library invocation',
        'features': FEATURES, 'transformed_columns': len(state['transformed_feature_names']), 'source_grouping': state['source_feature_groups'], 'base_value': base,
        'background': {'year': 2013, 'n': 128, 'seed': PROTOCOL['background_seed'], 'membership_sha256': b.membership_digest(ordinal[bg_index]), 'predictor_csv_sha256': hashlib.sha256(bg.to_csv(index=False).encode()).hexdigest()},
        'queries': {'n': 32, '2013': 16, '2014': 16, 'membership_sha256': b.membership_digest(ordinal[q_index]), 'disjoint_from_background': True, 'seed': PROTOCOL['verification_seed']},
        'coalition_count_per_query': 64, 'hybrid_rows_per_query': 8192, 'permutations_per_query': 720,
        'coalition_sha256': b.digest_array(games), 'attribution_sha256': b.digest_array(phi), 'positive_probability_sha256': b.digest_array(outputs),
        'numerical_errors': errors, 'first_pass_untraced': timing(result['coalition_and_attribution_seconds']), 'repeat_untraced': timing(repeat['coalition_and_attribution_seconds']),
        'complete_explanation_32_query_wall_seconds': {'first': first_complete_wall, 'repeat': repeat_complete_wall, 'repeat_average_per_query': repeat_complete_wall / 32},
        'timing_boundary': 'Coalition construction, original normalisation/preprocessing, all 8192 probability evaluations and subset arithmetic; direct single-query output/base checks and fixed-asset loading excluded from per-query timer. CPU resource total includes repeat, four separate-coalition checks, permutations and separate traced memory probe.',
        'normalisation_and_prediction_32_row_batch_seconds': inference_batch_seconds,
        'resources': {'python_tracemalloc_peak_bytes_four_query_probe': memory_peak, 'process_before': memory_before, 'process_after': memory_after, 'verification_cpu_seconds': cpu_seconds, 'threadpools_inside_limit': pools},
        'proposed_absolute_tolerance': 1e-10, 'tolerance_approved_for_f6': False, 'global_explanation': False,
        'records_individual_probabilities_and_attributions_exported': False, 'demonstration_catalogue_created': False}
    save(out / 'shap_feasibility.json', shap)
    # Compare already frozen policies; do NOT call a threshold-selection routine.
    improvements = HISTORY / 'improvement_2026-10-15'
    comparisons = {}
    for feature_set in ['F4', 'F6']:
        key = f'LogisticRegression_{feature_set}_unweighted'
        records = [next(r for r in json.loads((improvements / f'outputs/{r}/validation_results.json').read_text()) if r['configuration'] == key) for r in ['run1', 'run2']]
        frozen = [json.loads((improvements / f'outputs/{r}/frozen_decisions.json').read_text())['specifications'][key] for r in ['run1', 'run2']]
        dev.require(frozen[0] == frozen[1], 'Ambiguous historical frozen policy')
        dev.require(records[0]['thresholds'] == frozen[0]['thresholds'], 'Frozen policy/validation mismatch')
        for field in ['probability_metrics', 'operating_points', 'reliability']:
            dev.require(records[0][field] == records[1][field], 'Historical comparison evidence differs')
        rec = records[0]
        comparisons[feature_set] = {k: rec[k] for k in ['probability_metrics', 'operating_points', 'reliability', 'thresholds']}
        comparisons[feature_set]['policies_are_historical_comparison_only'] = True
        if feature_set == 'F6':
            recalculated = {'roc_auc': phases['development_2014']['metrics']['roc_auc'], 'average_precision': phases['development_2014']['metrics']['pr_auc_average_precision'],
                'brier_score': float(brier_score_loss(y[validation], p)), 'log_loss': float(log_loss(y[validation], p)), 'probability_sha256': b.digest_array(p.astype('<f8')), 'n': len(validation)}
            dev.require(recalculated == rec['probability_metrics'], 'F6 probability-quality replay differs')
            for policy, threshold in frozen[0]['thresholds'].items():
                actual = operating(y[validation], p, threshold); old = rec['operating_points'][policy]
                dev.require(all(actual[k] == old[k] for k in ['tn', 'fp', 'fn', 'tp', 'class_sha256']), 'F6 frozen-policy class replay differs')
            comparisons[feature_set]['probability_quality_and_all_frozen_class_digests_replayed'] = True
    save(out / 'existing_f4_f6_comparison.json', comparisons)
    dev.require({k: dev.sha(v['path']) for k, v in receipt.items()} == controls, 'Control mutation')
    dev.require({p.name: dev.sha(p) for p in [dev.MEMBER, dev.RAW]} == hashes, 'Development file mutation')
    save(out / 'preservation.json', {'controls_unchanged': True, 'development_files_unchanged': True, 'data_hashes': hashes, 'no_reserved_data_access': True})
    save(out / 'failures.json', [])
    emit('PASS bundle round-trip, all SIX probability source groups, 64 coalitions, 720 permutations, fresh-repeat and existing-policy replay. STOP research only.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--run', choices=['run1', 'run2'], required=True)
    args = parser.parse_args()
    main(args.run)
