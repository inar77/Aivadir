'use strict';
// Optional source-only renderings. This module receives a single public
// source table, never fields, answers, grading, project history or events.
// A changed/unsupported schema deliberately falls back to the full table.
(()=>{
 const SVG='http://www.w3.org/2000/svg';
 const DAG_IDS=['A','B','C','D','E','F'];
 const STATES=['draft','review','approved','archived'];
 const same=(lhs,rhs)=>Array.isArray(lhs)&&lhs.length===rhs.length&&lhs.every((x,i)=>x===rhs[i]);
 const key=(a,b)=>a+'>'+b;
 function make(tag,attrs={},text=null){const n=document.createElementNS(SVG,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==null)n.textContent=text;return n;}
 // Fixed, equally sized nodes. Positions are editorial, not times or a
 // computed schedule. Every path is neutral and drawn only if in the source.
 const DAG_LAYOUT={
  wide:{size:[620,244],nodes:{A:[25,99],B:[185,34],C:[185,164],D:[345,164],E:[345,34],F:[505,99]},box:[88,48],edges:{
   'A>B':'M113 119 C142 119 151 58 185 58','A>C':'M113 127 C142 127 151 188 185 188',
   'B>E':'M273 58 H345','B>D':'M273 68 C312 68 309 174 345 174','C>D':'M273 188 H345',
   'D>F':'M433 184 C472 184 475 127 505 127','E>F':'M433 58 C472 58 475 119 505 119'}},
  narrow:{size:[320,318],nodes:{A:[114,10],B:[25,90],C:[203,90],D:[203,175],E:[25,175],F:[114,255]},box:[92,45],edges:{
   'A>B':'M145 55 C145 72 71 70 71 90','A>C':'M175 55 C175 72 249 70 249 90',
   'B>E':'M67 135 V175','B>D':'M105 135 C125 157 226 151 226 175','C>D':'M252 135 V175',
   'D>F':'M249 220 C249 241 184 237 184 255','E>F':'M71 220 C71 241 141 237 141 255'}}
 };
 // A static view of the rule table. No event-log traversal, no simulated or
 // highlighted current/end state. Layout does not denote a timestamp.
 const FSM_LAYOUT={
  wide:{size:[620,152],nodes:{draft:[18,54],review:[181,54],approved:[355,54],archived:[510,54]},box:[96,44],edges:{
    'draft>review':['M114 66 C138 34 157 34 181 66',148,31,'middle'],
    'review>draft':['M181 86 C157 116 138 116 114 86',148,126,'middle'],
    'review>approved':['M277 76 H355',316,61,'middle'],
    'approved>archived':['M451 76 H510',480,61,'middle']}},
  narrow:{size:[320,218],nodes:{draft:[12,30],review:[196,30],approved:[196,146],archived:[12,146]},box:[112,44],edges:{
    'draft>review':['M124 42 C148 12 172 12 196 42',160,12,'middle'],
    'review>draft':['M196 62 C172 90 148 90 124 62',160,104,'middle'],
    'review>approved':['M252 74 V146',260,115,'start'],
    'approved>archived':['M196 168 H124',160,156,'middle']}}
 };
 function dag(source){
  if(!same(source?.columns,['ID','Czas [min]','Poprzednicy (- = brak)'])||!Array.isArray(source?.rows)||source.rows.length!==DAG_IDS.length)return null;
  const nodes=new Map(),edges=[];
  for(const row of source.rows){
   if(!Array.isArray(row)||row.length!==3)return null;
   const [id,minutes,pre]=row;
   if(!DAG_IDS.includes(id)||nodes.has(id)||!Number.isSafeInteger(minutes)||minutes<0||minutes>9999||typeof pre!=='string')return null;
   nodes.set(id,minutes);
   // Only the explicit source literal '-' or its comma-separated predecessor
   // names are accepted. Nothing may be added from a scoring model.
   if(pre==='-')continue;
   if(!/^[A-F](,[A-F])*$/.test(pre))return null;
   const prev=pre.split(',');if(new Set(prev).size!==prev.length)return null;
   for(const from of prev){const relation=key(from,id);if(!DAG_LAYOUT.wide.edges[relation]||!DAG_LAYOUT.narrow.edges[relation])return null;edges.push({from,to:id});}
  }
  if(DAG_IDS.some(id=>!nodes.has(id)))return null;
  return {nodes,edges};
 }
 function fsm(source){
  if(!same(source?.columns,['Stan przed','Zdarzenie','Stan po'])||!Array.isArray(source?.rows)||source.rows.length<1||source.rows.length>4)return null;
  const start=/początkowy stan = ([a-z]+)$/.exec(source.title||'')?.[1];if(!STATES.includes(start))return null;
  const nodes=new Set([start]),seen=new Set(),edges=[];
  for(const row of source.rows){
   if(!Array.isArray(row)||row.length!==3)return null;
   const [from,event,to]=row,relation=key(from,to);
   // Reject unsupported geometries and unusually long event names instead of
   // drawing an approximate or overlapping transition with made-up meaning.
   if(!STATES.includes(from)||!STATES.includes(to)||typeof event!=='string'||!/^[a-z]{1,10}$/.test(event)||seen.has(relation)||!FSM_LAYOUT.wide.edges[relation]||!FSM_LAYOUT.narrow.edges[relation])return null;
   seen.add(relation);nodes.add(from);nodes.add(to);edges.push({from,event,to});
  }
  // Preserve all state names from source, including the initial state.
  return {nodes,edges,start};
 }
 const descriptions={
  dag:model=>`Zależności z tabeli. ${DAG_IDS.map(id=>`${id}: ${model.nodes.get(id)} min`).join('; ')}. Poprzednik do czynności: ${model.edges.map(e=>`${e.from} → ${e.to}`).join('; ')}. Położenia nie są osią czasu.`,
  fsm:model=>`Dozwolone przejścia z tabeli, początkowy stan ${model.start}. ${model.edges.map(e=>`${e.from}, zdarzenie ${e.event}, następny stan ${e.to}`).join('; ')}. Schemat nie pokazuje kolejności dziennika ani jego wyników.`
 };
 function svg(model,kind,mode){
  const isDAG=kind==='dag',layout=(isDAG?DAG_LAYOUT:FSM_LAYOUT)[mode];
  const root=make('svg',{class:`xp-source-graph-svg xp-source-graph-${mode}`,viewBox:`0 0 ${layout.size.join(' ')}`,role:'img','aria-label':descriptions[kind](model),focusable:'false','data-source-graph-mode':mode});
  const markerId=`xp-source-${kind}-${mode}-arr`;
  const defs=make('defs'),marker=make('marker',{id:markerId,viewBox:'0 0 9 9',refX:8,refY:4.5,markerWidth:7,markerHeight:7,orient:'auto-start-reverse',markerUnits:'strokeWidth'});
  marker.append(make('path',{d:'M0 0 9 4.5 0 9Z',class:'xp-source-graph-arrow'}));defs.append(marker);root.append(defs);
  // All relationship lines are derived from public rows; this code never
  // consults the answer list, start/finish calculations or event journal.
  for(const e of model.edges){
   const geom=layout.edges[key(e.from,e.to)],attrs={'data-source-from':e.from,'data-source-to':e.to};
   if(!isDAG)attrs['data-source-event']=e.event;
   const edge=make('g',attrs);edge.append(make('path',{d:isDAG?geom:geom[0],class:'xp-source-graph-edge','marker-end':`url(#${markerId})`}));
   if(!isDAG)edge.append(make('text',{x:geom[1],y:geom[2],class:'xp-source-graph-event','text-anchor':geom[3]},e.event));
   root.append(edge);
  }
  const ids=isDAG?DAG_IDS:STATES.filter(id=>model.nodes.has(id));
  for(const id of ids){
   const [x,y]=layout.nodes[id],[w,h]=layout.box,attrs={'data-source-node':id};if(isDAG)attrs['data-source-minutes']=model.nodes.get(id);
   const item=make('g',attrs);item.append(make('rect',{x,y,width:w,height:h,rx:4,class:'xp-source-graph-box'}));
   item.append(make('text',{x:x+w/2,y:y+(isDAG?20:27),'text-anchor':'middle',class:'xp-source-graph-id'},id));
   if(isDAG)item.append(make('text',{x:x+w/2,y:y+37,'text-anchor':'middle',class:'xp-source-graph-data'},`${model.nodes.get(id)} min`));root.append(item);
  }
  return root;
 }
 function build(id,source,index){
  if(index!==0)return null;
  const kind=id==='dependency-dag'?'dag':id==='workflow-trace'?'fsm':null;
  if(!kind)return null;
  const model=kind==='dag'?dag(source):fsm(source);if(!model)return null;
  const details=document.createElement('details');details.className='xp-source-graph';details.dataset.experimentSourceGraph=id;
  const summary=document.createElement('summary');summary.textContent=kind==='dag'?'Schemat zależności ze źródła':'Schemat dozwolonych stanów';
  const note=document.createElement('span');note.className='xp-source-graph-hint';note.textContent='Widok pomocniczy';summary.append(note);details.append(summary);
  const figure=document.createElement('figure');figure.append(svg(model,kind,'wide'),svg(model,kind,'narrow'));
  const cap=document.createElement('figcaption');cap.textContent=kind==='dag'?'Strzałka prowadzi od poprzednika do zadania. Czasy w węzłach pochodzą z tabeli. Układ nie jest harmonogramem i nie oblicza rozwiązania.':`Początkowy stan: ${model.start} (z tabeli). Strzałki pokazują wyłącznie dozwolone przejścia. Nie odtwarzają dziennika zdarzeń.`;figure.append(cap);details.append(figure);
  return details;
 }
 window.AivadirExperimentSourceDiagrams=Object.freeze({build});
})();
