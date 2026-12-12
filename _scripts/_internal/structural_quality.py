"""Quality gates for derived graphs; no SQL execution or network access."""
from pathlib import Path, PurePosixPath
import subprocess

from _internal.structural_graph import canonical, digest, raw_hash


def git_bytes(root, *args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, check=False)
    if result.returncode:
        raise ValueError('Git verification failed: ' + ' '.join(args[:1]))
    return result.stdout


def bind_git(graph, project_dir, ref):
    """Prove only the raw source files checked, not compiled SQL or the entire manifest."""
    root = Path(project_dir).resolve()
    repo = Path(git_bytes(root, 'rev-parse', '--show-toplevel').decode().strip()).resolve()
    commit = git_bytes(root, 'rev-parse', '--verify', '--end-of-options', ref+'^{commit}').decode().strip()
    prefix = root.relative_to(repo).as_posix()
    evidence = [e for e in graph.evidence.values() if e.get('source_kind') == 'raw_sql']
    if not evidence:
        raise ValueError('no verified raw sources to bind to Git')
    for e in sorted(evidence, key=lambda e:e['id']):
        relative = PurePosixPath(e['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('unsafe Git source path')
        path = str(PurePosixPath(prefix) / relative)
        blob = git_bytes(repo, 'show', commit+':'+path)
        source = (root / relative).read_bytes()
        if raw_hash(source) != e['input_hash']:
            raise ValueError('raw source changed during Git verification: '+e['path'])
        mode = 'EXACT' if blob == source else 'CRLF_LF'
        if blob.replace(b'\r\n',b'\n') != source.replace(b'\r\n',b'\n'):
            raise ValueError('Git/source mismatch: '+e['path'])
        graph.prove('node', e['subject_id'], {'source_kind':'git_blob', 'path':e['path'], 'git_path':path, 'commit':commit, 'input_hash':raw_hash(blob), 'checkout_hash':e['input_hash'], 'match':mode, 'locator':'whole file', 'extractor':'git_blob_check'})
    graph.metadata.update({'source_identity':'manifest_artifact_with_git_scoped_sources','git_commit':commit,'git_verified_sources':len(evidence),'git_scope':'verified raw sources only; manifest and compiled SQL not attested'})


def regenerate(expected, manifest, project_dir=None):
    from _internal.structural_graph import manifest_graph, validate
    validate(expected)
    meta = expected['metadata']
    if any(e.get('source_kind') == 'raw_sql' for e in expected['evidence']) and project_dir is None:
        raise ValueError('regeneration requires original project directory')
    if meta.get('source_identity') == 'static_project_artifact':
        if manifest or not project_dir:
            raise ValueError('static regeneration requires --project-dir without a manifest')
        from _internal.structural_static import static_graph
        fresh = static_graph(project_dir, meta['selectors'])
    else:
        if not manifest:
            raise ValueError('manifest regeneration requires --manifest')
        fresh = manifest_graph(manifest, meta['selectors'], meta['sqlglot_version'] is not None,
                               project_dir, meta.get('git_commit'))
    if canonical(fresh) != canonical(expected):
        raise ValueError('regeneration mismatch: original inputs or extractor differ')
    return {'status':'REGENERATED_IDENTICAL','snapshot_id':expected['snapshot_id'],'coverage':expected['coverage']}


def seal_projection(payload):
    return {**payload,'projection_hash':digest(payload)}


def validate_projection(p):
    from _internal.structural_graph import closure
    if p.get('projection_hash') != digest({k:v for k,v in p.items() if k!='projection_hash'}):
        raise ValueError('projection fingerprint mismatch; regenerate from snapshot')
    nodes = {n['id']:n for n in p['nodes']}
    if len(nodes)!=len(p['nodes']) or not set(p['anchors'].values())<=nodes.keys():
        raise ValueError('invalid projection anchors or nodes')
    if p['selection_fingerprint'] != digest([p['snapshot_id'],p['anchors'],p['depth'],p['limit']]):
        raise ValueError('projection selection mismatch')
    if any(e['src'] not in nodes or e['dst'] not in nodes for e in p['edges']):
        raise ValueError('orphan projection edge')
    supported = {(e['subject_type'],e['subject_id']) for e in p['evidence']}
    if supported != ({('node',n) for n in nodes} | {('edge',e['id']) for e in p['edges']}):
        raise ValueError('projection evidence mismatch')
    if set(p['paths']) != nodes.keys():
        raise ValueError('projection path coverage mismatch')
    traversed = closure(p['anchors'].values(),p['edges'],'upstream',depth=p['depth'],limit=p['limit'])
    if traversed['paths'] != p['paths']:
        raise ValueError('projection paths do not match observed edges')
    return p


def coverage_gaps(p):
    return sorted(c['id'] for c in p['coverage'] if c.get('status') in {'PARSE_OR_EXTRACTION_ERROR','NO_COMPILED_SQL','UNRESOLVED_RESOURCE','STATIC_PARTIAL','STATIC_YAML_ERROR'} or c.get('parent_map_mismatch') or c.get('child_map_mismatch'))


def validate_projection_source(p, snapshot):
    """A self-hash detects corruption; regeneration from the store proves correspondence."""
    from _internal.structural_graph import variant, validate
    validate_projection(p); validate(snapshot)
    if canonical(variant(snapshot,p['anchors'],p['variant_id'],p['depth'],p['limit'])) != canonical(p):
        raise ValueError('projection does not match stored source snapshot')
    return p
