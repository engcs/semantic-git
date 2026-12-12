"""Partial dbt inventory from local YAML and direct literal Jinja outputs."""
from collections import defaultdict
from pathlib import Path
import re

from _internal.structural_graph import Graph, VERSION, closure, digest, raw_hash

TEMPLATE = re.compile(
    r'{%[-+]?\s*raw\s*[-+]?%}.*?{%[-+]?\s*endraw\s*[-+]?%}|{#.*?#}|{%.*?%}|{{(.*?)}}',
    re.DOTALL,
)
LITERAL = r"""(['"])([A-Za-z0-9_.-]+)\1"""
REF = re.compile(rf'\s*-?\s*ref\s*\(\s*{LITERAL}\s*\)\s*-?\s*')
SOURCE = re.compile(r"""\s*-?\s*source\s*\(\s*(['"])([A-Za-z0-9_.-]+)\1\s*,\s*(['"])([A-Za-z0-9_.-]+)\3\s*\)\s*-?\s*""")


def static_graph(project_dir, selectors=()):
    try:
        import yaml
    except ImportError as exc:
        raise ValueError('static dbt extraction requires PyYAML') from exc

    root = Path(project_dir).resolve()
    inputs = {}
    graph = Graph({
        'schema_version': 1, 'extractor_version': VERSION, 'selectors': sorted(set(selectors)),
        'source_identity': 'static_project_artifact', 'sqlglot_version': None,
        'yaml_version': yaml.__version__, 'manifest_schema': None, 'dialect': None,
        'completeness': 'PARTIAL_STATIC',
    })

    def read(path, locator='whole file'):
        if not path.resolve().is_relative_to(root):
            raise ValueError('static source escapes project directory')
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        inputs[relative] = raw_hash(data)
        return data.decode('utf-8-sig'), {
            'path': relative, 'input_hash': inputs[relative], 'locator': locator,
            'extractor': 'dbt_static',
            'source_kind': 'static_sql' if path.suffix == '.sql' else 'static_yaml',
        }

    config_text, _ = read(root / 'dbt_project.yml')
    config = yaml.safe_load(config_text)
    if not isinstance(config, dict) or not isinstance(config.get('name'), str):
        raise ValueError('invalid dbt project name')
    project = config['name']
    graph.metadata['project_key'] = project

    directories = config.get('model-paths', ['models'])
    if not isinstance(directories, list) or any(not isinstance(path, str) for path in directories):
        raise ValueError('unsupported model-paths')
    folders = [root / path for path in directories]
    if any(not folder.resolve().is_relative_to(root) for folder in folders):
        raise ValueError('static model path escapes project directory')
    files = sorted({path for folder in folders for path in folder.rglob('*')
                    if path.is_file() and path.suffix in {'.sql', '.yml', '.yaml'}})
    models, sources, sql_files = defaultdict(list), defaultdict(list), {}
    for path in files:
        text, proof = read(path)
        if path.suffix == '.sql':
            node = 'model.' + project + ':' + proof['path']
            models[path.stem].append(node)
            sql_files[node] = (text, proof)
            graph.node(node, 'model', {'name': path.stem, 'path': proof['path']}, proof, text)
            graph.coverage[node] = {'id': node, 'status': 'STATIC_PARTIAL'}
            continue

        try:
            data = yaml.safe_load(text)
            for index, source in enumerate(data.get('sources', []) if isinstance(data, dict) else []):
                for row, table in enumerate(source.get('tables', [])):
                    label = source['name'], table['name']
                    if not all(isinstance(part, str) for part in label):
                        raise ValueError('non-string source identity')
                    locator = f'sources[{index}].tables[{row}]'
                    node = 'source.' + project + ':' + proof['path'] + ':' + locator
                    graph.node(node, 'source', {'name': '.'.join(label)}, {**proof, 'locator': locator})
                    sources[label].append(node)
        except (yaml.YAMLError, ValueError, TypeError, KeyError, AttributeError) as exc:
            node = 'yaml:' + proof['path']
            graph.coverage[node] = {'id': node, 'status': 'STATIC_YAML_ERROR', 'diagnostic': type(exc).__name__}

    roots = sorted(node['id'] for node in graph.nodes.values()
                   if not selectors or any(term == node['id'] or term in node['properties']['name']
                                           for term in selectors))
    if not roots:
        raise ValueError('no matching roots')

    for model, (text, proof) in sql_files.items():
        for tag in TEMPLATE.finditer(text):
            body = tag.group(1)
            if body is None:
                continue
            ref = REF.fullmatch(body)
            source = SOURCE.fullmatch(body)
            if ref:
                candidates = models[ref[2]]
            elif source:
                candidates = sources[source[2], source[4]]
            else:
                candidates = []
            locator = {**proof, 'locator': f'characters [{tag.start()}, {tag.end()})'}
            if len(candidates) == 1:
                graph.edge(candidates[0], model, 'feeds', locator)
            else:
                external = model + f'::template:{tag.start()}'
                graph.node(external, 'external', {'name': 'unresolved Jinja output'}, locator)
                graph.edge(external, model, 'feeds', locator, 'unresolved')

    graph.metadata.update({
        'artifact_sha256': digest(inputs),
        'resource_inventory': sorted(node for node in graph.nodes if '::template:' not in node),
        'scope_roots': roots,
    })
    if selectors:
        edges = list(graph.edges.values())
        scoped = set(closure(roots, edges, 'upstream')['paths'])
        scoped.update(closure(roots, edges, 'downstream')['paths'])
        scoped.update(edge['src'] for edge in edges
                      if edge['resolution'] == 'unresolved' and edge['dst'] in scoped)
        graph.nodes = {key: node for key, node in graph.nodes.items() if key in scoped}
        graph.edges = {key: edge for key, edge in graph.edges.items()
                       if edge['src'] in scoped and edge['dst'] in scoped}
        graph.evidence = {key: proof for key, proof in graph.evidence.items()
                          if proof['subject_id'] in (graph.nodes if proof['subject_type'] == 'node' else graph.edges)}
        graph.coverage = {key: row for key, row in graph.coverage.items()
                          if key in scoped or row['status'] == 'STATIC_YAML_ERROR'}
    return graph.payload()
