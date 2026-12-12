"""Optional SQLGlot adapter; compiled SQL only, conservative local lineage."""
from __future__ import annotations

from sqlglot import exp, parse
from sqlglot.optimizer.scope import Scope, traverse_scope


def extract_sql(g, model, sql, dialect, artifact, original):
    from _internal.structural_graph import raw_hash
    # The source is the compiled SQL field, never raw source line numbers.
    sql_hash=raw_hash(sql.encode())
    def proof(locator,expression=None):
        p={'source_kind':'compiled_sql','path':'manifest.json','input_hash':artifact,'sql_hash':sql_hash,'locator':model+'.compiled_code:'+locator,'extractor':'sqlglot','original_file_path':original}
        if expression is not None: p['rendered_expression']=expression.sql(dialect=dialect)
        return p
    def path(e):
        parts=[]
        while e.parent is not None:
            parts.append(str(e.arg_key)+('['+str(e.index)+']' if e.index is not None else ''))
            e=e.parent
        return '/'.join(reversed(parts)) or 'root'
    statements = [(index, statement) for index, statement in enumerate(parse(sql, read=dialect))
                  if statement is not None and not isinstance(statement, exp.Semicolon)]
    if not statements or any(next(statement.find_all(exp.Command), None) is not None
                             for _, statement in statements):
        raise ValueError('compiled SQL has no supported AST or contains an opaque command')
    for number, statement in statements:
        prefix=f'{model}::stmt:{number}'
        def make(key,kind,e,parent,properties=None):
            loc=f'{number}/{path(e)}'; p=proof(loc,e)
            props={'expression':e.sql(dialect=dialect),**(properties or {})}
            g.node(key,kind,props,p)
            g.edge(parent,key,'contains',p)
            return key
        make(prefix,'statement',statement,model)
        scopes=traverse_scope(statement); output={}; scope_ids={}; select_items=[]
        for scope in scopes:
            e=scope.expression
            scope_id=prefix+'::scope:'+path(e)
            scope_ids[id(scope)]=scope_id
            parent=e.parent
            name=parent.alias_or_name if isinstance(parent,exp.CTE) else ''
            make(scope_id,'cte' if name else 'scope',e,prefix,{'name':name})
            if not isinstance(e,exp.Select): continue
            outputs={}
            for i,item in enumerate(e.expressions):
                alias=item.alias_or_name or '#'+str(i)
                key=scope_id+'::projection:'+alias.upper()+':'+str(i)
                expr=item.this if isinstance(item,exp.Alias) else item
                make(key,'projection',expr,scope_id,{'alias':alias,'scope':name})
                outputs.setdefault(alias.upper(),[]).append(key)
                select_items.append((scope,key,expr))
                for subtype,cls in [('case',exp.Case),('window',exp.Window),('aggregate',exp.AggFunc)]:
                    for j,op in enumerate(expr.find_all(cls)):
                        make(key+'::'+subtype+':'+str(j),subtype,op,key)
            output[id(scope)]=outputs
            for kind in ('where','having','qualify','group'):
                part=e.args.get(kind)
                if part is not None: make(scope_id+'::'+kind,kind,part,scope_id)
            for i,join in enumerate(e.args.get('joins') or []):
                make(scope_id+'::join:'+str(i),'join',join,scope_id)
        # Resolve a column only to a unique explicit projection in a visible CTE.
        # Wildcards, physical tables, lateral/subquery scopes and ambiguous aliases remain unresolved.
        for scope,key,expr in select_items:
            sources=scope.sources
            for j,col in enumerate(expr.find_all(exp.Column)):
                if col.find_ancestor(exp.Select) is not scope.expression: continue
                candidates=[]; sources_to_check=[sources.get(col.table)] if col.table else list(sources.values()) if len(sources)==1 else []
                for source in sources_to_check:
                    if isinstance(source,Scope): candidates.extend(output.get(id(source),{}).get(col.name.upper(),[]))
                p=proof(f'{number}/{path(col)}',col)
                if len(candidates)==1:
                    g.edge(candidates[0],key,'column_derivation',p,'resolved')
                else:
                    ref=key+'::unresolved-column:'+str(j)
                    g.node(ref,'unresolved_column',{'expression':col.sql(dialect=dialect)},p)
                    g.edge(ref,key,'column_derivation',p,'unresolved')
