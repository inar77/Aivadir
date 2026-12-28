'use strict';

// A separate personal board, held only in RAM. The existing profile, plan and
// history are never serialized into this file or modified by board actions.
const customWork=el('custom-workspace'), customDialog=el('custom-dialog');
const customStatusLabels={available:'Dostępne',planned:'W planie',done:'Wykonane'};
const customSkillLabels={diagnosis:'Rozpoznawanie przyczyn',precision:'Dokładność i kontrola',planning:'Planowanie i priorytety',handover:'Przekazywanie informacji',systems:'Myślenie techniczne'};
const customCategoryLabels={strength:'Komplet poprawnych prób',develop:'Obszar do rozwinięcia',explore:'Zadanie do poznania'};
const customState={board:{version:1,tasks:[]},report:null,revision:0,matchSequence:0,matchController:null,importSequence:0,importController:null,loading:false,importing:false,editing:null,draftTopics:[],editorReturn:null,selectedId:null,filter:'all',query:'',matchError:false,drag:null,moving:null};
const customFilters={all:'Wszystkie zadania',available:'Dostępne',planned:'W planie',done:'Wykonane',eligible:'Zgodne z warunkami'};
const customEscape=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const customVisible=()=>!customWork.hidden;
const customUuidPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const customKeys=['id','title','description','success','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'];
// An explicit allowlist makes future local-only fields stay local by default.
const customRequirementKeys=['id','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'];
function customRequirements(board){
 return {version:'custom.requirements.v1',tasks:board.tasks.map(t=>Object.fromEntries(customRequirementKeys.map(k=>[k,t[k]])))};
}
const customMaxTasks=40, customFileLimit=512*1024;
function customHasState(){return customState.board.tasks.length>0;}
let lastCustomCopy=JSON.stringify(customState.board),pendingCustomCopy=null;
function customUnsubmittedChanges(){
 const draft=customState.editing;
 if(!customDialog.open||!draft||!el('custom-form'))return false;
 // Compare the actual fields the user changed, not the mere open modal.
 const read=id=>el(id)?.value;
 const secondary=[read('custom-secondary-1'),read('custom-secondary-2')].filter(Boolean);
 const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 return ['title','description','success'].some(key=>read('custom-'+key)!==draft[key])||
  read('custom-skill')!==draft.skill_id||!equal(secondary,draft.secondary_skill_ids)||
  read('custom-sector')!==draft.sector||read('custom-minutes')!==String(draft.minutes)||
  el('custom-onsite')?.checked!==draft.onsite||read('custom-task-status')!==draft.status||
  !equal([...customState.draftTopics].sort(),[...draft.topics].sort());
}
function customCopyDirty(){
 return JSON.stringify(customState.board)!==lastCustomCopy||customUnsubmittedChanges();
}
function customCopyNote(){
 if(pendingCustomCopy!==null)return JSON.stringify(customState.board)!==pendingCustomCopy?'Nowsze zmiany po pobraniu. Potwierdź wcześniejszy plik lub pobierz nową kopię.':'Sprawdź, czy ostatni plik JSON został zapisany.';
 return customCopyDirty()?'Zmiany bez kopii. Pobierz JSON przed zamknięciem karty.':'Tablica tylko w tej karcie. Zachowaj osobny plik JSON.';
}
function updateCustomCopyNote(message=customCopyNote()){
 if(el('custom-copy-message'))el('custom-copy-message').textContent=message;
 if(el('custom-copy-confirm'))el('custom-copy-confirm').hidden=pendingCustomCopy===null;
}
function rememberCustomCopy(record=customState.board){
 lastCustomCopy=JSON.stringify(record);pendingCustomCopy=null;updateCustomCopyNote();
}
function confirmCustomCopy(){
 if(pendingCustomCopy===null)return;
 lastCustomCopy=pendingCustomCopy;pendingCustomCopy=null;
 el('custom-export')?.focus({preventScroll:true});
 updateCustomCopyNote(customCopyDirty()?'Potwierdzono wcześniejszy plik. Masz nowsze zmiany; pobierz nową kopię.':'Potwierdzono zapis pliku. Tablica nadal jest tylko w tej karcie.');
}

function customSkills(){return questionBank?Object.fromEntries(Object.entries(questionBank.capabilities).map(([id,c])=>[id,c.label])):customSkillLabels;}
function customUuid(){
 if(typeof crypto.randomUUID==='function')return crypto.randomUUID();
 const bytes=crypto.getRandomValues(new Uint8Array(16));
 bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
 const hex=Array.from(bytes,v=>v.toString(16).padStart(2,'0')).join('');
 return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
function customText(value,max){return typeof value==='string'&&value.trim().length>0&&[...value].length<=max&&!/[\p{C}\p{Zl}\p{Zp}]/u.test(value);}
function customValidBoard(board){
 if(!board||typeof board!=='object'||Array.isArray(board)||Object.keys(board).sort().join(',')!=='tasks,version'||board.version!==1||!Array.isArray(board.tasks)||board.tasks.length>customMaxTasks)return false;
 const ids=new Set(),skills=customSkills(),keys=customKeys.slice().sort().join(',');
 for(const task of board.tasks){
  if(!task||typeof task!=='object'||Array.isArray(task)||Object.keys(task).sort().join(',')!==keys||
   typeof task.id!=='string'||task.id.length!==36||!customUuidPattern.test(task.id)||ids.has(task.id)||
   !customText(task.title,80)||!customText(task.description,300)||!customText(task.success,200)||
   typeof task.skill_id!=='string'||!Object.hasOwn(skills,task.skill_id)||!Array.isArray(task.secondary_skill_ids)||task.secondary_skill_ids.length>2||
   new Set(task.secondary_skill_ids).size!==task.secondary_skill_ids.length||task.secondary_skill_ids.includes(task.skill_id)||task.secondary_skill_ids.some(id=>typeof id!=='string'||!Object.hasOwn(skills,id))||
   typeof task.sector!=='string'||!Object.hasOwn(catalog.sectors,task.sector)||!Number.isInteger(task.minutes)||task.minutes<1||task.minutes>480||typeof task.onsite!=='boolean'||
   !Array.isArray(task.topics)||new Set(task.topics).size!==task.topics.length||task.topics.some(id=>typeof id!=='string'||!Object.hasOwn(catalog.topics,id))||
   typeof task.status!=='string'||!Object.hasOwn(customStatusLabels,task.status))return false;
  ids.add(task.id);
 }
 return true;
}
function customValidReport(value,board){
 if(!value||value.version!=='custom.v1'||typeof value.note!=='string'||!Array.isArray(value.matches)||value.matches.length!==board.tasks.length)return false;
 const tasks=new Map(board.tasks.map(t=>[t.id,t])),ids=new Set();
 return value.matches.every(match=>{
  const task=tasks.get(match?.id);
  if(!task||ids.has(match.id)||match.status!==task.status||typeof match.eligible!=='boolean'||
   !Array.isArray(match.blockers)||match.blockers.some(v=>typeof v!=='string')||match.eligible!==(match.blockers.length===0)||
   !Object.hasOwn(customCategoryLabels,match.category)||typeof match.reason!=='string'||!Array.isArray(match.preferences)||match.preferences.some(v=>typeof v!=='string')||
   !Array.isArray(match.skills)||match.skills.length!==1+task.secondary_skill_ids.length)return false;
  const expected=[task.skill_id,...task.secondary_skill_ids];
  const known=new Set(expected),seen=new Set();
  for(const skill of match.skills){
   if(!skill||!known.has(skill.id)||seen.has(skill.id)||typeof skill.label!=='string'||!['supported','partial','review','missing'].includes(skill.support)||
    ![skill.correct,skill.attempted,skill.total].every(Number.isInteger)||skill.correct<0||skill.correct>skill.attempted||skill.attempted>skill.total||skill.total<1)return false;
   seen.add(skill.id);
  }
  if(match.category==='strength'&&!match.skills.every(s=>s.attempted===s.total&&s.correct===s.total))return false;
  if(match.category!=='explore'&&!match.skills.some(s=>s.attempted>0))return false;
  ids.add(match.id);return true;
 });
}
function customAbortMatch(){
 customState.matchSequence++;customState.matchController?.abort();customState.matchController=null;customState.loading=false;
}
function customAbortImport(){
 customState.importSequence++;customState.importController?.abort();customState.importController=null;customState.importing=false;
}
function customViewLeft(){
 customAbortMatch();customAbortImport();customEndDrag();customState.moving=null;customState.editorReturn=null;
 if(customDialog.open)customDialog.close();
}
function clearCustom(){
 customViewLeft();
 customState.board={version:1,tasks:[]};lastCustomCopy=JSON.stringify(customState.board);pendingCustomCopy=null;customState.report=null;customState.revision++;
 customState.editing=null;customState.draftTopics=[];customState.selectedId=null;customState.filter='all';customState.query='';customState.matchError=false;
 customWork.replaceChildren();customDialog.replaceChildren();el('custom-import-file').value='';
}
function customAnnounce(text){
 const element=el('custom-operation-status');if(element)element.textContent=text;
}
function customFocus(selector){
 const item=customWork.querySelector(selector);if(!item)return;
 // A deliberately requested focus (e.g. after changing a status) must not
 // end up inside a closed disclosure.
 for(let parent=item.parentElement;parent&&parent!==customWork;parent=parent.parentElement)if(parent.tagName==='DETAILS')parent.open=true;
 item.focus({preventScroll:true});const rect=item.getBoundingClientRect();
 if(rect.top<0||rect.bottom>innerHeight)item.scrollIntoView({block:'nearest'});
}
function customSelect(id,options,current,label,extra=''){
 const e=customEscape;
 return `<label for="${id}">${e(label)}</label><select id="${id}" ${extra}>${Object.entries(options).map(([key,title])=>`<option value="${e(key)}" ${String(current)===key?'selected':''}>${e(title)}</option>`).join('')}</select>`;
}
const customStageArt = status=>'<svg viewBox="0 0 34 25" aria-hidden="true" focusable="false" fill="none" stroke="#6b7065" stroke-width=".92" stroke-linecap="round" stroke-linejoin="round">'+{
 available:'<path d="m3.3 13 12-6 13 4-12 6z" fill="#c8d0c4"/><path d="m3 13.2 13.4 4.5 12-6V6.8L15 2.8 3 8.6z" fill="#faf6ec"/><path d="m3.2 9 13.2 4.4 12-6M16.4 13.4v4.3m-9-9.5 10 3.2m-5.8-5.1 8 2.5"/><path d="m2.8 17.4 13.6 4.4 12.4-6.1" stroke="#ad9178"/>',
 planned:'<path d="m4 5 17-2 8 13-17 4z" fill="#d2c9b8"/><path d="m4 4 17-2 7.2 12.6-16.5 4.6z" fill="#faf6ec"/><path d="m7 6.7 14-1.6m-11.3 6 13.8-2.8m-11.6 6.4 13.6-3.1"/><path d="m12 6-1.8-2.4m7.4 1.7L16 2.7m-1 13 .7-5.5 4 .8.2-5" stroke="#996343" stroke-width="1.3"/>',
 done:'<path d="m4 6 14-3 10 13-15 4z" fill="#d3d9ce"/><path d="m5 5 13-3 9 12.6-13.6 3.5z" fill="#faf6ec"/><path d="m9 7 9-2.1M12 10l8-2.2m-5 5.2 8-2.2"/><circle cx="23" cy="15" r="6" fill="#d0dfce" stroke="#597760"/><path d="m20 15.1 2.2 2.2 3.8-4.1" stroke="#365d44" stroke-width="1.5"/>'
}[status]+'</svg>';
const customMoveGrip='<svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true" focusable="false" stroke="currentColor" stroke-linecap="round" stroke-width="1.4"><circle cx="5" cy="5" r=".7"/><circle cx="5" cy="10" r=".7"/><circle cx="5" cy="15" r=".7"/><path d="M10 10h7m-2.5-2.5L17 10l-2.5 2.5M10 6v8"/></svg>';
function customStages(tasks){
 return `<div class="custom-stageboard" aria-label="Etapy i czas przewidziany dla całej tablicy"><div class="custom-stage-head"><strong>Etapy pracy</strong><span>Cała tablica · szacunek czasu</span></div><div class="custom-stage-rail" role="group" aria-label="Pokaż etap lub upuść zadanie na etap">${Object.entries(customStatusLabels).map(([status,label])=>{
  const list=tasks.filter(t=>t.status===status),minutes=list.reduce((sum,t)=>sum+t.minutes,0);
  return `<button type="button" class="custom-stage-bin" data-custom-stage="${status}" aria-pressed="false" title="Pokaż zadania: ${label}"><span class="custom-stage-illustration">${customStageArt(status)}</span><span class="custom-stage-label">${label}</span><b>${list.length}</b><span class="custom-stage-time" data-minutes="${minutes}">${minutes>=60?Math.floor(minutes/60)+' h'+(minutes%60?' '+minutes%60+' min':''):minutes+' min'}</span><span class="custom-drop-label" aria-hidden="true">Upuść tutaj</span></button>`;
 }).join('')}</div><p class="custom-stage-help"><span class="custom-desktop-hint">Przeciągnij uchwyt ${customMoveGrip} na etap lub kliknij go.</span><span class="custom-touch-hint">Dotknij ${customMoveGrip}, aby przenieść zadanie.</span></p></div>`;
}
function customCard(task){
 const e=customEscape,skills=customSkills();
 return `<article class="custom-task" data-custom-id="${e(task.id)}" data-status="${e(task.status)}">
 <div class="custom-row-main"><div class="custom-card-header"><h3><button type="button" class="custom-card-select" aria-pressed="false" aria-controls="custom-inspector" aria-label="Pokaż szczegóły zadania: ${e(task.title)}" data-custom-select="${e(task.id)}"><span>${e(task.title)}</span><span class="custom-select-arrow" aria-hidden="true">›</span></button></h3></div>
 <div class="custom-task-meta"><span class="custom-primary-skill">${e(skills[task.skill_id])}</span><span aria-hidden="true">·</span><span>${task.minutes} min</span></div></div>
 <div class="custom-match-slot" data-custom-match="${e(task.id)}"><p class="custom-loading-small">Sprawdzam wymagania z próbami…</p></div>
 <button type="button" class="custom-transfer" draggable="true" data-custom-transfer="${e(task.id)}" aria-label="Przenieś zadanie: ${e(task.title)}" title="Przenieś zadanie">${customMoveGrip}</button><details class="custom-row-operations"><summary aria-label="Opcje zadania: ${e(task.title)}" title="Opcje zadania"><span aria-hidden="true">⋯</span></summary>
 <div class="custom-row-menu">
 <div class="custom-match-detail"><p class="custom-loading-small">Sprawdzam wymagania z próbami…</p></div>
 <details class="custom-task-details"><summary>Opis i kryterium</summary><p>${e(task.description)}</p><p><b>Jak sprawdzę wykonanie?</b><br>${e(task.success)}</p>${task.secondary_skill_ids.length?`<p><b>Dodatkowe umiejętności:</b> ${task.secondary_skill_ids.map(id=>e(skills[id])).join(', ')}</p>`:''}</details>
 <div class="custom-card-actions"><label for="status-${e(task.id)}">Przenieś do</label><select id="status-${e(task.id)}" aria-label="Stan zadania: ${e(task.title)}" data-custom-status="${e(task.id)}">${Object.entries(customStatusLabels).map(([v,n])=>`<option value="${v}" ${v===task.status?'selected':''}>${n}</option>`).join('')}</select><div class="custom-card-buttons"><button class="secondary" data-custom-edit="${e(task.id)}">Edytuj</button><button class="text-btn custom-delete" data-custom-delete="${e(task.id)}">Usuń</button></div></div></div></details></article>`;
}
function customBoardMarkup(){
 const tasks=customState.board.tasks;
 const count=status=>tasks.filter(t=>t.status===status).length;
 return `<div class="custom-board-summary">
 <div class="custom-summary-actions"><button class="primary" id="custom-create" ${tasks.length>=customMaxTasks?'disabled':''}>+ Nowe zadanie</button><button class="secondary" id="custom-refresh" ${!tasks.length?'disabled':''}>Odśwież dopasowanie</button></div>
 <div class="custom-board-file"><span class="custom-file-count">${tasks.length} / ${customMaxTasks} zadań</span><div class="custom-file-actions"><button id="custom-import" class="secondary">Wczytaj</button><button id="custom-export" class="secondary">Pobierz JSON</button><button id="custom-clear-board" class="text-btn" ${!tasks.length?'disabled':''}>Wyczyść</button></div></div></div>
 <div class="custom-match-bar"><div id="custom-match-status" class="custom-match-status" role="status">${tasks.length?'Sprawdzam wymagania względem Twoich prób i preferencji…':'Nie ma zadań do sprawdzenia.'}</div><details id="custom-method" hidden><summary>Jak powstaje kolejność?</summary><p id="custom-method-note"></p></details><details class="custom-file-info"><summary>Nieszyfrowana kopia JSON</summary><p>Tablica działa w pamięci tej karty. Nieszyfrowany plik JSON jest oddzielny od planu i historii; nie zawiera profilu ani wyników prób. Pobierz go przed zamknięciem karty.</p></details></div><p id="custom-copy-note" class="custom-copy-note"><span id="custom-copy-message" aria-live="polite">${customCopyNote()}</span> <button type="button" id="custom-copy-confirm" class="text-btn" ${pendingCustomCopy===null?'hidden':''}>Potwierdź zapis ostatniej kopii</button></p><p id="custom-operation-status" class="custom-operation-status" role="status"></p>
 <div class="custom-workbench" data-empty-board="${tasks.length===0}">
 <section class="custom-board-area" aria-labelledby="custom-board-title">
 <div class="custom-board-toolbar"><div><h2 id="custom-board-title">Lista robocza</h2><p id="custom-filter-count" role="status"></p></div>${tasks.length?`<label class="custom-search-label" for="custom-board-search"><span>Szukaj na tablicy</span><input id="custom-board-search" type="search" maxlength="100" placeholder="Np. pomiar" value="${customEscape(customState.query)}" autocomplete="off"></label>`:''}<label class="custom-filter-label">Filtr<select id="custom-board-filter" aria-label="Filtr zadań">${Object.entries(customFilters).map(([v,n])=>`<option value="${v}">${n}</option>`).join('')}</select></label></div>
 ${tasks.length?customStages(tasks):''}
 <div class="custom-board" aria-label="Tablica według stanu">${Object.entries(customStatusLabels).map(([status,label])=>`<section class="custom-column custom-column-${status}" aria-labelledby="custom-column-${status}"><div class="custom-column-head"><h2 id="custom-column-${status}">${label}</h2><span class="custom-column-count">${count(status)}</span></div><div class="custom-column-body">${tasks.filter(t=>t.status===status).map(customCard).join('')}<div class="custom-empty-column" data-custom-empty="${status}" ${count(status)?'hidden':''}></div></div></section>`).join('')}</div>
 </section><aside id="custom-inspector" class="custom-inspector" aria-labelledby="custom-inspector-title"></aside></div>
 <div class="custom-board-caution">Dopasowanie oznacza zgodność z wybranymi warunkami i wyniki konkretnych prób, nie ocenę Twojej osobowości. Stan zadania zmieniasz wyłącznie samodzielnie.</div>`;
}
function customRender(){
 customEndDrag();
 customWork.innerHTML=customBoardMarkup();
 customSyncBoard();
}
function customSyncSelection(){
 const cards=[...customWork.querySelectorAll('.custom-task:not([hidden])')];
 if(!cards.some(card=>card.dataset.customId===customState.selectedId))customState.selectedId=cards[0]?.dataset.customId??null;
 for(const card of customWork.querySelectorAll('.custom-task')){
  const selected=card.dataset.customId===customState.selectedId;
  card.dataset.selected=String(selected);
  const button=card.querySelector('[data-custom-select]');
  button.setAttribute('aria-pressed',String(selected));
  button.querySelector('.custom-select-arrow').textContent=selected?'✓':'›';
 }
 customRenderInspector();
}
function customSearchText(value){
 // Polish diacritics should not force users to change keyboards.
 return String(value??'').toLocaleLowerCase('pl').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ł/g,'l');
}
function customTaskIncludes(task,query){
 if(!query.trim())return true;
 const skills=customSkills();
 const text=customSearchText([task.title,task.description,task.success,...[task.skill_id,...task.secondary_skill_ids].map(id=>skills[id]||'')].join(' '));
 return customSearchText(query).trim().split(/\s+/).every(word=>text.includes(word));
}
function customSyncBoard(){
 const filter=el('custom-board-filter');if(!filter)return;
 const matches=customState.report?.matches;
 if(customState.filter==='eligible'&&!matches)customState.filter='all';
 filter.querySelector('[value=eligible]').disabled=!matches;filter.value=customState.filter;
 for(const stage of customWork.querySelectorAll('[data-custom-stage]'))stage.setAttribute('aria-pressed',String(stage.dataset.customStage===customState.filter));
 let count=0;
 const byId=new Map(customState.board.tasks.map(t=>[t.id,t]));
 const search=el('custom-board-search');if(search&&search.value!==customState.query)search.value=customState.query;
 for(const status of Object.keys(customStatusLabels)){
  const cards=[...customWork.querySelectorAll('.custom-column-'+status+' .custom-task')];
  for(const card of cards){
   const task=byId.get(card.dataset.customId);
   const visible=task&&customTaskIncludes(task,customState.query)&&(customState.filter==='all'||customState.filter===status||
    customState.filter==='eligible'&&matches?.some(m=>m.id===card.dataset.customId&&m.eligible));
   card.hidden=!visible;if(visible)count++;
  }
  const empty=customWork.querySelector('[data-custom-empty='+status+']');
  empty.hidden=cards.some(card=>!card.hidden);
  empty.textContent=cards.length?'Brak zadań w tym widoku.':status==='available'?'Nie ma dostępnych zadań.':status==='planned'?'Nie ma zadań w planie.':'Nie ma wykonanych zadań.';
  empty.parentElement.append(empty);
  // One empty result state in the inspector, not three identical messages.
  empty.closest('.custom-column').hidden=Boolean((customState.query||customState.filter!=='all')&&!cards.some(card=>!card.hidden));
 }
 el('custom-filter-count').textContent=`Widoczne: ${count} z ${customState.board.tasks.length}`;
 customSyncSelection();
}
function customRenderInspector(){
 const panel=el('custom-inspector');if(!panel)return;
 const task=customState.board.tasks.find(t=>t.id===customState.selectedId);
 if(!task){
  delete panel.dataset.inspectorId;
  panel.innerHTML=customHasState()?
   '<div class="custom-inspector-empty"><h2 id="custom-inspector-title" tabindex="-1">Brak pasujących zadań</h2><p>Zmień wyszukiwanie lub filtr. Twoje zadania pozostają na tablicy.</p><button type="button" class="secondary" id="custom-inspector-show-all">Pokaż wszystkie</button></div>':
   `<div class="custom-field-blank"><div class="custom-field-figure" aria-hidden="true">${editorialTint(capabilityArt('handover'))}</div><div><h2 id="custom-inspector-title" tabindex="-1">Na czym chcesz poćwiczyć?</h2><p>Dodaj czynność i po czym poznasz jej wykonanie. Potem przeniesiesz ją z listy do planu.</p><div class="custom-field-route"><b>Dostępne</b><i aria-hidden="true">→</i><b>W planie</b><i aria-hidden="true">→</i><b>Wykonane</b></div></div></div>`;
  return;
 }
 const same=panel.dataset.inspectorId===task.id;
 const activeId=same&&panel.contains(document.activeElement)?document.activeElement.id:'';
 const menuOpen=same&&panel.querySelector('.cwi-options')?.open;
 const reasonOpen=same&&panel.querySelector('.cwi-reason')?.open;
 const e=customEscape,skills=customSkills(),match=customState.report?.matches.find(row=>row.id===task.id);
 const visibility=task.onsite?'Na miejscu':'Także zdalnie';
 const nextStatus=task.status==='available'?'planned':task.status==='planned'?'done':'planned';
 const nextLabel=task.status==='available'?'Przenieś do planu':task.status==='planned'?'Oznacz jako wykonane':'Wznów zadanie';
 const basis=match?`<div class="cwi-match-badges"><span class="custom-category custom-cat-${e(match.category)}">${e(customCategoryLabels[match.category])}</span><span class="custom-eligible ${match.eligible?'custom-eligible--yes':'custom-eligible--no'}">${match.eligible?'Zgodne z warunkami':'Poza warunkami'}</span></div>
 ${match.blockers.length?`<div class="cwi-constraint"><b>Co ogranicza zadanie?</b><ul class="custom-match-blockers cwi-blockers">${match.blockers.map(v=>`<li>${e(v)}</li>`).join('')}</ul></div>`:''}
 <div class="cwi-evidence-list">${match.skills.map(skill=>{
  const incorrect=skill.attempted-skill.correct,missing=skill.total-skill.attempted;
  // The API returns counts, not a sequence of answers. Group by outcome.
  // Larger future banks keep a compact grouped bar rather than creating
  // unbounded amounts of DOM. The current four-case bank shows each count.
  const groups=[['good',skill.correct,'✓'],['repeat',incorrect,'×'],['missing',missing,'○']];
  const discrete=skill.total<=8;
  return `<div class="cwi-evidence" data-inspector-skill="${e(skill.id)}" data-correct="${skill.correct}" data-attempted="${skill.attempted}" data-total="${skill.total}">
  <div class="cwi-skill-art" aria-hidden="true">${capabilityArt(skill.id)}</div>
  <div class="cwi-skill-main"><div class="cwi-skill-label"><strong>${e(skill.label)}</strong><small>${skill.id===task.skill_id?'Główna':'Dodatkowa'}</small></div>
  <div class="cwi-evidence-body"><span class="cwi-gauge${discrete?' cwi-gauge--cells':''}" style="--sample-total:${skill.total}" role="img" aria-label="Poprawne ${skill.correct}, do powtórki ${incorrect}, bez odpowiedzi ${missing}">${groups.filter(([,n])=>n>0).map(([kind,n,symbol])=>`<i class="cwi-${kind}" style="flex-grow:${n};--cells:${n}" aria-hidden="true">${discrete?Array.from({length:n},()=>`<span class="cwi-sample-cell" data-outcome="${kind}">${symbol}</span>`).join(''):''}</i>`).join('')}</span>
  <span aria-hidden="true" class="cwi-figures">${skill.attempted?skill.attempted+' z '+skill.total:'0 z '+skill.total}<small>rozwiązanych</small></span></div></div></div>`;
 }).join('')}</div>
 <div class="cwi-legend" aria-hidden="true"><span>✓ Poprawne</span> <span>× Do powtórki</span> <span>○ Bez odpowiedzi</span></div>
 <details class="cwi-reason" ${reasonOpen?'open':''}><summary>Dlaczego ta sugestia?</summary><p>${e(match.reason)}</p>${match.preferences.length?`<div class="cwi-preferences"><b>Twoje preferencje</b><ul>${match.preferences.map(v=>`<li>${e(v)}</li>`).join('')}</ul></div>`:''}</details>`:
 `<p class="cwi-no-match" role="status">${customState.matchError?'Wynik prób chwilowo niedostępny. Odśwież dopasowanie.':'Sprawdzam wymagania i wyniki prób…'}</p><ul class="cwi-required">${[task.skill_id,...task.secondary_skill_ids].map(id=>`<li>${e(skills[id])}</li>`).join('')}</ul>`;
 panel.dataset.inspectorId=task.id;
 panel.innerHTML=`<div class="cwi-head"><div class="cwi-kicker"><span>Szczegóły zadania</span><button type="button" class="cwi-back text-btn" id="custom-inspector-back" aria-label="Wróć do wybranego zadania na tablicy">↑ Lista</button></div><div class="cwi-heading"><h2 id="custom-inspector-title" tabindex="-1">${e(task.title)}</h2></div><div class="cwi-meta"><span class="cwi-status cwi-status-${e(task.status)}">${e(customStatusLabels[task.status])}</span><span>${task.minutes} min</span><span>${e(task.sector==='all'?'Ogólne':catalog.sectors[task.sector])}</span><span>${visibility}</span></div></div>
 <div class="cwi-content"><section class="cwi-objective" aria-label="Przebieg zadania"><div class="cwi-step"><span class="cwi-step-mark" aria-hidden="true">1</span><div><h3>Wykonaj</h3><p>${e(task.description)}</p></div></div><div class="cwi-step"><span class="cwi-step-mark" aria-hidden="true">2</span><div><h3>Sprawdź ukończenie</h3><p>${e(task.success)}</p></div></div></section><section class="cwi-fit"><h3>Wymagania i wyniki prób</h3>${basis}</section></div>
 <div class="cwi-actions"><button type="button" id="custom-inspector-next" class="primary" data-next-status="${nextStatus}">${nextLabel} <span aria-hidden="true">→</span></button><details class="cwi-options" ${menuOpen?'open':''}><summary id="custom-inspector-options-toggle">Więcej działań</summary><div class="cwi-option-controls"><button type="button" id="custom-inspector-edit" class="secondary">Edytuj zadanie</button><div class="cwi-option-status"><label for="custom-inspector-status">Zmień stan</label><select id="custom-inspector-status" aria-label="Stan wybranego zadania">${Object.entries(customStatusLabels).map(([v,n])=>`<option value="${v}" ${v===task.status?'selected':''}>${n}</option>`).join('')}</select></div><button type="button" id="custom-inspector-delete" class="text-btn" aria-label="Usuń wybrane zadanie">Usuń zadanie</button></div></details></div>`;
 if(activeId&&el(activeId)){const active=el(activeId);if(active.getClientRects().length)active.focus({preventScroll:true});}
}
function selectCustomInspector(id,focusPanel=true){
 if(!customVisible()||typeof id!=='string'||!customUuidPattern.test(id)||!customState.board.tasks.some(t=>t.id===id))return false;
 const card=customWork.querySelector('.custom-task[data-custom-id="'+id+'"]');
 if(card?.hidden){customState.filter='all';customState.query='';}
 customState.selectedId=id;customSyncBoard();
 if(focusPanel)customFocus('#custom-inspector-title');
 return true;
}
function customMoveTask(id,status,focusSelector,message='Zmieniono stan zadania.'){
 if(!Object.hasOwn(customStatusLabels,status))return false;
 const board=structuredClone(customState.board),task=board.tasks.find(t=>t.id===id);
 if(!task||task.status===status)return false;
 task.status=status;customState.selectedId=id;
 if(customState.filter!=='all'&&customState.filter!==status)customState.filter='all';
 if(!customTaskIncludes(task,customState.query))customState.query='';
 return customCommit(board,message,focusSelector);
}
function customMoveSelected(status,focusSelector){return customMoveTask(customState.selectedId,status,focusSelector);}
const customDragMime='application/x-aivadir-board-move';
function customEndDrag(){
 if(!customState.drag)return;
 customState.drag=null;customWork.classList.remove('custom-dragging');
 for(const item of customWork.querySelectorAll('[data-drag-source],[data-drop-source],[data-drop-active]')){
  delete item.dataset.dragSource;delete item.dataset.dropSource;delete item.dataset.dropActive;
 }
}
function customDragTarget(event){
 const state=customState.drag;if(!state||!customVisible()||state.revision!==customState.revision)return null;
 const stage=event.target.closest('[data-custom-stage],.custom-column');
 const status=stage?.dataset.customStage||Object.keys(customStatusLabels).find(k=>stage?.classList.contains('custom-column-'+k));
 const source=customWork.querySelector('.custom-task[data-custom-id="'+state.id+'"]');
 const task=customState.board.tasks.find(t=>t.id===state.id);
 return source&&!source.hidden&&task&&task.status!==status&&task.status===state.status&&Object.hasOwn(customStatusLabels,status)?{stage,status,task}:null;
}
function customMoveDialog(id,destination=null){
 const task=customState.board.tasks.find(t=>t.id===id);
 if(!customVisible()||!task||customDialog.open||destination&&(!Object.hasOwn(customStatusLabels,destination)||task.status===destination))return;
 customState.moving={id,source:task.status,revision:customState.revision};
 const e=customEscape,match=customState.report?.matches.find(m=>m.id===id);
 customDialog.innerHTML=`<form id="custom-move-form"><div class="custom-dialog-head"><div><div class="eyebrow">Przenieś zadanie</div><h2 id="custom-dialog-title">${e(task.title)}</h2></div><button type="button" class="secondary" id="custom-close" aria-label="Anuluj przeniesienie">×</button></div>
 <div class="custom-move-body"><p class="custom-move-from">Obecnie: <b>${customStatusLabels[task.status]}</b> · ${task.minutes} min</p><fieldset><legend>Wybierz nowy etap</legend><div class="custom-move-choices">${Object.entries(customStatusLabels).filter(([status])=>status!==task.status).map(([status,label])=>`<label class="custom-move-choice"><input type="radio" name="custom-destination" value="${status}" ${status===destination?'checked':''} required><span>${customStageArt(status)}<b>${label}</b></span></label>`).join('')}</div></fieldset>
 ${match&&!match.eligible?`<div class="custom-move-advisory"><b>Poza obecnymi warunkami</b><ul>${match.blockers.map(b=>`<li>${e(b)}</li>`).join('')}</ul><p>To wskazówka dotycząca ćwiczenia, nie blokada Twojego wyboru.</p></div>`:!match?'<p class="custom-move-advisory">Nie sprawdzono dopasowania w chwili otwarcia. Możesz samodzielnie uporządkować swoją tablicę.</p>':''}
 <p class="custom-move-done-note" ${destination==='done'?'':'hidden'}>„Wykonane” to Twoje oznaczenie, nie wynik sprawdzianu.</p></div>
 <div class="custom-dialog-actions"><button type="submit" class="primary" id="custom-confirm-move" ${destination?'':'disabled'}>Przenieś zadanie</button><button type="button" class="secondary" id="custom-cancel">Anuluj</button></div></form>`;
 customDialog.showModal();
 (customDialog.querySelector('[name="custom-destination"]:checked')||customDialog.querySelector('[name="custom-destination"]')).focus();
}
customWork.addEventListener('dragstart',event=>{
 const source=event.target.closest('[data-custom-transfer]'),card=source?.closest('.custom-task');
 const task=customState.board.tasks.find(t=>t.id===source?.dataset.customTransfer);
 if(!source||!card||card.hidden||!event.dataTransfer||!task||!customVisible()||customDialog.open){event.preventDefault();return;}
 customEndDrag();const nonce=customUuid();
 try{event.dataTransfer.setData(customDragMime,nonce);}catch{event.preventDefault();return;}
 event.dataTransfer.effectAllowed='move';
 customState.drag={id:task.id,status:task.status,revision:customState.revision,nonce};
 customWork.classList.add('custom-dragging');card.dataset.dragSource='true';
 for(const item of customWork.querySelectorAll('[data-custom-stage],.custom-column'))
  if(item.dataset.customStage===task.status||item.classList.contains('custom-column-'+task.status))item.dataset.dropSource='true';
});
customWork.addEventListener('dragover',event=>{
 const target=customDragTarget(event);
 for(const item of customWork.querySelectorAll('[data-drop-active]'))if(item!==target?.stage)delete item.dataset.dropActive;
 if(!target||!event.dataTransfer)return;
 event.preventDefault();event.dataTransfer.dropEffect='move';target.stage.dataset.dropActive='true';
});
customWork.addEventListener('dragleave',event=>{
 const active=event.target.closest('[data-drop-active]');
 if(active&&(!(event.relatedTarget instanceof Node)||!active.contains(event.relatedTarget)))delete active.dataset.dropActive;
});
customWork.addEventListener('drop',event=>{
 const target=customDragTarget(event),state=customState.drag;if(!state)return;
 event.preventDefault();const matching=event.dataTransfer?.getData(customDragMime)===state.nonce;
 customEndDrag();if(target&&matching)customMoveDialog(target.task.id,target.status);
});
document.addEventListener('dragend',customEndDrag);
function customDeleteTask(id){
 if(customState.board.tasks.some(t=>t.id===id)&&confirm('Usunąć wybrane własne zadanie z tablicy?')){
  customCommit({version:1,tasks:customState.board.tasks.filter(t=>t.id!==id)},'Usunięto własne zadanie.','#custom-create');
 }
}
function customSkillEvidence(skill){
 const e=customEscape;
 const dots=Array.from({length:skill.total},(_,i)=>`<i class="${i<skill.correct?'good':i<skill.attempted?'review':'unknown'}"></i>`).join('');
 return `<div class="custom-evidence" data-skill-id="${e(skill.id)}" data-correct="${skill.correct}" data-attempted="${skill.attempted}" data-total="${skill.total}" data-support="${e(skill.support)}"><div><b>${e(skill.label)}</b><small>${skill.attempted?`Trafne ${skill.correct}/${skill.attempted} · próby ${skill.attempted}/${skill.total}`:'Bez odpowiedzi w próbach'}</small></div><span class="custom-evidence-dots" aria-hidden="true">${dots}</span></div>`;
}
function customRenderMatch(report){
 const e=customEscape;customState.report=report;
 const active=document.activeElement,ranked=[];
 const next=report.matches.find(match=>match.status==='available'&&match.eligible);
 for(const match of report.matches){
  const card=customWork.querySelector(`.custom-task[data-custom-id="${match.id}"]`);
  if(!card)continue;
  card.dataset.eligible=String(match.eligible);card.dataset.category=match.category;
  const marker=card.querySelector('.custom-next');if(marker)marker.remove();
  delete card.dataset.customNext;
  if(match.id===next?.id){
   card.dataset.customNext='true';
   const label=document.createElement('span');label.className='custom-next';label.textContent='Propozycja na teraz';
   card.querySelector('.custom-card-header h3').before(label);
  }
  ranked.push(card);
  const slot=card.querySelector('.custom-match-slot');
  slot.innerHTML=`<span class="custom-eligible ${match.eligible?'custom-eligible--yes':'custom-eligible--no'}">${match.eligible?'Zgodne z warunkami':'Poza warunkami'}</span>`;
  card.querySelector('.custom-match-detail').innerHTML=`<details class="custom-why"><summary>Podstawa sugestii</summary><p class="custom-category custom-cat-${e(match.category)}">${e(customCategoryLabels[match.category])}</p><p>${e(match.reason)}</p>
   ${match.blockers.length?`<ul class="custom-match-blockers">${match.blockers.map(v=>`<li>${e(v)}</li>`).join('')}</ul>`:''}
   <div class="custom-evidence-list">${match.skills.map(customSkillEvidence).join('')}</div>
   ${match.preferences.length?`<p><b>Preferencje:</b> ${match.preferences.map(e).join(' · ')}</p>`:''}</details>`;
 }
 // Display server ranking in each existing status column without changing
 // the saved order or status of any task. Preserve focused card controls.
 for(const status of Object.keys(customStatusLabels)){
  const body=customWork.querySelector('.custom-column-'+status+' .custom-column-body');
  const order=ranked.filter(card=>card.dataset.status===status);
  if(body&&order.some((card,i)=>body.children[i]!==card))body.append(...order);
 }
 if(active?.isConnected&&customWork.contains(active)&&document.activeElement!==active)active.focus({preventScroll:true});
 const note=el('custom-match-status');if(note)note.textContent='Dopasowanie aktualne · kolejność według warunków i wyników prób';
 const method=el('custom-method');if(method){el('custom-method-note').textContent=report.note;method.hidden=false;}
 customSyncBoard();
}
async function requestCustomMatch(){
 customAbortMatch();
 customState.report=null;customState.matchError=false;
 for(const card of customWork.querySelectorAll('.custom-task')){
  delete card.dataset.eligible;delete card.dataset.category;delete card.dataset.customNext;card.querySelector('.custom-next')?.remove();
  card.querySelector('.custom-match-slot').innerHTML='<p class="custom-loading-small">Sprawdzam wymagania z próbami…</p>';
  card.querySelector('.custom-match-detail').innerHTML='<p class="custom-loading-small">Sprawdzam wymagania z próbami…</p>';
 }
 const refresh=el('custom-refresh');if(!refresh)return;
 customSyncBoard();
 if(!customHasState()){refresh.disabled=true;return;}
 const sequence=customState.matchSequence,revision=customState.revision;
 const controller=new AbortController();customState.matchController=controller;customState.loading=true;
 const status=el('custom-match-status');
 if(document.activeElement===refresh&&status){status.tabIndex=-1;status.focus({preventScroll:true});}
 refresh.disabled=true;
 const current=()=>customVisible()&&sequence===customState.matchSequence&&revision===customState.revision&&!controller.signal.aborted;
 const board=structuredClone(customState.board);
 const profileData=isDemo?emptyProfile():structuredClone(profile);
 const answers=isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers);
 const note=el('custom-match-status');note.textContent='Sprawdzam wymagania względem Twoich prób i preferencji…';el('custom-method').hidden=true;
 try{
  const response=await fetch('/api/custom/match',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload({profile:profileData,answers,board:customRequirements(board)},{signal:controller.signal})),signal:controller.signal});
  await AivadirRevisionClient.check(response);
  if(!response.ok)throw new Error('Dopasowanie niedostępne.');
  const report=await response.json();
  if(!current())return;
  if(!customValidReport(report,board))throw new Error('Nieprawidłowy wynik.');
  customRenderMatch(report);
 }catch(error){
  if(!current())return;
  note.textContent=AivadirRevisionClient.isConflict(error)?error.message:'Nie udało się sprawdzić dopasowania. Zadania nie zostały zmienione. Użyj „Odśwież dopasowanie”.';
  for(const slot of customWork.querySelectorAll('.custom-match-slot,.custom-match-detail'))slot.textContent='Wynik prób chwilowo niedostępny.';
  customState.matchError=true;customSyncBoard();
 }finally{
  if(current()){customState.loading=false;refresh.disabled=false;if(document.activeElement===status)refresh.focus({preventScroll:true});}
 }
}
function customCommit(board,message,focusSelector=null){
 if(!customValidBoard(board))return false;
 customAbortMatch();customAbortImport();
 customState.board=structuredClone(board);customState.report=null;customState.matchError=false;customState.revision++;
 customRender();customAnnounce(message);requestCustomMatch();
 if(focusSelector)customFocus(focusSelector);
 return true;
}
function openCustom(){
 if(!catalog)return;
 selectView('custom');el('heading').textContent='Własne zadania';
 customState.report=null;customState.matchError=false;
 customRender();requestCustomMatch();
}
function customNormalize(text){return text.replace(/[\r\n\t\u2028\u2029]+/g,' ').trim();}
// The asynchronous match render may replace an editor's opener. Keep a
// stable, task-aware return address rather than relying on a removed node.
function customRestoreEditorFocus(origin){
 if(!origin||!customVisible())return;
 let selector=origin.selector,element=customWork.querySelector(selector);
 if(origin.id&&selector==='#custom-inspector-edit'&&el('custom-inspector')?.dataset.inspectorId!==origin.id)element=null;
 if(!element||element.closest('[hidden]')){
  selector=origin.id?'[data-custom-select="'+origin.id+'"]':'#custom-create';
  element=customWork.querySelector(selector);
 }
 if(!element||element.disabled||element.closest('[hidden]'))selector=el('custom-create')?.disabled?'#custom-board-search':'#custom-create';
 customFocus(selector);
}
function customEditor(task=null){
 if(!task&&customState.board.tasks.length>=customMaxTasks){customAnnounce('Tablica mieści 40 zadań. Usuń zadanie, aby dodać następne.');return;}
 // Starting a newer edit must take precedence even before the user presses
 // Save. A late import must not replace the board underneath an open form.
 if(customState.importing){
  customAbortImport();
  const importButton=el('custom-import');if(importButton)importButton.disabled=false;
  customAnnounce('Przerwano wczytywanie pliku. Bieżąca tablica pozostaje bez zmian.');
 }
 const e=customEscape,skills=customSkills();
 const wide=matchMedia('(min-width:761px)').matches;
 const draft=task?structuredClone(task):{id:customUuid(),title:'',description:'',success:'',skill_id:'',secondary_skill_ids:[],sector:'all',minutes:30,onsite:false,topics:[],status:'available'};
 const opener=document.activeElement;
 customState.editorReturn={id:task?.id??null,selector:task&&opener?.dataset.customEdit===task.id?'[data-custom-edit="'+task.id+'"]':task&&opener?.id==='custom-inspector-edit'?'#custom-inspector-edit':'#custom-create'};
 customState.editing=draft;customState.draftTopics=[...draft.topics];
 customDialog.innerHTML=`<form id="custom-form" autocomplete="off"><div class="custom-dialog-head"><div><div class="eyebrow">Twoja tablica</div><h2 id="custom-dialog-title">${task?'Edytuj zadanie':'Nowe zadanie'}</h2></div><button type="button" class="secondary" id="custom-close" aria-label="Zamknij edytor">×</button></div>
 <div class="custom-form-fields custom-editor-fields">
 <section class="custom-editor-objective" aria-labelledby="custom-editor-purpose">
 <div class="custom-editor-section-head"><h3 id="custom-editor-purpose">Co zrobisz?</h3><span>Cel i rezultat</span></div>
 <label for="custom-title">Tytuł</label><input id="custom-title" type="text" required maxlength="80" value="${e(draft.title)}" placeholder="Nazwij zadanie jednym zdaniem">
 <label for="custom-description">Czynność</label><textarea id="custom-description" required maxlength="300" rows="3" placeholder="Co konkretnie wykonasz?">${e(draft.description)}</textarea>
 <label for="custom-success">Kryterium wykonania</label><textarea id="custom-success" required maxlength="200" rows="2" placeholder="Jaki rezultat potwierdzi wykonanie?">${e(draft.success)}</textarea>
 <details class="custom-editor-example" ${wide?'open':''}><summary>Przykład · kontrola pomiarów</summary><div class="custom-editor-example-body"><div class="custom-editor-example-art" aria-hidden="true">${editorialTint(capabilityArt('precision'))}</div><div><div class="custom-editor-example-line"><b>Czynność</b><span>Porównaj trzy przykładowe odczyty.</span></div><div class="custom-editor-example-line"><b>Rezultat</b><span>3 wyniki z jednostkami i oznaczeniem odchyleń.</span></div></div></div><small>Nowe wiersze i tabulatory zapisujemy jako spacje.</small></details>
 </section>
 <section class="custom-editor-requirements" aria-labelledby="custom-editor-conditions">
 <div class="custom-editor-section-head"><h3 id="custom-editor-conditions">Warunki ćwiczenia</h3><span>Podstawa dopasowania</span></div>
 ${customSelect('custom-skill',{'':'Wybierz umiejętność…',...skills},draft.skill_id,'Główna umiejętność','required aria-describedby="custom-skill-help"')}
 <small id="custom-skill-help">Wskaż umiejętność, której wymaga zadanie.</small>
 <div class="custom-form-pair custom-editor-time"><div><label for="custom-minutes">Czas (min)</label><input type="number" id="custom-minutes" min="1" max="480" step="1" required value="${draft.minutes}"></div><div>${customSelect('custom-task-status',customStatusLabels,draft.status,'Etap na tablicy','aria-describedby="custom-stage-note"')}</div></div>
 <small id="custom-stage-note">Twój status, nie wynik próby. To osobna tablica.</small>
 <div>${customSelect('custom-sector',{...catalog.sectors,all:'Ogólne (każdy obszar)'},draft.sector,'Obszar pracy')}</div>
 <label class="check custom-editor-onsite"><input type="checkbox" id="custom-onsite" ${draft.onsite?'checked':''}>Wymaga pracy na miejscu</label>
 <details class="custom-editor-additional" ${wide||draft.secondary_skill_ids.length||draft.topics.length?'open':''}><summary>Dodatkowe wymagania <span id="custom-extra-count">${draft.secondary_skill_ids.length+draft.topics.length||'opcjonalnie'}</span></summary>
 <fieldset><legend>Dodatkowe umiejętności <small>(opcjonalnie)</small></legend><div class="custom-form-pair custom-editor-secondary"><div>${customSelect('custom-secondary-1',{'':'Brak',...skills},draft.secondary_skill_ids[0]??'','Pierwsza dodatkowa')}</div><div>${customSelect('custom-secondary-2',{'':'Brak',...skills},draft.secondary_skill_ids[1]??'','Druga dodatkowa')}</div></div></fieldset>
 <fieldset><legend>Tematy <small>(opcjonalnie)</small></legend><div class="chips">${Object.entries(catalog.topics).map(([id,name])=>`<button type="button" data-custom-topic="${e(id)}" aria-pressed="${draft.topics.includes(id)}">${e(name)}</button>`).join('')}</div></fieldset>
 </details></section></div>
 <p id="custom-form-error" role="status"></p><div class="custom-dialog-actions custom-editor-actions"><p class="custom-editor-privacy">Dopasowanie przesyła wymagania, profil i odpowiedzi. Tytuł, opis i kryterium zostają w tej karcie.</p><div><button type="submit" class="primary" id="custom-save">Zapisz zadanie</button><button type="button" class="secondary" id="custom-cancel">Anuluj</button></div></div></form>`;
 customDialog.showModal();syncCustomSkills();el('custom-title').focus();
}
function syncCustomSkills(){
 const primary=el('custom-skill'),a=el('custom-secondary-1'),b=el('custom-secondary-2');
 if(!primary||!a||!b)return;
 if(a.value===primary.value)a.value='';
 if(b.value===primary.value||b.value&&b.value===a.value)b.value='';
 for(const [x,y] of [[a,b],[b,a]])for(const op of x.options)op.disabled=op.value!==''&&(op.value===primary.value||op.value===y.value);
 updateCustomExtraCount();
}
function updateCustomExtraCount(){
 const count=[el('custom-secondary-1')?.value,el('custom-secondary-2')?.value].filter(Boolean).length+customState.draftTopics.length;
 if(el('custom-extra-count'))el('custom-extra-count').textContent=count?String(count):'opcjonalnie';
}
const customFieldErrors={
 'custom-title':'Wpisz tytuł zadania.',
 'custom-description':'Opisz czynność, którą wykonasz.',
 'custom-success':'Wpisz sprawdzalne kryterium wykonania.',
 'custom-skill':'Wybierz główną umiejętność.',
 'custom-minutes':'Podaj czas od 1 do 480 minut.'
};
customDialog.addEventListener('invalid',event=>{
 if(!event.target.closest('#custom-form'))return;
 const first=el('custom-form').querySelector(':is(input,textarea,select):invalid');
 if(event.target!==first)return;
 event.target.setAttribute('aria-invalid','true');
 el('custom-form-error').textContent=customFieldErrors[event.target.id]||'Sprawdź to pole.';
},true);
function customClearFieldError(event){
 if(!event.target.closest('#custom-form'))return;
 const field=event.target;
 if(field.matches('input,textarea,select'))field.removeAttribute('aria-invalid');
 if(el('custom-form-error'))el('custom-form-error').textContent='';
}
customDialog.addEventListener('input',customClearFieldError);
customDialog.addEventListener('change',event=>{
 customClearFieldError(event);
 if(event.target.name==='custom-destination'&&customState.moving){
  el('custom-confirm-move').disabled=false;
  customDialog.querySelector('.custom-move-done-note').hidden=event.target.value!=='done';return;
 }
 if(['custom-skill','custom-secondary-1','custom-secondary-2'].includes(event.target.id))syncCustomSkills();
});
customDialog.addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button)return;
 if(button.id==='custom-close'||button.id==='custom-cancel'){customDialog.close();return;}
 const t=button.dataset.customTopic;
 if(t&&Object.hasOwn(catalog.topics,t)){
  customState.draftTopics=customState.draftTopics.includes(t)?customState.draftTopics.filter(v=>v!==t):[...customState.draftTopics,t];
  button.setAttribute('aria-pressed',String(customState.draftTopics.includes(t)));updateCustomExtraCount();
 }
});
customDialog.addEventListener('close',()=>{
 if(customDialog.open)return;
 customState.editing=null;customState.draftTopics=[];
 const move=customState.moving;customState.moving=null;
 if(move&&customVisible())customFocus('[data-custom-transfer="'+move.id+'"]');
 const origin=customState.editorReturn;customState.editorReturn=null;
 if(origin&&!move)customRestoreEditorFocus(origin);
});
customDialog.addEventListener('submit',event=>{
 if(event.target.id==='custom-move-form'){
  event.preventDefault();
  const move=customState.moving,destination=customDialog.querySelector('[name="custom-destination"]:checked')?.value;
  const task=customState.board.tasks.find(t=>t.id===move?.id);
  if(!move||!destination||!task||task.status!==move.source||move.revision!==customState.revision||!Object.hasOwn(customStatusLabels,destination)||task.status===destination||!customVisible())return;
  customState.moving=null;customDialog.close();
  customMoveTask(task.id,destination,'[data-custom-transfer="'+task.id+'"]','Przeniesiono zadanie do etapu „'+customStatusLabels[destination]+'”.');
  return;
 }
 if(event.target.id!=='custom-form')return;event.preventDefault();
 const existing=customState.editing;if(!existing)return;
 const item={id:existing.id,title:customNormalize(el('custom-title').value),description:customNormalize(el('custom-description').value),success:customNormalize(el('custom-success').value),skill_id:el('custom-skill').value,secondary_skill_ids:[el('custom-secondary-1').value,el('custom-secondary-2').value].filter(Boolean),sector:el('custom-sector').value,minutes:Number(el('custom-minutes').value),onsite:el('custom-onsite').checked,topics:[...customState.draftTopics],status:el('custom-task-status').value};
 for(const [key,max] of [['title',80],['description',300],['success',200]]){
  if(customText(item[key],max))continue;
  const field=el('custom-'+key);
  field.setAttribute('aria-invalid','true');
  el('custom-form-error').textContent=customFieldErrors[field.id]+' Użyj zwykłego tekstu, bez znaków sterujących.';
  field.focus();return;
 }
 const board=structuredClone(customState.board);const index=board.tasks.findIndex(t=>t.id===item.id);
 if(index>=0)board.tasks[index]=item;else board.tasks.push(item);
 if(!customValidBoard(board)){el('custom-form-error').textContent='Sprawdź wymagane pola, unikalne umiejętności dodatkowe i limit czasu. Tekst nie może zawierać pustych wartości ani znaków sterujących.';return;}
 customState.selectedId=item.id;
 if(!customTaskIncludes(item,customState.query))customState.query='';
 if(customState.filter!=='all'&&customState.filter!==item.status)customState.filter='all';
 customState.editorReturn=null;customDialog.close();customCommit(board,index>=0?'Zapisano zmiany zadania.':'Dodano własne zadanie.',`[data-custom-select="${item.id}"]`);
});
function customExport(){
 const record=structuredClone(customState.board);
 const blob=new Blob([JSON.stringify(record,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;link.download='aivadir-wlasne-zadania.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
 pendingCustomCopy=JSON.stringify(record);updateCustomCopyNote('Rozpoczęto pobieranie. Sprawdź ostatni plik, zanim potwierdzisz zapis.');
 customAnnounce('Rozpoczęto pobieranie nieszyfrowanej kopii zadań.');
}
async function customImport(file){
 customAbortImport();
 const seq=customState.importSequence,revision=customState.revision;
 const controller=new AbortController();customState.importController=controller;customState.importing=true;
 const current=()=>customVisible()&&seq===customState.importSequence&&revision===customState.revision&&!controller.signal.aborted;
 const importButton=el('custom-import'),status=el('custom-operation-status');
 customAnnounce('Sprawdzam plik z własnymi zadaniami…');
 if(document.activeElement===importButton&&status){status.tabIndex=-1;status.focus({preventScroll:true});}
 importButton.disabled=true;
 try{
  if(file.size>customFileLimit)throw new Error('Plik przekracza 512 KiB.');
  let value;try{value=AivadirJournalV3.parseFileText(await file.text());}
  catch(error){throw new Error(error?.message==='DUPLICATE_JOURNAL_KEY'?'Plik zawiera powtórzone pole.':'Nieprawidłowy plik JSON.');}
  if(!current())return;
  // Do not send an arbitrary imported file (including the old profile or
  // history archive) to this unrelated endpoint. Validate and project only
  // the exact private board schema before the independent server validation.
  if(!customValidBoard(value))throw new Error('To nie jest prawidłowy plik tablicy własnych zadań.');
  // Choosing a file allows local validation; consent to transmitting its
  // free-form text must precede the request, not the later state change.
  const next=customHasState()?'Po sprawdzeniu plik zastąpi obecną tablicę.':'Po sprawdzeniu otworzymy tablicę.';
  if(!confirm('Wysłać własne zadania z pliku do sprawdzenia przez serwer Aivadir, razem z tytułami, opisami i kryteriami? '+next+' Profil i historia nie zostaną wysłane.')){
   customAnnounce('Anulowano import. Pliku nie wysłano.');return;
  }
  if(!current())return;
  const projected={version:1,tasks:value.tasks.map(task=>Object.fromEntries(customKeys.map(key=>[key,task[key]])))};
  const response=await fetch('/api/custom/restore',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(projected),signal:controller.signal});
  if(!response.ok)throw new Error([413,422].includes(response.status)?'Serwer odrzucił format pliku.':'Serwer nie potwierdził wczytania pliku.');
  const board=await response.json();
  if(!current())return;
  if(!customValidBoard(board))throw new Error('Serwer nie zwrócił prawidłowej tablicy.');
  if(current()){customState.selectedId=null;customState.filter='all';customState.query='';if(customCommit(board,'Wczytano tablicę własnych zadań.',document.activeElement===status?'#custom-import':null))rememberCustomCopy();}
 }catch(error){
  if(current())customAnnounce(error instanceof Error?error.message+' Bieżąca tablica pozostaje bez zmian.':'Nie udało się wczytać tablicy. Bieżąca tablica pozostaje bez zmian.');
 }finally{if(current()){customState.importing=false;importButton.disabled=false;if(document.activeElement===status)importButton.focus({preventScroll:true});}}
}
el('custom-import-file').addEventListener('change',event=>{
 const file=event.target.files?.[0];event.target.value='';
 if(file&&customVisible())customImport(file);
});
customWork.addEventListener('input',event=>{
 if(event.target.id==='custom-board-search'){customState.query=event.target.value;customSyncBoard();}
});
customWork.addEventListener('change',event=>{
 const target=event.target,id=target.dataset.customStatus;
 if(target.id==='custom-board-filter'&&Object.hasOwn(customFilters,target.value)){
  customState.filter=target.value;customSyncBoard();return;
 }
 if(target.id==='custom-inspector-status'){customMoveSelected(target.value,'#custom-inspector-status');return;}
 if(!id||!Object.hasOwn(customStatusLabels,target.value))return;
 customMoveTask(id,target.value,`[data-custom-select="${id}"]`);
});
customWork.addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button||button.disabled)return;
 if(button.dataset.customTransfer){customMoveDialog(button.dataset.customTransfer);return;}
 if(button.dataset.customStage){
  customState.filter=customState.filter===button.dataset.customStage?'all':button.dataset.customStage;
  customSyncBoard();return;
 }
 if(button.dataset.customSelect){selectCustomInspector(button.dataset.customSelect,customWork.getBoundingClientRect().width<960);return;}
 if(button.id==='custom-inspector-next'){customMoveSelected(button.dataset.nextStatus,'#custom-inspector-next');return;}
 if(button.id==='custom-inspector-status')return;
 if(button.id==='custom-inspector-edit'){
  const task=customState.board.tasks.find(t=>t.id===customState.selectedId);if(task)customEditor(task);return;
 }
 if(button.id==='custom-inspector-delete'){customDeleteTask(customState.selectedId);return;}
 if(button.id==='custom-inspector-back'){
  if(customState.selectedId)customFocus('[data-custom-select="'+customState.selectedId+'"]');return;
 }
 if(button.id==='custom-inspector-show-all'){customState.filter='all';customState.query='';customSyncBoard();customFocus('#custom-board-search');return;}
 if(button.id==='custom-inspector-create'){customEditor();return;}
 if(button.id==='custom-create'){customEditor();return;}
 if(button.id==='custom-refresh'){requestCustomMatch();return;}
 if(button.id==='custom-import'){el('custom-import-file').click();return;}
 if(button.id==='custom-export'){customExport();return;}
 if(button.id==='custom-copy-confirm'){confirmCustomCopy();return;}
 if(button.id==='custom-clear-board'){
  if(customHasState()&&confirm('Usunąć wszystkie własne zadania z tej karty? Mój plan, historia prób i pobrane kopie pozostaną bez zmian.')){
   customState.selectedId=null;customState.filter='all';customState.query='';if(customCommit({version:1,tasks:[]},'Wyczyszczono tablicę własnych zadań.','#custom-create'))rememberCustomCopy();
  }
  return;
 }
 const editId=button.dataset.customEdit,deleteId=button.dataset.customDelete;
 if(editId){const task=customState.board.tasks.find(t=>t.id===editId);if(task)customEditor(task);return;}
 if(deleteId)customDeleteTask(deleteId);
});
el('custom-tab').onclick=openCustom;
document.addEventListener('click',event=>{if(event.target.closest('[data-open-custom]'))openCustom();});
