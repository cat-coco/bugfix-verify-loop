import json
from pathlib import Path
import unittest
from check_currency import check
from convert import parse,ENDPOINT

class SampleTests(unittest.TestCase):
    def setUp(self):
        self.cid='EXL040203_096'
        def read(where):
            return json.loads((Path(__file__).parent/'examples'/where/(self.cid+'.json')).read_text(encoding='utf-8'))
        self.fixture=read('oracle')
        self.o=read('preserved')
    def result(self):
        return check(self.cid,'INSERT_ROW',ENDPOINT,self.fixture,self.o)['status']
    def test_other_order(self):
        self.assertEqual(self.result(),'PASS')
    def test_swapped(self):
        a,b=self.o['sources']
        a['currency'],b['currency']=b['currency'],a['currency']
        self.assertEqual(self.result(),'FAIL')
    def test_no_row(self):
        self.o['sources']=[]
        self.assertEqual(self.result(),'FAIL')
    def test_lost_row(self):
        self.o['sources'].pop()
        self.assertEqual(self.result(),'FAIL')
    def test_missing_currency(self):
        del self.o['sources'][1]['currency']
        self.assertEqual(self.result(),'FAIL')
    def test_dup_key(self):
        self.o['sources']*=2
        self.assertEqual(self.result(),'BLOCKED')
    def test_nondiscriminating(self):
        self.fixture['original_by_key']={'src-1':'USD','src-2':'USD'}
        self.assertEqual(self.result(),'BLOCKED')
    def test_wrong_mode(self):
        self.o['displayType']='NEW_SHEET'
        self.assertEqual(self.result(),'BLOCKED')
    def test_default(self):
        self.fixture['request_currency']=self.o['request_currency']='CNY'
        self.assertEqual(self.result(),'BLOCKED')
    def test_export(self):
        cases=Path(__file__).with_name('cases.md').read_text(encoding='utf8')
        escaped='\n'.join(('\\' if l.startswith(('#','-')) else '')+l+'\\' for l in cases.splitlines())
        for txt in (cases,escaped):
            records=parse(txt)
            self.assertEqual([(r['id'],r['mode'],r['gaps']) for r in records],
                             [(self.cid,'INSERT_ROW',[]),('EXL040203_097','NEW_SHEET',[])])
        self.assertTrue(parse(cases.replace('不需要做处理','须统一转换'))[0]['gaps'])
        self.assertTrue(parse(cases.replace('传非DefaultCurrency','传DefaultCurrency'))[1]['gaps'])

if __name__=='__main__': unittest.main()
