import common as c
from common import ROOT
import time,numpy as np
import f6_shap
out=ROOT/'analysis/evidence/pilot.json';c.require(not out.exists(),'Preserve pilot evidence')
c.require((ROOT/'ANALYSIS_PROTOCOL.md').exists(),'Predeclared protocol required')
t=time.perf_counter();population,ordinal,hashes=c.load_2013();e=c.engine();q=c.queries(population,c.draw()[:8])
result=f6_shap.explain_verified(e.pipeline,e.background,q,tolerance=1e-10)
seconds=result['coalition_and_attribution_seconds'];conservative=max(float(seconds.max()),2*float(np.median(seconds)))
choices=[n for n in [512,256,128] if n*conservative<=60]
c.require(bool(choices),'Runtime bound exceeded; stop for review')
n=choices[0]
receipt={'analysis_id':c.ID,'protocol_sha256':c.sha(ROOT/'ANALYSIS_PROTOCOL.md'),'seed':c.SEED,'population_n':18406,'pilot_n':8,'chosen_n':n,
    'seconds_per_record':seconds.tolist(),'conservative_seconds_per_record':conservative,'projected_main_explanation_seconds':conservative*n,
    'per_run_budget_seconds':60,'choice_rule':'Largest of 512/256/128 with max(pilot max, 2*pilot median)*n <=60 seconds',
    'max_reconstruction_error':float(result['reconstruction_errors'].max()),'source_hashes':hashes,'wall_seconds_including_load':time.perf_counter()-t,'memory':c.memory(),
    'fitting':False,'labels_ingested':False,'scores_used_for_selection':False}
c.write(out,receipt);print(c.canonical(receipt).decode())
