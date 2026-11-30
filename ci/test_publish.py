import unittest,tempfile,subprocess,os,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Publish(unittest.TestCase):
    def setup_repo(self,cut=False):
        d=pathlib.Path(tempfile.mkdtemp());remote=d/'remote.git';work=d/'work';tools=d/'bin';tools.mkdir()
        def run(*a,**kw):return subprocess.run(a,capture_output=True,text=True,check=True,**kw)
        run('git','init','--bare',str(remote));run('git','init','-b','main',str(work))
        run('git','config','user.email','fixture@example.invalid',cwd=work);run('git','config','user.name','fixture',cwd=work)
        (work/'initial.txt').write_text('baseline');run('git','add','.',cwd=work);run('git','commit','-m','baseline',cwd=work);run('git','remote','add','origin',str(remote),cwd=work);run('git','push','-u','origin','main',cwd=work)
        for name,size in [('one.txt',10),('two.txt',110000),('three.txt',30)]:(work/name).write_text('x'*size)
        (tools/'gh').write_text('#!/bin/sh\necho fixture-PR\n');(tools/'gh').chmod(0o755)
        (tools/'sleep').write_text('#!/bin/sh\nexit 0\n');(tools/'sleep').chmod(0o755)
        if cut:
            real=subprocess.check_output(['which','git'],text=True).strip()
            (tools/'git').write_text('#!/bin/sh\nif [ "$1" = push ]; then echo simulated_network_cut >&2; exit 1; fi\nexec '+real+' "$@"\n');(tools/'git').chmod(0o755)
        env=dict(os.environ,PATH=str(tools)+':'+os.environ['PATH'])
        r=subprocess.run(['bash',str(ROOT/'scripts/publish.sh'),'fixture','publish fixture','one.txt','two.txt','three.txt'],cwd=work,env=env,capture_output=True,text=True)
        return r,remote,work
    def test_atomic_three_files_large(self):
        r,remote,work=self.setup_repo();self.assertEqual(r.returncode,0,r.stderr)
        names=subprocess.check_output(['git','--git-dir',str(remote),'ls-tree','--name-only','fixture'],text=True).splitlines()
        self.assertTrue(all(n in names for n in ['one.txt','two.txt','three.txt']))
        self.assertEqual(subprocess.check_output(['git','rev-parse','HEAD'],cwd=work),subprocess.check_output(['git','--git-dir',str(remote),'rev-parse','fixture']))
    def test_cut_network_never_partial_remote_commit(self):
        r,remote,work=self.setup_repo(True);self.assertNotEqual(r.returncode,0)
        refs=subprocess.check_output(['git','--git-dir',str(remote),'for-each-ref','--format=%(refname)'],text=True)
        self.assertNotIn('refs/heads/fixture',refs)
        names=subprocess.check_output(['git','show','--pretty=','--name-only','HEAD'],cwd=work,text=True)
        self.assertTrue(all(n in names for n in ['one.txt','two.txt','three.txt']))
        self.assertEqual(r.stderr.count('simulated_network_cut'),3)
