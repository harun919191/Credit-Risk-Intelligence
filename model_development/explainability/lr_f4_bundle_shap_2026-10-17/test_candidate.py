import sys
sys.dont_write_bytecode=True
import unittest,itertools
import run as r
import numpy as np
import pandas as pd
from test_baseline import Guards
import research_inference as inference
import exact_probability_shap as s

class CandidateChecks(unittest.TestCase):
    def test_resource_measurement_native_handle(self):
        measured=r.process_memory()
        if r.os.name=='nt':
            self.assertTrue(measured['available'])
            self.assertGreater(measured['resident_bytes'],0)

    def test_dataset_projection_fails_closed(self):
        with self.assertRaises(ValueError):r.projected_read(r.BASE/'unapproved.csv',inference.FEATURES)
        with self.assertRaises(ValueError):r.projected_read(r.b.RAW,inference.FEATURES+['grade'])

    def test_historical_adapter_preserves_unknown_and_missing_without_runtime_approval(self):
        x=pd.DataFrame({'annual_inc':['10000',None,' 20000 '],'emp_length':['n/a','< 1 year','10+ years'],
            'home_ownership':['OTHER','RENT','OWN'],'purpose':['unseen_purpose','other','car']})
        pd.testing.assert_frame_equal(inference.normalise(x),r.b.normalise(x,inference.FEATURES))
        self.assertEqual(inference.normalise(x).emp_length.iloc[0],'__MISSING__')
        with self.assertRaises(ValueError):inference.normalise(x.assign(target=1))

    def test_exact_shap_additive_interaction_symmetry_and_dummy(self):
        values=np.array([.1+.2*bool(mask&1)+.3*bool(mask&2)+.12*bool(mask&1 and mask&2) for mask in range(16)])
        phi=s.subset_attributions(values)
        np.testing.assert_allclose(phi,[.26,.36,0,0],rtol=0,atol=1e-15)
        np.testing.assert_allclose(phi,s.permutation_attributions(values),rtol=0,atol=1e-15)
        self.assertAlmostEqual(values[0]+phi.sum(),values[15])

    def test_real_probability_function_and_source_group_completeness_synthetic(self):
        x=pd.DataFrame({'annual_inc':[str(10000+1000*i) for i in range(8)],'emp_length':['n/a','1 year']*4,
            'home_ownership':['OWN','RENT']*4,'purpose':['car','other']*4})
        pipe=r.b.make_pipeline('LogisticRegression',inference.FEATURES,r.b.read_config())
        pipe.fit(inference.normalise(x),np.array([0,1,0,1,0,1,0,1]))
        values,phi,_=s.explain(pipe,x.iloc[:4],x.iloc[4:])
        direct=inference.predict(pipe,x.iloc[4:]);base=inference.predict(pipe,x.iloc[:4]).mean()
        np.testing.assert_allclose(base+phi.sum(axis=1),direct,rtol=0,atol=1e-14)
        state=r.fitted_state(pipe)
        self.assertEqual(set(state['source_feature_groups']),set(inference.FEATURES))
        self.assertEqual(sum(map(len,state['source_feature_groups'].values())),len(state['transformed_feature_names']))
        bad=x.assign(loan_status='Fully Paid')
        with self.assertRaises(ValueError):s.validate_inputs(bad,x)

if __name__=='__main__':unittest.main(verbosity=2)
