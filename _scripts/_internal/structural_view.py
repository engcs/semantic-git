"""Standalone renderer. Embed local evidence safely; no network or external JS."""
import json


def render(payload):
    data=json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return '''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Semantic Git | Structural Graph</title><style>
:root{color-scheme:light;--ink:#152631;--muted:#536b79;--line:#dbe3e6;--blue:#245777;--green:#27765d;--red:#aa4739;--bg:#f5f7f7}*{box-sizing:border-box}body{margin:0;font:14px system-ui,sans-serif;color:var(--ink);background:var(--bg)}header{padding:26px 5%;background:#102c3b;color:white}header h1{margin:4px 0;font-size:clamp(24px,4vw,40px)}header p{color:#c4d8df;max-width:900px}main{max-width:1480px;margin:auto;padding:24px 4%}button,input,select{font:inherit;padding:9px 12px;border:1px solid var(--line);border-radius:5px;background:white;color:var(--ink)}button{cursor:pointer}button.active{background:var(--blue);color:white}.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:14px 0}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}.stat,.panel{background:white;border:1px solid var(--line);border-radius:8px;padding:15px}.stat b{font-size:25px;display:block}.muted,small{color:var(--muted)}.layout{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(280px,1fr);gap:14px}.panel{min-width:0}.scroll{overflow:auto;max-height:650px}.node{width:100%;text-align:left;margin-bottom:6px;border-left:4px solid #8da0ad;overflow-wrap:anywhere}.node.MODIFIED,.node.RAW_HASH_CHANGED{border-left-color:#b97822}.node.ADDED{border-left-color:var(--green)}.node.REMOVED{border-left-color:var(--red)}.node.UNRESOLVED{border-left-color:#969696}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef3f4;padding:12px;border-radius:6px;font-size:12px}h2{font-size:18px;margin:0 0 10px}h3{font-size:14px;overflow-wrap:anywhere}svg{min-width:800px;width:100%;height:auto}.sides{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}.side{min-width:0}@media(min-width:1000px){.sides.comparison{grid-template-columns:repeat(2,minmax(0,1fr))}}#coverage li{overflow-wrap:anywhere;margin-block:6px}.relation{display:block;width:100%;text-align:left;overflow-wrap:anywhere;margin-block:4px}.warning{background:#fff5df;border-left:4px solid #b97822;padding:12px;margin:12px 0}table{border-collapse:collapse;width:100%;table-layout:fixed;overflow-wrap:anywhere}td,th{border-bottom:1px solid var(--line);padding:8px;text-align:left}table th:first-child{width:36%}th{color:var(--muted)}@media(max-width:800px){.layout{grid-template-columns:1fr}.scroll{max-height:400px}}
</style><header><small style="color:#a8c9d7">SEMANTIC GIT / CHANGE-025</small><h1>Structural Graph Lab</h1><p>Comparação de estrutura, dependências e evidências. Uma alteração estrutural não é automaticamente uma alteração de significado.</p></header><main><div id="warning" class="warning"></div><div id="stats" class="stats"></div><div class="bar"><button id="before">V1 / Antes</button><button id="after">V2 / Depois</button><button id="diff">Diff</button><input id="search" placeholder="Buscar nó ou expressão" aria-label="Buscar"><select id="status"><option value="">Todos os estados</option><option>MODIFIED</option><option>ADDED</option><option>REMOVED</option><option>UNCHANGED</option><option>UNRESOLVED</option><option>RAW_HASH_CHANGED</option><option>COSMETIC</option></select></div><div class="layout"><section class="panel"><h2>Estrutura navegável</h2><div id="graph" class="scroll"></div><h3>Nós e papéis</h3><button id="up" hidden>Voltar ao recorte</button><div id="nodes" class="scroll"></div></section><section class="panel"><h2>Inspeção e evidências</h2><div id="detail" class="scroll"><p>Selecione um nó.</p></div></section></div><section class="panel" style="margin-top:14px"><h2>Cobertura e resultados de testes</h2><div id="coverage"></div></section></main><script id="payload" type="application/json">'''+data+'''</script><script>
const P=JSON.parse(document.getElementById('payload').textContent), $=id=>document.getElementById(id), variant=Array.isArray(P.roles), snapshot=Array.isArray(P.nodes)&&(!!P.snapshot_id||P.nodes.some(n=>n.kind)), diff=variant||!snapshot;let mode=diff?'diff':'after', focus=null;
function el(tag,text,parent,cls){const e=document.createElement(tag);if(text!==null)e.textContent=text;if(cls)e.className=cls;if(parent)parent.append(e);return e}function clear(e){e.replaceChildren()}function pre(parent,v){el('pre',typeof v==='string'?v:JSON.stringify(v,null,2),parent)}function short(n){return n?.properties?.alias||n?.properties?.name||n?.id?.split('.').pop()||''}
function entries(){if(variant){if(mode==='diff')return P.roles.map(x=>({id:x.role,...x}));return P[mode].nodes.map(n=>({id:n.id,[mode]:n,status:''}))}if(snapshot)return P.nodes.map(n=>({id:n.id,after:n,status:''}));return P.nodes.filter(n=>mode==='diff'||n[mode]).map(n=>n)}
function graphData(){if(variant)return mode==='diff'?{nodes:[...P.before.nodes,...P.after.nodes],edges:[...P.before.edges,...P.after.edges]}:P[mode];if(snapshot)return P;const nodes=P.nodes.map(n=>mode==='diff'?(n.after||n.before):n[mode]).filter(Boolean),edges=P.edges.map(e=>mode==='diff'?(e.after||e.before):e[mode]).filter(Boolean);return {nodes,edges}}
function sideGraph(side){if(variant)return P[side];if(snapshot)return P;return {nodes:P.nodes.map(n=>n[side]).filter(Boolean),edges:P.edges.map(e=>e[side]).filter(Boolean),evidence:P['evidence_'+side]||[]}}
function selectNode(id){
  const entry=entries().find(row=>row.id===id);
  if(entry){info(entry);return}
  const sides={id};
  for(const side of ['before','after']){
    if((snapshot&&side==='before')||(mode!=='diff'&&side!==mode))continue;
    const found=sideGraph(side).nodes.find(n=>n.id===id);
    if(found)sides[side]=found;
  }
  if(sides.before||sides.after)info(sides)
}
function info(entry){
  const detail=$('detail');
  clear(detail);
  el('h3',entry.id,detail);
  if(entry.status)el('p',entry.status,detail,'muted');
  if(entry.reason)el('p',entry.reason,detail,'warning');
  if(entry.dependency_delta){
    el('h3','Diferenças nas dependências',detail);
    pre(detail,entry.dependency_delta)
  }
  if(entry.sql_ast){
    const edits=el('details',null,detail);
    el('summary','Edições da AST',edits);
    pre(edits,entry.sql_ast)
  }
  const panes=el('div',null,detail,entry.before&&entry.after?'sides comparison':'sides');
  for(const side of ['before','after']){
    const node=entry[side];
    if(!node)continue;
    const panel=el('section',null,panes,'side');
    el('h3',snapshot?'Snapshot':side==='before'?'Antes / V1':'Depois / V2',panel);
    pre(panel,node.properties||node);
    const view=sideGraph(side);
    const evidence=(view.evidence||[]).filter(e=>e.subject_id===node.id);
    const sources=el('details',null,panel);
    el('summary','Evidências ('+evidence.length+')',sources);
    for(const item of evidence)pre(sources,item);
    const children=view.edges.filter(e=>e.kind==='contains'&&e.src===node.id);
    if(children.length){
      const expand=el('button','Expandir operações ('+children.length+')',panel);
      expand.onclick=()=>{focus=node.id;$('search').value='';$('status').value='';paint()}
    }
    const neighbors=view.edges.filter(e=>e.kind!=='contains'&&(e.src===node.id||e.dst===node.id));
    const relations=el('details',null,panel);
    el('summary','Dependências ('+neighbors.length+')',relations);
    for(const edge of neighbors.slice(0,80)){
      const incoming=edge.dst===node.id;
      const other=incoming?edge.src:edge.dst;
      const button=el('button',(incoming?'Upstream':'Downstream')+' · '+edge.kind+' · '+other,
                      relations,'relation');
      button.onclick=()=>selectNode(other)
    }
    if(neighbors.length>80)el('p','Primeiras 80 relações no recorte.',relations,'muted');
  }
}
function paint(){for(const m of ['before','after','diff']){$(m).classList.toggle('active',mode===m);$(m).disabled=!!snapshot&&m!=='after'}const graph=graphData();
const children=new Set(graph.edges.filter(e=>e.kind==='contains'&&e.src===focus).map(e=>e.dst));
const internal=new Set(graph.edges.filter(e=>e.kind==='contains').map(e=>e.dst));
const query=$('search').value.toLowerCase(),status=$('status').value;
$('up').hidden=!focus;
const a=focus?[...children].map(id=>entries().find(row=>row.id===id)
   || {id, [mode==='before'?'before':'after']:graph.nodes.find(node=>node.id===id)})
   : entries().filter(row=>variant||query||status||(!internal.has(row.id)&&(row.after||row.before)?.kind!=='unresolved_column'));
const filtered=a.filter(n=>(!status||n.status===status)&&JSON.stringify(n).toLowerCase().includes(query));clear($('stats'));for(const [name,v] of [['Itens no recorte',a.length],['Modificados',a.filter(n=>n.status==='MODIFIED').length],['Visíveis',filtered.length]]){let e=el('div',null,$('stats'),'stat');el('b',String(v),e);el('small',name,e)}clear($('nodes'));for(const n of filtered.slice(0,500)){let b=el('button',(n.status?n.status+' · ':'')+(variant&&mode==='diff'?n.id:(n.after||n.before).kind+' · '+short(n.after||n.before)),$('nodes'),'node '+(n.status||''));b.onclick=()=>info(n)}if(filtered.length>500)el('p','Recorte visual limitado a 500; refine a busca.',$('nodes'),'muted');const g=graph;const visible=new Set(filtered.flatMap(row=>[row.before?.id,row.after?.id]).filter(Boolean));if(variant&&mode==='diff'){for(const edge of g.edges){if(visible.has(edge.dst))visible.add(edge.src)}}const all=new Map(g.nodes.map(n=>[n.id,n]));const chosen=[...new Set(g.edges.flatMap(e=>[e.src,e.dst]))].filter(id=>all.has(id)&&visible.has(id));const shown=chosen.slice(0,42);clear($('graph'));if(mode==='diff')el('p','União visual de contexto; selecione Antes ou Depois para inspecionar um único lado.',$('graph'),'muted');if(shown.length){const NS='http://www.w3.org/2000/svg',s=document.createElementNS(NS,'svg');s.setAttribute('viewBox','0 0 840 '+(Math.ceil(shown.length/3)*95+20));$('graph').append(s);const pts=new Map(shown.map((id,i)=>[id,[20+(i%3)*275,20+Math.floor(i/3)*95]]));function svg(t,attrs){const e=document.createElementNS(NS,t);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);s.append(e);return e}for(const e of g.edges){if(!pts.has(e.src)||!pts.has(e.dst))continue;let [x,y]=pts.get(e.src),[xx,yy]=pts.get(e.dst);svg('path',{d:'M'+(x+120)+' '+(y+48)+' L'+(xx+120)+' '+yy,stroke:'#a8bcc8','stroke-width':1.5,fill:'none'})}for(const id of shown){let [x,y]=pts.get(id),n=all.get(id);let r=svg('rect',{x,y,width:245,height:48,rx:6,fill:'#eff5f7',stroke:'#7896a6',cursor:'pointer'});let t=svg('text',{x:x+8,y:y+20,'font-size':11,fill:'#183645'});t.textContent=short(n).slice(0,34);let l=svg('text',{x:x+8,y:y+35,'font-size':10,fill:'#597181'});l.textContent=n.kind;r.onclick=()=>{const sides={id};for(const side of ['before','after']){if(snapshot&&side==='before'||mode!=='diff'&&side!==mode)continue;const node=sideGraph(side).nodes.find(x=>x.id===id);if(node)sides[side]=node}info(sides)};t.onclick=r.onclick;l.onclick=r.onclick}el('small','Mostrando até 42 nós conectados neste recorte.',$('graph'))}else el('p','Sem relações resolvidas neste recorte.',$('graph'),'muted');}
$('warning').textContent=P.claim||P.metadata?.note||'Projeção estrutural derivada; cobertura não implica equivalência de comportamento.';for(const m of ['before','after','diff'])$(m).onclick=()=>{mode=m;focus=null;clear($('detail'));paint()};$('up').onclick=()=>{focus=null;paint()};$('search').oninput=paint;$('status').onchange=paint;const cv=$('coverage');if(P.pilot){el('p',P.pilot.note,cv);const table=el('table',null,cv);const head=el('tr',null,table);for(const h of ['Cenário','V1 executado','V1 programado','V2 executado','V2 programado'])el('th',h,head);for(const w of P.pilot.witnesses){let tr=el('tr',null,table);for(const v of w)el('td',String(v),tr)}el('p',P.pilot.summary,cv,'muted')}if(P.model_impact?.paths){
  const impact=el('details',null,cv);
  el('summary','Caminhos de impacto potencial',impact);
  const paths=el('ul',null,impact);
  for(const path of Object.values(P.model_impact.paths))el('li',path.join(' → '),paths);
}
const coverage=variant?{before:P.before.coverage,after:P.after.coverage,unresolved_before:P.before.unresolved_boundary||[],unresolved_after:P.after.unresolved_boundary||[],frontier_before:P.before.frontier||[],frontier_after:P.after.frontier||[]}:P.coverage||{before:P.coverage_before,after:P.coverage_after};const details=el('details',null,cv);el('summary','Inspecionar cobertura e fronteiras',details);pre(details,coverage);paint();
</script></html>'''
