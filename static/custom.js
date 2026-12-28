'use strict';

// A separate personal board, held only in RAM. The existing profile, plan and
// history are never serialized into this file or modified by board actions.
const customWork=el('custom-workspace'), customDialog=el('custom-dialog');
const customStatusLabels={available:'Dostępne',planned:'W planie',done:'Wykonane'};
const customSkillLabels={diagnosis:'Rozpoznawanie przyczyn',precision:'Dokładność i kontrola',planning:'Planowanie i priorytety',handover:'Przekazywanie informacji',systems:'Myślenie techniczne'};
const customCategoryLabels={strength:'Komplet poprawnych prób',develop:'Obszar do rozwinięcia',explore:'Zadanie do poznania'};
const customState={board:{version:1,tasks:[]},report:null,revision:0,matchSequence:0,matchController:null,importSequence:0,importController:null,loading:false,importing:false,editing:null,draftTopics:[],selectedId:null,filter:'all',matchError:false};
const customFilters={all:'Wszystkie zadania',available:'Dostępne',planned:'W planie',done:'Wykonane',eligible:'Zgodne z warunkami'};
const customEscape=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const customVisible=()=>!customWork.hidden;
const customUuidPattern=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const customKeys=['id','title','description','success','skill_id','secondary_skill_ids','sector','minutes','onsite','topics','status'];
const customMaxTasks=40, customFileLimit=512*1024;
function customHasState(){return customState.board.tasks.length>0;}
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
 customAbortMatch();customAbortImport();
 if(customDialog.open)customDialog.close();
}
function clearCustom(){
 customViewLeft();
 customState.board={version:1,tasks:[]};customState.report=null;customState.revision++;
 customState.editing=null;customState.draftTopics=[];customState.selectedId=null;customState.filter='all';customState.matchError=false;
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
function customCard(task){
 const e=customEscape,skills=customSkills();
 return `<article class="custom-task" data-custom-id="${e(task.id)}" data-status="${e(task.status)}">
 <div class="custom-row-main"><div class="custom-card-header"><h3><button type="button" class="custom-card-select" aria-pressed="false" aria-controls="custom-inspector" aria-label="Pokaż szczegóły zadania: ${e(task.title)}" data-custom-select="${e(task.id)}"><span>${e(task.title)}</span><span class="custom-select-arrow" aria-hidden="true">›</span></button></h3></div>
 <div class="custom-task-meta"><span class="custom-primary-skill">${e(skills[task.skill_id])}</span><span aria-hidden="true">·</span><span>${task.minutes} min</span></div></div>
 <div class="custom-match-slot" data-custom-match="${e(task.id)}"><p class="custom-loading-small">Sprawdzam wymagania z próbami…</p></div>
 <details class="custom-row-operations"><summary aria-label="Opcje zadania: ${e(task.title)}" title="Opcje zadania"><span aria-hidden="true">⋯</span></summary>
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
 <div class="custom-match-bar"><div id="custom-match-status" class="custom-match-status" role="status">${tasks.length?'Sprawdzam wymagania względem Twoich prób i preferencji…':'Nie ma zadań do sprawdzenia.'}</div><details id="custom-method" hidden><summary>Jak powstaje kolejność?</summary><p id="custom-method-note"></p></details><details class="custom-file-info"><summary>Nieszyfrowana kopia JSON</summary><p>Tablica działa w pamięci tej karty. Nieszyfrowany plik JSON jest oddzielny od planu i historii; nie zawiera profilu ani wyników prób. Pobierz go przed zamknięciem karty.</p></details></div><p id="custom-operation-status" class="custom-operation-status" role="status"></p>
 <div class="custom-workbench">
 <section class="custom-board-area" aria-labelledby="custom-board-title">
 <div class="custom-board-toolbar"><div><h2 id="custom-board-title">Lista robocza</h2><p id="custom-filter-count" role="status"></p></div><label class="custom-filter-label">Filtr<select id="custom-board-filter" aria-label="Filtr zadań">${Object.entries(customFilters).map(([v,n])=>`<option value="${v}">${n}</option>`).join('')}</select></label></div>
 <div class="custom-board" aria-label="Tablica według stanu">${Object.entries(customStatusLabels).map(([status,label])=>`<section class="custom-column custom-column-${status}" aria-labelledby="custom-column-${status}"><div class="custom-column-head"><h2 id="custom-column-${status}">${label}</h2><span class="custom-column-count">${count(status)}</span></div><div class="custom-column-body">${tasks.filter(t=>t.status===status).map(customCard).join('')}<div class="custom-empty-column" data-custom-empty="${status}" ${count(status)?'hidden':''}></div></div></section>`).join('')}</div>
 </section><aside id="custom-inspector" class="custom-inspector" aria-labelledby="custom-inspector-title"></aside></div>
 <div class="custom-board-caution">Dopasowanie oznacza zgodność z wybranymi warunkami i wyniki konkretnych prób, nie ocenę Twojej osobowości. Stan zadania zmieniasz wyłącznie samodzielnie.</div>`;
}
function customRender(){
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
function customSyncBoard(){
 const filter=el('custom-board-filter');if(!filter)return;
 const matches=customState.report?.matches;
 if(customState.filter==='eligible'&&!matches)customState.filter='all';
 filter.querySelector('[value=eligible]').disabled=!matches;filter.value=customState.filter;
 let count=0;
 for(const status of Object.keys(customStatusLabels)){
  const cards=[...customWork.querySelectorAll('.custom-column-'+status+' .custom-task')];
  for(const card of cards){
   const visible=customState.filter==='all'||customState.filter===status||
    customState.filter==='eligible'&&matches?.some(m=>m.id===card.dataset.customId&&m.eligible);
   card.hidden=!visible;if(visible)count++;
  }
  const empty=customWork.querySelector('[data-custom-empty='+status+']');
  empty.hidden=cards.some(card=>!card.hidden);
  empty.textContent=cards.length?'Brak zadań w tym widoku.':status==='available'?'Nie ma dostępnych zadań.':status==='planned'?'Nie ma zadań w planie.':'Nie ma wykonanych zadań.';
  empty.parentElement.append(empty);
 }
 el('custom-filter-count').textContent=`Widoczne: ${count} z ${customState.board.tasks.length}`;
 customSyncSelection();
}
function customRenderInspector(){
 const panel=el('custom-inspector');if(!panel)return;
 const task=customState.board.tasks.find(t=>t.id===customState.selectedId);
 if(!task){
  delete panel.dataset.inspectorId;
  panel.innerHTML=`<div class="custom-inspector-empty"><h2 id="custom-inspector-title" tabindex="-1">${customHasState()?'W tym widoku nie ma zadań':'Brak wybranego zadania'}</h2><p>${customHasState()?'Zmień filtr, aby zobaczyć pozostałe zadania.':'Dodaj zadanie z opisem i jasnym kryterium ukończenia. Tutaj sprawdzisz jego wymagania i powiązane wyniki prób.'}</p>${customHasState()?'<button type="button" class="secondary" id="custom-inspector-show-all">Pokaż wszystkie</button>':'<button type="button" class="secondary" id="custom-inspector-create">Utwórz pierwsze zadanie</button>'}</div>`;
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
 if(card?.hidden)customState.filter='all';
 customState.selectedId=id;customSyncBoard();
 if(focusPanel)customFocus('#custom-inspector-title');
 return true;
}
function customMoveSelected(status,focusSelector){
 if(!Object.hasOwn(customStatusLabels,status))return;
 const board=structuredClone(customState.board),task=board.tasks.find(t=>t.id===customState.selectedId);
 if(!task||task.status===status)return;
 task.status=status;
 if(customState.filter!=='all'&&customState.filter!==status)customState.filter='all';
 customCommit(board,'Zmieniono stan zadania.',focusSelector);
}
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
 const controller=new AbortController();customState.matchController=controller;customState.loading=true;refresh.disabled=true;
 const current=()=>customVisible()&&sequence===customState.matchSequence&&revision===customState.revision&&!controller.signal.aborted;
 const board=structuredClone(customState.board);
 const profileData=isDemo?emptyProfile():structuredClone(profile);
 const answers=isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers);
 const note=el('custom-match-status');note.textContent='Sprawdzam wymagania względem Twoich prób i preferencji…';el('custom-method').hidden=true;
 try{
  const response=await fetch('/api/custom/match',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:profileData,answers,board}),signal:controller.signal});
  if(!response.ok)throw new Error('Dopasowanie niedostępne.');
  const report=await response.json();
  if(!current())return;
  if(!customValidReport(report,board))throw new Error('Nieprawidłowy wynik.');
  customRenderMatch(report);
 }catch(error){
  if(!current())return;
  note.textContent='Nie udało się sprawdzić dopasowania. Zadania nie zostały zmienione. Użyj „Odśwież dopasowanie”.';
  for(const slot of customWork.querySelectorAll('.custom-match-slot,.custom-match-detail'))slot.textContent='Wynik prób chwilowo niedostępny.';
  customState.matchError=true;customSyncBoard();
 }finally{
  if(current()){customState.loading=false;refresh.disabled=false;}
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
function customEditor(task=null){
 if(!task&&customState.board.tasks.length>=customMaxTasks){customAnnounce('Tablica mieści 40 zadań. Usuń zadanie, aby dodać następne.');return;}
 const e=customEscape,skills=customSkills();
 const draft=task?structuredClone(task):{id:customUuid(),title:'',description:'',success:'',skill_id:Object.keys(skills)[0],secondary_skill_ids:[],sector:'all',minutes:30,onsite:false,topics:[],status:'available'};
 customState.editing=draft;customState.draftTopics=[...draft.topics];
 customDialog.innerHTML=`<form id="custom-form"><div class="custom-dialog-head"><div><div class="eyebrow">Własne zadanie</div><h2 id="custom-dialog-title">${task?'Edytuj zadanie':'Nowe zadanie'}</h2></div><button type="button" class="secondary" id="custom-close" aria-label="Zamknij edytor">×</button></div>
 <div class="custom-form-fields"><label for="custom-title">Tytuł</label><input id="custom-title" type="text" required maxlength="80" value="${e(draft.title)}" placeholder="np. Opracuj instrukcję kontroli jakości">
 <label for="custom-description">Co mam zrobić?</label><textarea id="custom-description" required maxlength="300" rows="3" placeholder="Opisz własne zadanie.">${e(draft.description)}</textarea>
 <label for="custom-success">Kryterium wykonania</label><textarea id="custom-success" required maxlength="200" rows="2" placeholder="Po czym poznasz, że zadanie zostało wykonane?">${e(draft.success)}</textarea><small>Przejścia wiersza lub tabulatory zapiszemy jako spacje.</small>
 ${customSelect('custom-skill',skills,draft.skill_id,'Główna umiejętność','required')}
 <div class="custom-form-pair">${customSelect('custom-secondary-1',{'':'Brak',...skills},draft.secondary_skill_ids[0]??'','Dodatkowa umiejętność 1')}${customSelect('custom-secondary-2',{'':'Brak',...skills},draft.secondary_skill_ids[1]??'','Dodatkowa umiejętność 2')}</div>
 <div class="custom-form-pair"><div>${customSelect('custom-sector',{...catalog.sectors,all:'Ogólne (każdy obszar)'},draft.sector,'Obszar pracy')}</div><div><label for="custom-minutes">Czas (minuty)</label><input type="number" id="custom-minutes" min="1" max="480" step="1" required value="${draft.minutes}"></div></div>
 <label class="check"><input type="checkbox" id="custom-onsite" ${draft.onsite?'checked':''}>Zadanie wymaga pracy na miejscu</label>
 <fieldset><legend>Zainteresowania, których dotyczy zadanie (opcjonalnie)</legend><div class="chips">${Object.entries(catalog.topics).map(([id,name])=>`<button type="button" data-custom-topic="${e(id)}" aria-pressed="${draft.topics.includes(id)}">${e(name)}</button>`).join('')}</div></fieldset>
 ${customSelect('custom-task-status',customStatusLabels,draft.status,'Stan zadania')}</div>
 <p id="custom-form-error" role="status"></p><div class="custom-dialog-actions"><button type="submit" class="primary" id="custom-save">Zapisz zadanie</button><button type="button" class="secondary" id="custom-cancel">Anuluj</button></div></form>`;
 // Arrange the optional paired fields in their own small columns.
 const pair=customDialog.querySelector('.custom-form-pair');
 const [la,sa,lb,sb]=Array.from(pair.children);
 const a=document.createElement('div'),b=document.createElement('div');a.append(la,sa);b.append(lb,sb);pair.replaceChildren(a,b);
 customDialog.showModal();syncCustomSkills();el('custom-title').focus();
}
function syncCustomSkills(){
 const primary=el('custom-skill'),a=el('custom-secondary-1'),b=el('custom-secondary-2');
 if(!primary||!a||!b)return;
 if(a.value===primary.value)a.value='';
 if(b.value===primary.value||b.value&&b.value===a.value)b.value='';
 for(const [x,y] of [[a,b],[b,a]])for(const op of x.options)op.disabled=op.value!==''&&(op.value===primary.value||op.value===y.value);
}
customDialog.addEventListener('change',event=>{
 if(['custom-skill','custom-secondary-1','custom-secondary-2'].includes(event.target.id))syncCustomSkills();
});
customDialog.addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button)return;
 if(button.id==='custom-close'||button.id==='custom-cancel'){customDialog.close();return;}
 const t=button.dataset.customTopic;
 if(t&&Object.hasOwn(catalog.topics,t)){
  customState.draftTopics=customState.draftTopics.includes(t)?customState.draftTopics.filter(v=>v!==t):[...customState.draftTopics,t];
  button.setAttribute('aria-pressed',String(customState.draftTopics.includes(t)));
 }
});
customDialog.addEventListener('close',()=>{customState.editing=null;customState.draftTopics=[];});
customDialog.addEventListener('submit',event=>{
 if(event.target.id!=='custom-form')return;event.preventDefault();
 const existing=customState.editing;if(!existing)return;
 const item={id:existing.id,title:customNormalize(el('custom-title').value),description:customNormalize(el('custom-description').value),success:customNormalize(el('custom-success').value),skill_id:el('custom-skill').value,secondary_skill_ids:[el('custom-secondary-1').value,el('custom-secondary-2').value].filter(Boolean),sector:el('custom-sector').value,minutes:Number(el('custom-minutes').value),onsite:el('custom-onsite').checked,topics:[...customState.draftTopics],status:el('custom-task-status').value};
 const board=structuredClone(customState.board);const index=board.tasks.findIndex(t=>t.id===item.id);
 if(index>=0)board.tasks[index]=item;else board.tasks.push(item);
 if(!customValidBoard(board)){el('custom-form-error').textContent='Sprawdź wymagane pola, unikalne umiejętności dodatkowe i limit czasu. Tekst nie może zawierać pustych wartości ani znaków sterujących.';return;}
 customState.selectedId=item.id;
 if(customState.filter!=='all'&&customState.filter!==item.status)customState.filter='all';
 customDialog.close();customCommit(board,index>=0?'Zapisano zmiany zadania.':'Dodano własne zadanie.',`[data-custom-select="${item.id}"]`);
});
function customExport(){
 const blob=new Blob([JSON.stringify(customState.board,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;link.download='aivadir-wlasne-zadania.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
 customAnnounce('Pobrano nieszyfrowaną kopię własnych zadań. Nie zawiera profilu ani historii prób.');
}
async function customImport(file){
 customAbortImport();
 const seq=customState.importSequence,revision=customState.revision;
 const controller=new AbortController();customState.importController=controller;customState.importing=true;
 const current=()=>customVisible()&&seq===customState.importSequence&&revision===customState.revision&&!controller.signal.aborted;
 el('custom-import').disabled=true;customAnnounce('Sprawdzam plik z własnymi zadaniami…');
 try{
  if(file.size>customFileLimit)throw new Error('Plik przekracza 512 KiB.');
  let value;try{value=JSON.parse(await file.text());}catch{throw new Error('Nieprawidłowy plik JSON.');}
  if(!current())return;
  // Do not send an arbitrary imported file (including the old profile or
  // history archive) to this unrelated endpoint. Validate and project only
  // the exact private board schema before the independent server validation.
  if(!customValidBoard(value))throw new Error('To nie jest prawidłowy plik tablicy własnych zadań.');
  const projected={version:1,tasks:value.tasks.map(task=>Object.fromEntries(customKeys.map(key=>[key,task[key]])))};
  const response=await fetch('/api/custom/restore',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(projected),signal:controller.signal});
  if(!response.ok)throw new Error('Plik ma nieprawidłowy format tablicy własnych zadań.');
  const board=await response.json();
  if(!current())return;
  if(!customValidBoard(board))throw new Error('Serwer nie zwrócił prawidłowej tablicy.');
  if(customHasState()&&!confirm('Zastąpić bieżącą tablicę własnych zadań sprawdzoną kopią? Mój plan i historia prób pozostaną bez zmian.')){customAnnounce('Anulowano import. Tablica pozostaje bez zmian.');return;}
  if(current()){customState.selectedId=null;customState.filter='all';customCommit(board,'Wczytano tablicę własnych zadań.');}
 }catch(error){
  if(current())customAnnounce(error instanceof Error?error.message+' Bieżąca tablica pozostaje bez zmian.':'Nie udało się wczytać tablicy. Bieżąca tablica pozostaje bez zmian.');
 }finally{if(current()){customState.importing=false;el('custom-import').disabled=false;}}
}
el('custom-import-file').addEventListener('change',event=>{
 const file=event.target.files?.[0];event.target.value='';
 if(file&&customVisible())customImport(file);
});
customWork.addEventListener('change',event=>{
 const target=event.target,id=target.dataset.customStatus;
 if(target.id==='custom-board-filter'&&Object.hasOwn(customFilters,target.value)){
  customState.filter=target.value;customSyncBoard();return;
 }
 if(target.id==='custom-inspector-status'){customMoveSelected(target.value,'#custom-inspector-status');return;}
 if(!id||!Object.hasOwn(customStatusLabels,target.value))return;
 const board=structuredClone(customState.board),task=board.tasks.find(t=>t.id===id);
 if(!task||task.status===target.value)return;
 customState.selectedId=id;
 if(customState.filter!=='all'&&customState.filter!==target.value)customState.filter='all';
 task.status=target.value;customCommit(board,'Zmieniono stan zadania.',`[data-custom-select="${id}"]`);
});
customWork.addEventListener('click',event=>{
 const button=event.target.closest('button');if(!button||button.disabled)return;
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
 if(button.id==='custom-inspector-show-all'){customState.filter='all';customSyncBoard();customFocus('#custom-board-filter');return;}
 if(button.id==='custom-inspector-create'){customEditor();return;}
 if(button.id==='custom-create'){customEditor();return;}
 if(button.id==='custom-refresh'){requestCustomMatch();return;}
 if(button.id==='custom-import'){el('custom-import-file').click();return;}
 if(button.id==='custom-export'){customExport();return;}
 if(button.id==='custom-clear-board'){
  if(customHasState()&&confirm('Usunąć wszystkie własne zadania z tej karty? Mój plan, historia prób i pobrane kopie pozostaną bez zmian.')){
   customState.selectedId=null;customState.filter='all';customCommit({version:1,tasks:[]},'Wyczyszczono tablicę własnych zadań.','#custom-create');
  }
  return;
 }
 const editId=button.dataset.customEdit,deleteId=button.dataset.customDelete;
 if(editId){const task=customState.board.tasks.find(t=>t.id===editId);if(task)customEditor(task);return;}
 if(deleteId)customDeleteTask(deleteId);
});
el('custom-tab').onclick=openCustom;
document.addEventListener('click',event=>{if(event.target.closest('[data-open-custom]'))openCustom();});
