"""Exact source-feature Shapley enumeration against a finite empirical background.

No SHAP package dependency: explicit, auditable 4-player formula on probability output.
"""
import itertools,math,time
import numpy as np
import pandas as pd
from research_inference import FEATURES,predict

def validate_inputs(background,queries):
    if list(background.columns)!=FEATURES or list(queries.columns)!=FEATURES:raise ValueError('Exact F4 grouping required')
    if not len(background) or not len(queries):raise ValueError('Nonempty approved development inputs required')

def coalition_values(pipe,background,query,separate=False):
    blocks=[]
    for mask in range(16):
        block=background.copy()
        for i,col in enumerate(FEATURES):
            if mask&(1<<i):block[col]=query[col]
        blocks.append(block)
    if separate:return np.array([predict(pipe,block).mean() for block in blocks])
    return predict(pipe,pd.concat(blocks,ignore_index=True)).reshape(16,len(background)).mean(axis=1)

def subset_attributions(values):
    phi=np.zeros(4,dtype=np.float64)
    for i in range(4):
        for mask in range(16):
            if not mask&(1<<i):
                n=mask.bit_count();weight=math.factorial(n)*math.factorial(3-n)/math.factorial(4)
                phi[i]+=weight*(values[mask|(1<<i)]-values[mask])
    return phi

def permutation_attributions(values):
    phi=np.zeros(4,dtype=np.float64)
    for order in itertools.permutations(range(4)):
        mask=0
        for i in order:
            next_mask=mask|(1<<i);phi[i]+=values[next_mask]-values[mask];mask=next_mask
    return phi/24

def explain(pipe,background,queries):
    validate_inputs(background,queries)
    values=[];contributions=[];durations=[]
    for _,query in queries.iterrows():
        start=time.perf_counter();v=coalition_values(pipe,background,query)
        contributions.append(subset_attributions(v));values.append(v);durations.append(time.perf_counter()-start)
    return np.array(values),np.array(contributions),np.array(durations)
