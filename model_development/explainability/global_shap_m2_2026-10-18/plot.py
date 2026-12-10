"""Standalone scientific figures from aggregate data only; isolated plotting environment."""
from pathlib import Path
import sys,os,json,hashlib,importlib.metadata
ROOT=Path(__file__).resolve().parent
BACKEND=ROOT.parents[2]/'credit_risk_intelligence/backend'
SUMMARY=ROOT/'backend/global_assets/summary.json'
if not SUMMARY.is_file():
    raise FileNotFoundError(f'Missing controlled historical summary: {SUMMARY}')
sys.path.insert(0,str(BACKEND));import integration_bootstrap
sys.path.insert(0,str(ROOT/'analysis/.plot_runtime'))
os.environ['MPLCONFIGDIR']=str(ROOT/'analysis/.mplconfig')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
s=json.loads(SUMMARY.read_text(encoding='utf8'))
features=sorted(s['features'],key=lambda v:-v['mean_abs_pp'])
labels={'annual_inc':'Annual income','emp_length':'Employment length','home_ownership':'Home ownership','purpose':'Loan purpose','loan_amnt':'Final accepted loan amount','dti':'Historical-style DTI'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'svg.hashsalt':s['analysis_id']})
fig,(ax,bx)=plt.subplots(1,2,figsize=(12,5),gridspec_kw={'width_ratios':[1.1,1]},layout='constrained')
y=np.arange(6);names=[labels[r['feature']] for r in features];absolute=[r['mean_abs_pp'] for r in features];signed=[r['mean_signed_pp'] for r in features]
ax.barh(y,absolute,color='#23796e');ax.set_yticks(y,names);ax.invert_yaxis();ax.set_xlim(left=0,right=max(absolute)*1.3);ax.set_xlabel('Mean absolute contribution (probability pp)');ax.set_title('Magnitude across the fixed sample',loc='left',weight='bold')
for i,v in enumerate(absolute):ax.text(v+max(absolute)*.025,i,f'{v:.3f}',va='center')
bx.barh(y,signed,color=['#a26020' if v>=0 else '#176b65' for v in signed]);bx.set_yticks(y,names);bx.invert_yaxis();bx.axvline(0,color='#526270',linewidth=.8);bx.set_xlabel('Mean signed contribution (probability pp)');bx.set_title('Directional average; effects can cancel',loc='left',weight='bold');bx.margins(x=.25)
fig.suptitle('LR+F6 exact probability-scale Shapley — 512 sampled 2013 development records',fontsize=13,weight='bold')
for suffix in ['png','pdf','svg']:fig.savefig(ROOT/f'figures/global_magnitude_direction.{suffix}',dpi=180,bbox_inches='tight')
plt.close(fig)
fig,ax=plt.subplots(figsize=(11,5.5),layout='constrained')
for i,row in enumerate(features):
    ax.plot([row['min_pp'],row['max_pp']],[i,i],color='#9babb4',lw=1)
    ax.plot([row['p05_pp'],row['p95_pp']],[i,i],color='#176b65',lw=3)
    ax.add_patch(Rectangle((row['p25_pp'],i-.16),row['p75_pp']-row['p25_pp'],.32,facecolor='#23796e',alpha=.35,edgecolor='#176b65'))
    ax.plot([row['median_pp'],row['median_pp']],[i-.22,i+.22],color='#1c2d3a',lw=2)
ax.axvline(0,color='#a26020',linestyle='--',linewidth=1);ax.set_yticks(y,names);ax.invert_yaxis();ax.set_xlabel('Signed contribution to class-1 probability (percentage points)')
ax.set_title('Contribution distributions — common scale, no raw feature-value colouring',loc='left',weight='bold')
fig.suptitle('512 random 2013 training-year records; min–max / 5th–95th / IQR / median',fontsize=12)
for suffix in ['png','pdf','svg']:fig.savefig(ROOT/f'figures/global_distributions.{suffix}',dpi=180,bbox_inches='tight')
plt.close(fig)
versions={n:importlib.metadata.version(n) for n in ['matplotlib','numpy','contourpy','cycler','fonttools','kiwisolver','pillow','pyparsing','packaging']}
(ROOT/'figures/plot_environment.json').write_text(json.dumps({'versions':versions,'aggregate_source_sha256':hashlib.sha256(SUMMARY.read_bytes()).hexdigest(),'model_executed':False,'source_records_loaded':False},indent=2),encoding='utf8')
print(json.dumps({'figures_written':6,'plotting_versions':versions}))
