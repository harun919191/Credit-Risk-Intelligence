"""Synthetic checks plus the eight original tests, imported without bytecode writes."""
import sys
sys.dont_write_bytecode=True
import unittest
import improve as m
import numpy as np
from test_baseline import Guards

class ImprovementChecks(unittest.TestCase):
    def setUp(self):self.cfg=m.read_config()

    def test_capacity_ties_and_nearest_threshold(self):
        y=np.array([0,1,0,1,0,0,1,0,0,0]);p=np.array([.9,.8,.8,.7,.6,.5,.4,.3,.2,.1])
        config=dict(self.cfg,capacity_targets=[.2])
        t=m.thresholds(y,p,config)['review_20pct']
        self.assertEqual(t,.9) # 10% and 30% equally close: choose higher threshold.

    def test_f2_threshold_independent_bruteforce(self):
        y=np.array([0,1,1,0,0,1]);p=np.array([.1,.8,.6,.7,.4,.3])
        actual=m.thresholds(y,p,self.cfg)['max_F2']
        pairs=[]
        for t in sorted(set(p),reverse=True):
            pred=p>=t;tp=sum((y==1)&pred);fp=sum((y==0)&pred);fn=sum((y==1)&~pred)
            pairs.append((5*tp/(5*tp+4*fn+fp),t))
        self.assertEqual(actual,max(pairs)[1])

    def test_weight_ratio_uses_passed_training_labels(self):
        a=m.model_cfg('XGBoost','weighted',np.array([0,0,0,1]))
        z=m.model_cfg('XGBoost','weighted',np.array([0,1,1,1]))
        self.assertEqual(a['models']['XGBoost']['scale_pos_weight'],3.)
        self.assertEqual(z['models']['XGBoost']['scale_pos_weight'],1/3)
        self.assertEqual(m.model_cfg('LogisticRegression','weighted',np.array([0,1]))['models']['LogisticRegression']['class_weight'],'balanced')
        self.assertEqual(m.model_cfg('RandomForest','weighted',np.array([0,1]))['models']['RandomForest']['class_weight'],'balanced_subsample')
        self.assertIsNone(m.b.read_config()['models']['LogisticRegression']['class_weight'])

    def test_overlap_rejected_before_fit(self):
        with self.assertRaises(ValueError):
            m.fit_predict('LogisticRegression','weighted',[],None,np.array([0,1]),np.array([0]),np.array([0]),np.array([1,2]),[],'synthetic')

    def test_independent_probability_and_operating_metrics(self):
        y=np.array([0,1,1,0]);p=np.array([.1,.8,.4,.7])
        q=m.probability_metrics(y,p);op=m.operating_metrics(y,p,.5)
        self.assertAlmostEqual(q['brier_score'],(.01+.04+.36+.49)/4)
        self.assertAlmostEqual(q['log_loss'],-np.mean(np.log([.9,.8,.4,.3])))
        self.assertEqual(op['confusion_matrix'],[[1,1],[1,1]])
        self.assertEqual(op['f2'],.5);self.assertEqual(op['flagged_pct'],50.)

    def test_reliability_edges_and_empty_bins(self):
        r=m.reliability(np.array([0,1]),np.array([0.,1.]))
        self.assertEqual(sum(z['n'] for z in r['bins']),2)
        self.assertEqual(r['bins'][-1]['n'],1)
        self.assertIsNone(r['bins'][1]['observed_rate'])
        self.assertEqual(r['ece_equal_width'],0.)

    def test_float32_brier_uses_consistent_float64_arithmetic(self):
        y=np.array([0,1,1,0]);p=np.array([.1,.8,.4,.7],dtype=np.float32)
        q=m.probability_metrics(y,p)
        self.assertAlmostEqual(q['brier_score'],np.mean((p.astype(np.float64)-y)**2),places=14)

    def test_sigmoid_monotonicity_and_extreme_probabilities(self):
        p=np.array([0.,.2,.5,.8,1.]);mapping={'slope':.5,'intercept':-1.}
        result=m.apply_sigmoid(p,mapping,self.cfg)
        self.assertTrue(np.isfinite(result).all());self.assertTrue((np.diff(result)>0).all())
        self.assertEqual(len(result),len(p))

    def test_frozen_threshold_applied_without_capacity_recalculation(self):
        train_y=np.array([0,1]*10);train_p=np.linspace(.01,.99,20)
        threshold=m.thresholds(train_y,train_p,self.cfg)['review_10pct']
        shifted_p=np.full(10,.999)
        output=m.operating_metrics(np.array([0,1]*5),shifted_p,threshold)
        self.assertEqual(output['flagged_pct'],100.)
        self.assertEqual(output['threshold'],threshold)

if __name__=='__main__':unittest.main(verbosity=2)
