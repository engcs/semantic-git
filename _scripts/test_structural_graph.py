import copy
import json
import tempfile
import unittest
from pathlib import Path
from _internal.structural_graph import Graph, Store, compare, digest, manifest_graph, query, variant, variant_diff, validate


class StructuralGraphTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.src='source.p.raw.a'; self.a='model.p.a'; self.b='model.p.b'
    def fixture(self,code='select 1 as x',broken=False):
        def node(k,kind,parents,sql=None):
            return {'unique_id':k,'resource_type':kind,'name':k.split('.')[-1],'package_name':'p','original_file_path':'models/'+k.split('.')[-1]+'.sql','raw_code':sql,'compiled_code':sql,'depends_on':{'nodes':parents,'macros':[]}}
        m={'metadata':{'dbt_schema_version':'https://schemas.getdbt.com/dbt/manifest/v12.json','project_name':'p','adapter_type':'snowflake'},'nodes':{self.a:node(self.a,'model',[self.src],code),self.b:node(self.b,'model',[self.a],'select x from a')},'sources':{self.src:node(self.src,'source',[])}}
        if broken: m['nodes'][self.a]['depends_on']['nodes'].append('source.p.absent')
        p=self.root/'manifest.json';p.write_text(json.dumps(m));return p
    def test_roundtrip_determinism(self):
        p=self.fixture();g=manifest_graph(p);self.assertEqual(g,manifest_graph(p));s=Store(self.root/'g.db');s.save(g);s.save(g);self.assertEqual(g,s.load(g['snapshot_id']))
    def test_diff_and_impact(self):
        x=manifest_graph(self.fixture());y=manifest_graph(self.fixture('select 2 as x'));d=compare(x,y)
        self.assertEqual({n['id']:n['status'] for n in d['nodes']}[self.a],'MODIFIED');self.assertEqual(query(y,[self.a],'downstream')['paths'][self.b],[self.a,self.b])
        self.assertEqual(query(y,[self.a],'downstream',depth=0)['frontier'],[self.b]);self.assertTrue(query(y,[self.a],'downstream',limit=1)['truncated'])
    def test_snapshot_isolation(self):
        a=manifest_graph(self.fixture());b=manifest_graph(self.fixture('select 2 as x'));s=Store(self.root/'g.db');s.save(a);s.save(b);self.assertEqual(a,s.load(a['snapshot_id']));self.assertEqual(b,s.load(b['snapshot_id']))
    def test_external_stub(self):
        g=manifest_graph(self.fixture(broken=True));self.assertTrue(any(n['kind']=='external' for n in g['nodes']));self.assertTrue(any(e['resolution']=='unresolved' for e in g['edges']))
    def test_source_normalization_and_mismatch(self):
        p=self.fixture();d=self.root/'models';d.mkdir();(d/'a.sql').write_text('select 1 as x\n');(d/'b.sql').write_text('select x from a\n')
        g=manifest_graph(p,project_dir=self.root);self.assertTrue(all(c['source_check']=='MATCHED_NORMALIZED' for c in g['coverage'] if c['id'] in {self.a,self.b}));self.assertTrue(any(e['source_kind']=='raw_sql' for e in g['evidence']))
        (d/'a.sql').write_text('select 2 as x');self.assertRaises(ValueError,manifest_graph,p,project_dir=self.root)
    def test_invalid_edge(self):
        g=manifest_graph(self.fixture());g['edges'][0]['src']='missing';g['snapshot_id']=digest({k:v for k,v in g.items() if k!='snapshot_id'});self.assertRaises(ValueError,validate,g)
    def test_explicit_variant_roles(self):
        g=Graph({'project_key':'p'});proof={'path':'fixture.sql','locator':'line 1','source_kind':'fixture'}
        for k,value in [('common',1),('v1',2),('v2',3)]:g.node(k,'projection',{'value':value},proof)
        for k in ('v1','v2'):g.edge('common',k,'column_derivation',proof,'resolved')
        p=g.payload();a=variant(p,{'numerator':'v1'},'V1');b=variant(p,{'numerator':'v2'},'V2');self.assertEqual(set(a['paths']),{'v1','common'});self.assertEqual(variant_diff(a,b)['roles'][0]['status'],'MODIFIED')
    def test_git_scoped_binding_and_regeneration(self):
        import subprocess
        from _internal.structural_quality import regenerate
        def git(*args):
            return subprocess.check_output(['git','-C',str(self.root),*args]).decode().strip()
        p=self.fixture();d=self.root/'models';d.mkdir();(d/'a.sql').write_text('select 1 as x');(d/'b.sql').write_text('select x from a')
        git('init','-q');git('add','models');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
        head=git('rev-parse','HEAD');g=manifest_graph(p,project_dir=self.root,git_ref='HEAD')
        self.assertEqual(g['metadata']['git_commit'],head);self.assertEqual(g['metadata']['git_verified_sources'],2)
        self.assertEqual(regenerate(g,p,self.root)['status'],'REGENERATED_IDENTICAL')
        self.assertRaises(ValueError,regenerate,g,p)
        (d/'a.sql').write_text('select 1 as x\n');self.assertRaises(ValueError,manifest_graph,p,(),False,self.root,'HEAD')
        (d/'a.sql').write_text('select 1 as x');(d/'b.sql').write_bytes(b'select x from a\r\n');self.assertRaises(ValueError,manifest_graph,p,(),False,self.root,'HEAD')
    def test_git_crlf_only(self):
        import subprocess
        p=self.fixture();d=self.root/'models';d.mkdir();(d/'a.sql').write_bytes(b'select 1 as x\n');(d/'b.sql').write_bytes(b'select x from a\n')
        def git(*args): subprocess.run(['git','-C',str(self.root),*args],check=True,capture_output=True)
        git('init','-q');git('config','core.autocrlf','false');git('add','models');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture')
        (d/'a.sql').write_bytes(b'select 1 as x\r\n')
        g=manifest_graph(p,project_dir=self.root,git_ref='HEAD')
        e=next(e for e in g['evidence'] if e['source_kind']=='git_blob' and e['subject_id']==self.a)
        self.assertEqual(e['match'],'CRLF_LF');self.assertNotEqual(e['input_hash'],e['checkout_hash'])
    def test_regeneration_detects_manifest_drift(self):
        from _internal.structural_quality import regenerate
        p=self.fixture();g=manifest_graph(p);self.assertEqual(regenerate(g,p)['status'],'REGENERATED_IDENTICAL')
        self.fixture('select 2 as x');self.assertRaises(ValueError,regenerate,g,p)
    def test_partial_coverage_is_local_for_present_nodes(self):
        p=manifest_graph(self.fixture(broken=True));d=compare(p,p)
        self.assertEqual(next(n['status'] for n in d['nodes'] if n['id']==self.b),'UNCHANGED')
        self.assertEqual(next(n['status'] for n in d['nodes'] if n['id']=='source.p.absent'),'UNRESOLVED')
    def test_native_child_map_disagreement(self):
        p=self.fixture();m=json.loads(p.read_text());m['child_map']={self.a:[]};p.write_text(json.dumps(m))
        g=manifest_graph(p);self.assertTrue(next(c for c in g['coverage'] if c['id']==self.a)['child_map_mismatch'])
    def test_projection_tamper(self):
        p=manifest_graph(self.fixture());a=variant(p,{'root':self.a},'V1');b=copy.deepcopy(a);b['nodes'][0]['properties']['name']='invented'
        self.assertRaises(ValueError,variant_diff,a,b)
    def test_sqlglot_optional(self):
        try: import sqlglot
        except ImportError: self.skipTest('SQLGlot unavailable')
        g=manifest_graph(self.fixture('with b as (select 1 as x) select b.x + 1 as y from b'),sql=True)
        self.assertTrue(any(n['kind']=='projection' for n in g['nodes']));self.assertTrue(any(e['kind']=='column_derivation' and e['resolution']=='resolved' for e in g['edges']));self.assertFalse(any(c['status']=='PARSE_OR_EXTRACTION_ERROR' for c in g['coverage']))
    def test_html_escapes_source(self):
        from _internal.structural_view import render
        result=render({'nodes':[{'kind':'model','id':'a','properties':{'name':'</script><script>alert(1)</script>'}}],'edges':[]})
        self.assertNotIn('</script><script>alert(1)</script>',result)

if __name__=='__main__': unittest.main()
