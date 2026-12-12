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
        p=self.fixture();g=manifest_graph(p);self.assertEqual(g,manifest_graph(p));s=Store(self.root/'g.db');self.addCleanup(s.close);s.save(g);s.save(g);self.assertEqual(g,s.load(g['snapshot_id']))
    def test_diff_and_impact(self):
        x=manifest_graph(self.fixture());y=manifest_graph(self.fixture('select 2 as x'));d=compare(x,y)
        self.assertEqual({n['id']:n['status'] for n in d['nodes']}[self.a],'MODIFIED');self.assertEqual(query(y,[self.a],'downstream')['paths'][self.b],[self.a,self.b])
        self.assertEqual(query(y,[self.a],'downstream',depth=0)['frontier'],[self.b]);self.assertTrue(query(y,[self.a],'downstream',limit=1)['truncated'])
    def test_snapshot_isolation(self):
        a=manifest_graph(self.fixture());b=manifest_graph(self.fixture('select 2 as x'));s=Store(self.root/'g.db');self.addCleanup(s.close);s.save(a);s.save(b);self.assertEqual(a,s.load(a['snapshot_id']));self.assertEqual(b,s.load(b['snapshot_id']))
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
    def test_scope_exit_is_not_removal(self):
        p=self.fixture();a=manifest_graph(p,[self.b]);m=json.loads(p.read_text());m['nodes'][self.b]['depends_on']['nodes']=[];p.write_text(json.dumps(m));b=manifest_graph(p,[self.b])
        row=next(x for x in compare(a,b)['nodes'] if x['id']==self.a)
        self.assertEqual((row['status'],row['reason']),('UNRESOLVED','RESOURCE_PRESENT_OUTSIDE_SCOPE'))
    def test_unresolved_boundary_and_relation_filter(self):
        p=manifest_graph(self.fixture(broken=True));q=query(p,[self.a],'upstream',kinds={'feeds'})
        self.assertEqual(q['kinds'],['feeds']);self.assertEqual(len(q['unresolved_boundary']),1);self.assertEqual(len(q['boundary_evidence']),1)
        self.assertNotIn('source.p.absent',q['paths']);self.assertRaises(ValueError,query,p,[self.a],kinds={'contains'})
    def test_projection_source_rejects_resealed_forgery(self):
        from _internal.structural_quality import seal_projection, validate_projection_source
        p=manifest_graph(self.fixture());a=variant(p,{'root':self.a},'V1');self.assertEqual(validate_projection_source(a,p),a)
        b=copy.deepcopy(a);b.pop('projection_hash');b['nodes'][0]['properties']['name']='invented';b=seal_projection(b)
        self.assertRaises(ValueError,validate_projection_source,b,p)
    def test_variant_dependency_change_without_direct_expression_change(self):
        a=manifest_graph(self.fixture());b=manifest_graph(self.fixture('select 2 as x'))
        v1=variant(a,{'result':self.b},'V1');v2=variant(b,{'result':self.b},'V2');r=variant_diff(v1,v2)['roles'][0]
        self.assertEqual(r['status'],'UNCHANGED');self.assertTrue(r['potential_dependency_change']);self.assertEqual(r['dependency_delta']['shared_modified'],[self.a])
    def test_resealed_snapshot_invalid_node_fingerprint(self):
        g=manifest_graph(self.fixture());g['nodes'][0]['properties']['name']='invented';g['snapshot_id']=digest({k:v for k,v in g.items() if k!='snapshot_id'});self.assertRaises(ValueError,validate,g)
    def test_sqlite_index_corruption(self):
        g=manifest_graph(self.fixture());s=Store(self.root/'g.db');self.addCleanup(s.close);s.save(g);s.db.execute('UPDATE edges SET src=dst WHERE snapshot_id=?',(g['snapshot_id'],));self.assertRaises(ValueError,s.load,g['snapshot_id'])
    def test_graph_command_roundtrip(self):
        import argparse, contextlib, io
        from _internal.structural_graph import add_parser, run
        parser=argparse.ArgumentParser();add_parser(parser.add_subparsers(dest='area',required=True))
        def execute(*args):
            buf=io.StringIO()
            with contextlib.redirect_stdout(buf): self.assertEqual(run(parser.parse_args(['graph',*args]),self.root),0)
            return json.loads(buf.getvalue()) if buf.getvalue() else None
        manifest=self.fixture();a=execute('build','--manifest',str(manifest))['snapshot_id']
        self.assertEqual(execute('validate',a,'--manifest',str(manifest))['status'],'REGENERATED_IDENTICAL')
        v1=execute('variant',a,'--label','V1','--anchor','result='+self.b)
        self.fixture('select 2 as x');b=execute('build','--manifest',str(manifest))['snapshot_id']
        v2=execute('variant',b,'--label','V2','--anchor','result='+self.b)
        p1=self.root/'v1.json';p2=self.root/'v2.json';p1.write_text(json.dumps(v1));p2.write_text(json.dumps(v2))
        self.assertTrue(execute('variant-diff',str(p1),str(p2))['roles'][0]['potential_dependency_change'])
        self.assertEqual(execute('impact',a,self.a,'--kind','feeds')['paths'][self.b],[self.a,self.b])
        self.assertRaises(ValueError,execute,'validate',a,'--manifest',str(manifest))
    def test_sqlglot_optional(self):
        try: import sqlglot
        except ImportError: self.skipTest('SQLGlot unavailable')
        g=manifest_graph(self.fixture('with b as (select 1 as x) select b.x + 1 as y from b'),sql=True)
        self.assertTrue(any(n['kind']=='projection' for n in g['nodes']));self.assertTrue(any(e['kind']=='column_derivation' and e['resolution']=='resolved' for e in g['edges']));self.assertFalse(any(c['status']=='PARSE_OR_EXTRACTION_ERROR' for c in g['coverage']))
    def test_sqlglot_rejects_opaque_and_invalid_sql(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        for sql in ('select 1; CALL proc()', 'select 1; select ('):
            with self.subTest(sql=sql):
                graph = manifest_graph(self.fixture(sql), sql=True)
                record = next(row for row in graph['coverage'] if row['id'] == self.a)
                self.assertEqual(record['status'], 'PARSE_OR_EXTRACTION_ERROR')
                self.assertTrue(record['diagnostic'])
                self.assertFalse(any(node['id'].startswith(self.a + '::') for node in graph['nodes']))

    def test_sql_scope_operations_and_conservative_lineage(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        sql = """
            with a as (select 1 as x, 2 as "x"), b as (select 3 as x)
            select case when a.x > a."x" then sum(a.x) over () else 0 end as total
            from a join b on a.x = b.x
            where x > 0 qualify total > 0
        """
        graph = manifest_graph(self.fixture(sql), sql=True)
        self.assertEqual(graph, manifest_graph(self.fixture(sql), sql=True))
        nodes = {node['id']: node for node in graph['nodes']}
        self.assertTrue({'cte', 'case', 'aggregate', 'window', 'join_predicate', 'where',
                         'qualify'} <= {node['kind'] for node in nodes.values()})
        refs = [edge for edge in graph['edges'] if edge['kind'] == 'column_derivation']
        case_sources = {nodes[edge['src']]['properties'].get('alias') for edge in refs
                        if nodes[edge['dst']]['kind'] == 'case'}
        self.assertEqual(case_sources, {'x'})  # Two distinct physical outputs.
        self.assertEqual(len({edge['src'] for edge in refs if nodes[edge['dst']]['kind'] == 'case'}), 2)
        self.assertTrue(any(edge['resolution'] == 'unresolved' for edge in refs
                            if nodes[edge['dst']]['kind'] == 'where'))
        self.assertTrue(all('compiled_code:' in row['locator'] for row in graph['evidence']
                            if row['source_kind'] == 'compiled_sql'))

    def test_sql_wildcard_and_column_alias_lists(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        sql = 'with a(y) as (select 1 as x), b as (select a.* from a) select b.y from b'
        graph = manifest_graph(self.fixture(sql), sql=True)
        self.assertTrue(any(node['kind'] == 'wildcard' for node in graph['nodes']))
        nodes = {node['id']: node for node in graph['nodes']}
        output = next(node['id'] for node in nodes.values()
                      if node['kind'] == 'projection' and '::scope:root' in node['id']
                      and node['id'].startswith(self.a + '::'))
        lineage = query(graph, [output])['paths']
        self.assertEqual({nodes[node]['kind'] for node in lineage}, {'projection', 'wildcard_column'})
        self.assertTrue(any(nodes[node]['properties'].get('alias') == 'x' for node in lineage))

    def test_sql_cross_model_lineage_requires_declared_fully_qualified_identity(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        fixture = self.fixture()
        manifest = json.loads(fixture.read_text())
        manifest['nodes'][self.a]['relation_name'] = 'DB.SCHEMA.A'
        consumer = manifest['nodes'][self.b]
        consumer['compiled_code'] = 'select source.x as y from DB.SCHEMA.A as source'
        for parents in ([self.a], []):
            consumer['depends_on']['nodes'] = parents
            fixture.write_text(json.dumps(manifest))
            graph = manifest_graph(fixture, sql=True)
            links = [edge for edge in graph['edges'] if edge['kind'] == 'column_derivation'
                     and edge['dst'].startswith(self.b + '::')]
            self.assertEqual(len(links), 1)
            self.assertEqual(links[0]['resolution'], 'resolved' if parents else 'unresolved')
            if parents:
                self.assertTrue(links[0]['src'].startswith(self.a + '::'))

    def test_sql_ast_diff_reports_comments_and_predicate_edits(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        baseline = manifest_graph(self.fixture('select x from a where x > 1'), sql=True)
        for sql, classification in (
            ('select /* note */ x from a where x > 1', 'COSMETIC'),
            ('select x from a where x >= 2', 'STRUCTURAL'),
        ):
            new = manifest_graph(self.fixture(sql), sql=True)
            row = next(row for row in compare(baseline, new)['nodes']
                       if row['id'] == self.a + '::stmt:0')
            self.assertEqual(row['sql_ast']['classification'], classification)
            self.assertEqual(bool(row['sql_ast']['edits']), classification == 'STRUCTURAL')
            if classification == 'COSMETIC':
                self.assertFalse(any(item['status'] == 'MODIFIED'
                                     for item in compare(baseline, new)['nodes']
                                     if item['id'].startswith(self.a + '::')))


    def test_partial_static_dbt_fallback_and_regeneration(self):
        try:
            import yaml
        except ImportError:
            self.skipTest('PyYAML unavailable')
        from _internal.structural_quality import regenerate
        from _internal.structural_static import static_graph

        (self.root / 'dbt_project.yml').write_text('name: p\n')
        models = self.root / 'models'
        models.mkdir()
        (models / 'a.sql').write_text("select * from {{ source('raw', 'inputs') }}")
        (models / 'b.sql').write_text(
            "{# {{ ref('masked') }} #} {% raw %}{{ ref('also_masked') }}{% endraw %}"
            "select * from {{ ref('a') }} join {{ ref(var('name')) }} on true"
        )
        (models / 'sources.yml').write_text(
            'version: 2\nsources:\n- name: raw\n  tables:\n  - name: inputs\n'
        )
        graph = static_graph(self.root, ['b'])
        self.assertEqual(graph['metadata']['completeness'], 'PARTIAL_STATIC')
        self.assertEqual([edge['resolution'] for edge in sorted(graph['edges'], key=lambda e: e['src'])],
                         ['observed', 'unresolved', 'observed'])
        self.assertEqual(regenerate(graph, None, self.root)['status'], 'REGENERATED_IDENTICAL')
        (models / 'a.sql').write_text("select 1")
        self.assertRaises(ValueError, regenerate, graph, None, self.root)

    def test_variant_projection_alias_does_not_change_expression(self):
        graph = Graph({'project_key': 'p'})
        proof = {'path': 'fixture.sql', 'locator': 'line 1', 'source_kind': 'fixture'}
        for name in ('v1', 'v2'):
            graph.node(name, 'projection', {'expression': 'x + 1', 'alias': name}, proof)
        snapshot = graph.payload()
        before = variant(snapshot, {'numerator': 'v1'}, 'V1')
        after = variant(snapshot, {'numerator': 'v2'}, 'V2')
        self.assertEqual(variant_diff(before, after)['roles'][0]['status'], 'UNCHANGED')

    def test_sql_diff_traces_unchanged_consumer_expression(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        graphs = [manifest_graph(self.fixture(f'with a as (select {n} as x) select x + 1 as y from a'),
                                 sql=True) for n in (1, 2)]
        delta = compare(*graphs)
        impacted = delta['potential_column_impact']['after']
        consumer = next(row for row in delta['nodes'] if row['id'].endswith('::projection:y:0'))
        self.assertEqual(consumer['status'], 'UNCHANGED')
        self.assertEqual(impacted[consumer['id']][-1], consumer['id'])
        self.assertTrue(impacted[consumer['id']][0].endswith('::projection:x:0'))

    def test_snowflake_anonymous_sources_are_conservatively_extracted(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        graph = manifest_graph(self.fixture(
            'select x from (select 1 as x) cross join table(generator(rowcount => 2))'
        ), sql=True)
        coverage = next(row for row in graph['coverage'] if row['id'] == self.a)
        self.assertEqual(coverage['status'], 'PARSED_PARTIAL_LINEAGE')
        self.assertTrue(any(edge['resolution'] == 'unresolved' and edge['dst'].startswith(self.a)
                            for edge in graph['edges'] if edge['kind'] == 'column_derivation'))

    def test_sql_ast_distinguishes_unique_moves_from_ambiguous_matches(self):
        try:
            import sqlglot
        except ImportError:
            self.skipTest('SQLGlot unavailable')
        from _internal.structural_sql import statement_delta

        scenarios = (
            ('select a,b,c from t', 'select c,a,b from t', 'MOVE', 'UNIQUE_EXACT_SUBTREE'),
            ('select a,a,b from t', 'select a,b,a from t', 'MOVE_CANDIDATE', 'AMBIGUOUS_SUBTREE'),
            ('select a,b from t', 'select z,a,b from t', 'INSERT', None),
        )
        for before, after, action, correspondence in scenarios:
            with self.subTest(after=after):
                delta = statement_delta(before, after, 'snowflake', sqlglot.__version__)
                self.assertEqual([(edit['type'], edit.get('correspondence')) for edit in delta['edits']],
                                 [(action, correspondence)])
                self.assertEqual(delta, statement_delta(before, after, 'snowflake', sqlglot.__version__))

    def test_html_escapes_source(self):
        from _internal.structural_view import render
        result=render({'nodes':[{'kind':'model','id':'a','properties':{'name':'</script><script>alert(1)</script>'}}],'edges':[]})
        self.assertNotIn('</script><script>alert(1)</script>',result)

if __name__=='__main__': unittest.main()
