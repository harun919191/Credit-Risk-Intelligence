"""Focused guard, mathematical and packaged-inference tests; never fits a model."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1] / 'baselines/baseline_2026-10-15/.runtime'))
import copy
import json
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import research_inference as inference
import exact_probability_shap as exact
import development as dev
from threadpoolctl import threadpool_limits

def fixture():
    # Synthetic software inputs, not historical/demo cases and never exported.
    return pd.DataFrame([[50000.0, 'n/a', 'RENT', 'debt_consolidation', 12000.0, 18.5]], columns=inference.FEATURES)

class GuardsAndMath(unittest.TestCase):
    def test_unapproved_dataset_rejected_before_read(self):
        with patch.object(pd, 'read_csv') as read:
            with self.assertRaises(ValueError): dev.projected_read(BASE / 'not-approved.csv', dev.RAW_COLUMNS)
            with self.assertRaises(ValueError): dev.projected_read(dev.RAW, ['loan_status'])
            read.assert_not_called()

    def test_exact_predictor_allowlist_and_order(self):
        for frame in [fixture()[inference.FEATURES[::-1]], fixture().drop(columns='dti'), fixture().assign(loan_status='Charged Off'), fixture().assign(issue_d='not_a_predictor')]:
            with self.assertRaises(ValueError): inference.normalise(frame)

    def test_historical_numeric_and_missing_semantics(self):
        frame = fixture(); frame.loc[0, 'dti'] = 0
        result = inference.normalise(frame)
        self.assertEqual(result.emp_length.iloc[0], '__MISSING__'); self.assertEqual(result.dti.iloc[0], 0)
        frame.loc[0, 'annual_inc'] = np.inf
        with self.assertRaises(ValueError): inference.normalise(frame)

    def test_exact_six_player_additive_game_and_dummy(self):
        weights = np.array([.01, -.02, .03, .04, 0., .06])
        values = np.array([.2 + sum(weights[i] for i in range(6) if mask & (1 << i)) for mask in range(64)])
        np.testing.assert_allclose(exact.subset_attributions(values), weights, rtol=0, atol=1e-15)
        np.testing.assert_allclose(exact.permutation_attributions(values), weights, rtol=0, atol=1e-14)
        self.assertEqual(exact.subset_attributions(values)[4], 0.)

    def test_interaction_shared_between_original_source_players(self):
        values = np.array([.1 + (.2 if mask & 1 and mask & 32 else 0.) for mask in range(64)])
        expected = np.array([.1, 0, 0, 0, 0, .1])
        np.testing.assert_allclose(exact.subset_attributions(values), expected, rtol=0, atol=1e-15)

    def test_incomplete_nonfinite_games_rejected(self):
        for game in [np.zeros(16), np.full(64, np.nan), np.full(64, np.inf)]:
            with self.assertRaises(ValueError): exact.subset_attributions(game)
        with self.assertRaises(ValueError): exact.validate_inputs(fixture().iloc[:0], fixture())
        with self.assertRaises(ValueError): exact.validate_inputs(fixture().drop(columns='dti'), fixture())

    def test_proposed_schema_not_approved_and_no_extra_predictors(self):
        schema = json.loads((BASE / 'proposed_input_contract.schema.json').read_text())
        self.assertEqual(schema['required'], inference.FEATURES)
        self.assertFalse(schema['additionalProperties']); self.assertTrue(schema['x-no-runtime-approval'])
        self.assertEqual(schema['properties']['dti']['minimum'], 0)
        self.assertNotIn('maximum', schema['properties']['dti'])

class PackagedInference(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anchor = (BASE / 'MANIFEST_SHA256.txt').read_text().strip()
        cls.pipe, cls.manifest = inference.load_trusted_bundle(BASE / 'research_bundle', cls.anchor)

    def test_wrong_anchor_fails_before_deserialisation(self):
        with patch.object(inference.joblib, 'load') as load:
            with self.assertRaises(ValueError): inference.load_trusted_bundle(BASE / 'research_bundle', '0' * 64)
            load.assert_not_called()

    def test_asset_corruption_fails_before_deserialisation(self):
        class WrongDigest:
            def hexdigest(self): return '0' * 64
        with patch.object(inference.hashlib, 'file_digest', return_value=WrongDigest()), patch.object(inference.joblib, 'load') as load:
            with self.assertRaises(ValueError): inference.load_trusted_bundle(BASE / 'research_bundle', self.anchor)
            load.assert_not_called()

    def test_no_fit_in_probability_or_explanation_and_six_complete_groups(self):
        bg = pd.concat([fixture(), fixture().assign(annual_inc=80000, dti=0)], ignore_index=True)
        with patch.object(self.pipe, 'fit', side_effect=AssertionError('Fitting forbidden')), threadpool_limits(limits=1):
            result = exact.explain_verified(self.pipe, bg, fixture())
        self.assertEqual(result['contributions'].shape, (1, 6))
        self.assertEqual(result['source_features'], inference.FEATURES)
        self.assertEqual(result['probabilities'][0], inference.predict(self.pipe, fixture())[0])
        self.assertLessEqual(result['reconstruction_errors'].max(), 1e-10)

    def test_incomplete_or_bad_reconstruction_never_returns_result(self):
        with patch.object(exact, 'subset_attributions', return_value=np.full(6, np.nan)):
            with self.assertRaises(ValueError): exact.explain_verified(self.pipe, fixture(), fixture())
        with patch.object(exact, 'subset_attributions', return_value=np.ones(6)):
            with self.assertRaises(ValueError): exact.explain_verified(self.pipe, fixture(), fixture())

    def test_fitted_state_grouping_vocabulary_and_candidate_status(self):
        state = json.loads((BASE / 'research_bundle/fitted_state.json').read_text())
        self.assertEqual(len(state['transformed_feature_names']), 31)
        self.assertEqual(set(state['source_feature_groups']), set(inference.FEATURES))
        self.assertEqual(state['scaler_training_n'], 18406)
        self.assertEqual({k: len(v) for k, v in state['categorical_vocabularies'].items()}, {'emp_length': 12, 'home_ownership': 3, 'purpose': 13})
        self.assertFalse(self.manifest['release_approved']); self.assertFalse(self.manifest['servable'])
        self.assertIsNone(self.manifest['approved_operating_threshold'])
        self.assertEqual(self.manifest['calibration'], 'none')

if __name__ == '__main__': unittest.main(verbosity=2)
