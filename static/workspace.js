'use strict';

// Live, read-only view over the existing plan, answers and private board.
// No synthetic profile, scoring in the client or automatic plan assignment.
const workspaceState = {sequence:0, root:null, development:null, plan:null, observer:null};
const workspaceIcon=(
 kind
)=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+({
 target:'<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
 plan:'<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M8 3v4M16 3v4M4 10h16M8 14l2 2 5-4"/>',
 board:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M15 4v16M5.5 8h1M11.5 12h1M17.5 8h1"/>',
 history:'<path d="M4.6 8a8.6 8.6 0 1 1-1 6M4 3v5h5M12 7v5l3 2"/>'
}[kind]||'')+'</svg>';
function workspaceDate(value){
 return new Intl.DateTimeFormat('pl-PL',{dateStyle:'medium',timeStyle:'short'}).format(new Date(value));
}
function workspaceMarkup(){
 const entries=Object.entries(plan), completed=entries.filter(([,entry])=>entry.done).length;
 const own=customState.board.tasks;
 const count=status=>own.filter(task=>task.status===status).length;
 const personal=own.find(task=>task.status==='planned')||own.find(task=>task.status==='available');
 const latest=historyAttempts.slice().reverse().sort((a,b)=>b.saved_at.localeCompare(a.saved_at))[0];
 const attempted=latest?latest.skills.reduce((n,skill)=>n+skill.attempted,0):0;
 const total=latest?latest.skills.reduce((n,skill)=>n+skill.total,0):0;
 const correct=latest?latest.skills.reduce((n,skill)=>n+skill.correct,0):0;
 return `<section class="workspace-dashboard" id="workspace-dashboard" aria-labelledby="workspace-title">
 <div class="workspace-head"><h2 id="workspace-title">Twoja przestrzeń pracy</h2><span>Dane bieżącej karty</span></div>
 <div class="workspace-grid">
  <article class="workspace-cell workspace-next" aria-labelledby="workspace-recommendation-title">
   <div class="workspace-cell-head">${workspaceIcon('target')}<h3 id="workspace-recommendation-title">Zadanie do wypróbowania</h3></div>
   <div id="workspace-recommendation" class="workspace-live" aria-live="polite">
    <p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p>
   </div>
  </article>
  <article class="workspace-cell workspace-scheduled" aria-labelledby="workspace-plan-title">
   <div class="workspace-cell-head">${workspaceIcon('plan')}<h3 id="workspace-plan-title">Następne w planie</h3></div>
   <div id="workspace-plan" class="workspace-live" aria-live="polite" data-total="${entries.length}" data-completed="${completed}">
    ${entries.length?'<p class="workspace-wait" role="status">Sprawdzam terminy…</p>':`<div class="workspace-empty-copy"><strong>Nie masz jeszcze planu</strong><p>Wybierz kierunek i dodaj pierwsze zadanie.</p></div><button class="secondary workspace-button" data-workspace-development="">Wybierz zadanie <span aria-hidden="true">→</span></button>`}
   </div>
  </article>
  <div class="workspace-journal">
   <article id="workspace-own" class="workspace-mini" aria-labelledby="workspace-own-title" data-available="${count('available')}" data-planned="${count('planned')}" data-done="${count('done')}">
    <div class="workspace-cell-head">${workspaceIcon('board')}<h3 id="workspace-own-title">Własne zadania</h3></div>
    ${own.length?`<div class="workspace-own-counts"><span><b>${count('available')}</b><small>Dostępne</small></span><span><b>${count('planned')}</b><small>W planie</small></span><span><b>${count('done')}</b><small>Wykonane</small></span></div>${personal?`<p class="workspace-own-next"><strong>${personal.status==='planned'?'W planie:':'Do wyboru:'}</strong> ${esc(personal.title)}</p>`:''}`:'<p>Dodaj zadania, które chcesz wykonać samodzielnie.</p>'}
    <button class="workspace-link" data-workspace-custom="${esc(personal?.id||'')}">${own.length?'Przejdź do tablicy':'Utwórz pierwsze zadanie'} ${jumpArrow}</button>
   </article>
   <article id="workspace-history" class="workspace-mini" data-count="${historyAttempts.length}" aria-labelledby="workspace-history-title" ${latest?`data-saved-at="${esc(latest.saved_at)}" data-attempted="${attempted}" data-correct="${correct}" data-total="${total}"`:''}>
    <div class="workspace-cell-head">${workspaceIcon('history')}<h3 id="workspace-history-title">Ostatni zapis prób</h3></div>
    ${latest?`<div class="workspace-history-stat"><strong>${correct}/${attempted}</strong><span>trafnych w zapisanych odpowiedziach</span></div><p>${attempted}/${total} wykonanych · <time datetime="${esc(latest.saved_at)}">${esc(workspaceDate(latest.saved_at))}</time></p>`:'<p>Brak zapisanej historii. Raport zapisujesz samodzielnie po próbie.</p>'}
    <button class="workspace-link" data-workspace-history>Otwórz historię ${jumpArrow}</button>
   </article>
  </div>
 </div>
 </section>`;
}
function workspaceCancel(){
 workspaceState.sequence++;
 workspaceState.development?.abort();workspaceState.plan?.abort();
 workspaceState.development=workspaceState.plan=null;
 workspaceState.observer?.disconnect();workspaceState.observer=null;workspaceState.root=null;
}
function workspaceCurrent(root, ticket, controller){
 return root===workspaceState.root&&root.isConnected&&!assessment.hidden&&ticket===workspaceState.sequence&&!controller.signal.aborted;
}
function workspaceMount(){
 workspaceCancel();
 const root=el('workspace-dashboard');if(!root)return;
 workspaceState.root=root;
 // All existing tab and reset transitions ultimately hide/replace assessment.
 // Keep this request lifecycle independent of report and development views.
 workspaceState.observer=new MutationObserver(()=>{
  if(workspaceState.root===root&&(assessment.hidden||!root.isConnected))workspaceCancel();
 });
 workspaceState.observer.observe(assessment,{attributes:true,attributeFilter:['hidden'],childList:true});
 workspaceDevelopment();workspacePlan();
}
async function workspaceDevelopment(){
 const root=workspaceState.root, target=el('workspace-recommendation');
 if(!root||!target||assessment.hidden)return;
 workspaceState.development?.abort();
 const controller=new AbortController();workspaceState.development=controller;
 const ticket=workspaceState.sequence,isCurrent=()=>workspaceCurrent(root,ticket,controller);
 const sentProfile=isDemo?emptyProfile():structuredClone(profile);
 const answers=isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers);
 delete target.dataset.taskId;delete target.dataset.category;
 target.innerHTML='<p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p>';
 try{
  const response=await fetch('/api/development',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:sentProfile,answers}),signal:controller.signal});
  if(!response.ok)throw Error('Brak propozycji');
  const data=await response.json();
  if(!isCurrent())return;
  if(!validDevelopment(data))throw Error('Nieprawidłowa odpowiedź');
  const suggestion=data.suggestions.find(item=>!Object.hasOwn(plan,item.id));
  if(!suggestion){
   target.innerHTML=`<div class="workspace-empty-copy"><strong>${data.suggestions.length?'Propozycje są już w planie':'Brak nowych propozycji'}</strong><p>${data.suggestions.length?'Przejdź do zaplanowanego zadania albo zmień preferencje.':'Zmień dostępność lub obszar, aby zobaczyć inne zadania.'}</p></div><button class="secondary workspace-button" data-workspace-development="">Zobacz kierunki <span aria-hidden="true">→</span></button>`;
   return;
  }
  target.dataset.taskId=suggestion.id;target.dataset.category=suggestion.category;
  const evidence=suggestion.attempted?`Trafne ${suggestion.correct}/${suggestion.attempted} · wykonano ${suggestion.attempted}/${suggestion.total}`:'Bez prób w tym obszarze';
  const illustration=developmentIllustration(suggestion);
  target.innerHTML=`<div class="workspace-suggestion">
   <div class="workspace-suggestion-copy">
    <span class="development-category cat-${esc(suggestion.category)}">${esc(suggestion.category_label)}</span>
    <h4>${esc(suggestion.title)}</h4><p class="workspace-direction">${esc(suggestion.direction)} <span aria-hidden="true">·</span> ${suggestion.minutes} min ${suggestion.onsite?'· Na miejscu':''}</p>
   </div><div class="workspace-suggestion-art" aria-hidden="true">${illustration}</div>
   </div><p class="workspace-task-action">${esc(suggestion.action)}</p>
   <div class="workspace-result-row"><span>${esc(evidence)}</span><button class="primary workspace-button" data-workspace-development="${esc(suggestion.id)}">Zobacz ścieżkę <span aria-hidden="true">→</span></button></div>`;
 }catch(error){
  if(!isCurrent())return;
  target.innerHTML='<p class="workspace-error" role="status">Propozycje chwilowo niedostępne. Dane pozostają bez zmian.</p><button class="secondary workspace-button" id="workspace-retry-development">Spróbuj ponownie</button>';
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
   ${task?`<h4>${esc(entry.duty?task.duty:task.title)}</h4><p class="workspace-direction ${due&&due<currentDay()?'workspace-overdue':''}">${due?`Termin: <time datetime="${esc(due)}">${esc(due)}</time>`:'Bez terminu'} · ${task.minutes} min</p><p class="workspace-task-action">${esc(entry.duty?task.action:task.next_step)}</p>`:'<p class="workspace-task-action">Wszystkie zadania ukończone. Wybierz nowy kierunek, gdy będziesz gotowy.</p>'}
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
 if(button.id==='workspace-retry-development'){workspaceDevelopment();return;}
 if(button.id==='workspace-retry-plan'){workspacePlan();return;}
 if(Object.hasOwn(d,'workspaceDevelopment')){
  // The chosen path is loaded by the same server-backed development view.
  // Its opening request is cancelled when a particular task is chosen.
  openDevelopment();if(Object.hasOwn(catalog.tasks,d.workspaceDevelopment))requestDevelopment(true,d.workspaceDevelopment);
  return;
 }
 if(Object.hasOwn(d,'workspacePlan')){
  viewPlan(true);
  if(d.workspacePlan){
   const marker=Array.from(el('myplan').querySelectorAll('[data-toggle]')).find(item=>item.dataset.toggle===d.workspacePlan);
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
