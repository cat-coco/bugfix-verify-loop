"""Local planner and evidence-gate regression tests. No Java service required."""
import unittest
from copy import deepcopy
from planner import HOME, load, generate, discover, verify_design, FIELDS
from run_demo import inspect

class PlannerChecks(unittest.TestCase):
    def setUp(self):
        self.facts={'callers':['preview','settle'],'comparisons':[['cents','GREATER_THAN','10000']]}
        self.issue=load(HOME/'model/issue.json')
        self.rules=load(HOME/'model/business.json')
        self.history=load(HOME/'model/prior.json')
        self.plan=self.make()
        self.suite=generate(self.plan,self.issue)
    def make(self, thresholds=()):
        return discover(self.facts,self.issue,self.rules,self.history,thresholds)
    def gaps(self):
        return verify_design(self.plan,self.suite,self.issue)
    def test_rule_conflict(self):
        self.rules['decision_table'].append({'id':'extra','when':{},'fee':0})
        with self.assertRaisesRegex(ValueError,'ambiguous'): self.make()
    def test_missing_rule(self):
        self.rules['decision_table'].pop()
        with self.assertRaisesRegex(ValueError,'uncovered'): self.make()
    def test_discovered_caller(self):
        self.facts['callers'].append('retry')
        with self.assertRaisesRegex(ValueError,'caller'): self.make()
    def test_budget(self):
        self.issue['max_cases']=24
        with self.assertRaisesRegex(ValueError,'budget'): self.make()
    def test_missing_case(self):
        self.suite['verifies'].pop()
        self.assertIn('missing V025',self.gaps())
    def test_duplicate_case(self):
        self.suite['verifies'].append(self.suite['verifies'][0])
        self.assertIn('duplicate case',self.gaps())
    def test_optional(self):
        self.suite['verifies'][-1]['required']=False
        self.assertIn('role V025',self.gaps())
    def test_text_without_check(self):
        self.suite['verifies'][0]['verify']['pass'].pop(2)
        self.assertIn('assertions V001',self.gaps())
    def test_merge_preserves_ids(self):
        revised=self.make([500000])
        self.assertEqual(len(revised),48)
        self.assertEqual(generate(revised[:25],self.issue),self.suite)
        self.assertEqual(revised[24]['sources'],['H1','patch-threshold:500000'])
    def test_no_history_boundary_still_found(self):
        self.history=[]
        self.assertEqual(len(self.make()),24)
        self.assertEqual(len(self.make([500000])),48)
    def test_baseline_must_be_business_failure(self):
        case=self.plan[0]
        checks=[dict(target=f,op='eq',actual=a,expected=e,passed=a==e,missing=False)
                for f,a,e in zip(FIELDS,[500,1,60,9940],case['after'])]
        report={'suite_id':'FEE-DEMO','changed_during_run':[],'suite_sha256':'x','context_sha256':'y',
                'gate':'FAIL','results':[dict(id='V001',status='FAIL',required=True,category='fix',assertions=checks)]}
        with self.assertRaisesRegex(ValueError,'baseline signature'): inspect(report,[case],'original',{'verify-suite.json':'x','context.json':'y'})
    def test_wrong_evidence_digest(self):
        with self.assertRaisesRegex(ValueError,'digest'):
            inspect(dict(suite_id='FEE-DEMO',changed_during_run=[],suite_sha256='a',context_sha256='b'),
                    self.plan,'original',{'verify-suite.json':'c','context.json':'b'})
if __name__=='__main__':
    unittest.main()
