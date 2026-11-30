import unittest,sys,os,json,tempfile,pathlib
sys.path.insert(0,os.path.dirname(__file__))
import evaluator_schema as E
class Evaluator(unittest.TestCase):
    def good(self):return {'verdict':'pass','scores':dict.fromkeys(E.AXES,2),'issues':[]}
    def test_fences_prose_arabic_digits(self):
        s=json.dumps(self.good()).replace('2','٢')
        self.assertEqual(E.parse('prose\n```json\n'+s+'\n```after'),self.good())
    def test_truncation_rejected_no_fabrication(self):
        with self.assertRaises(ValueError):E.parse(json.dumps(self.good())[:-4])
    def test_schema_rejects_missing_scores(self):
        with self.assertRaises(ValueError):E.parse('{"verdict":"pass","scores":{},"issues":[]}')
    def test_one_retry_raw_preserved(self):
        calls=[];d=tempfile.mkdtemp()
        def call(prompt,schema):calls.append(prompt);return {'text':'bad' if len(calls)==1 else json.dumps(self.good())}
        r=E.evaluate_one('draft','task',call,d,'fixture');self.assertEqual(r['attempts'],2);self.assertEqual(r['status'],'ok');self.assertEqual(len(list(pathlib.Path(d).glob('*.txt'))),2)
    def test_two_failures_are_parse_error(self):
        calls=[]
        def call(*a):calls.append(1);return {'text':'cut {"verdict":'}
        r=E.evaluate_one('draft','task',call,tempfile.mkdtemp(),'fixture');self.assertEqual(r['status'],'parse_error');self.assertEqual(len(calls),2)
