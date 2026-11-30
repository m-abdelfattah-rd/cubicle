import unittest, os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import element_review as R
import check_provenance as P
class Review(unittest.TestCase):
    def test_generator_every_item_has_provenance(self):
        out, gates=R.generate(run_id='123',commit_sha='a'*40)
        self.assertEqual(len(out['items']),30)
        self.assertTrue(out['legend'])
        self.assertTrue(all(i['provenance']['generator']=='element-review.yml' for i in out['items']))
        self.assertTrue(all(i['provenance']['input_sha256'] for i in out['items']))
        self.assertEqual(out['mode'],'warn-only')
    def test_unprovenanced_change_fails(self):
        from pathlib import Path
        d=Path(tempfile.mkdtemp());(d/'public/work-reviewed').mkdir(parents=True)
        (d/'public/work-reviewed/index.json').write_text(json.dumps({'items':[{'id':'el0'}]}))
        self.assertTrue(P.validate(str(d))[1])
    def test_invalid_commit_provenance_fails(self):
        from pathlib import Path
        d=Path(tempfile.mkdtemp());(d/'public/work-reviewed').mkdir(parents=True)
        (d/'public/work-reviewed/index.json').write_text(json.dumps({'mode':'warn-only','legend':{'A':'x'},'items':[{'id':'el0','provenance':{'generator':'element-review.yml','run_id':'123','commit_sha':'invalid'}}]}))
        self.assertTrue(P.validate(str(d))[1])
