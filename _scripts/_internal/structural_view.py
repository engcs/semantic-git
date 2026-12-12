"""Offline, human-readable projection of a structural graph export."""
import json


def render(payload):
    data = json.dumps(payload, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return PAGE.replace('__GRAPH_PAYLOAD__', data, 1)


PAGE = """<!doctype html>
<html lang="pt-BR">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Semantic Git · Grafo estrutural</title>
<style>
:root{--ink:#192c34;--muted:#50646b;--line:#d4e0de;--paper:#fff;--accent:#175849;--tint:#eaf4f0;--amber:#805010;--warm:#fff3df}
*{box-sizing:border-box}body{margin:0;background:#f3f6f5;color:var(--ink);font:16px/1.55 system-ui,sans-serif}
header{background:#143b36;color:white;padding:2rem max(5vw,1rem)}header span{color:#c0dbd1;font-size:.85rem}h1{margin:.15rem 0 0;font-size:clamp(1.55rem,4vw,2.5rem);line-height:1.15}
main{max-width:1050px;margin:auto;padding:1.25rem clamp(.8rem,4vw,2rem) 4rem}
h2{font-size:1.25rem;margin:1.5rem 0 .65rem}h3{margin:.1rem 0 .65rem;font-size:1rem}p{margin:.35rem 0 .85rem}
h2,h3,li,summary,p,button,dd{overflow-wrap:anywhere}
nav{display:flex;gap:.45rem;flex-wrap:wrap}button,input{font:inherit;color:inherit;background:white;border:1px solid var(--line);border-radius:.55rem;padding:.5rem .75rem}
button,summary{cursor:pointer}button[aria-pressed=true]{background:var(--accent);color:white;border-color:var(--accent)}
:focus-visible{outline:3px solid #b26317;outline-offset:2px}.muted{color:var(--muted)}.group,.card{background:var(--paper);border:1px solid var(--line);border-radius:.75rem;margin:.6rem 0;padding:.8rem 1rem;min-width:0}
.card{border-left:4px solid var(--accent)}.card.modified{border-left-color:#bc7c22}.card header{padding:0;background:transparent;color:inherit;display:flex;align-items:start;justify-content:space-between;gap:.6rem}
.chip{font-size:.78rem;padding:.15rem .5rem;border-radius:.4rem;background:var(--tint);color:var(--accent)}.modified .chip{background:var(--warm);color:var(--amber)}
.sides{display:grid;grid-template-columns:minmax(0,1fr);gap:.7rem}.side{min-width:0;background:#f3f7f5;padding:.65rem .75rem;border-radius:.5rem}
@media(min-width:680px){.sides.paired{grid-template-columns:repeat(2,minmax(0,1fr))}}
details>summary{font-weight:600;padding:.45rem 0}details[open]>summary{margin-bottom:.25rem}
pre{margin:.35rem 0 .65rem;padding:.65rem;background:#eaf1ef;border-radius:.4rem;white-space:pre-wrap;overflow-wrap:anywhere;font: .82rem/1.5 ui-monospace,monospace}
ul,ol{padding-left:1.3rem;margin:.4rem 0 .6rem}li+li{margin-top:.4rem}
.route{border-left:2px solid #9fbbb3;margin:.4rem .1rem;padding-left:.9rem}
.list{display:grid;gap:.4rem}.list button{text-align:left;width:100%}
input{width:100%;margin:.4rem 0 .75rem}.witness{border-top:1px solid var(--line);padding:.5rem 0}
dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:.25rem .7rem;margin:.5rem 0}dd{margin:0}small{color:var(--muted)}
</style>
<header><span>Semantic Git</span><h1 id="title">Grafo estrutural</h1></header>
<main>
<nav id="views" aria-label="Versão"></nav>
<section id="overview" aria-label="Visão geral"></section>
<section id="examples"></section>
<section id="impact"></section>
<details id="explore" class="group"><summary>Explorar estrutura e dependências</summary>
<label for="search">Buscar por nome, tipo ou expressão</label><input id="search" type="search">
<div id="inventory"></div><div id="selection" tabindex="-1" hidden></div></details>
<details class="group"><summary>Cobertura e referências não resolvidas</summary><div id="coverage"></div></details>
</main>
<script type="application/json" id="payload">__GRAPH_PAYLOAD__</script>
<script>
const payload = JSON.parse(document.getElementById('payload').textContent);
const byId = id => document.getElementById(id);
const variants = Array.isArray(payload.roles);
const comparison = variants || (!payload.snapshot_id && typeof payload.before === 'string' && typeof payload.after === 'string');
const sides = ['before', 'after'];
const sideLabels = variants ? {before: payload.before.variant_id, after: payload.after.variant_id}
                            : {before: 'Antes', after: 'Depois'};
let mode = comparison ? 'diff' : 'after';

function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}
function detail(parent, title, className) {
  const element = add(parent, 'details', undefined, className);
  add(element, 'summary', title);
  return element;
}
function code(parent, data) {
  add(parent, 'pre', typeof data === 'string' ? data : JSON.stringify(data, null, 2));
}
function label(value) {
  return value?.properties?.alias || value?.properties?.name || value?.id?.split('.').at(-1) || '';
}
const titles = {
  model:'Modelos', source:'Fontes', macro:'Macros', test:'Testes', analysis:'Análises',
  projection:'Projeções', statement:'Instruções', cte:'CTEs', scope:'Escopos', subquery:'Subconsultas',
  case:'Condições CASE', where:'Filtros WHERE', qualify:'Filtros QUALIFY', having:'Filtros HAVING',
  join:'Junções', join_predicate:'Predicados de junção', aggregate:'Agregações', window:'Janelas',
  formula:'Fórmulas', wildcard:'Seleção de colunas', wildcard_column:'Colunas expandidas',
  group:'Agrupamentos', external:'Recursos externos', unresolved_column:'Colunas não resolvidas'
};
const statuses = {
  MODIFIED:'Alterado', ADDED:'Adicionado', REMOVED:'Removido', UNCHANGED:'Sem alteração',
  UNRESOLVED:'Indeterminado', COSMETIC:'Cosmético', RAW_HASH_CHANGED:'Fonte alterada'
};
function graphFor(side) {
  if (variants) return payload[side];
  if (!comparison) return payload;
  return {
    nodes: payload.nodes.map(row => row[side]).filter(Boolean),
    edges: payload.edges.map(row => row[side]).filter(Boolean),
    evidence: payload['evidence_' + side] || [],
    coverage: payload['coverage_' + side] || []
  };
}
function index(graph) {
  const result = {graph, nodes: new Map(), indexes: new Map(), contained: new Set()};
  for (const node of graph.nodes || []) result.nodes.set(node.id, node);
  function append(id, key, value) {
    if (!result.indexes.has(id)) result.indexes.set(id, {});
    const entry = result.indexes.get(id);
    (entry[key] ||= []).push(value);
  }
  for (const edge of graph.edges || []) {
    if (edge.kind === 'contains') {
      append(edge.src, 'operations', edge.dst);
      result.contained.add(edge.dst);
    } else {
      append(edge.dst, 'upstream', edge);
      append(edge.src, 'downstream', edge);
    }
  }
  for (const proof of graph.evidence || []) append(proof.subject_id, 'proof', proof);
  return result;
}
const afterGraph = index(graphFor('after'));
const graphs = {before: comparison ? index(graphFor('before')) : afterGraph, after: afterGraph};
function activeSides() { return mode === 'diff' ? sides : [mode]; }
function nodeById(id) { return graphs.after.nodes.get(id) || graphs.before.nodes.get(id); }
function formatId(id) { return label(nodeById(id)) || id.split('.').at(-1); }
function button(parent, title, handler) {
  const element = add(parent, 'button', title);
  element.type = 'button';
  element.onclick = handler;
  return element;
}
function nodeList(parent, items, side) {
  const list = add(parent, 'div', undefined, 'list');
  for (const item of items) button(list, label(item), () => showNode(item.id, side));
}
function groups(parent, items, side, grouping) {
  const grouped = new Map();
  for (const item of items) {
    const key = grouping(item);
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key).push(item);
  }
  for (const [key, values] of grouped) {
    const group = detail(parent, key + ' (' + values.length + ')', 'group');
    group.addEventListener('toggle', () => {
      if (group.open && group.children.length === 1) nodeList(group, values, side);
    });
  }
}
function inspect(parent, node, side) {
  if (!node) return;
  const context = graphs[side];
  const entry = context.indexes.get(node.id) || {};
  const metadata = detail(parent, 'Expressão e evidências');
  code(metadata, node.properties?.expression || node.properties || node);
  for (const proof of entry.proof || []) {
    const evidence = detail(metadata, proof.locator || proof.path || 'Evidência');
    code(evidence, proof);
  }
  const operations = (entry.operations || []).map(id => context.nodes.get(id)).filter(Boolean);
  if (operations.length) {
    const section = detail(parent, 'Operações internas (' + operations.length + ')');
    groups(section, operations, side, n => titles[n.kind] || n.kind);
  }
  for (const [key, text, endpoint] of [['upstream','De onde vem','src'],['downstream','Quem usa','dst']]) {
    const links = entry[key] || [];
    if (!links.length) continue;
    const section = detail(parent, text + ' (' + links.length + ')');
    const list = add(section, 'div', undefined, 'list');
    for (const edge of links) {
      const title = formatId(edge[endpoint]) + (edge.resolution === 'unresolved' ? ' · referência não resolvida' : '');
      if (context.nodes.has(edge[endpoint])) button(list, title, () => showNode(edge[endpoint], side));
      else add(list, 'p', title, 'muted');
    }
  }
}
function showNode(id, side) {
  const selection = byId('selection');
  byId('explore').open = true;
  selection.hidden = false;
  selection.replaceChildren();
  const card = add(selection, 'article', undefined, 'card');
  const node = graphs[side].nodes.get(id);
  add(card, 'h3', label(node));
  if (comparison) add(card, 'small', sideLabels[side]);
  inspect(card, node, side);
  selection.focus();
  selection.scrollIntoView({block:'nearest'});
}
function renderInventory() {
  const target = byId('inventory');
  target.replaceChildren();
  const term = byId('search').value.trim().toLocaleLowerCase('pt-BR');
  for (const side of activeSides()) {
    const {nodes, contained} = graphs[side];
    const visible = Array.from(nodes.values()).filter(node => {
      if (term) return JSON.stringify(node).toLocaleLowerCase('pt-BR').includes(term);
      return variants || (!contained.has(node.id) && node.kind !== 'unresolved_column');
    });
    if (comparison && mode === 'diff') add(target, 'h3', sideLabels[side]);
    if (!visible.length) add(target, 'p', 'Nenhum item encontrado.', 'muted');
    const byKind = n => titles[n.kind] || n.kind;
    const byModel = n => {
      const [owner, operation] = n.id.split('::', 2);
      return operation ? formatId(owner) : byKind(n);
    };
    groups(target, visible, side, variants && !term ? byModel : byKind);
  }
}
function renderOverview() {
  const overview = byId('overview');
  overview.replaceChildren();
  if (variants) {
    add(overview, 'h2', mode === 'diff' ? 'O que mudou' : 'Componentes em ' + sideLabels[mode]);
    for (const role of payload.roles) {
      const card = add(overview, 'article', undefined, 'card' + (mode === 'diff' && role.status === 'MODIFIED' ? ' modified' : ''));
      const heading = add(card, 'header');
      add(heading, 'h3', role.role.charAt(0).toUpperCase() + role.role.slice(1));
      if (mode === 'diff') add(heading, 'span', statuses[role.status] || role.status, 'chip');
      const description = payload.pilot?.role_notes?.[role.role];
      if (description) add(card, 'p', mode === 'diff' ? description.diff : description[mode]);
      if (mode === 'diff' && role.potential_dependency_change) {
        add(card, 'small', 'Dependências diferentes no recorte');
      }
      const technical = detail(card, 'Inspecionar lógica e evidências');
      const panels = add(technical, 'div', undefined, 'sides' + (mode === 'diff' ? ' paired' : ''));
      if (mode === 'diff' && role.potential_dependency_change) {
        const dependencies = detail(technical, 'O que mudou nas dependências');
        const fields = {before_only:'Só em ' + sideLabels.before, after_only:'Só em ' + sideLabels.after, shared_modified:'Alteradas nas duas exposições'};
        for (const [key, ids] of Object.entries(role.dependency_delta || {})) {
          if (!ids.length) continue;
          const items = detail(dependencies, fields[key] + ' (' + ids.length + ')');
          const list = add(items, 'ul');
          for (const id of ids) add(list, 'li', formatId(id));
        }
      }
      for (const side of activeSides()) {
        const panel = add(panels, 'section', undefined, 'side');
        add(panel, 'h3', sideLabels[side]);
        inspect(panel, role[side], side);
      }
    }
    return;
  }
  if (comparison && mode === 'diff') {
    add(overview, 'h2', 'Alterações estruturais');
    const changes = payload.nodes.filter(row => row.status !== 'UNCHANGED');
    for (const state of Object.keys(statuses)) {
      const rows = changes.filter(row => row.status === state);
      if (!rows.length) continue;
      const group = detail(overview, statuses[state] + ' (' + rows.length + ')', 'group');
      group.addEventListener('toggle', () => {
        if (!group.open || group.children.length > 1) return;
        for (const row of rows) {
          const card = detail(group, label(row.after || row.before), 'card');
          const panels = add(card, 'div', undefined, 'sides paired');
          for (const side of sides) if (row[side]) {
            const panel = add(panels, 'section', undefined, 'side');
            add(panel, 'h3', sideLabels[side]);
            inspect(panel, row[side], side);
          }
          if (row.reason) add(card, 'p', row.reason, 'muted');
          if (row.sql_ast) code(detail(card, 'Edições da AST'), row.sql_ast);
        }
      });
    }
    if (!changes.length) add(overview, 'p', 'Nenhuma alteração estrutural observada.');
  } else {
    add(overview, 'h2', 'Estrutura do projeto');
    const count = graphs[mode].nodes.size;
    add(overview, 'p', count + ' itens no recorte. Abra um grupo para navegar por modelos, operações e fontes.');
    byId('explore').open = true;
  }
}
function renderPilot() {
  const examples = byId('examples');
  const impact = byId('impact');
  examples.replaceChildren();
  impact.replaceChildren();
  if (payload.pilot?.witnesses?.length) {
    add(examples, 'h2', 'Casos verificados');
    if (payload.pilot.case_context) add(examples, 'p', payload.pilot.case_context);
    add(examples, 'p', payload.pilot.note, 'muted');
    const cases = detail(examples, 'Ver ' + payload.pilot.witnesses.length + ' cenários', 'group');
    for (const [name, a, b, c, d] of payload.pilot.witnesses) {
      const row = add(cases, 'article', undefined, 'witness');
      add(row, 'h3', name);
      const values = add(row, 'dl');
      for (const side of activeSides()) {
        add(values, 'dt', sideLabels[side]);
        const [executed, planned] = side === 'before' ? [a, b] : [c, d];
        const description = payload.pilot.result_labels
          ? (executed ? 'Conta como executado' : 'Fora de executado') + ' · ' +
            (planned ? 'Conta como programado' : 'Fora de programado')
          : executed + ' executado · ' + planned + ' programado';
        add(values, 'dd', description);
      }
    }
    add(cases, 'p', payload.pilot.summary, 'muted');
  }
  const paths = Object.values(payload.model_impact?.paths || {});
  if (paths.length) {
    add(impact, 'h2', 'Impacto potencial');
    const section = detail(impact, 'Ver rotas para ' + paths.length + ' consumidores', 'group');
    const buckets = new Map();
    for (const path of paths) {
      const first = path[1] || path[0];
      if (!buckets.has(first)) buckets.set(first, []);
      buckets.get(first).push(path);
    }
    for (const [first, routes] of buckets) {
      const group = detail(section, 'Via ' + formatId(first) + ' (' + routes.length + ')');
      for (const route of routes) {
        const item = detail(group, formatId(route.at(-1)));
        const list = add(item, 'ol', undefined, 'route');
        for (const id of route) add(list, 'li', formatId(id));
      }
    }
  }
}
function renderCoverage() {
  const parent = byId('coverage');
  parent.replaceChildren();
  if (payload.claim) add(parent, 'p', payload.claim, 'muted');
  for (const side of activeSides()) {
    const graph = graphs[side].graph;
    if (comparison) add(parent, 'h3', sideLabels[side]);
    const statuses = new Map();
    for (const row of graph.coverage || []) statuses.set(row.status, (statuses.get(row.status) || 0) + 1);
    const list = add(parent, 'ul');
    for (const [status, count] of statuses) add(list, 'li', count + ' · ' + status);
    const boundary = graph.unresolved_boundary || (graph.edges || []).filter(edge => edge.resolution === 'unresolved');
    add(parent, 'p', boundary.length + ' referências não resolvidas no recorte.');
    if (boundary.length) code(detail(parent, 'Referências não resolvidas'), boundary);
    if (graph.coverage?.length) code(detail(parent, 'Registros de cobertura'), graph.coverage);
  }
}
function paint() {
  for (const control of byId('views').children) control.setAttribute('aria-pressed',control.dataset.mode === mode);
  byId('selection').hidden = true;
  renderOverview();
  renderPilot();
  renderInventory();
  renderCoverage();
}
byId('title').textContent = payload.pilot?.title || (variants ? sideLabels.before + ' × ' + sideLabels.after : 'Grafo estrutural');
if (comparison) for (const [value, title] of [['diff','Comparar'],['before',sideLabels.before],['after',sideLabels.after]]) {
  const control = button(byId('views'), title, () => { mode = value; paint(); });
  control.id = value;
  control.dataset.mode = value;
}
byId('search').oninput = renderInventory;
paint();
</script>
</html>"""
