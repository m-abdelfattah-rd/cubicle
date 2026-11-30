import unittest,sys,os,socket,urllib.error
sys.path.insert(0,os.path.dirname(__file__))
from link_health import check
class Links(unittest.TestCase):
    def test_failure_types(self):
        for exc,kind in [(urllib.error.URLError(socket.gaierror(-2,'not found')),'dns'),(urllib.error.URLError(ConnectionRefusedError()),'connection'),(urllib.error.HTTPError('https://x.invalid',503,'x',{},None),'http')]:
            def op(*a,**k):raise exc
            r=check('fixture','https://x.invalid',op);self.assertFalse(r['ok']);self.assertEqual(r['failure_kind'],kind)
    def test_only_200_is_live(self):
        class Resp:
            def __init__(self,st):self.status=st
            def __enter__(self):return self
            def __exit__(self,*a):pass
        for st in [200,204,301,500]:self.assertEqual(check('fixture','https://x.invalid',lambda *a,**k:Resp(st))['ok'],st==200)
    def test_access_redirect_is_auth_required_not_failure(self):
        class H: 
            def get(self,k,d=''):
                return 'https://x.cloudflareaccess.com/cdn-cgi/access/login' if k=='Location' else d
        def op(*a,**k): raise urllib.error.HTTPError('https://x.invalid',302,'Found',H(),None)
        r=check('fixture','https://x.invalid',op)
        self.assertFalse(r['ok']); self.assertTrue(r['auth_required']); self.assertIsNone(r['failure_kind']); self.assertEqual(r['status'],302)
