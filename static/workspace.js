'use strict';

// This local studio connects actual practice evidence to the already-existing
// Python recommendations. Viewing it never changes the profile, plan or journal.
const workspaceState = {sequence:0,root:null,development:null,plan:null,evidence:null,observer:null,report:null,evidenceRows:null,selected:null,manual:false,developmentError:false,evidenceError:false,taskChoice:null,path:null,pathController:null,pathError:false,pathTask:null,stageNumber:1,allStagesOpen:false};
function workspaceDate(value){
 return new Intl.DateTimeFormat('pl-PL',{dateStyle:'medium',timeStyle:'short'}).format(new Date(value));
}
function studioAnswers(){
 return isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers);
}
function studioProfile(){return isDemo?emptyProfile():structuredClone(profile);}
function studioSkillRows(answers=studioAnswers()){
 return Object.entries(questionBank.capabilities).map(([id,cap])=>{
  const items=skillSamples(id);
  return {id,label:cap.label,total:items.length,attempted:items.filter(([sid])=>Number.isInteger(answers.samples[sid])).length};
 });
}
function studioMarks(row){
 const assessed=Number.isInteger(row.correct);
 return Array.from({length:row.total},(_,i)=>{
  const kind=assessed?(i<row.correct?'right':i<row.attempted?'review':'waiting'):i<row.attempted?'answered':'waiting';
  return '<i class="'+kind+'" aria-hidden="true">'+({right:'✓',review:'×',answered:'•',waiting:''}[kind])+'</i>';
 }).join('');
}
function studioLegend(){
 return '<span class="studio-legend-item"><i class="right" aria-hidden="true">✓</i> Trafna</span><span class="studio-legend-item"><i class="review" aria-hidden="true">×</i> Do powtórki</span><span class="studio-legend-item"><i class="waiting" aria-hidden="true"></i> Brak próby</span><span id="studio-ungraded-legend" class="studio-legend-item"><i class="answered" aria-hidden="true">•</i> Nieprzeliczona</span>';
}
function studioMap(rows,active){
 const total=rows.reduce((n,r)=>n+r.total,0),attempted=rows.reduce((n,r)=>n+r.attempted,0);
 return `<section class="studio-map-pane" aria-labelledby="atlas-title">
  <div class="studio-map-header"><h2 id="atlas-title" tabindex="-1" data-focus>Wybierz umiejętność do sprawdzenia</h2><span class="studio-count" aria-label="${attempted} z ${total} wykonanych prób"><b>${attempted}</b><small>/${total}</small> <span>wykonano</span></span></div>
  <div class="studio-map" id="studio-map">
   ${rows.map((row,i)=>`<div class="studio-node" data-studio-node="${esc(row.id)}">
     <button class="studio-node-select" data-studio-skill="${esc(row.id)}" data-answered="${row.attempted}" data-total="${row.total}" aria-pressed="false" aria-controls="studio-detail">
      <span class="b-area-art" aria-hidden="true">${editorialTint(capabilityArt(row.id))}</span><span class="studio-node-label"><b>${esc(row.label)}</b></span>
      <span class="studio-node-count"><span class="studio-marks">${studioMarks(row)}</span><small>${row.attempted}/${row.total} wykonano</small></span>
     </button>
     <button class="atlas-row studio-open-practice" data-track="${esc(row.id)}" data-answered="${row.attempted}" data-total="${row.total}" title="Otwórz próbę: ${esc(row.label)}" aria-label="Otwórz próbę: ${esc(row.label)}">${jumpArrow}</button>
    </div>`).join('')}
  </div>
  <div class="studio-map-footer"><div class="studio-legend" aria-label="Legenda znaczników">${studioLegend()}</div><span id="studio-evidence-status" role="status">Przeliczam wyniki…</span></div>
  <div id="studio-evidence" class="studio-evidence" aria-live="polite"><p>Wybierz obszar.</p></div>
  ${active?`<button class="workspace-link studio-quick" data-quick="limits" aria-label="Otwórz próbę: kontrola wymiaru">Szybka próba: kontrola wymiaru ${jumpArrow}</button>`:`<button class="workspace-link studio-quick" data-assessment="begin">Pełna ścieżka prób ${jumpArrow}</button>`}
 </section>`;
}
function studioInspector(){
 return `<section id="studio-detail" class="studio-inspector" aria-labelledby="studio-detail-title">
  <div id="workspace-recommendation" class="workspace-live studio-recommendation" aria-live="polite"><h2 id="studio-detail-title">Zadanie</h2><p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p></div>
 </section>`;
}

function workspaceMarkup(){
 const entries=Object.entries(plan),completed=entries.filter(([,entry])=>entry.done).length;
 const own=customState.board.tasks;
 const count=status=>own.filter(task=>task.status===status).length;
 const personal=own.find(task=>task.status==='planned')||own.find(task=>task.status==='available');
 const latest=historyAttempts.slice().reverse().sort((a,b)=>b.saved_at.localeCompare(a.saved_at))[0];
 const attempted=latest?latest.skills.reduce((n,skill)=>n+skill.attempted,0):0;
 const total=latest?latest.skills.reduce((n,skill)=>n+skill.total,0):0;
 const correct=latest?latest.skills.reduce((n,skill)=>n+skill.correct,0):0;
 const active=Object.keys(assessmentAnswers.behavior).length||Object.keys(assessmentAnswers.samples).length;
 const rows=studioSkillRows();
 return `<section class="studio taskfocus" id="workspace-dashboard" aria-labelledby="heading">
  <section class="clarity-flow ${active?'clarity-active':''}" aria-label="Jak zacząć">
   <p class="clarity-intro">Aivadir proponuje zadania i kierunki rozwoju na podstawie Twoich odpowiedzi w krótkich ćwiczeniach.</p>
   <div class="clarity-steps">
    <article class="clarity-step">
     <div class="clarity-art" aria-hidden="true">${editorialTint(capabilityArt('precision'))}</div>
     <div><h2><span>1.</span> Sprawdź się</h2><p>Próby z pięciu obszarów umiejętności.</p>
      ${active?`<button class="primary" data-assessment="begin">Kontynuuj próby <span aria-hidden="true">→</span></button>`:`<button class="primary" data-quick="limits" aria-label="Otwórz próbę: kontrola wymiaru">Spróbuj pierwszego zadania <span aria-hidden="true">→</span></button>`}</div>
    </article>
    <article class="clarity-step">
     <div class="clarity-art clarity-result-art" aria-hidden="true"><svg viewBox="0 0 120 84" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M22 13h68v59H22z" fill="#faf6ee" stroke="#64736c" stroke-width="1.7"/><path d="M29 22h52M29 59h52M38 31h9v20h-9zM54 39h9v12h-9zM70 27h9v24h-9z" stroke="#586b70" fill="#d5e0dc" stroke-width="1.5"/><path d="m87 49 9 9 15-21" stroke="#a14d37" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/><path d="M26 76h72" stroke="#a99c87" stroke-dasharray="3 4"/></svg></div>
     <div><h2><span>2.</span> Poznaj swój wynik</h2><p>Co wychodzi dobrze, a co wymaga ćwiczeń.</p>
      <button class="secondary" data-assessment="${active?'report':'example'}">${active?'Mój wynik':'Przykładowy wynik'}</button></div>
    </article>
    <article class="clarity-step">
     <div class="clarity-art" aria-hidden="true">${editorialTint(capabilityArt('planning'))}</div>
     <div><h2><span>3.</span> Wybierz następne zadanie</h2><p>Dobierz ćwiczenie i dodaj je do planu.</p>
      <button class="secondary" data-open-development>Kierunki rozwoju <span aria-hidden="true">→</span></button></div>
    </article>
   </div>
  </section>
  <div class="studio-toolbar clarity-toolbar"><div><strong>Twoja pracownia</strong></div><div class="studio-tools"><button data-open-lab>Ćwiczenia w laboratorium ${jumpArrow}</button></div></div>
  <div class="studio-main">${studioMap(rows,active)}${studioInspector()}
  <aside class="studio-register" aria-label="Bieżąca praca">
   <section class="studio-register-cell studio-register-plan">
    <div class="studio-register-head"><h3>Następne w planie</h3></div>
    <div id="workspace-plan" class="workspace-live" aria-live="polite" data-total="${entries.length}" data-completed="${completed}">
    ${entries.length?'<p class="workspace-wait" role="status">Sprawdzam terminy…</p>':`<div class="workspace-empty-copy"><strong>Plan jest pusty</strong></div><button class="workspace-link" data-workspace-development="">Inne kierunki ${jumpArrow}</button>`}
    </div>
   </section>
   <section id="workspace-own" class="studio-register-cell studio-register-own" data-available="${count('available')}" data-planned="${count('planned')}" data-done="${count('done')}">
    <div class="studio-register-head"><h3>Własne zadania</h3></div>
    ${own.length?`<div class="studio-own-count"><span><b>${count('available')}</b> dostępne</span><span><b>${count('planned')}</b> w planie</span><span><b>${count('done')}</b> wykonane</span></div>${personal?`<p class="studio-own-next"><strong>${personal.status==='planned'?'W planie:':'Do wyboru:'}</strong> ${esc(personal.title)}</p>`:''}`:''}
    <button class="workspace-link" data-workspace-custom="${esc(personal?.id||'')}">${own.length?'Przejdź do tablicy':'Utwórz pierwsze zadanie'} ${jumpArrow}</button>
   </section>
   <section id="workspace-history" class="studio-register-cell studio-register-history" data-count="${historyAttempts.length}" ${latest?`data-saved-at="${esc(latest.saved_at)}" data-attempted="${attempted}" data-correct="${correct}" data-total="${total}"`:''}>
    <div class="studio-register-head"><h3>Ostatni zapis prób</h3></div>
    ${latest?`<p class="studio-history-result"><strong>${correct}/${attempted}</strong> trafnych</p><p>${attempted}/${total} wykonano · <time datetime="${esc(latest.saved_at)}">${esc(workspaceDate(latest.saved_at))}</time></p>`:'<p>Brak zapisanej próby.</p>'}
    <button class="workspace-link" data-workspace-history>Otwórz historię ${jumpArrow}</button>
   </section>
   </aside></div>
  <div class="studio-bottom">Próby pokazują odpowiedzi, nie cechy osobowości. Brak danych nie jest negatywnym wynikiem.</div>
 </section>`;
}
function workspaceCancel(){
 workspaceState.sequence++;
 workspaceState.development?.abort();workspaceState.plan?.abort();workspaceState.evidence?.abort();studioResetPath();
 workspaceState.development=workspaceState.plan=workspaceState.evidence=null;
 workspaceState.observer?.disconnect();workspaceState.observer=null;workspaceState.root=null;
 workspaceState.report=workspaceState.evidenceRows=null;
 workspaceState.selected=null;workspaceState.taskChoice=null;workspaceState.manual=false;workspaceState.developmentError=workspaceState.evidenceError=false;
}
function workspaceCurrent(root,ticket,controller){
 return root===workspaceState.root&&root.isConnected&&!assessment.hidden&&ticket===workspaceState.sequence&&!controller.signal.aborted;
}
function workspaceMount(){
 workspaceCancel();
 const root=el('workspace-dashboard');if(!root)return;
 workspaceState.root=root;
 workspaceState.observer=new MutationObserver(()=>{
  if(workspaceState.root===root&&(assessment.hidden||!root.isConnected))workspaceCancel();
 });
 workspaceState.observer.observe(assessment,{attributes:true,attributeFilter:['hidden'],childList:true});
 studioDefault();studioRenderSelection();workspaceEvidence();workspaceDevelopment();workspacePlan();
}
function studioDefault(){
 if(workspaceState.manual)return;
 const items=workspaceState.report?.suggestions??[];
 const observed=item=>item.category!=='explore';
 const fresh=item=>!Object.hasOwn(plan,item.id);
 const chosen=items.find(item=>observed(item)&&fresh(item))||items.find(observed)||items.find(fresh)||items[0];
 const rows=studioSkillRows();
 workspaceState.selected=chosen?.skill_id||rows.find(row=>row.attempted)?.id||rows[0]?.id;workspaceState.taskChoice=chosen?.id??null;
}
function studioEvidenceRow(id){
 return workspaceState.evidenceRows?.find(row=>row.id===id)||studioSkillRows().find(row=>row.id===id);
}
function studioValidEvidence(data,answers){
 const local=studioSkillRows(answers),ids=new Set();
 if(!data||data.bank_version!==questionBank.bank_version||data.method_version!==questionBank.method_version||data.total_samples!==local.reduce((n,row)=>n+row.total,0)||data.attempted!==local.reduce((n,row)=>n+row.attempted,0)||!Array.isArray(data.skills)||data.skills.length!==local.length)return false;
 return data.skills.every(row=>{
  const expected=local.find(item=>item.id===row?.id);
  if(!expected||ids.has(row.id)||row.total!==expected.total||row.attempted!==expected.attempted||row.label!==expected.label||!Number.isInteger(row.correct)||row.correct<0||row.correct>row.attempted||!['supported','partial','review','missing'].includes(row.support)||typeof row.support_label!=='string')return false;
  const support=row.total>=2&&row.correct===row.total?'supported':row.correct?'partial':row.attempted?'review':'missing';
  if(row.support!==support)return false;
  ids.add(row.id);return true;
 });
}
function studioUpdateMap(){
 const graded=Boolean(workspaceState.evidenceRows);
 for(const button of assessment.querySelectorAll('[data-studio-skill]')){
  const row=studioEvidenceRow(button.dataset.studioSkill);
  if(!row)continue;
  if(graded){button.dataset.correct=String(row.correct);button.dataset.support=row.support;}
  else{delete button.dataset.correct;delete button.dataset.support;}
  button.querySelector('.studio-marks').innerHTML=studioMarks(row);
  const label=button.querySelector('.studio-node-count small');
  label.textContent=graded&&row.attempted?`${row.correct}/${row.attempted} trafne · ${row.attempted}/${row.total}`:`${row.attempted}/${row.total} wykonano`;
 }
 const status=el('studio-evidence-status');
 if(status)status.innerHTML=graded?'Wyniki przeliczone z odpowiedzi.':workspaceState.evidenceError?'Trafność chwilowo niedostępna. <button id="studio-retry-evidence" class="workspace-link">Ponów</button>':'Przeliczam wyniki…';
 const ungraded=el('studio-ungraded-legend');
 if(ungraded)ungraded.hidden=graded;
}
async function workspaceEvidence(){
 const root=workspaceState.root;if(!root||assessment.hidden)return;
 workspaceState.evidence?.abort();
 const controller=new AbortController();workspaceState.evidence=controller;
 const ticket=workspaceState.sequence,isCurrent=()=>workspaceCurrent(root,ticket,controller);
 const sentProfile=studioProfile(),answers=studioAnswers();
 workspaceState.evidenceRows=null;workspaceState.evidenceError=false;studioUpdateMap();studioRenderSelection();
 try{
  const response=await fetch('/api/assessment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:sentProfile,answers}),signal:controller.signal});
  if(!response.ok)throw Error('Brak wyniku');
  const data=await response.json();
  if(!isCurrent())return;
  if(!studioValidEvidence(data,answers))throw Error('Niezgodne dane');
  workspaceState.evidenceRows=data.skills;studioUpdateMap();studioRenderSelection();
 }catch(error){
  if(!isCurrent())return;
  workspaceState.evidenceError=true;studioUpdateMap();studioRenderSelection();
 }
}
function studioSuggestion(id){
 const items=workspaceState.report?.suggestions.filter(item=>item.skill_id===id)||[];
 const explicit=items.find(item=>item.id===workspaceState.taskChoice);
 const observed=item=>item.category!=='explore';
 const fresh=item=>!Object.hasOwn(plan,item.id);
 return explicit||items.find(item=>observed(item)&&fresh(item))||items.find(observed)||items.find(fresh)||items[0]||null;
}
function studioResetPath(){
 workspaceState.pathController?.abort();workspaceState.pathController=null;
 workspaceState.path=workspaceState.pathTask=null;workspaceState.pathError=false;workspaceState.stageNumber=1;workspaceState.allStagesOpen=false;
}
function studioStagePanel(current){
 const panel=el('studio-stage-panel');
 if(!panel||!current||el('studio-path')?.dataset.focusId!==current.focus_id)return;
 const step=current.path.find(item=>item.number===workspaceState.stageNumber)||current.path[0];
 workspaceState.stageNumber=step.number;
 panel.dataset.number=String(step.number);panel.dataset.taskId=step.task_id;panel.setAttribute('aria-labelledby','studio-stage-'+step.number);
 panel.innerHTML=`<div class="studio-stage-instruction"><h4>Co zrobić?</h4><p class="studio-path-action">${esc(step.action)}</p></div><div class="studio-stage-criterion"><h4>Kryterium wykonania</h4><p class="studio-path-success">${esc(step.success)}</p></div>`;
 for(const tab of el('studio-path').querySelectorAll('[data-studio-stage]')){
  const selected=Number(tab.dataset.studioStage)===step.number;
  tab.setAttribute('aria-selected',String(selected));tab.tabIndex=selected?0:-1;
  tab.closest('.studio-path-step')?.classList.toggle('selected',selected);
 }
 const prev=el('studio-stage-prev'),next=el('studio-stage-next'),position=el('studio-stage-position');
 if(prev)prev.disabled=step.number===1;
 if(next)next.disabled=step.number===current.path.length;
 if(position)position.textContent=`Krok ${step.number} z ${current.path.length}`;
}
function studioSwitchStage(number,focusTab=false){
 const current=workspaceState.path,view=el('studio-path');
 if(!current||!view||view.dataset.focusId!==current.focus_id||!Number.isInteger(number)||!current.path.some(step=>step.number===number))return;
 const active=document.activeElement;
 workspaceState.stageNumber=number;studioStagePanel(current);
 if(focusTab||active?.disabled)el('studio-stage-'+number)?.focus({preventScroll:true});
}
function studioGuidedMarkup(current){
 return `<div class="studio-path-head"><h3 id="studio-path-title">Plan pracy</h3></div>
 <ol class="studio-path-steps studio-stage-rail" role="tablist" aria-label="Kroki zadania">${current.path.map(step=>`<li class="studio-path-step" role="presentation" data-number="${step.number}" data-task-id="${esc(step.task_id)}"><button id="studio-stage-${step.number}" class="studio-stage-tab" type="button" role="tab" data-studio-stage="${step.number}" aria-selected="false" aria-controls="studio-stage-panel" tabindex="-1"><span class="studio-stage-art">${editorialStageArt(workspaceState.selected,step.number)}</span><span class="studio-stage-label"><span class="studio-stage-index">${step.number}</span><b>${esc(step.title)}</b></span></button></li>`).join('')}</ol>
 <section id="studio-stage-panel" class="studio-stage-panel" role="tabpanel" tabindex="0"></section>
 <div class="studio-stage-nav"><button id="studio-stage-prev" class="secondary" type="button" data-studio-stage-nav="prev"><span aria-hidden="true">←</span> Wstecz</button><span id="studio-stage-position" role="status"></span><button id="studio-stage-next" class="secondary" type="button" data-studio-stage-nav="next">Dalej <span aria-hidden="true">→</span></button></div>
 <details id="studio-all-stages" class="studio-all-stages" ${workspaceState.allStagesOpen?'open':''}><summary>Cała instrukcja</summary><ol>${current.path.map(step=>`<li class="studio-full-step" data-number="${step.number}" data-task-id="${esc(step.task_id)}"><h4>${step.number}. ${esc(step.title)}</h4><p class="studio-full-action">${esc(step.action)}</p><div class="studio-full-criterion"><b>Kryterium:</b> <p class="studio-full-success">${esc(step.success)}</p></div></li>`).join('')}</ol></details>
 <p class="studio-stage-note">Nawigacja nie zapisuje wykonania.</p>`;
}

function studioRenderPath(suggestion){
 const path=el('studio-path');
 if(!path)return;
 delete path.dataset.focusId;delete path.dataset.taskId;
 if(el('studio-actions'))el('studio-actions').replaceChildren();
 const preview=el('studio-action-preview');if(preview)preview.hidden=false;
 if(!suggestion){
  path.innerHTML='<h3 id="studio-path-title">Plan pracy</h3><p class="workspace-wait">Wybierz dostępny kierunek, aby zobaczyć jego kroki.</p>';
  return;
 }
 const current=workspaceState.pathTask===suggestion.id?workspaceState.path:null;
 if(!current){
  path.innerHTML=`<h3 id="studio-path-title">Plan pracy</h3><p class="workspace-wait" role="status">${workspaceState.pathError&&workspaceState.pathTask===suggestion.id?'Nie udało się pobrać kroków. Wybór zadania pozostaje bez zmian.':'Wczytuję kroki dla wybranego zadania…'}</p>${workspaceState.pathError&&workspaceState.pathTask===suggestion.id?'<button id="studio-retry-path" class="secondary">Spróbuj ponownie</button>':''}`;
  return;
 }
 path.dataset.focusId=current.focus_id;path.dataset.taskId=current.focus_id;if(preview)preview.hidden=true;
 path.innerHTML=studioGuidedMarkup(current);
 studioStagePanel(current);
 const entry=plan[suggestion.id];
 const actions=el('studio-actions');
 actions.innerHTML=`<button class="primary" ${entry?`data-studio-plan="${esc(suggestion.id)}"`:`data-studio-add="${esc(suggestion.id)}"`}>${entry?'Otwórz zadanie w planie':'Dodaj zadanie do planu'} <span aria-hidden="true">→</span></button>`;
}
function studioEnsurePath(suggestion,force=false){
 if(!suggestion){studioResetPath();studioRenderPath(null);return;}
 const report=workspaceState.report;
 if(!force&&workspaceState.pathTask===suggestion.id&&(workspaceState.path||workspaceState.pathController||workspaceState.pathError)){
  studioRenderPath(suggestion);return;
 }
 studioResetPath();workspaceState.pathTask=suggestion.id;
 if(report.focus_id===suggestion.id){
  workspaceState.path=report;studioRenderPath(suggestion);return;
 }
 studioRenderPath(suggestion);workspaceLoadPath(suggestion.id);
}
async function workspaceLoadPath(id){
 const root=workspaceState.root;
 if(!root||assessment.hidden)return;
 const controller=new AbortController();workspaceState.pathController=controller;
 const ticket=workspaceState.sequence;
 const isCurrent=()=>workspaceCurrent(root,ticket,controller)&&workspaceState.pathController===controller&&workspaceState.pathTask===id&&studioSuggestion(workspaceState.selected)?.id===id;
 const sentProfile=studioProfile(),answers=studioAnswers();
 try{
  const response=await fetch('/api/development?focus_id='+encodeURIComponent(id),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:sentProfile,answers}),signal:controller.signal});
  if(!response.ok)throw Error('Brak ścieżki');
  const data=await response.json();
  if(!isCurrent())return;
  if(!validDevelopment(data)||data.focus_id!==id||data.bank_version!==questionBank.bank_version||data.attempted!==countAnswered(answers.samples))throw Error('Niezgodna ścieżka');
  const chosen=studioSuggestion(workspaceState.selected),returned=data.suggestions.find(item=>item.id===id);
  if(!chosen||!returned||returned.skill_id!==chosen.skill_id||returned.title!==chosen.title||returned.action!==chosen.action||returned.category!==chosen.category)throw Error('Niezgodne zadanie');
  workspaceState.path=data;workspaceState.pathError=false;studioRenderPath(chosen);
 }catch(error){
  if(!isCurrent())return;
  workspaceState.path=null;workspaceState.pathError=true;studioRenderPath(studioSuggestion(workspaceState.selected));
 }finally{
  if(isCurrent())workspaceState.pathController=null;
 }
}
function studioRenderSelection(){
 const id=workspaceState.selected,row=studioEvidenceRow(id);
 const detail=el('studio-detail'),evidence=el('studio-evidence'),target=el('workspace-recommendation');
 if(!row||!detail||!evidence||!target)return;
 const graded=Number.isInteger(row.correct);
 const focused=document.activeElement,keys=['studioStart','workspaceDevelopment','studioPlan','studioAdd','studioStage','studioStageNav'];
 const oldAction=focused?.closest('#workspace-dashboard')===workspaceState.root?Object.entries(focused.dataset||{}).find(([key])=>keys.includes(key)):null;
 const selectedTaskSelect=focused?.id==='studio-task-select';
 const refocus=()=>{
  if(focused?.isConnected)return;
  if(selectedTaskSelect){el('studio-task-select')?.focus({preventScroll:true});return;}
  if(!oldAction)return;
  const [key,value]=oldAction;
  Array.from(workspaceState.root.querySelectorAll('button')).find(button=>button.dataset[key]===value)?.focus({preventScroll:true});
 };
 detail.dataset.skillId=id;
 for(const node of assessment.querySelectorAll('[data-studio-node]'))node.classList.toggle('selected',node.dataset.studioNode===id);
 for(const button of assessment.querySelectorAll('[data-studio-skill]'))button.setAttribute('aria-pressed',String(button.dataset.studioSkill===id));
 evidence.dataset.answered=String(row.attempted);evidence.dataset.total=String(row.total);
 if(graded){evidence.dataset.correct=String(row.correct);evidence.dataset.support=row.support;}
 else{delete evidence.dataset.correct;delete evidence.dataset.support;}
 evidence.innerHTML=`<h3>Próby w wybranym obszarze</h3><p class="studio-practice-description">${esc(introTitles[id]||row.label)}</p>
  <button class="secondary studio-start" data-studio-start="${esc(id)}">${row.attempted===0?'Rozpocznij próbę':row.attempted<row.total?'Kontynuuj próby':'Przejrzyj próby'} <span aria-hidden="true">→</span></button>`;
 delete target.dataset.taskId;delete target.dataset.category;
 if(!workspaceState.report){
  target.innerHTML=(workspaceState.developmentError?'<h2 id="studio-detail-title">Kierunki niedostępne</h2><p class="workspace-error" role="status">Nie można teraz pobrać zadań.</p><button id="workspace-retry-development" class="secondary">Spróbuj ponownie</button>':'<h2 id="studio-detail-title">Zadanie</h2><p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p>')+'<section id="studio-path" class="studio-path" aria-live="polite" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>';
  studioEnsurePath(null);refocus();return;
 }
 const suggestion=studioSuggestion(id);
 if(!suggestion){
  const noAll=!workspaceState.report.suggestions.length;
  target.innerHTML=`<div class="studio-inspector-kicker">${esc(row.label)}</div><h2 id="studio-detail-title" tabindex="-1">${noAll?'Brak nowych propozycji':'Brak zadania w tym obszarze'}</h2><p class="studio-task-description">W aktualnych warunkach nie ma zadania do pokazania.</p><button class="workspace-link" data-workspace-development="">Zobacz kierunki ${jumpArrow}</button><section id="studio-path" class="studio-path" aria-live="polite" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>`;
  studioEnsurePath(null);refocus();return;
 }
 target.dataset.taskId=suggestion.id;target.dataset.category=suggestion.category;
 const scheduled=Object.hasOwn(plan,suggestion.id);
 const options=workspaceState.report.suggestions.filter(item=>item.skill_id===id);
 const grade=suggestion.attempted>0?`Podstawa propozycji: ${suggestion.correct} z ${suggestion.attempted} trafnych odpowiedzi · ${suggestion.attempted}/${suggestion.total} prób`:'To propozycja na start, nie wynik oceny Twoich umiejętności.';
 target.innerHTML=`<div class="studio-task-breadcrumb"><span>${esc(row.label)}</span><span aria-hidden="true">→</span><strong>${esc(suggestion.direction)}</strong><button class="workspace-link" data-workspace-development="${esc(suggestion.id)}">Mapa kierunków ${jumpArrow}</button></div>
 <div class="studio-task-heading"><div><p class="studio-task-status">Proponowane ćwiczenie · ${esc(suggestion.category_label)}${scheduled?' · W Twoim planie':''}</p><h2 id="studio-detail-title" tabindex="-1">${esc(suggestion.title)}</h2><span class="studio-task-meta">${suggestion.minutes} min · ${suggestion.onsite?'Na miejscu':'Także zdalnie'}</span><p class="studio-chain-basis">${esc(grade)}</p><div id="studio-actions" class="studio-actions" aria-live="polite"></div></div><figure class="studio-task-art" aria-hidden="true">${editorialTaskPlate(suggestion)}<figcaption>Ilustracja obszaru</figcaption></figure></div>
 <p class="studio-task-description" id="studio-action-preview">${esc(suggestion.action)}</p>
 ${options.length>1?`<label class="studio-other-task" for="studio-task-select"><span>Inne zadanie</span><select id="studio-task-select">${options.map(item=>`<option value="${esc(item.id)}" ${item.id===suggestion.id?'selected':''}>${esc(item.title)}</option>`).join('')}</select></label>`:''}
 <section id="studio-path" class="studio-path" aria-live="polite" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>`;
 studioEnsurePath(suggestion);refocus();
}

async function workspaceDevelopment(){
 const root=workspaceState.root;if(!root||assessment.hidden)return;
 workspaceState.development?.abort();
 const controller=new AbortController();workspaceState.development=controller;
 const ticket=workspaceState.sequence,isCurrent=()=>workspaceCurrent(root,ticket,controller);
 const sentProfile=studioProfile(),answers=studioAnswers();
 workspaceState.report=null;workspaceState.developmentError=false;studioResetPath();studioRenderSelection();
 try{
  const response=await fetch('/api/development',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:sentProfile,answers}),signal:controller.signal});
  if(!response.ok)throw Error('Brak propozycji');
  const data=await response.json();
  if(!isCurrent())return;
  if(!validDevelopment(data)||data.bank_version!==questionBank.bank_version||data.attempted!==countAnswered(answers.samples))throw Error('Nieprawidłowa odpowiedź');
  workspaceState.report=data;studioDefault();studioRenderSelection();
 }catch(error){
  if(!isCurrent())return;
  workspaceState.developmentError=true;studioRenderSelection();
 }
}

function workspacePlanValid(result,entries){
 if(!result||!['completed','total','remaining_minutes','overdue'].every(field=>Number.isInteger(result[field])&&result[field]>=0))return false;
 const ids=Object.keys(entries),done=ids.filter(id=>entries[id].done).length;
 if(result.total!==ids.length||result.completed!==done||result.overdue>ids.length-done)return false;
 return result.next_id===null?done===ids.length:ids.includes(result.next_id)&&!entries[result.next_id].done;
}
async function workspacePlan(){
 const root=workspaceState.root,target=el('workspace-plan');
 if(!root||!target||assessment.hidden||!Object.keys(plan).length)return;
 workspaceState.plan?.abort();
 const controller=new AbortController();workspaceState.plan=controller;
 const ticket=workspaceState.sequence,isCurrent=()=>workspaceCurrent(root,ticket,controller);
 const entries=structuredClone(plan);
 const sentProfile=isDemo?emptyProfile():structuredClone(profile);
 delete target.dataset.nextId;target.innerHTML='<p class="workspace-wait" role="status">Sprawdzam terminy…</p>';
 try{
  const response=await fetch('/api/plan/summary?today='+currentDay(),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:1,profile:sentProfile,entries,samples:{}}),signal:controller.signal});
  if(!response.ok)throw Error('Brak podsumowania');
  const result=await response.json();
  if(!isCurrent())return;
  if(!workspacePlanValid(result,entries))throw Error('Nieprawidłowa odpowiedź');
  target.dataset.total=result.total;target.dataset.completed=result.completed;
  target.dataset.nextId=result.next_id??'';
  const id=result.next_id,entry=id?entries[id]:null,task=id?catalog.tasks[id]:null;
  const due=entry?.due;
  target.innerHTML=`<div class="workspace-plan-progress"><strong>${result.completed}<small> / ${result.total}</small></strong><div><progress aria-label="Ukończone zadania" value="${result.completed}" max="${result.total}"></progress><span>${result.remaining_minutes} min do wykonania${result.overdue?` · ${result.overdue} po terminie`:''}</span></div></div>
   ${task?`<h4>${esc(entry.duty?task.duty:task.title)}</h4><p class="workspace-direction ${due&&due<currentDay()?'workspace-overdue':''}">${due?`Termin: <time datetime="${esc(due)}">${esc(due)}</time>`:'Bez terminu'} · ${task.minutes} min</p>`:'<p class="workspace-task-action">Wszystkie zadania ukończone.</p>'}
   <button class="secondary workspace-button" data-workspace-plan="${esc(id??'')}">${task?'Przejdź do zadania':'Otwórz mój plan'} <span aria-hidden="true">→</span></button>`;
 }catch(error){
  if(!isCurrent())return;
  target.innerHTML='<p class="workspace-error" role="status">Nie można teraz odczytać terminów. Plan jest bez zmian.</p><div class="workspace-retry"><button id="workspace-retry-plan" class="secondary workspace-button">Spróbuj ponownie</button><button class="workspace-link" data-workspace-plan="">Otwórz plan</button></div>';
 }
}
function workspaceFocus(node){
 if(!node)return;
 node.tabIndex=-1;node.focus({preventScroll:true});
 node.scrollIntoView({block:'start',behavior:'instant'});
}
assessment.addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button||button.disabled||!button.closest('#workspace-dashboard'))return;
 const d=button.dataset;
 if(button.id==='studio-retry-evidence'){workspaceEvidence();return;}
 if(d.studioSkill&&Object.hasOwn(questionBank.capabilities,d.studioSkill)){workspaceState.manual=true;workspaceState.selected=d.studioSkill;workspaceState.taskChoice=null;studioResetPath();studioRenderSelection();if(event.detail>0&&matchMedia('(max-width:580px)').matches)el('studio-detail-title')?.scrollIntoView({block:'nearest',behavior:'instant'});return;}
 if(d.studioStart&&Object.hasOwn(questionBank.capabilities,d.studioStart)){assessment.querySelector('[data-track="'+d.studioStart+'"]')?.click();return;}
 if(d.studioStage){studioSwitchStage(Number(d.studioStage));return;}
 if(d.studioStageNav){studioSwitchStage(workspaceState.stageNumber+(d.studioStageNav==='next'?1:-1));return;}
 if(button.id==='studio-retry-path'){studioEnsurePath(studioSuggestion(workspaceState.selected),true);return;}
 if(d.studioAdd){
  const item=studioSuggestion(workspaceState.selected);
  if(!item||item.id!==d.studioAdd||workspaceState.path?.focus_id!==item.id||!Object.hasOwn(catalog.tasks,item.id))return;
  if(isDemo){profile=emptyProfile();showProfile();edit();}
  plan[item.id]??={done:false,due:null};plan[item.id].duty=true;viewPlan(true,item.id);workspaceFocus(el('heading'));return;
 }
 if(button.id==='workspace-retry-development'){workspaceDevelopment();return;}
 if(button.id==='workspace-retry-plan'){workspacePlan();return;}
 if(Object.hasOwn(d,'workspaceDevelopment')){
  // The chosen path is loaded by the same server-backed development view.
  // Its opening request is cancelled when a particular task is chosen.
  openDevelopment();if(Object.hasOwn(catalog.tasks,d.workspaceDevelopment))requestDevelopment(true,d.workspaceDevelopment);
  return;
 }
 if(Object.hasOwn(d,'workspacePlan')||Object.hasOwn(d,'studioPlan')){
  const taskId=d.workspacePlan??d.studioPlan;viewPlan(true,taskId||null);
  if(taskId){
   const marker=Array.from(el('myplan').querySelectorAll('[data-toggle]')).find(item=>item.dataset.toggle===taskId);
   workspaceFocus(marker?.closest('.plan-card')?.querySelector('h3')||el('heading'));
  }else workspaceFocus(el('heading'));
  return;
 }
 if(Object.hasOwn(d,'workspaceCustom')){
  openCustom();
  if(d.workspaceCustom){
   if(typeof selectCustomInspector==='function'){selectCustomInspector(d.workspaceCustom,true);return;}
   const card=Array.from(customWork.querySelectorAll('[data-custom-id]')).find(item=>item.dataset.customId===d.workspaceCustom);
   workspaceFocus(card?.querySelector('h3')||el('heading'));
  }else{
   customEditor();
  }
  return;
 }
 if(Object.hasOwn(d,'workspaceHistory')){viewPlan(true);workspaceFocus(el('history-title'));}
});

assessment.addEventListener('change',event=>{
 if(event.target.id!=='studio-task-select')return;
 const id=event.target.value,selected=workspaceState.selected;
 if(!workspaceState.report?.suggestions.some(item=>item.id===id&&item.skill_id===selected))return;
 workspaceState.manual=true;workspaceState.taskChoice=id;studioResetPath();studioRenderSelection();
});

assessment.addEventListener('keydown',event=>{
 const tab=event.target.closest('[data-studio-stage]');
 if(!tab||!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
 const current=workspaceState.path;if(!current)return;
 const count=current.path.length,n=Number(tab.dataset.studioStage);
 const selected=event.key==='Home'?1:event.key==='End'?count:event.key==='ArrowRight'?(n%count)+1:((n+count-2)%count)+1;
 event.preventDefault();studioSwitchStage(selected,true);
});
assessment.addEventListener('toggle',event=>{
 if(event.target.id==='studio-all-stages'&&event.target.isConnected&&event.target.closest('#studio-path')?.dataset.focusId===workspaceState.pathTask)workspaceState.allStagesOpen=event.target.open;
},true);
