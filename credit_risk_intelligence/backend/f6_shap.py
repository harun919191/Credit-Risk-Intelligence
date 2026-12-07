"""Explicit six-player Shapley game on the unchanged final probability function.

This research module needs an approved development background supplied by the guarded
runner. It cannot establish provenance from an arbitrary DataFrame by itself.
"""
import itertools
import math
import time
import numpy as np
import pandas as pd
from f6_inference import FEATURES, predict

PLAYERS = 6
COALITIONS = 1 << PLAYERS

def validate_inputs(background, queries):
    if list(background.columns) != FEATURES or list(queries.columns) != FEATURES:
        raise ValueError('Exactly six original source-feature groups required')
    if not len(background) or not len(queries):
        raise ValueError('Nonempty approved development background and queries required')

def coalition_values(pipe, background, query, separate=False):
    if list(background.columns) != FEATURES or list(query.index) != FEATURES or not len(background):
        raise ValueError('Invalid six-source coalition inputs')
    blocks = []
    for mask in range(COALITIONS):
        block = background.copy()
        for index, col in enumerate(FEATURES):
            if mask & (1 << index):
                block[col] = query[col]
        blocks.append(block)
    if separate:
        return np.array([predict(pipe, block).mean() for block in blocks])
    return predict(pipe, pd.concat(blocks, ignore_index=True)).reshape(COALITIONS, len(background)).mean(axis=1)

def subset_attributions(values):
    values = np.asarray(values, dtype=np.float64)
    if values.shape != (COALITIONS,) or not np.isfinite(values).all():
        raise ValueError('Incomplete or nonfinite coalition game')
    phi = np.zeros(PLAYERS, dtype=np.float64)
    for index in range(PLAYERS):
        for mask in range(COALITIONS):
            if not mask & (1 << index):
                size = mask.bit_count()
                weight = math.factorial(size) * math.factorial(PLAYERS - size - 1) / math.factorial(PLAYERS)
                phi[index] += weight * (values[mask | (1 << index)] - values[mask])
    return phi

def permutation_attributions(values):
    phi = np.zeros(PLAYERS, dtype=np.float64)
    for order in itertools.permutations(range(PLAYERS)):
        mask = 0
        for index in order:
            new_mask = mask | (1 << index)
            phi[index] += values[new_mask] - values[mask]
            mask = new_mask
    return phi / math.factorial(PLAYERS)

def explain(pipe, background, queries):
    validate_inputs(background, queries)
    games, contributions, seconds = [], [], []
    for _, query in queries.iterrows():
        start = time.perf_counter()
        game = coalition_values(pipe, background, query)
        phi = subset_attributions(game)
        seconds.append(time.perf_counter() - start)
        games.append(game)
        contributions.append(phi)
    return np.asarray(games), np.asarray(contributions), np.asarray(seconds)

def explain_verified(pipe, background, queries, tolerance=1e-10):
    """In-memory research result tied to direct single-request class-1 probabilities."""
    games, phi, seconds = explain(pipe, background, queries)
    outputs = np.array([predict(pipe, queries.iloc[[i]])[0] for i in range(len(queries))])
    base = float(predict(pipe, background).mean())
    error = np.abs(base + phi.sum(axis=1) - outputs)
    if not np.isfinite(phi).all() or not np.isfinite(error).all() or np.any(error > tolerance):
        raise ValueError('Incomplete or reconstruction-invalid probability explanation')
    return {'source_features': FEATURES.copy(), 'output_scale': 'positive_class_probability', 'base_value': base,
            'probabilities': outputs, 'contributions': phi, 'coalition_values': games,
            'reconstruction_errors': error, 'coalition_and_attribution_seconds': seconds}
