"""Optional adapter for compiled SQL and conservatively resolved column lineage."""
from __future__ import annotations

from collections import Counter, defaultdict

from sqlglot import Dialect, exp, parse, parse_one
from sqlglot.errors import OptimizeError, SqlglotError
from sqlglot.optimizer.scope import Scope, traverse_scope


def ast_path(expression):
    parts = []
    while expression.parent is not None:
        part = str(expression.arg_key)
        if expression.index is not None:
            part += f'[{expression.index}]'
        parts.append(part)
        expression = expression.parent
    return '/'.join(reversed(parts)) or 'root'


def identifier_key(dialect, expression):
    if isinstance(expression, exp.Identifier):
        return dialect.normalize_identifier(expression.copy()).name
    return None


def table_key(dialect, table):
    parts = tuple(identifier_key(dialect, part) for part in table.parts)
    if len(parts) == 3 and all(parts) and not set(table.args) - {'this', 'db', 'catalog', 'alias'}:
        return parts
    return None


def add_unresolved(graph, target, source, reason):
    ref = target + '::unresolved:' + source['locator'].split('.compiled_code:', 1)[1]
    graph.node(ref, 'unresolved_column', {
        'expression': source['rendered_expression'], 'reason': reason,
    }, source)
    graph.edge(ref, target, 'column_derivation', source, 'unresolved')


def link_model_columns(graph, resources, exports, pending, dialect):
    parser_dialect = Dialect.get_or_raise(dialect)
    relations = defaultdict(list)
    for model in exports:
        relation = resources[model].get('relation_name')
        if not relation:
            continue
        try:
            table = parse_one(relation, read=dialect, into=exp.Table)
        except SqlglotError:
            continue
        key = table_key(parser_dialect, table)
        if key is not None:
            relations[key].append(model)

    for consumer, target, relation, column, evidence in pending:
        parents = set((resources[consumer].get('depends_on') or {}).get('nodes', []))
        candidates = [model for model in relations[relation] if model in parents]
        columns = exports[candidates[0]].get(column, []) if len(candidates) == 1 else []
        if len(columns) == 1:
            graph.edge(columns[0], target, 'column_derivation', evidence, 'resolved')
            graph.edge(columns[0], target, 'column_derivation', {
                'source_kind': 'manifest', 'path': 'manifest.json',
                'input_hash': evidence['input_hash'], 'extractor': 'dbt_manifest',
                'locator': consumer + '.depends_on.nodes',
                'producer_relation_locator': candidates[0] + '.relation_name',
            }, 'resolved')
        else:
            add_unresolved(graph, target, evidence, 'MODEL_COLUMN_IDENTITY_UNPROVEN')


def extract_sql(graph, model, sql, dialect, artifact, original):
    from _internal.structural_graph import raw_hash

    sql_hash = raw_hash(sql.encode())
    parser_dialect = Dialect.get_or_raise(dialect)
    statements = [(index, statement) for index, statement in enumerate(parse(sql, read=dialect))
                  if statement is not None and not isinstance(statement, exp.Semicolon)]
    if not statements or any(next(statement.find_all(exp.Command), None) is not None
                             for _, statement in statements):
        raise ValueError('compiled SQL has no supported AST or contains an opaque command')

    def identifier(expression):
        return identifier_key(parser_dialect, expression)

    pending = []
    exported = None
    for number, statement in statements:
        prefix = f'{model}::stmt:{number}'

        def proof(expression):
            return {
                'source_kind': 'compiled_sql', 'path': 'manifest.json', 'input_hash': artifact,
                'sql_hash': sql_hash, 'locator': f'{model}.compiled_code:{number}/{ast_path(expression)}',
                'extractor': 'sqlglot', 'original_file_path': original,
                'rendered_expression': expression.sql(dialect=dialect),
            }

        def make(key, kind, expression, parent, **properties):
            source = proof(expression)
            normalized = expression.sql(dialect=dialect, comments=False)
            graph.node(key, kind, {'expression': normalized, **properties}, source,
                       source['rendered_expression'])
            graph.edge(parent, key, 'contains', source)
            return key

        make(prefix, 'statement', statement, model)
        scopes = traverse_scope(statement)
        scope_ids = {id(scope): prefix + '::scope:' + ast_path(scope.expression) for scope in scopes}
        scope_expressions = {id(scope.expression) for scope in scopes}
        outputs = {}
        for scope in scopes:
            expression = scope.expression
            scope_id = scope_ids[id(scope)]
            parent = expression.parent
            name = parent.alias_or_name if isinstance(parent, exp.CTE) else ''
            kind = 'cte' if name else 'subquery' if scope.is_subquery or scope.is_derived_table else 'scope'
            make(scope_id, kind, expression, scope_ids.get(id(scope.parent), prefix), name=name)
            if not isinstance(expression, exp.Select):
                continue

            sources = {}
            try:
                references_in_scope = list(scope.selected_sources.values())
            except OptimizeError:
                names = Counter(name for name, _ in scope.references)
                if not names.get('') or any(count > 1 for name, count in names.items() if name):
                    raise
                nested = {id(child.expression): child for child in scope.derived_table_scopes}
                references_in_scope = [
                    (reference, scope.sources.get(name) if name else nested.get(id(reference)))
                    for name, reference in scope.references
                ]
            for reference, source in references_in_scope:
                table_alias = reference.args.get('alias')
                source_name = table_alias.this if table_alias else reference.this
                if isinstance(reference.parent, exp.Subquery) and reference.parent.args.get('alias'):
                    source_name = reference.parent.args['alias'].this
                name_key = identifier(source_name)
                sources.setdefault(name_key, []).append(source)

            def local_parts(item):
                return item.walk(prune=lambda part: part is not item and id(part) in scope_expressions)

            def references(key, item):
                for column in local_parts(item):
                    if not isinstance(column, exp.Column) or column.is_star:
                        continue
                    qualifier = identifier(column.args.get('table'))
                    visible = sources.get(qualifier, []) if qualifier is not None else [
                        source for group in sources.values() for source in group
                    ]
                    # Unqualified references in multisource and correlated scopes stay unresolved.
                    candidates = []
                    if (len(visible) == 1 and isinstance(visible[0], Scope)
                            and not (qualifier is None and scope.can_be_correlated)
                            and not column.db and not column.catalog):
                        columns = outputs.get(id(visible[0]))
                        if columns is not None:
                            candidates = columns.get(identifier(column.this), [])
                    evidence = proof(column)
                    if len(candidates) == 1:
                        graph.edge(candidates[0], key, 'column_derivation', evidence, 'resolved')
                        continue
                    source = visible[0] if len(visible) == 1 else None
                    relation = table_key(parser_dialect, source) if isinstance(source, exp.Table) else None
                    if relation and not scope.can_be_correlated and not column.db and not column.catalog:
                        pending.append((model, key, relation, identifier(column.this), evidence))
                    else:
                        add_unresolved(graph, key, evidence, 'AMBIGUOUS_OR_UNKNOWN_COLUMN')

            def operations(key, item):
                kinds = ((exp.Case, 'case'), (exp.Window, 'window'), (exp.AggFunc, 'aggregate'),
                         (exp.Binary, 'formula'), (exp.Neg, 'formula'))
                for part in local_parts(item):
                    for cls, kind in kinds:
                        if isinstance(part, cls):
                            op = make(key + '::' + kind + ':' + ast_path(part), kind, part, key)
                            references(op, part)
                            break

            columns = defaultdict(list)
            complete = True
            for index, item in enumerate(expression.expressions):
                alias = item.alias_or_name or f'#{index}'
                projection = item.this if isinstance(item, exp.Alias) else item
                key = scope_id + f'::projection:{alias}:{index}'
                if item.is_star:
                    make(key, 'wildcard', item, scope_id, alias=alias)
                    qualifier = identifier(item.args.get('table'))
                    visible = sources.get(qualifier, []) if qualifier is not None else [
                        source for group in sources.values() for source in group
                    ]
                    star = item.this if isinstance(item, exp.Column) else item
                    source = visible[0] if len(visible) == 1 else None
                    expanded = outputs.get(id(source))
                    if expanded is None or any(star.args.values()) or scope.outer_columns:
                        add_unresolved(graph, key, proof(item), 'WILDCARD_SCHEMA_UNPROVEN')
                        complete = False
                    else:
                        for name_key, candidates in expanded.items():
                            for ordinal, candidate in enumerate(candidates):
                                output = make(
                                    key + f'::column:{name_key}:{ordinal}', 'wildcard_column',
                                    item, key, alias=name_key,
                                )
                                graph.edge(candidate, output, 'column_derivation', proof(item), 'resolved')
                                columns[name_key].append(output)
                    continue
                make(key, 'projection', projection, scope_id, alias=alias)
                alias_node = item.args.get('alias') if isinstance(item, exp.Alias) else (
                    item.this if isinstance(item, exp.Column) else None
                )
                if scope.outer_columns:
                    # Scope stores bare strings and loses quoting. Read the original AST instead.
                    alias_parent = expression.parent
                    alias_list = alias_parent.args.get('alias') if alias_parent is not None else None
                    declared = alias_list.args.get('columns', []) if alias_list else []
                    if index < len(declared):
                        alias_node = declared[index]
                    elif not declared:
                        alias_node = None
                name_key = identifier(alias_node)
                if name_key is None:
                    complete = False
                else:
                    columns[name_key].append(key)
                references(key, projection)
                operations(key, projection)
            if complete:
                outputs[id(scope)] = columns
                if expression is statement and len(statements) == 1:
                    exported = columns

            for kind in ('where', 'having', 'qualify', 'group'):
                part = expression.args.get(kind)
                if part is not None:
                    key = make(scope_id + '::' + kind, kind, part, scope_id)
                    references(key, part)
                    operations(key, part)
            for index, join in enumerate(expression.args.get('joins') or []):
                key = make(f'{scope_id}::join:{index}', 'join', join, scope_id)
                predicate = join.args.get('on')
                if predicate is not None:
                    condition = make(key + '::on', 'join_predicate', predicate, key)
                    references(condition, predicate)
                    operations(condition, predicate)
    return exported, pending


def statement_delta(before, after, dialect, expected_version):
    from sqlglot import __version__, diff
    from sqlglot.diff import Insert, Keep, Move, Remove, Update

    if expected_version != __version__:
        return {'classification': 'UNAVAILABLE', 'reason': 'SQLGLOT_VERSION_MISMATCH'}
    try:
        left, right = (parse_one(text, read=dialect) for text in (before, after))
    except SqlglotError as exc:
        return {'classification': 'UNAVAILABLE', 'reason': type(exc).__name__}
    for tree in (left, right):
        for item in tree.walk():
            item.comments = None
    if left == right:
        return {'classification': 'COSMETIC', 'edits': []}

    occurrences_before, occurrences_after = (Counter(tree.walk()) for tree in (left, right))
    edits = []
    for action in diff(left, right):
        if isinstance(action, Keep):
            continue
        if isinstance(action, (Insert, Remove)):
            source = action.expression if isinstance(action, Remove) else None
            target = action.expression if isinstance(action, Insert) else None
        elif isinstance(action, (Move, Update)):
            source, target = action.source, action.target
        else:
            continue
        edit = {'type': type(action).__name__.upper()}
        for side, expression in (('before', source), ('after', target)):
            if expression is not None:
                edit[side] = {'locator': ast_path(expression), 'expression': expression.sql(dialect=dialect)}
        if isinstance(action, Move):
            if source == target and ast_path(source) != ast_path(target):
                if occurrences_before[source] == occurrences_after[target] == 1:
                    edit['correspondence'] = 'UNIQUE_EXACT_SUBTREE'
                else:
                    edit['type'] = 'MOVE_CANDIDATE'
                    edit['correspondence'] = 'AMBIGUOUS_SUBTREE'
            else:
                edit['type'] = 'MOVE_CANDIDATE'
                edit['correspondence'] = 'HEURISTIC_ONLY'
        edits.append(edit)

    from _internal.structural_graph import canonical
    return {'classification': 'STRUCTURAL', 'edits': sorted(edits, key=canonical)}
