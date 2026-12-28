'use strict';
// Personal, fictional projects. No profile, saved assessment, code execution,
// file upload to a service, external service, persistence, or automatic task assignment.
(() => {
 const HOST=document.getElementById('lab-workspace'), V='experiments.v1', BASE='/api/experiments', REQUEST_LIMIT=15000;
 const FOCUS=['diagnosis','precision','planning','handover','systems'];
 const METHODS=['paper','spreadsheet','python'];
 const SHORT_METHOD={paper:'papier',spreadsheet:'arkusz',python:'Python'};
 const SHORT_FOCUS={diagnosis:'Analiza',precision:'Dokładność',systems:'Procesy',planning:'Planowanie',handover:'Dokumentacja'};
 const STATES=['missing','match','review'];
 const FILTER_REASONS=['time','method','focus'];
 let session=null;
 const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
 const btn=(text,cls,act)=>{const e=el('button',text,cls);e.type='button';if(act)e.onclick=act;return e;};
 const own=(v,k)=>Object.hasOwn(v,k);
 const keys=(v,k)=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===k.length&&k.every(x=>own(v,x));
 const list=(v,min,max)=>Array.isArray(v)&&v.length>=min&&v.length<=max;
 const text=(v,max=4000)=>typeof v==='string'&&v.trim().length>0&&v.length<=max;
 const id=v=>typeof v==='string'&&/^[a-z0-9][a-z0-9_-]{0,62}$/.test(v);
 const int=(v,lo=-1e9,hi=1e9)=>Number.isSafeInteger(v)&&v>=lo&&v<=hi;
 const ids=(v,available,min=0)=>list(v,min,available.length)&&v.every(x=>available.includes(x))&&new Set(v).size===v.length;
 const boolOrNull=v=>v===null||typeof v==='boolean';
 const label=(which,id,def=id)=>which.find(x=>x.id===id)?.label||def;
 const allText=(v,min,max)=>list(v,min,max)&&v.every(x=>text(x));
 const safeCell=v=>v===null||typeof v==='boolean'||Number.isSafeInteger(v)||typeof v==='string'&&v.length<=4000;
 const hex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
 const by=(s,id)=>s.catalog.items.find(x=>x.id===id);
 function itemValid(x){
  return keys(x,['id','title','focus','minutes','methods','deliverable','brief'])&&id(x.id)&&text(x.title,200)&&
   ids(x.focus,FOCUS,1)&&int(x.minutes,1,480)&&ids(x.methods,METHODS,1)&&text(x.deliverable)&&text(x.brief);
 }
 function catalogValid(x){
  const pair=(v,expected)=>list(v,expected.length,expected.length)&&v.every(y=>keys(y,['id','label'])&&expected.includes(y.id)&&text(y.label,120))&&new Set(v.map(y=>y.id)).size===expected.length;
  return keys(x,['version','focus','methods','items','note'])&&x.version===V&&pair(x.focus,FOCUS)&&pair(x.methods,METHODS)&&
   list(x.items,1,60)&&x.items.every(itemValid)&&new Set(x.items.map(y=>y.id)).size===x.items.length&&text(x.note);
 }
 function fieldValid(f){
  return keys(f,['id','label','kind','nullable','minimum','maximum','choices'])&&id(f.id)&&text(f.label,200)&&typeof f.nullable==='boolean'&&
   ['integer','token','boolean','digest'].includes(f.kind)&&
   list(f.choices,0,60)&&f.choices.every(x=>text(x,200))&&new Set(f.choices).size===f.choices.length&&
   (f.kind==='integer'?(f.minimum===null||int(f.minimum))&&(f.maximum===null||int(f.maximum))&&(f.minimum===null||f.maximum===null||f.minimum<=f.maximum)&&f.choices.length===0:
     f.minimum===null&&f.maximum===null&&(f.kind==='token'?f.choices.length>0:f.choices.length===0));
 }
 function detailValid(v,item){
  if(!keys(v,['version','item','sources','steps','fields','criteria','note'])||v.version!==V||!itemValid(v.item))return false;
  for(const key of Object.keys(item)){
   if(JSON.stringify(v.item[key])!==JSON.stringify(item[key]))return false;
  }
  return list(v.sources,1,24)&&v.sources.every(x=>keys(x,['title','columns','rows'])&&text(x.title,200)&&
    allText(x.columns,1,24)&&list(x.rows,1,200)&&x.rows.every(r=>list(r,x.columns.length,x.columns.length)&&r.every(safeCell)))&&
   allText(v.steps,1,24)&&allText(v.criteria,1,24)&&list(v.fields,1,80)&&v.fields.every(fieldValid)&&new Set(v.fields.map(x=>x.id)).size===v.fields.length&&text(v.note);
 }
 function fieldValue(f,v){
  if(v===null)return f.nullable;
  if(f.kind==='integer')return int(v,f.minimum??-1e9,f.maximum??1e9);
  if(f.kind==='token')return f.choices.includes(v);
  if(f.kind==='boolean')return typeof v==='boolean';
  return hex(v);
 }
 function calcExpected(item,input){
  const time=input.minutes===null?null:input.minutes>=item.minutes;
  const common=input.methods===null?[]:item.methods.filter(x=>input.methods.includes(x));
  const method=input.methods===null?null:common.length>0;
  const matched=item.focus.filter(x=>input.focus.includes(x));
  return {time,method,common,matched};
 }
 const sameSet=(a,b)=>a.length===b.length&&a.every(x=>b.includes(x));
 function fitValid(v,c,input){
  if(!keys(v,['version','rows','note'])||v.version!==V||!text(v.note)||!list(v.rows,c.items.length,c.items.length)||new Set(v.rows.map(x=>x?.id)).size!==c.items.length)return false;
  return v.rows.every(r=>{
   if(!keys(r,['id','fits_conditions','time_fits','method_fits','common_methods','focus_matches','focus_filter_applied','focus_fits','time_shortfall_minutes','blockers','unknown']))return false;
   const it=c.items.find(x=>x.id===r.id);if(!it)return false;
   const expected=calcExpected(it,input),applied=input.focus.length>0,focusOK=!applied||expected.matched.length>0;
   const bad=[...(expected.time===false?['time']:[]),...(expected.method===false?['method']:[]),...(!focusOK?['focus']:[])];
   const unknown=[...(expected.time===null?['time']:[]),...(expected.method===null?['method']:[])];
   return typeof r.fits_conditions==='boolean'&&r.fits_conditions===(bad.length===0)&&r.time_fits===expected.time&&r.method_fits===expected.method&&
    ids(r.common_methods,METHODS)&&sameSet(r.common_methods,expected.common)&&ids(r.focus_matches,FOCUS)&&sameSet(r.focus_matches,expected.matched)&&
    r.focus_filter_applied===applied&&r.focus_fits===focusOK&&r.time_shortfall_minutes===(expected.time===null?null:Math.max(0,it.minutes-input.minutes))&&
    ids(r.blockers,FILTER_REASONS)&&sameSet(r.blockers,bad)&&ids(r.unknown,['time','method'])&&sameSet(r.unknown,unknown);
  });
 }
 function resultValid(v,d,input){
  if(!keys(v,['version','id','checks','note'])||v.version!==V||v.id!==d.item.id||!text(v.note)||!list(v.checks,d.fields.length,d.fields.length)||
      new Set(v.checks.map(x=>x?.id)).size!==d.fields.length)return false;
  return v.checks.every(r=>{
   if(!keys(r,['id','state','detail','expected'])||!text(r.detail)||!STATES.includes(r.state))return false;
   const f=d.fields.find(x=>x.id===r.id);if(!f)return false;
   if(!own(input,r.id))return r.state==='missing'&&r.expected===null;
   return r.state!=='missing'&&fieldValue(f,r.expected)&&(r.state==='match')===(input[r.id]===r.expected);
  });
 }
 const live=s=>session===s&&s.root.isConnected&&!HOST.hidden;
 function abort(s,k){s[k]?.abort();s[k]=null;}
 function leave(){
  if(!session)return;
  const old=session;session=null;
  for(const k of ['catalogRequest','detailRequest','fitRequest','checkRequest'])abort(old,k);
  old.drafts.clear();old.fields?.clear();old.detail=null;old.verdict=null;old.root.replaceChildren();
 }
 HOST.addEventListener('aivadir:lab-left',leave);
 async function send(path,controller,input){
  const options={signal:controller.signal,credentials:'omit',cache:'no-store',redirect:'error'};
  if(input!==undefined){options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(input);}
  let expired=false;
  const timer=setTimeout(()=>{expired=true;controller.abort();},REQUEST_LIMIT);
  try{
   const r=await fetch(BASE+path,options);
   if(!r.ok){const e=Error('http');e.status=r.status;throw e;}return await r.json();
  }catch(error){if(expired)throw Object.assign(Error('deadline'),{timeout:true});throw error;}
  finally{clearTimeout(timer);}
 }
 function focus(node){if(!node)return;node.focus({preventScroll:true});const b=node.getBoundingClientRect();if(b.top<0||b.bottom>innerHeight)node.scrollIntoView({block:'nearest'});}
 function error(container,msg,retry){
  container.replaceChildren();const e=el('div',undefined,'xp-error');e.setAttribute('role','status');
  e.append(el('strong',msg),btn('Spróbuj ponownie','secondary',retry));container.append(e);
 }
 function status(msg,cls='xp-status'){const e=el('p',msg,cls);e.setAttribute('role','status');return e;}
 function open(focusId=null){
  // A conscious Direction link supplies only the selected public area.
  // Never reinterpret an unavailable area as a different project.
  if(focusId!==null&&!FOCUS.includes(focusId))return false;
  if(session&&live(session))return false;
  if(focusId!==null)selectView('practice');
  practiceViewLeft();leave();HOST.innerHTML=window.casebookModeSwitch('experiments');
  const root=el('section',undefined,'xp-shell');root.dataset.experiments='';root.setAttribute('aria-label','Biblioteka projektów');
  HOST.append(root);document.getElementById('heading').textContent='Laboratorium praktyczne';
  const s={root,catalog:null,detail:null,selected:null,requestedFocus:focusId,browseFocus:focusId,fit:null,fitInput:null,filter:{minutes:'',modesSpecified:false,methods:new Set(),areas:new Set()},drafts:new Map(),verdict:null,
   catalogRequest:null,detailRequest:null,fitRequest:null,checkRequest:null};
  session=s;loadCatalog(s);return true;
 }
 async function loadCatalog(s){
  abort(s,'catalogRequest');const c=new AbortController();s.catalogRequest=c;s.root.replaceChildren(status('Wczytuję bibliotekę projektów…'));
  try{
   const v=await send('',c);if(!live(s)||s.catalogRequest!==c)return;
   if(!catalogValid(v))throw Error('catalog');
   s.catalog=v;renderWorkspace(s);
   const preview=s.requestedFocus===null?v.items[0]:v.items.find(item=>item.focus[0]===s.requestedFocus);
   if(preview)selectItem(s,preview.id,s.requestedFocus!==null);
   else s.detailHost.replaceChildren(status('Nie ma projektów w tym obszarze. Wybierz inny z biblioteki.'));

  }catch(e){if(live(s)&&s.catalogRequest===c)error(s.root,e.timeout?'Serwer nie odpowiedział na czas. Biblioteka nie została wczytana.':'Nie udało się wczytać biblioteki projektów.',()=>loadCatalog(s));}
  finally{if(s.catalogRequest===c)s.catalogRequest=null;}
 }
 function renderWorkspace(s){
  const title=el('div',undefined,'xp-overview');
  const textzone=el('div');textzone.append(el('span','Samodzielna praktyka','xp-kicker'),el('h2','Projekty z danymi'),el('p','Wybierz zadanie, przygotuj własny artefakt i sprawdź określone wyniki.'));
  const total=el('div',undefined,'xp-project-count');total.append(el('b',String(s.catalog.items.length)),el('span','projektów'));
  title.append(textzone,total);s.root.replaceChildren(title);
  s.filterView=el('details',undefined,'xp-fit');s.filterView.dataset.experimentFit='';renderFilter(s);s.root.append(s.filterView);
  const split=el('div',undefined,'xp-split');s.rail=el('aside',undefined,'xp-rail');s.rail.setAttribute('aria-label','Lista projektów');
  s.detailHost=el('div',undefined,'xp-detail');s.detailHost.dataset.experimentDetail='';split.append(s.rail,s.detailHost);
  s.root.append(split);renderRail(s);
  const note=el('details',undefined,'xp-note');note.append(el('summary','Zakres biblioteki'),el('p',s.catalog.note));s.root.append(note);
 }
 function readFilter(s){
  const raw=s.filter.minutes.trim(),minutes=raw===''?null:/^\d+$/.test(raw)?Number(raw):NaN;
  if(s.filter.timeBad||minutes!==null&&!int(minutes,0,480))return null;
  return {minutes,methods:s.filter.modesSpecified?METHODS.filter(x=>s.filter.methods.has(x)):null,focus:FOCUS.filter(x=>s.filter.areas.has(x))};
 }
 function renderFilter(s){
  const group=s.filterView,summary=el('summary',undefined,'xp-fit-summary');
  summary.append(el('b','Sprawdź własne warunki'),el('span','Czas · metoda · obszar','xp-fit-caption'));
  const box=el('div',undefined,'xp-fit-body');
  const time=el('div',undefined,'xp-filter-time'),tl=el('label','Dostępny czas (min)');tl.htmlFor='xp-minutes';
  const minutes=el('input');minutes.id='xp-minutes';minutes.dataset.experimentMinutes='';minutes.type='number';minutes.min='0';minutes.max='480';minutes.step='1';minutes.placeholder='Nie podano';minutes.value=s.filter.minutes;
  time.append(tl,minutes,el('small','Puste pole = nie podano.'));
  const methods=el('fieldset',undefined,'xp-method-field'),legend=el('legend','Metoda');methods.append(legend);
  const declare=el('label',undefined,'xp-declare'),decl=el('input');decl.type='checkbox';decl.dataset.experimentMethodsSpecified='';decl.checked=s.filter.modesSpecified;
  declare.append(decl,el('span','Określam dostępne metody'));methods.append(declare);
  const mchoices=el('div',undefined,'xp-chipset');const checks=[];
  for(const m of s.catalog.methods){
   const lab=el('label',undefined,'xp-chip'),inp=el('input');inp.type='checkbox';inp.dataset.experimentMethod=m.id;
   inp.checked=s.filter.methods.has(m.id);inp.disabled=!s.filter.modesSpecified;
   lab.append(inp,el('span',m.label));mchoices.append(lab);checks.push(inp);
   inp.onchange=()=>{inp.checked?s.filter.methods.add(m.id):s.filter.methods.delete(m.id);changed();};
  }
  methods.append(mchoices,el('small','Zaznaczona deklaracja bez metod = nie masz żadnej z nich.'));
  const areas=el('fieldset',undefined,'xp-focus-field');areas.append(el('legend','Obszary — opcjonalnie'));
  const choices=el('div',undefined,'xp-chipset');
  for(const f of s.catalog.focus){
   const lab=el('label',undefined,'xp-chip'),inp=el('input');inp.type='checkbox';inp.dataset.experimentFocus=f.id;inp.checked=s.filter.areas.has(f.id);
   lab.append(inp,el('span',f.label));choices.append(lab);inp.onchange=()=>{inp.checked?s.filter.areas.add(f.id):s.filter.areas.delete(f.id);changed();};
  }
  areas.append(choices);const foot=el('div',undefined,'xp-filter-foot');
  s.fitStatus=status('','xp-fit-status');s.fitSubmit=btn('Sprawdź warunki','secondary',()=>checkFit(s));s.fitSubmit.dataset.experimentFitSubmit='';
  foot.append(s.fitStatus,s.fitSubmit);box.append(time,methods,areas,foot);group.replaceChildren(summary,box);
  function changed(){
   abort(s,'fitRequest');s.fit=null;s.fitInput=null;const valid=readFilter(s);
   minutes.setAttribute('aria-invalid',String(!valid));s.fitSubmit.disabled=!valid;
   s.fitStatus.textContent=valid?'Sprawdź ponownie, aby zobaczyć zgodność.':'Podaj całkowitą liczbę od 0 do 480 minut lub pozostaw puste.';
   renderRail(s);syncDetailFit(s);
  }
  minutes.oninput=()=>{s.filter.minutes=minutes.value;s.filter.timeBad=minutes.validity.badInput;changed();};
  decl.onchange=()=>{s.filter.modesSpecified=decl.checked;checks.forEach(x=>x.disabled=!decl.checked);changed();};
 }
 async function checkFit(s){
  const input=readFilter(s);if(!input||!live(s)||s.fitRequest)return;
  abort(s,'fitRequest');const c=new AbortController();s.fitRequest=c;s.fitSubmit.disabled=true;s.fitStatus.textContent='Sprawdzam podane warunki…';
  try{
   const v=await send('/fit',c,input);if(!live(s)||s.fitRequest!==c)return;
   if(!fitValid(v,s.catalog,input))throw Error('fit');
   s.fit=v;s.fitInput=input;
   const noConflict=v.rows.filter(r=>r.fits_conditions).length,unknown=v.rows.filter(r=>r.unknown.length).length;
   s.fitStatus.textContent=noConflict+' bez stwierdzonego konfliktu · '+unknown+' z niepodaną dostępnością. To nie ocena osoby.';
   renderRail(s);syncDetailFit(s);
  }catch(e){if(live(s)&&s.fitRequest===c)s.fitStatus.textContent=e.timeout?'Serwer nie odpowiedział na czas. Wybór pozostał; ponów sprawdzenie samodzielnie.':'Nie udało się sprawdzić warunków. Wybór nie zniknął.';}
  finally{if(s.fitRequest===c){s.fitRequest=null;s.fitSubmit.disabled=false;}}
 }
 function rowHint(s,row,item){
  if(!row)return item.methods.map(m=>SHORT_METHOD[m]).join(' · ');
  const reasons=[];
  if(row.blockers.includes('time'))reasons.push('brakuje '+row.time_shortfall_minutes+' min');
  if(row.blockers.includes('method'))reasons.push(s.fitInput?.methods?.length===0?'brak dostępnej metody':'inna metoda');
  if(row.blockers.includes('focus'))reasons.push('inny obszar');
  if(row.unknown.includes('time'))reasons.push('czas niepodany');
  if(row.unknown.includes('method'))reasons.push('metoda niepodana');
  return reasons.length?reasons.join(' · '):'Podane warunki zgodne';
 }
 function renderRail(s){
  if(!s.rail)return;
  s.rail.replaceChildren();
  const head=el('div',undefined,'xp-rail-head');head.append(el('h3','Biblioteka'),el('span',String(s.catalog.items.length)));s.rail.append(head);
  if(s.requestedFocus!==null){
   const area=s.browseFocus||s.requestedFocus;
   const note=el('p','Przeglądasz: '+label(s.catalog.focus,area),'xp-opened-area');note.dataset.experimentOpenedArea=area;s.rail.append(note);
  }
  const selectLab=el('label','Wybierz projekt','xp-mobile-select'),pick=el('select');pick.dataset.experimentSelect='';
  pick.id='xp-project-select';selectLab.htmlFor=pick.id;
  for(const macro of s.catalog.focus){
   const group=el('optgroup');group.label=macro.label;
   for(const it of s.catalog.items.filter(x=>x.focus[0]===macro.id)){const op=el('option',it.title+' · '+it.minutes+' min');op.value=it.id;op.selected=s.selected===it.id;group.append(op);}
   pick.append(group);
  }
  selectLab.append(pick);pick.onchange=()=>selectItem(s,pick.value,true);s.rail.append(selectLab);
  function groupOf(macro){
   const group=el('section',undefined,'xp-rail-group');group.append(el('h4',macro.label));
   for(const it of s.catalog.items.filter(x=>x.focus[0]===macro.id)){
    const row=s.fit?.rows.find(r=>r.id===it.id), b=btn('','xp-project',()=>selectItem(s,it.id,true));b.dataset.experimentItem=it.id;b.setAttribute('aria-pressed',String(s.selected===it.id));
    const mark=el('span',row?(row.fits_conditions?(row.unknown.length?'?':'✓'):'×'):'◦','xp-row-mark');mark.setAttribute('aria-hidden','true');
    if(row)b.dataset.experimentFitState=row.fits_conditions?(row.unknown.length?'unknown':'clear'):'conflict';
    const copy=el('span',undefined,'xp-project-copy');copy.append(el('b',it.title),el('small',it.minutes+' min · '+rowHint(s,row,it)));
    b.append(mark,copy);group.append(b);
   }
   return group;
  }
  const listbox=el('div',undefined,'xp-project-list');
  for(const macro of s.catalog.focus)listbox.append(groupOf(macro));
  s.rail.append(listbox);
  // Mobile: choose one of five real areas, then see its three projects rather
  // than fifteen long cards. Browsing an area does not open a project.
  const md=el('div',undefined,'xp-mobile-list'),tabs=el('div',undefined,'xp-mobile-groups');
  tabs.setAttribute('role','group');tabs.setAttribute('aria-label','Przeglądaj obszary');
  const current=s.browseFocus||s.catalog.focus[0].id;
  for(const f of s.catalog.focus){
   const tab=btn(SHORT_FOCUS[f.id],'xp-mobile-group',()=>{s.browseFocus=f.id;renderRail(s);focus(s.rail.querySelector('[data-experiment-browse="'+f.id+'"]'));});
   tab.dataset.experimentBrowse=f.id;tab.setAttribute('aria-label',f.label);tab.setAttribute('aria-pressed',String(current===f.id));tabs.append(tab);
  }
  md.append(tabs,groupOf(s.catalog.focus.find(x=>x.id===current)));s.rail.append(md);
 }
 async function selectItem(s,wanted,activate){
  const item=by(s,wanted);if(!item)return;
  if(s.selected===wanted&&s.detail){if(activate)focus(s.detailHost.querySelector('h2'));return;}
  saveDraft(s);abort(s,'detailRequest');abort(s,'checkRequest');s.selected=wanted;s.browseFocus=item.focus[0];s.detail=null;s.fields=null;s.verdict=null;renderRail(s);
  s.detailHost.replaceChildren(status('Wczytuję źródła i zadanie…'));
  const c=new AbortController();s.detailRequest=c;
  try{
   const v=await send('/'+encodeURIComponent(wanted),c);
   if(!live(s)||s.detailRequest!==c)return;
   if(!detailValid(v,item))throw Error('detail');
   s.detail=v;renderDetail(s);if(activate)focus(s.detailHost.querySelector('h2'));
  }catch(e){if(live(s)&&s.detailRequest===c)error(s.detailHost,e.timeout?'Serwer nie odpowiedział na czas. Wybrany projekt nie został wczytany.':'Nie udało się wczytać wybranego projektu.',()=>selectItem(s,wanted,true));}
  finally{if(s.detailRequest===c)s.detailRequest=null;}
 }
 function sourceLiteral(v){
  // JSON literal spelling is part of the task. Distinguish string "2",
  // number 2, null, false, "" and a literal trailing newline without altering.
  return JSON.stringify(v);
 }
 function sourceTable(source,index){
  const fig=el('figure',undefined,'xp-source'),caption=el('figcaption',source.title);
  caption.id='xp-source-caption-'+index;caption.append(el('small',source.rows.length+' × '+source.columns.length));
  const wrap=el('div',undefined,'xp-table-wrap');wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-labelledby',caption.id);
  const table=el('table');table.setAttribute('aria-label',source.title);const h=el('thead'),r=el('tr');
  for(const x of source.columns){const th=el('th',x);th.scope='col';r.append(th);}h.append(r);table.append(h);
  const body=el('tbody');for(const row of source.rows){
   const tr=el('tr');
   for(const v of row){const cell=el('td',sourceLiteral(v));cell.dataset.cellKind=v===null?'null':typeof v;tr.append(cell);}body.append(tr);
  }
  table.append(body);wrap.append(table);fig.append(caption,wrap);return fig;
 }
 function dataJson(d){
  return JSON.stringify({version:d.version,project_id:d.item.id,sources:d.sources},null,2);
 }
 function downloadSources(d){
  const blob=new Blob([dataJson(d)],{type:'application/json'}),url=URL.createObjectURL(blob),a=el('a');
  a.href=url;a.download='aivadir-projekt-'+d.item.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
 }
 function countWord(n,one,few,many){return n+' '+(n===1?one:n%10>=2&&n%10<=4&&!(n%100>=12&&n%100<=14)?few:many);}
 function process(s,d){
  const rail=el('ol',undefined,'xp-process');rail.setAttribute('aria-label','Ścieżka własnego projektu');
  const stages=[
   ['sources','Dane',countWord(d.sources.length,'źródło','źródła','źródeł'),countWord(d.sources.reduce((n,t)=>n+t.rows.length,0),'wiersz danych','wiersze danych','wierszy danych'),'.xp-sources h3'],
   ['work','Własny artefakt','Przygotuj samodzielnie',countWord(d.steps.length,'krok pracy','kroki pracy','kroków pracy'),'.xp-workguide h3'],
   ['check','Sprawdzenie',countWord(d.fields.length,'pole do sprawdzenia','pola do sprawdzenia','pól do sprawdzenia'),countWord(d.criteria.length,'kryterium','kryteria','kryteriów'),'[data-experiment-check] summary']
  ];
  for(const [key,name,title,small,target] of stages){
   const li=el('li'),jump=btn('','xp-process-jump',()=>{
    if(!live(s)||s.detail!==d)return;
    const dest=s.detailHost.querySelector(target);
    if(key==='check')dest.parentElement.open=true;
    if(!dest.matches('summary,button,input,[tabindex]'))dest.tabIndex=-1;
    focus(dest);dest.scrollIntoView({block:'start',behavior:'instant'});
   });
   jump.dataset.experimentJump=key;jump.append(el('span',name,'xp-process-label'),el('b',title),el('small',small));li.append(jump);rail.append(li);
  }
  return rail;
 }
 // A portable result is intentionally distinct from the public source JSON.
 // Parse and validate the entire small document locally before changing a field.
 const ARTIFACT_LIMIT=16*1024, ARTIFACT_FIELDS=32;
 function readArtifact(textValue,d){
  if(typeof textValue!=='string'||textValue.length>ARTIFACT_LIMIT||new TextEncoder().encode(textValue).byteLength>ARTIFACT_LIMIT)
   throw Error('Plik lub tekst przekracza 16 KiB.');
  let document;
  try{
   if(typeof window.AivadirJournalV3?.parseFileText!=='function')throw Error('parser');
   document=window.AivadirJournalV3.parseFileText(textValue);
  }catch(e){throw Error(e?.message==='DUPLICATE_JOURNAL_KEY'?'JSON zawiera powtórzone pole.':e?.message==='parser'?'Lokalny importer jest niedostępny.':'Nieprawidłowy JSON.');}
  if(!keys(document,['version','project_id','values']))throw Error('Oczekiwano wyłącznie pól version, project_id i values.');
  if(document.version!==d.version||document.project_id!==d.item.id)throw Error('Inny projekt lub wersja. Otwórz właściwy projekt albo użyj jego aktualnego formatu.');
  const raw=document.values;
  if(raw===null||typeof raw!=='object'||Array.isArray(raw))throw Error('Pole values musi być obiektem JSON.');
  const pairs=Object.entries(raw);
  if(pairs.length>ARTIFACT_FIELDS)throw Error('Wynik może zawierać najwyżej 32 pola.');
  const known=new Map(d.fields.map(f=>[f.id,f])),out=new Map();
  for(const [key,value] of pairs){
   const f=known.get(key);
   if(!f||!/^[a-z0-9][a-z0-9-]{0,47}$/.test(key))throw Error('JSON zawiera nieznane pole tego projektu.');
   const global=value===null||typeof value==='boolean'||int(value,-1000000,1000000)||
    typeof value==='string'&&/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$/.test(value);
   if(!global||!fieldValue(f,value))throw Error('Nieprawidłowy typ lub zakres pola „'+f.id+'”.');
   out.set(key,value);
  }
  return out;
 }
 function artifactType(f){
  const type=f.kind==='integer'?'integer '+(f.minimum??-1000000)+'…'+(f.maximum??1000000):
   f.kind==='boolean'?'true / false':
   f.kind==='digest'?'64 małe znaki hex':JSON.stringify(f.choices);
  return type+(f.nullable?' / null':'');
 }
 function setArtifactFields(s,values){
  // ReadArtifact already validated all values before this operation.
  for(const [fid,{control,nullable,f}] of s.fields){
   const value=values.get(fid),exists=values.has(fid);
   control.disabled=false;control.value='';
   if(nullable){
    nullable.checked=false;delete nullable.dataset.previousValue;
    control.placeholder=f.kind==='integer'?'Nie odpowiadam':'64 małe znaki hex';
   }
   if(!exists)continue;
   if(value===null){
    if(nullable){nullable.checked=true;control.disabled=true;control.placeholder='Jawny null';}
    else control.value='null';
   }else if(f.kind==='token')control.value='v'+f.choices.indexOf(value);
   else if(f.kind==='boolean')control.value=value?'v0':'v1';
   else control.value=String(value);
  }
 }
 function renderArtifactImport(s,d){
  const shell=el('div',undefined,'xp-artifact-import');
  const toggle=btn('Wklej / wczytaj wynik JSON','secondary');toggle.dataset.experimentArtifactOpen='';
  toggle.setAttribute('aria-controls','xp-artifact-panel');toggle.setAttribute('aria-expanded','false');
  const panel=el('div',undefined,'xp-artifact-panel');panel.id='xp-artifact-panel';panel.hidden=true;panel.dataset.experimentArtifactPanel='';panel.setAttribute('role','region');panel.setAttribute('aria-label','Lokalny wynik projektu JSON');
  const intro=el('p','Użyj wyniku lokalnego programu, nie kodu. Import sprawdzi tylko format; niczego nie wysyła.','xp-artifact-intro');
  const guide=el('details',undefined,'xp-artifact-guide');
  guide.append(el('summary','Szablon i identyfikatory pól'));
  const pre=el('pre',JSON.stringify({version:d.version,project_id:d.item.id,values:{}},null,2));pre.tabIndex=0;
  guide.append(pre,el('p','Dodaj własne wartości pod właściwymi kluczami. Pominięty klucz = puste pole. Dozwolone typy:'));
  const keylist=el('dl',undefined,'xp-artifact-keys'),types=new Map();
  // Group identical declarations so 9 related fields do not repeat the same
  // token alternatives 9 times. These are allowed types, not answers.
  for(const f of d.fields){const kind=artifactType(f),group=types.get(kind)||[];group.push(f.id);types.set(kind,group);}
  for(const [kind,group] of types){
   const dt=el('dt');for(const [i,key] of group.entries()){if(i)dt.append(document.createTextNode(', '));dt.append(el('code',key));}
   keylist.append(dt,el('dd',kind));
  }
  guide.append(keylist);
  const label=el('label','Treść wyniku JSON');label.htmlFor='xp-artifact-text';
  const area=el('textarea');area.id='xp-artifact-text';area.dataset.experimentArtifactText='';area.rows=4;
  area.spellcheck=false;area.autocomplete='off';area.maxLength=ARTIFACT_LIMIT+1;
  area.placeholder='Wklej JSON lub wczytaj plik';
  const actions=el('div',undefined,'xp-artifact-actions');
  const file=el('input');file.type='file';file.accept='.json,application/json';file.hidden=true;file.dataset.experimentArtifactFile='';
  const fileButton=btn('Wczytaj plik JSON','secondary',()=>file.click());fileButton.dataset.experimentArtifactFileButton='';
  const validate=btn('Sprawdź format JSON','secondary');validate.dataset.experimentArtifactValidate='';
  const cancel=btn('Anuluj','text-btn');cancel.dataset.experimentArtifactCancel='';
  actions.append(fileButton,validate,cancel,file);
  const message=status('','xp-artifact-status');message.dataset.experimentArtifactStatus='';
  const apply=btn('Zastąp pola w formularzu','primary');apply.dataset.experimentArtifactApply='';apply.hidden=true;
  const confirmation=el('div',undefined,'xp-artifact-confirm');confirmation.append(message,apply);
  panel.append(intro,guide,label,area,actions,confirmation);shell.append(toggle,panel);
  let candidate=null,candidateText='',fileTicket=0;
  const current=()=>live(s)&&s.detail===d&&shell.isConnected&&!panel.hidden;
  function reset(msg=''){
   candidate=null;candidateText='';apply.hidden=true;area.removeAttribute('aria-invalid');message.textContent=msg;
  }
  function closePanel(moveFocus=true){
   ++fileTicket;reset();area.value='';file.value='';guide.open=false;panel.hidden=true;toggle.setAttribute('aria-expanded','false');
   if(moveFocus)focus(toggle);
  }
  toggle.onclick=()=>{
   if(!live(s)||s.detail!==d)return;
   if(!panel.hidden){closePanel();return;}
   panel.hidden=false;toggle.setAttribute('aria-expanded','true');focus(area);
  };
  cancel.onclick=()=>closePanel();
  area.addEventListener('input',()=>{++fileTicket;reset();});
  file.addEventListener('change',async()=>{
   const selected=file.files?.[0];file.value='';if(!selected||!current())return;
   const ticket=++fileTicket;
   reset('Czytam plik lokalnie…');
   if(selected.size>ARTIFACT_LIMIT){reset('Plik przekracza 16 KiB. Bieżące pola pozostają bez zmian.');return;}
   try{
    // Reject malformed UTF-8 rather than turning a corrupted input into
    // different (and perhaps valid) text. No external upload or storage.
    const decoded=new TextDecoder('utf-8',{fatal:true}).decode(await selected.arrayBuffer());
    if(!current()||fileTicket!==ticket)return;
    area.value=decoded;reset('Wczytano lokalny tekst. Sprawdź jego format.');
    focus(area);
   }catch{if(current()&&fileTicket===ticket)reset('Nie udało się odczytać JSON w UTF-8. Bieżące pola pozostają bez zmian.');}
  });
  validate.onclick=()=>{
   if(!current())return;
   ++fileTicket;reset();
   try{
    candidate=readArtifact(area.value,d);candidateText=area.value;
    message.textContent='Format poprawny: '+candidate.size+' z '+d.fields.length+
     ' pól. Pozostałe będą puste. Zastosowanie zastąpi wszystkie dotychczasowe wpisy tego projektu.';
    apply.hidden=false;focus(apply);
   }catch(e){reset(e.message+' Bieżące pola pozostają bez zmian.');area.setAttribute('aria-invalid','true');focus(area);}
  };
  apply.onclick=()=>{
   if(!current()||candidate===null||candidateText!==area.value)return;
   const count=candidate.size;
   setArtifactFields(s,candidate);
   // Abort an earlier explicit check and hide its obsolete verdict, just
   // like a manual edit. Import itself cannot send any values.
   invalidateCheck(s,'Wczytano '+count+' z '+d.fields.length+' pól. Import nie wysłał danych. Wybierz „Sprawdź wpisane wyniki”, jeśli chcesz.');
   saveDraft(s);closePanel(false);
   const first=s.fields.values().next().value;
   if(first)focus(first.control.disabled?first.nullable:first.control);else focus(toggle);
  };
  return shell;
 }
 function renderDetail(s){
  const d=s.detail,item=d.item;const card=el('article',undefined,'xp-sheet');
  card.dataset.experimentId=item.id;
  const hero=el('div',undefined,'xp-hero'),copy=el('div',undefined,'xp-hero-copy');copy.append(el('span',item.focus.map(x=>label(s.catalog.focus,x)).join(' · '),'xp-kicker'));
  const title=el('h2',item.title);title.tabIndex=-1;copy.append(title);
  const meta=el('p',item.minutes+' min · '+item.methods.map(x=>label(s.catalog.methods,x)).join(' / '),'xp-meta');
  copy.append(meta);
  const fitline=el('p',undefined,'xp-selected-fit');fitline.dataset.experimentSelectedFit='';fitline.hidden=true;copy.append(fitline);
  copy.append(el('p',item.brief,'xp-brief'));hero.append(copy);
  if(typeof window.experimentGroupArt==='function'){
   const drawing=el('figure',undefined,'xp-project-art');drawing.setAttribute('aria-hidden','true');drawing.innerHTML=window.experimentGroupArt(item.focus[0]);hero.append(drawing);
  }
  card.append(hero,process(s,d));
  const deliver=el('div',undefined,'xp-deliverable');deliver.append(el('span','Twój rezultat','xp-kicker'),el('p',item.deliverable));card.append(deliver);
  const panel=el('div',undefined,'xp-work-split');
  const sources=el('section',undefined,'xp-sources');sources.append(el('h3','Źródła projektu'));
  sources.append(el('p','Dane fikcyjne. Tekst w cudzysłowie, liczba bez cudzysłowu. null i "" to różne wartości; \\n oznacza nowy wiersz.','xp-source-hint'));
  d.sources.forEach((v,i)=>{
   sources.append(sourceTable(v,i));
   const diagram=window.AivadirExperimentSourceDiagrams?.build(item.id,v,i);
   if(diagram)sources.append(diagram);
  });
  const sourceTools=el('details',undefined,'xp-source-tools'),summary=el('summary','Dane do Pythona / JSON');
  const pre=el('pre',dataJson(d));pre.tabIndex=0;
  const sourceActions=el('div',undefined,'xp-source-actions'),copyNote=status('','xp-copy-status');
  const download=btn('Pobierz dane JSON','secondary',()=>downloadSources(d));download.dataset.experimentSourceDownload='';
  const clip=btn('Kopiuj JSON','text-btn',async()=>{
   try{if(!navigator.clipboard?.writeText)throw Error('clipboard');await navigator.clipboard.writeText(dataJson(d));if(live(s)&&s.detail===d)copyNote.textContent='Skopiowano wyłącznie fikcyjne dane źródłowe.';}
   catch{if(live(s)&&s.detail===d){copyNote.textContent='Zaznacz i skopiuj tekst ręcznie albo pobierz JSON.';focus(pre);}}
  });
  const starter=el('a','Pobierz starter Python (.py)','text-btn');starter.href='/static/project_starter.py';starter.download='project_starter.py';starter.dataset.experimentStarterDownload='';
  sourceActions.append(download,clip,starter);sourceTools.append(summary,pre,sourceActions,copyNote,el('p','Starter uruchamiasz lokalnie, nie w aplikacji.','xp-source-hint'));sources.append(sourceTools);
  const work=el('section',undefined,'xp-workguide');work.append(el('h3','Jak wykonać projekt?'));
  const steps=el('ol',undefined,'xp-steps');d.steps.forEach((v,i)=>{const li=el('li');li.append(el('span',String(i+1).padStart(2,'0')),el('p',v));steps.append(li);});work.append(steps);
  const criteria=el('ul',undefined,'xp-criteria');d.criteria.forEach(c=>criteria.append(el('li',c)));work.append(el('h3','Kryteria własnego artefaktu'),criteria);
  panel.append(sources,work);card.append(panel);
  const check=el('details',undefined,'xp-check');check.dataset.experimentCheck='';check.append(el('summary','Wpisz wyniki do weryfikacji'));
  const inner=el('div',undefined,'xp-check-inner');
  inner.append(el('p','Wykonaj zadanie samodzielnie na podstawie źródeł. Wyślesz tylko wpisane wartości. Szkic pozostaje w otwartych Projektach; opuszczenie tego trybu go usuwa.','xp-check-hint'));
  const form=el('form');form.noValidate=true;form.dataset.experimentForm='';
  form.append(renderArtifactImport(s,d));
  const numbers=d.fields.filter(f=>f.kind==='integer');
  const sameRange=numbers.length>1&&numbers.every(f=>f.minimum===numbers[0].minimum&&f.maximum===numbers[0].maximum);
  const rangeLabel=f=>'Liczba całkowita'+(f.minimum!==null?' od '+f.minimum.toLocaleString('pl-PL'):'')+(f.maximum!==null?' do '+f.maximum.toLocaleString('pl-PL'):'');
  if(sameRange){const range=el('p','Pola liczbowe: '+rangeLabel(numbers[0]).toLocaleLowerCase('pl-PL')+'.','xp-common-range');range.id='xp-common-range';form.append(range);}
  const grid=el('div',undefined,'xp-fields');if(item.id==='dependency-dag')grid.dataset.paired='true';s.fields=new Map();
  for(const f of d.fields){
   const wrapper=el('div',undefined,'xp-field'),lab=el('label',f.label),fieldId='xp-value-'+f.id;
   lab.htmlFor=fieldId;wrapper.append(lab);
   let control,nullable;
   if(f.kind==='token'||f.kind==='boolean'){
    control=el('select');const missing=el('option','— Nie odpowiadam');missing.value='';control.append(missing);
    const vals=f.kind==='token'?f.choices:[true,false];
    vals.forEach((v,i)=>{const option=el('option',f.kind==='token'?v:(v?'Tak (true)':'Nie (false)'));option.value='v'+i;control.append(option);});
    if(f.nullable){const option=el('option','Jawne null — brak wartości');option.value='null';control.append(option);}
   }else{
    control=el('input');if(f.kind==='integer'){control.type='number';control.step='1';
     if(f.minimum!==null)control.min=String(f.minimum);if(f.maximum!==null)control.max=String(f.maximum);control.placeholder='Nie odpowiadam';}
    else{control.type='text';control.spellcheck=false;control.autocomplete='off';control.maxLength=64;control.inputMode='text';control.placeholder='64 małe znaki hex';}
   }
   control.id=fieldId;control.dataset.experimentValue=f.id;wrapper.append(control);
   if(f.nullable&&f.kind!=='token'&&f.kind!=='boolean'){
    const lab=el('label',undefined,'xp-null');nullable=el('input');nullable.type='checkbox';nullable.dataset.experimentNull=f.id;nullable.setAttribute('aria-label',f.label+' — jawne null');
    lab.append(nullable,el('span','Jawne null — brak wartości'));wrapper.append(lab);
    const placeholder=control.placeholder;
    nullable.onchange=()=>{
     if(nullable.checked){nullable.dataset.previousValue=control.value;control.value='';control.placeholder='Jawny null';}
     else{control.value=nullable.dataset.previousValue??'';control.placeholder=placeholder;delete nullable.dataset.previousValue;}
     control.disabled=nullable.checked;invalidateCheck(s);
    };
   }
   const hint=el('small',undefined,'xp-field-format');hint.id=fieldId+'-hint';
   if(f.kind==='integer'){
    if(sameRange)control.setAttribute('aria-describedby','xp-common-range');
    else if(f.minimum!==null||f.maximum!==null)hint.textContent=rangeLabel(f);
   }
   if(f.kind==='digest')hint.textContent='SHA-256 · 64 znaki [0–9a–f]';
   if(hint.textContent){control.setAttribute('aria-describedby',hint.id);wrapper.append(hint);}
   control.addEventListener('input',()=>invalidateCheck(s));
   control.addEventListener('change',()=>invalidateCheck(s));
   s.fields.set(f.id,{control,nullable,f,wrapper});grid.append(wrapper);
  }
  const foot=el('div',undefined,'xp-check-foot');const clear=btn('Wyczyść pola','text-btn',()=>{
   for(const {control,nullable,f} of s.fields.values()){control.value='';control.disabled=false;if(nullable){nullable.checked=false;control.placeholder=f.kind==='integer'?'Nie odpowiadam':'64 małe znaki hex';delete nullable.dataset.previousValue;}}
   invalidateCheck(s,'Wyczyszczono pola. Niczego nie przesłano.');focus(s.fields.values().next().value.control);
  });
  s.checkStatus=status('','xp-check-status');s.checkSubmit=el('button','Sprawdź wpisane wyniki','primary');s.checkSubmit.type='submit';s.checkSubmit.dataset.experimentSubmit='';
  foot.append(clear,s.checkSubmit);form.append(grid,foot,s.checkStatus);
  s.resultHost=el('div',undefined,'xp-results');s.resultHost.dataset.experimentResults='';
  form.addEventListener('submit',e=>{e.preventDefault();submitCheck(s);});
  inner.append(form,s.resultHost);check.append(inner);card.append(check);
  const note=el('details',undefined,'xp-note');note.append(el('summary','Jak działa sprawdzenie?'),el('p',d.note));card.append(note);
  s.detailHost.replaceChildren(card);restoreDraft(s);syncDetailFit(s);
 }
 function syncDetailFit(s){
  const n=s.detailHost?.querySelector('[data-experiment-selected-fit]'),it=s.detail?.item;if(!n||!it)return;
  const fit=s.fit?.rows.find(r=>r.id===it.id);n.hidden=!fit;if(fit)n.textContent=(fit.fits_conditions?'Bez stwierdzonego konfliktu: ':'Konflikty: ')+rowHint(s,fit,it);
 }
 function saveDraft(s){
  if(!s.detail||!s.fields)return;const vals=new Map();
  for(const [id,{control,nullable}] of s.fields)vals.set(id,{value:control.value,explicitNull:!!nullable?.checked});
  s.drafts.set(s.detail.item.id,{vals,open:!!s.detailHost.querySelector('[data-experiment-check]')?.open});
 }
 function restoreDraft(s){
  const state=s.drafts.get(s.detail.item.id);if(!state)return;
  for(const [id,{control,nullable,f}] of s.fields){const value=state.vals.get(id);if(!value)continue;control.value=value.value;if(nullable){nullable.checked=value.explicitNull;control.disabled=nullable.checked;control.placeholder=nullable.checked?'Jawny null':f.kind==='integer'?'Nie odpowiadam':'64 małe znaki hex';}}
  s.detailHost.querySelector('[data-experiment-check]').open=state.open;
 }
 function invalidateCheck(s,message=''){
  if(!live(s)||!s.fields)return;
  const had=!!s.checkRequest||!!s.verdict;
  abort(s,'checkRequest');s.verdict=null;s.checkSubmit.disabled=false;
  if(s.resultHost.childElementCount)s.resultHost.replaceChildren();
  // Native input then change can fire on blur during another control's
  // pointerdown. Keep the existing dirty status/layout stable through click.
  const next=message||(had||s.checkStatus.textContent?'Zmieniono wartości. Sprawdź ponownie, jeśli chcesz.':'');
  if(next!==s.checkStatus.textContent)s.checkStatus.textContent=next;
  for(const{control}of s.fields.values())control.removeAttribute('aria-invalid');
 }
 function inputValues(s){
  const out={},bad=[];
  for(const [fid,{control,nullable,f}] of s.fields){
   let value;let exists=true;
   if(nullable?.checked)value=null;
   else if(control.validity.badInput){bad.push(control);continue;}
   else if(control.value==='')exists=false;
   else if(f.kind==='token'||f.kind==='boolean'){
    value=control.value==='null'?null:f.kind==='token'?f.choices[Number(control.value.slice(1))]:[true,false][Number(control.value.slice(1))];
   }else if(f.kind==='integer')value=control.valueAsNumber;
   else value=control.value;
   if(!exists)continue;
   if(!fieldValue(f,value)){bad.push(control);continue;}
   out[fid]=value;
  }
  if(bad.length){
   bad.forEach(x=>x.setAttribute('aria-invalid','true'));
   s.checkStatus.textContent='Sprawdź zaznaczone pola: format lub zakres jest nieprawidłowy. Niczego nie przesłano.';
   focus(bad[0]);return null;
  }return out;
 }
 async function submitCheck(s){
  if(!live(s)||!s.detail||s.checkRequest)return;
  const values=inputValues(s);if(values===null)return;
  abort(s,'checkRequest');const c=new AbortController(),d=s.detail;s.checkRequest=c;s.checkSubmit.disabled=true;s.checkStatus.textContent='Sprawdzam wysłane wartości…';
  s.resultHost.replaceChildren();
  try{
   const v=await send('/'+encodeURIComponent(d.item.id)+'/check',c,{version:d.version,values});
   if(!live(s)||s.detail!==d||s.checkRequest!==c)return;
   if(!resultValid(v,d,values))throw Error('response');
   s.verdict=v;s.checkStatus.textContent='Wynik dotyczy tylko tych wartości, nie Twoich ogólnych predyspozycji.';renderResult(s,v);
   focus(s.resultHost.querySelector('h3'));
  }catch(e){if(live(s)&&s.detail===d&&s.checkRequest===c)s.checkStatus.textContent=e.status===409?'Wersja projektu uległa zmianie. Otwórz ponownie Laboratorium; nie przeliczono starych wartości.':e.timeout?'Serwer nie odpowiedział na czas. Pola pozostały; ponów sprawdzenie samodzielnie.':'Nie udało się potwierdzić wartości. Pola pozostają bez zmian.';}
  finally{if(s.checkRequest===c){s.checkRequest=null;s.checkSubmit.disabled=false;}}
 }
 function renderResult(s,v){
  const h=el('h3','Weryfikacja wartości');h.tabIndex=-1;
  const byState={match:[],review:[],missing:[]};
  // Counts refer only to the API's verified fields in this artifact, never
  // a score, ranking, overall qualification or estimate about the learner.
  for(const f of s.detail.fields){
   const row=v.checks.find(x=>x.id===f.id);byState[row.state].push({f,row});
  }
  const metrics=el('div',undefined,'xp-result-metrics');metrics.setAttribute('role','group');metrics.setAttribute('aria-label','Pola artefaktu według stanu');
  const labels={match:'Zgodne',review:'Do poprawy',missing:'Brak'};
  for(const key of ['match','review','missing']){
   const cell=el('div',undefined,'xp-result-count');cell.dataset.experimentResultCount=key;
   cell.append(el('b',String(byState[key].length)),el('span',labels[key]));metrics.append(cell);
  }
  function lineFor({f,row}){
   const line=el('div',undefined,'xp-check-line');line.dataset.experimentCheckField=f.id;line.dataset.experimentCheckState=row.state;
   const marker=el('span',row.state==='match'?'✓':row.state==='review'?'!':'—','xp-check-marker');marker.setAttribute('aria-hidden','true');
   const copy=el('div'),stateNames={match:'Zgodne z danymi',review:'Do sprawdzenia',missing:'Brak odpowiedzi'};
   copy.append(el('span',stateNames[row.state],'xp-check-state'),el('b',f.label),el('p',row.detail));
   if(row.state!=='missing')copy.append(el('p','Oczekiwana wartość: '+sourceLiteral(row.expected),'xp-expected xp-expected-value'));
   else copy.append(el('p','Nie wysłano wartości — rozwiązanie nieujawnione.','xp-expected'));
   if(row.state==='review'){
    const jump=btn('Wróć do tego pola ↑','text-btn xp-correct-value',()=>{
     const editor=s.fields.get(f.id);if(!editor)return;
     const target=editor.control.disabled?editor.nullable:editor.control;
     focus(target);target?.scrollIntoView({block:'center',behavior:'instant'});
    });jump.dataset.experimentCorrection=f.id;jump.setAttribute('aria-label','Popraw wartość: '+f.label);copy.append(jump);
   }
   line.append(marker,copy);return line;
  }
  const list=records=>{const box=el('div',undefined,'xp-check-list');for(const r of records)box.append(lineFor(r));return box;};
  const intro=el('p','Liczby dotyczą pól przygotowanego artefaktu.','xp-result-explain');
  s.resultHost.replaceChildren(h,metrics,intro);
  if(byState.review.length){
   const group=el('section',undefined,'xp-review-group');group.setAttribute('aria-label','Pola do poprawy');
   group.append(el('h4','Pola do poprawy'),list(byState.review));s.resultHost.append(group);
  }else if(byState.match.length){
   s.resultHost.append(el('p','W przesłanych wartościach nie znaleziono niezgodności.','xp-result-clear'));
  }else{
   s.resultHost.append(el('p','Nie przesłano jeszcze żadnej wartości.','xp-result-clear'));
  }
  for(const key of ['missing','match']){
   const records=byState[key];if(!records.length)continue;
   const details=el('details',undefined,'xp-result-group');details.dataset.experimentResultGroup=key;
   const summary=el('summary',undefined,'xp-result-toggle');
   const hint=el('span','Pokaż pola');summary.append(el('b',(key==='missing'?'Brak odpowiedzi':'Zgodne wartości')+' · '+records.length),hint);
   details.addEventListener('toggle',()=>{hint.textContent=details.open?'Zwiń pola':'Pokaż pola';});
   details.append(summary,list(records));s.resultHost.append(details);
  }
  s.resultHost.append(el('p',v.note,'xp-verdict-note'));
 }

 HOST.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||b.disabled)return;
  if(b.hasAttribute('data-experiments-open')){open();return;}
  if(b.hasAttribute('data-cbk-classic')&&session&&live(session))openPractice();
 });
 window.AivadirExperiments=Object.freeze({open,supportsFocus:focusId=>FOCUS.includes(focusId),isLinkedOpen:()=>!!session&&live(session)&&session.requestedFocus!==null});
})();
