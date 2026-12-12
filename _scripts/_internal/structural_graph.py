"""Derived, versioned dbt structural graph. No SQL is executed."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import deque
from pathlib import Path

VERSION = '0.5.2'
FLOW = {'feeds', 'column_derivation', 'macro_dependency', 'test_dependency', 'exposure_dependency'}
SECTIONS = ('nodes', 'sources', 'macros', 'exposures', 'metrics', 'semantic_models', 'saved_queries', 'unit_tests')


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def raw_hash(value):
    return hashlib.sha256(value).hexdigest()


def clean_path(value):
    return str(value or '').replace('\\', '/')


class Graph:
    def __init__(self, metadata):
        self.metadata = metadata
        self.nodes, self.edges, self.evidence, self.coverage = {}, {}, {}, {}

    def node(self, key, kind, properties, source, raw=None):
        item = {'id': key, 'kind': kind, 'properties': properties, 'structural_hash': digest([kind, properties]),
                'raw_hash': raw_hash(raw.encode()) if raw is not None else None}
        if key in self.nodes and self.nodes[key] != item:
            raise ValueError('node identity collision: ' + key)
        self.nodes[key] = item
        self.prove('node', key, source)
        return key

    def prove(self, kind, key, source):
        record = {'subject_type': kind, 'subject_id': key, **source}
        eid = digest(record)
        self.evidence[eid] = {'id': eid, **record}

    def edge(self, src, dst, kind, source, resolution='observed', properties=None):
        item = {'src': src, 'dst': dst, 'kind': kind, 'resolution': resolution, 'properties': properties or {}}
        key = digest(item)
        self.edges[key] = {'id': key, **item}
        self.prove('edge', key, source)

    def payload(self):
        p = {'metadata': self.metadata, **{k: [v[x] for x in sorted(v)] for k,v in [('nodes',self.nodes),('edges',self.edges),('evidence',self.evidence),('coverage',self.coverage)]}}
        p['snapshot_id'] = digest(p)
        validate(p)
        return p


def validate(p):
    if p['snapshot_id'] != digest({k:v for k,v in p.items() if k != 'snapshot_id'}):
        raise ValueError('snapshot fingerprint mismatch')
    for key in ('nodes','edges','evidence','coverage'):
        ids = [x['id'] for x in p[key]]
        if len(ids) != len(set(ids)) or ids != sorted(ids):
            raise ValueError('duplicate or unsorted ' + key)
    for item in p['nodes']:
        if item['structural_hash'] != digest([item['kind'],item['properties']]):
            raise ValueError('node structural fingerprint mismatch')
    for kind in ('edges','evidence'):
        for item in p[kind]:
            if item['id'] != digest({k:v for k,v in item.items() if k!='id'}):
                raise ValueError(kind+' identity mismatch')
    n = {x['id'] for x in p['nodes']}; e = {x['id'] for x in p['edges']}
    if any(x['src'] not in n or x['dst'] not in n for x in p['edges']):
        raise ValueError('orphan edge')
    supported = {(x['subject_type'],x['subject_id']) for x in p['evidence']}
    expected = {('node',x) for x in n} | {('edge',x) for x in e}
    if supported != expected:
        raise ValueError('missing or orphan evidence')
    return p


def closure(start, edges, direction='downstream', kinds=FLOW, depth=None, limit=None):
    if direction not in {'upstream','downstream'} or depth is not None and depth < 0 or limit is not None and limit < len(start):
        raise ValueError('invalid traversal bounds')
    adjacency = {}
    for e in edges:
        if e['kind'] in kinds and e['resolution'] in {'observed','resolved'}:
            a,b = (e['src'],e['dst']) if direction == 'downstream' else (e['dst'],e['src'])
            adjacency.setdefault(a, []).append(b)
    paths = {x:[x] for x in sorted(set(start))}; q = deque(paths); frontier = set()
    while q:
        a = q.popleft()
        for b in sorted(set(adjacency.get(a, []))):
            if b in paths: continue
            if (depth is not None and len(paths[a])-1 >= depth) or (limit is not None and len(paths) >= limit):
                frontier.add(b); continue
            paths[b] = paths[a]+[b]; q.append(b)
    return {'paths':paths,'frontier':sorted(frontier - paths.keys()),'truncated':bool(frontier - paths.keys())}


def manifest_graph(path, selectors=(), sql=False, project_dir=None, git_ref=None):
    if git_ref and not project_dir: raise ValueError('--git-ref requires --project-dir')
    path = Path(path); content = path.read_bytes(); m = json.loads(content)
    meta = m['metadata']; schema = meta.get('dbt_schema_version','')
    if not schema.endswith('/v12.json'):
        raise ValueError('unsupported manifest schema; expected v12')
    artifact = raw_hash(content)
    resources = {}
    for section in SECTIONS:
        for key,item in m.get(section,{}).items():
            if key in resources or item.get('unique_id') != key: raise ValueError('invalid resource identity: '+key)
            resources[key] = item
    roots = sorted(k for k in resources if any(s == k or s in resources[k].get('name','') for s in selectors)) if selectors else sorted(resources)
    if not roots: raise ValueError('no matching roots')
    links = []
    for k,v in resources.items():
        depends = v.get('depends_on') or {}
        for src in depends.get('nodes',[]):
            kind = {'test':'test_dependency','unit_test':'test_dependency','exposure':'exposure_dependency'}.get(v.get('resource_type'),'feeds')
            links.append((src,k,kind))
        for src in depends.get('macros',[]): links.append((src,k,'macro_dependency'))
    edges = [{'src':a,'dst':b,'kind':c,'resolution':'observed'} for a,b,c in links]
    # Expand declared data closure first; add macro prerequisites but not all macro consumers.
    if selectors:
        scoped = set(closure(roots,edges,'upstream',FLOW-{'macro_dependency'})['paths']) | set(closure(roots,edges,'downstream',FLOW-{'macro_dependency'})['paths'])
        scoped |= set(closure(scoped,edges,'upstream',FLOW)['paths'])
    else: scoped=set(resources)|{a for a,_,_ in links}
    dialect=meta.get('adapter_type',''); parser_version=None
    if sql:
        import sqlglot
        parser_version=sqlglot.__version__
    g=Graph({'schema_version':1,'extractor_version':VERSION,'artifact_sha256':artifact,'project_key':meta.get('project_name'),'manifest_schema':schema,'dbt_version':meta.get('dbt_version'),'dialect':dialect,'source_identity':'manifest_artifact','selectors':sorted(set(selectors)),'sqlglot_version':parser_version})
    g.metadata.update({'resource_inventory':sorted(resources),'scope_roots':roots})
    sql_exports, pending_columns = {}, []
    for k in sorted(scoped):
        v=resources.get(k); loc={'source_kind':'manifest','path':'manifest.json','input_hash':artifact,'locator':k,'extractor':'dbt_manifest'}
        if v is None:
            g.node(k,'external',{'name':k},loc)
            g.coverage[k]={'id':k,'status':'UNRESOLVED_RESOURCE'}; continue
        raw=v.get('raw_code') or v.get('macro_sql'); compiled=v.get('compiled_code'); original=clean_path(v.get('original_file_path'))
        properties={'name':v.get('name',k),'path':original,'relation':v.get('relation_name'),'materialized':(v.get('config') or {}).get('materialized'),'checksum':v.get('checksum'),'compiled_hash':raw_hash(compiled.encode()) if compiled else None}
        g.node(k,v.get('resource_type','unknown'),properties,loc,raw)
        status='MANIFEST_ONLY'; source_check='NOT_CHECKED'
        if project_dir and raw is not None and original and v.get('resource_type') in {'model','analysis','snapshot'} and v.get('package_name')==meta.get('project_name'):
            root=Path(project_dir).resolve(); source=(root/original).resolve()
            if not source.is_relative_to(root): raise ValueError('unsafe source path')
            if not source.is_file() or source.read_text(encoding='utf-8-sig').replace('\r\n','\n').strip() != raw.replace('\r\n','\n').strip():
                raise ValueError('manifest/source mismatch: '+original)
            source_check='MATCHED_NORMALIZED'
            g.prove('node',k,{'source_kind':'raw_sql','path':original,'input_hash':raw_hash(source.read_bytes()),'locator':'whole file','extractor':'manifest_source_check','normalization':'UTF-8 BOM, CRLF, outer whitespace'})
        if sql and v.get('resource_type') in {'model','analysis','snapshot'}:
            if compiled:
                try:
                    from _internal.structural_sql import extract_sql
                    fragment = Graph({})
                    exported, pending = extract_sql(fragment,k,compiled,dialect,artifact,original)
                    status='PARSED_PARTIAL_LINEAGE'
                except Exception as exc:
                    # Publish SQL observations only after the entire artifact is extracted.
                    status='PARSE_OR_EXTRACTION_ERROR'; g.coverage[k]={'id':k,'status':status,'diagnostic':str(exc)[:500],'source_check':source_check}; continue
                g.nodes.update(fragment.nodes)
                g.edges.update(fragment.edges)
                g.evidence.update(fragment.evidence)
                if exported is not None and v.get('resource_type') == 'model':
                    sql_exports[k] = exported
                pending_columns.extend(pending)
            else: status='NO_COMPILED_SQL'
        g.coverage[k]={'id':k,'status':status,'source_check':source_check}
    if pending_columns:
        from _internal.structural_sql import link_model_columns
        link_model_columns(g, resources, sql_exports, pending_columns, dialect)
    for a,b,c in sorted(set(links)):
        if a in scoped and b in scoped:
            g.edge(a,b,c,{'source_kind':'manifest','path':'manifest.json','input_hash':artifact,'locator':b+'.depends_on','extractor':'dbt_manifest'},'observed' if a in resources else 'unresolved')
    # Report native map disagreements instead of assuming parent_map is equivalent.
    children = {}
    for a,b,c in links:
        if c != 'macro_dependency': children.setdefault(a,set()).add(b)
    for k in sorted(scoped & resources.keys()):
        native_children=m.get('child_map',{}).get(k)
        if native_children is not None and set(native_children)!=children.get(k,set()):
            g.coverage[k]['child_map_mismatch']=True
        expected=set((resources[k].get('depends_on') or {}).get('nodes',[])); native=m.get('parent_map',{}).get(k)
        if native is not None and expected != set(native):
            g.coverage[k]['parent_map_mismatch']=True
    if git_ref:
        from _internal.structural_quality import bind_git
        bind_git(g,project_dir,git_ref)
    return g.payload()


class Store:
    def __init__(self,path):
        path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path); self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, metadata TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS nodes(snapshot_id TEXT,id TEXT,data TEXT NOT NULL,PRIMARY KEY(snapshot_id,id),FOREIGN KEY(snapshot_id) REFERENCES snapshots(id));
        CREATE TABLE IF NOT EXISTS edges(snapshot_id TEXT,id TEXT,src TEXT NOT NULL,dst TEXT NOT NULL,data TEXT NOT NULL,PRIMARY KEY(snapshot_id,id),FOREIGN KEY(snapshot_id,src) REFERENCES nodes(snapshot_id,id),FOREIGN KEY(snapshot_id,dst) REFERENCES nodes(snapshot_id,id));
        CREATE INDEX IF NOT EXISTS edges_src ON edges(snapshot_id,src); CREATE INDEX IF NOT EXISTS edges_dst ON edges(snapshot_id,dst);
        CREATE TABLE IF NOT EXISTS evidence(snapshot_id TEXT,id TEXT,data TEXT NOT NULL,PRIMARY KEY(snapshot_id,id),FOREIGN KEY(snapshot_id) REFERENCES snapshots(id));
        CREATE TABLE IF NOT EXISTS coverage(snapshot_id TEXT,id TEXT,data TEXT NOT NULL,PRIMARY KEY(snapshot_id,id),FOREIGN KEY(snapshot_id) REFERENCES snapshots(id));''')
    def close(self):
        self.db.close()
    def __enter__(self):
        return self
    def __exit__(self,*exc):
        self.close()
    def save(self,p):
        validate(p); sid=p['snapshot_id']
        with self.db:
            if self.db.execute('SELECT 1 FROM snapshots WHERE id=?',(sid,)).fetchone():
                if canonical(self.load(sid)) != canonical(p): raise ValueError('stored snapshot drift')
                return sid
            self.db.execute('INSERT INTO snapshots VALUES (?,?)',(sid,canonical(p['metadata'])))
            for table in ('nodes','edges','evidence','coverage'):
                for x in p[table]:
                    if table=='edges': self.db.execute('INSERT INTO edges VALUES (?,?,?,?,?)',(sid,x['id'],x['src'],x['dst'],canonical(x)))
                    else: self.db.execute(f'INSERT INTO {table} VALUES (?,?,?)',(sid,x['id'],canonical(x)))
        return sid
    def load(self,sid):
        row=self.db.execute('SELECT metadata FROM snapshots WHERE id=?',(sid,)).fetchone()
        if row is None: raise ValueError('unknown snapshot')
        p={'snapshot_id':sid,'metadata':json.loads(row[0])}
        for table in ('nodes','edges','evidence','coverage'):
            rows=self.db.execute(f'SELECT id,data FROM {table} WHERE snapshot_id=? ORDER BY id',(sid,))
            p[table]=[]
            for key,data in rows:
                item=json.loads(data)
                if item['id']!=key: raise ValueError('stored row identity mismatch')
                p[table].append(item)
        indexed={r[0]:(r[1],r[2]) for r in self.db.execute('SELECT id,src,dst FROM edges WHERE snapshot_id=?',(sid,))}
        if any(indexed[e['id']]!=(e['src'],e['dst']) for e in p['edges']): raise ValueError('stored edge index mismatch')
        return validate(p)


def compare(a,b):
    validate(a); validate(b)
    if a['metadata']['project_key'] != b['metadata']['project_key']: raise ValueError('different projects')
    if any(a['metadata'].get(k)!=b['metadata'].get(k) for k in ('schema_version','extractor_version','selectors','sqlglot_version','dialect','yaml_version','manifest_schema')):
        raise ValueError('incompatible extraction scopes or versions')
    out={}
    from _internal.structural_quality import coverage_gaps
    gaps=set(coverage_gaps(a)+coverage_gaps(b))
    def affected(item):
        ids=[item['id']] if 'kind' in item and 'src' not in item else [item['src'],item['dst']]
        return any(k==g or k.startswith(g+'::') for k in ids for g in gaps)
    inventory_a=set(a['metadata'].get('resource_inventory',[])); inventory_b=set(b['metadata'].get('resource_inventory',[]))
    scope_a={n['id'] for n in a['nodes']}; scope_b={n['id'] for n in b['nodes']}
    def absence(item,other_inventory,other_scope,kind):
        keys=[item['id']] if kind=='nodes' else [item['src'],item['dst']]
        if any(k.split('::',1)[0] in other_inventory and k.split('::',1)[0] not in other_scope for k in keys):
            return 'UNRESOLVED','RESOURCE_PRESENT_OUTSIDE_SCOPE'
        if gaps: return 'UNRESOLVED','INCOMPLETE_EXTRACTION'
        return None,None
    for kind in ('nodes','edges'):
        x={r['id']:r for r in a[kind]}; y={r['id']:r for r in b[kind]}; changes=[]
        for k in sorted(x.keys()|y.keys()):
            before=x.get(k); after=y.get(k)
            reason=None
            if before is None:
                status,reason=absence(after,inventory_a,scope_a,kind); status=status or 'ADDED'
            elif after is None:
                status,reason=absence(before,inventory_b,scope_b,kind); status=status or 'REMOVED'
            elif before==after: status='UNRESOLVED' if affected(before) else 'UNCHANGED'
            elif kind == 'nodes' and before['structural_hash'] == after['structural_hash']:
                normalized_sql = '::stmt:' in k and a['metadata'].get('sqlglot_version')
                status = 'COSMETIC' if normalized_sql else 'RAW_HASH_CHANGED'
            else: status='MODIFIED'
            change = {'id':k,'status':status,'reason':reason,'before':before,'after':after}
            if kind == 'nodes' and status == 'COSMETIC' and before['kind'] == 'statement':
                change['sql_ast'] = {'classification': 'COSMETIC', 'edits': []}
            if (kind == 'nodes' and status == 'MODIFIED' and before['kind'] == after['kind'] == 'statement'
                    and not affected(before)):
                try:
                    from _internal.structural_sql import statement_delta
                except ImportError:
                    change['sql_ast'] = {'classification': 'UNAVAILABLE', 'reason': 'SQLGLOT_UNAVAILABLE'}
                else:
                    change['sql_ast'] = statement_delta(
                        before['properties']['expression'], after['properties']['expression'],
                        a['metadata']['dialect'], a['metadata']['sqlglot_version'],
                    )
                if change['sql_ast']['classification'] == 'COSMETIC':
                    change['status'] = 'COSMETIC'
            changes.append(change)
        out[kind]=changes
    # Trace structural changes through observed dependencies in each physical snapshot.
    roots = {
        'before': set(), 'after': set(),
    }
    for item in out['nodes']:
        if item['status'] not in {'ADDED', 'REMOVED', 'MODIFIED'}:
            continue
        for side in roots:
            node = item[side]
            if node and node['kind'] in {'projection', 'wildcard_column'}:
                roots[side].add(node['id'])
    out['potential_column_impact'] = {}
    for side, snapshot in (('before', a), ('after', b)):
        paths = closure(roots[side], snapshot['edges'], kinds={'column_derivation'})['paths']
        out['potential_column_impact'][side] = {
            node: path for node, path in paths.items() if node not in roots[side]
        }

    # Missing/failed extraction prevents completeness claims.
    out.update({'before':a['snapshot_id'],'after':b['snapshot_id'],'coverage_before':a['coverage'],'coverage_after':b['coverage'],'evidence_before':a['evidence'],'evidence_after':b['evidence'],'claim':'structural observation only; absent nodes may be extraction gaps, not proven removal'})
    return out


def query(p,roots,direction='upstream',depth=3,limit=100,kinds=None):
    kinds=set(FLOW if kinds is None else kinds)
    if not kinds or not kinds<=FLOW: raise ValueError('invalid traversal relation types')
    known={n['id'] for n in p['nodes']}
    if not set(roots)<=known: raise ValueError('unknown root')
    t=closure(roots,p['edges'],direction,kinds=kinds,depth=depth,limit=limit); keys=set(t['paths'])
    nodes=[n for n in p['nodes'] if n['id'] in keys]; edges=[e for e in p['edges'] if e['src'] in keys and e['dst'] in keys]
    subjects={('node',n['id']) for n in nodes}|{('edge',e['id']) for e in edges}
    boundary=[e for e in p['edges'] if e['kind'] in kinds and (e['dst'] if direction=='upstream' else e['src']) in keys and e['resolution']=='unresolved']
    boundary_ids={e['id'] for e in boundary}
    return {'snapshot_id':p['snapshot_id'],'direction':direction,'kinds':sorted(kinds),'nodes':nodes,'edges':edges,'evidence':[e for e in p['evidence'] if (e['subject_type'],e['subject_id']) in subjects],'coverage':[r for r in p['coverage'] if r['id'] in keys or any(k.startswith(r['id']+'::') for k in keys)],'unresolved_boundary':boundary,'boundary_evidence':[e for e in p['evidence'] if e['subject_type']=='edge' and e['subject_id'] in boundary_ids],**t}


def variant(p,anchors,label,depth=8,limit=150):
    # Explicit role-to-physical-node mapping; no heuristic version inference.
    if not anchors or len(set(anchors.values()))!=len(anchors): raise ValueError('invalid anchors')
    projection=query(p,list(anchors.values()),'upstream',depth,limit)
    from _internal.structural_quality import seal_projection
    return seal_projection({'variant_id':label,'anchors':anchors,'depth':depth,'limit':limit,'selection_fingerprint':digest([p['snapshot_id'],anchors,depth,limit]),**projection})


def variant_diff(a,b):
    from _internal.structural_quality import validate_projection
    validate_projection(a); validate_projection(b)
    if a.get('truncated') or b.get('truncated'): raise ValueError('variant projection truncated; expand scope')
    if set(a['anchors']) != set(b['anchors']): raise ValueError('roles differ; review alignment')
    an={n['id']:n for n in a['nodes']}; bn={n['id']:n for n in b['nodes']}
    roles=[]
    for r in sorted(a['anchors']):
        left,right=a['anchors'][r],b['anchors'][r]
        ap=closure([left],a['edges'],'upstream')['paths']; bp=closure([right],b['edges'],'upstream')['paths']
        ak=set(ap)-{left}; bk=set(bp)-{right}
        shared=[k for k in sorted(ak&bk) if an[k]!=bn[k]]
        dependency_delta={'before_only':sorted(ak-bk),'after_only':sorted(bk-ak),'shared_modified':shared}
        before, after = an[left], bn[right]
        expressions = [node['properties'].get('expression') for node in (before, after)]
        if before['kind'] == after['kind'] == 'projection' and all(isinstance(x, str) for x in expressions):
            unchanged = expressions[0] == expressions[1]
        else:
            unchanged = before['structural_hash'] == after['structural_hash']
        roles.append({'role': r, 'before': before, 'after': after,
                      'status': 'UNCHANGED' if unchanged else 'MODIFIED',
                      'dependency_delta': dependency_delta,
                      'potential_dependency_change': any(dependency_delta.values())})
    return {'before':a,'after':b,'roles':roles,'claim':'explicit role alignment; direct expression and dependency changes are distinct; no equivalence assertion'}


def add_parser(top):
    g=top.add_parser('graph',help='derived structural graph (experimental)'); g.add_argument('--db',default='.semantic-graph/graph.sqlite'); ops=g.add_subparsers(dest='operation',required=True)
    b=ops.add_parser('build'); b.add_argument('--manifest'); b.add_argument('--select',action='append',default=[]); b.add_argument('--sql',action='store_true'); b.add_argument('--project-dir'); b.add_argument('--git-ref')
    for name in ('validate','export','query','impact','variant'):
        p=ops.add_parser(name); p.add_argument('snapshot');
        if name in ('query','impact'):
            p.add_argument('nodes',nargs='+'); p.add_argument('--depth',type=int,default=3); p.add_argument('--limit',type=int,default=100); p.add_argument('--kind',action='append',choices=sorted(FLOW))
        if name=='variant': p.add_argument('--label',required=True); p.add_argument('--anchor',action='append',required=True)
        if name=='export': p.add_argument('--output'); p.add_argument('--html',action='store_true')
        if name=='validate': p.add_argument('--manifest'); p.add_argument('--project-dir')
    d=ops.add_parser('diff'); d.add_argument('before'); d.add_argument('after'); d.add_argument('--output'); d.add_argument('--html',action='store_true')
    v=ops.add_parser('variant-diff'); v.add_argument('before'); v.add_argument('after'); v.add_argument('--output'); v.add_argument('--html',action='store_true')


def run(args,root):
    path=Path(args.db)
    with Store(path if path.is_absolute() else root/path) as store:
        return run_with_store(args,store)


def run_with_store(args,store):
    if args.operation=='build':
        if args.manifest:
            p = manifest_graph(args.manifest, args.select, args.sql, args.project_dir, args.git_ref)
        else:
            if not args.project_dir or args.sql or args.git_ref:
                raise ValueError('build without --manifest requires --project-dir alone or with --select')
            from _internal.structural_static import static_graph
            p = static_graph(args.project_dir, args.select)
        store.save(p)
        result = {'snapshot_id':p['snapshot_id'],'nodes':len(p['nodes']),'edges':len(p['edges']),'coverage':p['coverage']}
    elif args.operation=='diff': result=compare(store.load(args.before),store.load(args.after))
    elif args.operation=='variant-diff':
        from _internal.structural_quality import validate_projection_source
        a=json.loads(Path(args.before).read_text(encoding='utf-8-sig')); b=json.loads(Path(args.after).read_text(encoding='utf-8-sig'))
        for v in (a,b): validate_projection_source(v,store.load(v['snapshot_id']))
        result=variant_diff(a,b)
    else:
        p=store.load(args.snapshot)
        if args.operation=='validate':
            if args.manifest or args.project_dir:
                from _internal.structural_quality import regenerate
                result=regenerate(p,args.manifest,args.project_dir)
            else: result={'status':'INTEGRITY_OK','snapshot_id':p['snapshot_id'],'coverage':p['coverage']}
        elif args.operation=='export': result=p
        elif args.operation=='variant':
            pairs=[x.split('=',1) for x in args.anchor]; anchors=dict(pairs)
            if len(anchors)!=len(pairs): raise ValueError('duplicate role')
            result=variant(p,anchors,args.label)
        else: result=query(p,args.nodes,'downstream' if args.operation=='impact' else 'upstream',args.depth,args.limit,args.kind)
    if getattr(args,'html',False):
        from _internal.structural_view import render
        data=render(result)
    else: data=canonical(result)+'\n'
    if getattr(args,'output',None): Path(args.output).write_text(data,encoding='utf-8')
    else: sys.stdout.write(data)
    return 0
