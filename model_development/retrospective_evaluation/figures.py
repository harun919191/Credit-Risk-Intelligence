"""Three fixed common-population exhibits; no scores/threshold arrays exported."""
from common import *
import numpy as np
def create(y,probabilities,results):
    sys.path.append(str(OUT/'plot_dependencies')) # Plot-only packages; frozen model paths retain precedence.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from sklearn.metrics import roc_curve,precision_recall_curve
    from metrics import reliability
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,'axes.labelsize':10,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white','figure.facecolor':'white'})
    palette={'F6':'#145A8D','F4':'#B96320'};styles={'F6':'-','F4':'--'}
    def save(fig,name):
        for ext in ['png','pdf']:fig.savefig(OUT/(name+'.'+ext),dpi=300,bbox_inches='tight')
        plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.5),layout='constrained')
    for k,p in probabilities.items():
        fpr,tpr,_=roc_curve(y,p);precision,recall,_=precision_recall_curve(y,p)
        axes[0].plot(fpr,tpr,color=palette[k],ls=styles[k],lw=1.9,label=f"{k}: ROC-AUC {results[k]['roc_auc']:.3f}")
        axes[1].plot(recall,precision,color=palette[k],ls=styles[k],lw=1.9,label=f"{k}: AP {results[k]['average_precision']:.3f}")
    axes[0].plot([0,1],[0,1],':',color='#666666',label='Random ranking')
    axes[1].axhline(float(y.mean()),ls=':',color='#666666',label=f'Prevalence {y.mean():.3f}')
    for ax,xlabel,ylabel,title in zip(axes,['False-positive rate','Recall'],['True-positive rate','Precision'],['ROC comparison','Precision–recall comparison']):
        ax.set(xlim=(0,1),ylim=(0,1),xlabel=xlabel,ylabel=ylabel,title=title);ax.grid(alpha=.18);ax.legend(loc='best',fontsize=9)
    fig.suptitle(f'Selected 2015 common assessable population · n = {len(y):,}\nFrozen uncalibrated Logistic Regression; retrospective evaluation',fontsize=12)
    save(fig,'figure_1_common_roc_pr')
    fig,axes=plt.subplots(1,2,figsize=(10.8,4.5),layout='constrained')
    vmax=max(max(results[k][n] for n in ['tn','fp','fn','tp']) for k in probabilities)
    for ax,k in zip(axes,probabilities):
        r=results[k];matrix=np.array([[r['tn'],r['fp']],[r['fn'],r['tp']]])
        ax.imshow(matrix,cmap='Blues',vmin=0,vmax=vmax)
        for (i,j),n in np.ndenumerate(matrix):ax.text(j,i,f'{n:,}',ha='center',va='center',fontsize=15,color='white' if n>vmax*.55 else '#15243A')
        ax.set(xticks=[0,1],yticks=[0,1],xticklabels=['0 · Not flagged','1 · Review flagged'],yticklabels=['0 · Fully Paid','1 · Charged Off'],xlabel='Predicted class',ylabel='Actual outcome',title=f"{k} · threshold {r['threshold']:.8f}")
    fig.suptitle(f'Frozen-threshold outcomes · common n = {len(y):,}\nReview flags support humans; they are not lending decisions',fontsize=12)
    save(fig,'figure_2_common_confusion')
    fig,axes=plt.subplots(1,2,figsize=(11.5,4.5),layout='constrained',gridspec_kw={'width_ratios':[1.2,1]})
    rows=[]
    for k,p in probabilities.items():
        bins=reliability(y,p,'C_common',k);rows.extend(bins);nonempty=[r for r in bins if r['n']]
        axes[0].plot([r['mean_probability'] for r in nonempty],[r['observed_charge_off_rate'] for r in nonempty],color=palette[k],ls=styles[k],marker='o' if k=='F6' else 's',label=k,lw=1.8)
    axes[0].plot([0,1],[0,1],':',color='#666666',label='Perfect reliability')
    axes[0].set(xlim=(0,1),ylim=(0,1),xlabel='Mean estimated probability in bin',ylabel='Observed Charged Off proportion',title='Descriptive reliability · ten fixed bins');axes[0].grid(alpha=.18);axes[0].legend()
    axes[1].axis('off');headers=['Probability bin','F6 n','F4 n'];cells=[]
    for b in range(10):
        label=f'[{b/10:.1f}, {(b+1)/10:.1f}'+(']' if b==9 else ')')
        cells.append([label]+[f"{next(r['n'] for r in rows if r['model']==k and r['bin']==b+1):,}" for k in probabilities])
    table=axes[1].table(cellText=cells,colLabels=headers,loc='center',cellLoc='right',colLoc='right');table.auto_set_font_size(False);table.set_fontsize(9);table.scale(1,1.5);axes[1].set_title('Bin counts (empty bins omitted from curve)')
    fig.suptitle(f'Uncalibrated probabilities · common n = {len(y):,}\nEqual-width bins are descriptive; no recalibration fitted',fontsize=12)
    save(fig,'figure_3_common_reliability')
    return rows
