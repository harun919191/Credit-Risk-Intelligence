"""Synthetic guard tests and independent metric/aggregate checks; no protected rows."""
import unittest
import numpy as np
import pandas as pd
import baseline as b

class Guards(unittest.TestCase):
    def setUp(self):
        self.cfg=b.read_config()
        self.frame=pd.DataFrame({'annual_inc':['10','20','30','40'],'emp_length':['n/a','< 1 year','10+ years','1 year'],
            'home_ownership':['RENT','OWN','RENT','MORTGAGE'],'purpose':['car','other','car','other']})

    def test_path_and_projection_fail_closed(self):
        with self.assertRaises(ValueError): b.allowed_read(b.BASE/'unapproved.csv',b.RAW_COLUMNS)
        with self.assertRaises(ValueError): b.allowed_read(b.MEMBER,['target'])

    def test_exact_allowlist_blocks_target_and_metadata(self):
        for col in ['loan_status','target','issue_d','grade','unexpected']:
            with self.assertRaises(ValueError): b.normalise(self.frame.assign(**{col:'1'}),b.FEATURES[:4])

    def test_missing_employment_is_separate_from_short_and_top_band(self):
        f=b.normalise(self.frame,b.FEATURES[:4])
        self.assertEqual(list(f.emp_length),['__MISSING__','< 1 year','10+ years','1 year'])

    def test_absolute_month_and_zero_are_preserved(self):
        f=self.frame.copy()
        for c in b.FEATURES[4:]: f[c]='0'
        f['earliest_cr_line']=['Jan-1950','Dec-2000','n/a','Feb-1999']
        n=b.normalise(f,b.FEATURES)
        self.assertEqual(n.earliest_cr_line.iloc[0],1950*12)
        self.assertEqual(n.earliest_cr_line.iloc[1],2000*12+11)
        self.assertTrue(np.isnan(n.earliest_cr_line.iloc[2]))
        self.assertEqual(n.dti.iloc[0],0)

    def test_training_only_medians_scaler_and_unseen_category(self):
        train=b.normalise(self.frame,b.FEATURES[:4]); train.loc[0,'annual_inc']=np.nan
        pipe=b.make_pipeline('LogisticRegression',b.FEATURES[:4],self.cfg)
        pipe.fit(train,np.array([0,1,0,1]))
        self.assertTrue(b.audit_preprocessing(pipe,train,b.FEATURES[:4])['median_training_only_verified'])
        validation=train.iloc[:1].copy(); validation.loc[0,'annual_inc']=1e12
        validation.loc[0,'purpose']='NOVEL_PURPOSE'
        before=pipe.named_steps['preprocess'].named_transformers_['numeric'].named_steps['imputer'].statistics_.copy()
        probs=pipe.predict_proba(validation)
        self.assertTrue(np.isfinite(probs).all())
        np.testing.assert_array_equal(before,pipe.named_steps['preprocess'].named_transformers_['numeric'].named_steps['imputer'].statistics_)
        encoder=pipe.named_steps['preprocess'].named_transformers_['categorical']
        self.assertNotIn('NOVEL_PURPOSE',encoder.categories_[2])
        # A deliberately contaminated fit must be detected by the audit.
        poisoned=b.make_pipeline('LogisticRegression',b.FEATURES[:4],self.cfg)
        poisoned.fit(pd.concat([train,validation],ignore_index=True),np.array([0,1,0,1,1]))
        with self.assertRaises(ValueError): b.audit_preprocessing(poisoned,train,b.FEATURES[:4])

    def test_independent_metrics_with_ties_and_threshold_boundary(self):
        y=np.array([0,1,1,0,1,0]); p=np.array([.1,.5,.5,.8,.9,.2])
        result=b.metric_values(y,p,.5)
        positive=p[y==1]; negative=p[y==0]
        rank_auc=np.mean([float(a>z)+.5*float(a==z) for a in positive for z in negative])
        ap=0.; previous_recall=0.
        for threshold in sorted(set(p),reverse=True):
            positive_predictions=p>=threshold
            tp=int(((y==1)&positive_predictions).sum())
            recall=tp/int(y.sum()); precision=tp/int(positive_predictions.sum())
            ap+=(recall-previous_recall)*precision; previous_recall=recall
        self.assertAlmostEqual(result['roc_auc'],rank_auc)
        self.assertAlmostEqual(result['pr_auc_average_precision'],ap)
        self.assertEqual(result['confusion_matrix'],[[2,1],[0,3]])
        self.assertEqual(result['precision'],.75)
        self.assertEqual(result['recall'],1.)

    def test_no_positive_predictions_defined(self):
        r=b.metric_values(np.array([0,1]),np.array([.1,.2]),.5)
        self.assertEqual(r['precision'],0.)
        self.assertEqual(r['recall'],0.)
        self.assertEqual(r['f1'],0.)

    def test_nonfinite_library_default_does_not_relax_metric_serialisation(self):
        import json
        parameters=b.export_parameters({'missing':np.nan,'max_depth':4})
        self.assertIn('NaN',parameters['missing'])
        json.dumps(parameters,allow_nan=False)
        with self.assertRaises(ValueError): json.dumps({'roc_auc':float('nan')},allow_nan=False)

if __name__=='__main__': unittest.main(verbosity=2)
