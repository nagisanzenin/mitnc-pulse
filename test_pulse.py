import unittest,json
from unittest.mock import patch
from verify import verify,valid,identify,ROOT,classify
from update import DATA

class Tests(unittest.TestCase):
    def test_names(self):
        self.assertTrue(valid('a/b.c'))
        for n in ['../a','owner/..','foo/b?ref=123','x/y/z','x/a\n','foo/--\nbar']:
            self.assertFalse(valid(n))
    def test_root(self):
        for name in ['LICENSE.md','Licence','copying.txt']:
            self.assertTrue(ROOT.fullmatch(name))
        for name in ['vendor/LICENSE','README.md','LICENSE-MIT']:
            self.assertFalse(ROOT.fullmatch(name))
    def test_mention(self):
        self.assertNotEqual(identify('MITNC-1.0'), 'MITNC')
        self.assertNotEqual(identify('MIT + NO CLAUDE License (MITNC-1.0)\nModified terms'), 'MITNC')
    def test_types(self):
        self.assertEqual(classify('None',True),'Born')
        self.assertEqual(classify('None'),'Added')
        self.assertEqual(classify('MIT'),'Migrated')
        self.assertEqual(classify('Multiple'),'Unknown')
    def test_snapshot(self):
        rows=json.loads(DATA.read_text())['repositories']
        self.assertEqual(len(rows),len({r['id'] for r in rows}))
        for row in rows:
            self.assertTrue(valid(row['name']))
            self.assertEqual(len(row['events']),len({e['sha'] for e in row['events']}))
            self.assertEqual(row['license']=='MITNC',row['events'][-1]['type']!='Left')
            for e in row['events']:
                self.assertRegex(e['sha'],r'^[0-9a-f]{40}$')
                self.assertTrue(ROOT.fullmatch(e['path']))
    @patch('verify.api')
    @patch('verify.tree')
    @patch('verify.read')
    def test_replay_removal_and_return(self,read,tree,api):
        repo='org/project'
        meta=dict(private=False,id=1,full_name=repo,owner={'id':2},stargazers_count=0,language=None,fork=True)
        def change(current,prior,sha,old=None):
            files=[] if current=='None' else [{'path':'LICENSE'}]
            tree.return_value=('abc',files)
            read.side_effect=[current,prior]
            api.side_effect=[meta,[dict(sha=sha,parents=[{'sha':'old'}],commit={'committer':{'date':'2026-12-20T00:00:00Z'}})]]
            return verify(repo,old)
        first=change('MITNC','MIT','a')
        self.assertTrue(first['fork'])
        same=change('MITNC','MIT','a',first)
        removed=change('None','MITNC','b',same)
        restored=change('MITNC','None','c',removed)
        self.assertEqual([e['type'] for e in restored['events']],['Migrated','Left','Added'])
