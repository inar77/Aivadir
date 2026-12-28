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
 return '<span class="studio-legend-item"><i class="right" aria-hidden="true">✓</i> Trafna</span><span class="studio-legend-item"><i class="review" aria-hidden="true">×</i> Do powtórki</span><span class="studio-legend-item"><i class="waiting" aria-hidden="true"></i> Bez odpowiedzi</span><span id="studio-ungraded-legend" class="studio-legend-item"><i class="answered" aria-hidden="true">•</i> Nieprzeliczona</span>';
}
function studioMap(rows,active){
 const total=rows.reduce((n,r)=>n+r.total,0),attempted=rows.reduce((n,r)=>n+r.attempted,0);
 return `<section class="studio-map-pane" aria-labelledby="atlas-title">
  <div class="studio-map-header"><h2 id="atlas-title" tabindex="-1" data-focus>Wybierz umiejętność do sprawdzenia</h2><span class="studio-count" role="img" aria-label="${attempted} z ${total} wykonanych prób"><b>${attempted}</b><small>/${total}</small> <span>wykonano</span></span></div>
  <div class="studio-map" id="studio-map">
   ${rows.map((row,i)=>`<div class="studio-node" data-studio-node="${esc(row.id)}">
     <button class="studio-node-select" data-studio-skill="${esc(row.id)}" data-answered="${row.attempted}" data-total="${row.total}" aria-pressed="false" aria-controls="studio-detail">
      <span class="b-area-art" aria-hidden="true">${editorialTint(capabilityArt(row.id))}</span><span class="studio-node-label"><b>${esc(row.label)}</b></span>
      <span class="studio-node-count"><span class="studio-marks">${studioMarks(row)}</span><small>${row.attempted}/${row.total} wykonano</small></span>
     </button>
     <button class="atlas-row studio-open-practice" data-track="${esc(row.id)}" data-answered="${row.attempted}" data-total="${row.total}" title="Otwórz próbę: ${esc(row.label)}" aria-label="Otwórz próbę: ${esc(row.label)}">${jumpArrow}<span class="studio-track-text" aria-hidden="true">Próba</span></button>
    </div>`).join('')}
  </div>
  <div class="studio-map-footer"><div class="studio-legend" aria-label="Legenda znaczników">${studioLegend()}</div><span id="studio-evidence-status" role="status">Przeliczam wyniki…</span></div>
  <div id="studio-evidence" class="studio-evidence"><p>Wybierz obszar.</p></div>
  ${active&&Object.hasOwn(questionBank.samples,'limits')?`<button class="workspace-link studio-quick" data-quick="limits" aria-label="Otwórz próbę: kontrola wymiaru">Szybka próba: kontrola wymiaru ${jumpArrow}</button>`:`<button class="workspace-link studio-quick" data-assessment="begin">Pełna ścieżka prób ${jumpArrow}</button>`}
 </section>`;
}
function studioInspector(){
 return `<section id="studio-detail" class="studio-inspector" aria-labelledby="studio-detail-title">
  <p id="studio-result-status" class="sr-only" role="status"></p><div id="workspace-recommendation" class="workspace-live studio-recommendation"><h2 id="studio-detail-title" tabindex="-1">Zadanie</h2><p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p></div>
 </section>`;
}

// Local field-note illustration of the first real measurement exercise. No
// invented score, tolerance markings, diagram reading or completed task.
function fieldMeasureArt(){
 return `<svg viewBox="0 0 270 152" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false"><g fill="none" stroke-linecap="round" stroke-linejoin="round">
 <path d="M37 118c22 8 69 11 101 7m-99-4c28 7 62 8 92 5m45-4c18 4 43 4 58 1" stroke="#afa38e" stroke-width="1" opacity=".52"/>
 <g transform="rotate(-10 129 75)" stroke="#403e36" stroke-width="1.8">
 <path d="m33 50 176-1 11 5v10l-151 1-3 40-11 13-7-1 1-56-16-2z" fill="#d0d6cb"/>
 <path d="m37 51 171-1 11 4-163 1z" fill="#fbf8e9"/><path d="M49 61l7 3v49m11-49 133-2" stroke="#767f74"/>
 <path d="m47 47 2-23 6 22 5 5m88-3-3-19-6 18-3 3" fill="#d0d6cb"/>
 <path d="m120 49 34-.5 8 6-1 16-8 1-1 36-8 9-7 .5-2-45-14 1z" fill="#bbc6b8"/>
 <path d="M124 52h26v12h-26z" fill="#f3eedc"/><path d="m128 59 17-.5m-2 14 2 38m7-41-16 1" stroke="#778075"/>
 <path d="M73 54v4m5-4v3m5-3v3m5-3v5m5-5v3m5-3v3m5-3v5m5-5v3m5-3v3m54-4v4m6-4v3m6-3v5m6-5v3m6-3v3m6-3v5"/>
 <path d="m71 108 57-.7m-51-3-6 4 6 3m46-8 5 4-5 3" stroke="#a74932" stroke-width="1.5"/>
 </g>
 <g stroke="#48483d" stroke-width="1.6" transform="rotate(8 198 100)">
 <path d="M171 91c0-16 50-16 50 0v19c0 16-50 17-50 0z" fill="#adb9a7"/>
 <ellipse cx="196" cy="91" rx="25" ry="11" fill="#e0e5d6"/><ellipse cx="196" cy="91" rx="13" ry="5.6" fill="#797f71"/>
 <path d="M183 91q13-8 26-1" stroke="#666e62"/><path d="M175 98v11m4-8v13m5-12v13m5-11v13m5-12v13m5-12v12m5-13v12m5-13v11m4-13v11" stroke="#63705f" stroke-width=".8"/>
 </g>
 <path d="m214 79 15-12h13m-32 48 13 13h15" stroke="#a87854" stroke-width="1" stroke-dasharray="2 3"/>
 </g></svg>`;
}
function fieldReadout(sample){
 const rows=sample?.rows;
 // Take the sample values from the same public payload as the real exercise.
 // This is a preview, not a purported learner result or an answer key.
 if(!Array.isArray(rows)||rows.length!==3||!rows.every(r=>Array.isArray(r)&&r.length===2))return '';
 return '<div class="field-readout"><table><caption>Pomiary w tej próbie</caption><tbody>'+rows.map(([part,reading])=>
  `<tr><th scope="row"><span class="sr-only">Część </span>${esc(part)}</th><td>${esc(reading)}</td></tr>`).join('')+'</tbody></table></div>';
}
const fieldReportMark='<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 2.8h8.2l3 3v11.6h-11.2zM12.5 3v3h3M7 12.6v1.7m2.8-4.1v4.1m2.8-6.1v6.1"/></svg>';
const fieldBranchMark='<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15h3c1.7 0 3-1.3 3-3V8.6c0-2 1.7-3.6 3.8-3.6H16M10 10h5m-2.2-7.5 2.7 2.4-2.7 2.5"/><circle cx="3" cy="15" r="1.2"/></svg>';
function studioDraftProgress(){
 const entries=Object.keys(questionBank.samples).map(id=>assessmentAnswers.samples[id]);
 const answered=entries.filter(Number.isInteger).length,skipped=entries.filter(v=>v===null).length;
 return {total:entries.length,answered,skipped,open:entries.length-answered-skipped};
}
// These grouped marks reveal only what the learner answered or left blank,
// never the correctness of their answer. The scored area map remains separate.
function studioDraftReadout(){
 const {total,answered,skipped,open}=studioDraftProgress();
 if(!total)return '';
 const groups=[['answer',answered,''],['skipped',skipped,'·'],['open',open,'']];
 return `<div class="field-draft" data-answered="${answered}" data-skipped="${skipped}" data-open="${open}"><div class="field-draft-tally"><strong>${answered}<small>/${total}</small></strong><span>odpowiedzi w próbach</span></div><div class="field-draft-ribbon" aria-hidden="true">${total<=40?groups.flatMap(([kind,n,mark])=>Array.from({length:n},()=>`<i class="${kind}">${mark}</i>`)).join(''):groups.filter(([,n])=>n).map(([kind,n])=>`<i class="${kind}" style="flex-grow:${n}"></i>`).join('')}</div><div class="field-draft-key"><span><i class="skipped"></i>${skipped} pominięto</span><span><i class="open"></i>${open} przed Tobą</span></div></div>`;
}
function studioAnnounceResult(text){const node=el('studio-result-status');if(node&&node.textContent!==text)node.textContent=text;}
function studioDraftNext(){
 const cap=Object.keys(questionBank.capabilities).find(id=>!Object.hasOwn(assessmentAnswers.behavior,id));
 if(cap)return 'Następny krok: '+questionBank.capabilities[cap].label+'.';
 const item=Object.keys(questionBank.samples).find(id=>!Object.hasOwn(assessmentAnswers.samples,id));
 if(item)return 'Następna próba: '+sampleName(item,questionBank.samples[item])+'.';
 return 'Wszystkie kroki zostały już odwiedzone.';
}
function studioSkillLabel(id){
 const samples=skillSamples(id);
 const visited=Number(Object.hasOwn(assessmentAnswers.behavior,id))+samples.filter(([sid])=>Object.hasOwn(assessmentAnswers.samples,sid)).length;
 const count=samples.length+1;
 return visited===0?'Rozpocznij próbę':visited<count?'Kontynuuj próby':'Przejrzyj próby';
}
function studioLead(kind,taskId='',title='',subtitle=''){
 const values={
  first:['Pierwsza próba','Sprawdź wymiar części',questionBank.samples.limits?.prompt||'Porównaj trzy pomiary z tolerancją i wskaż część do kontroli.','Rozwiąż próbę','data-quick="limits" aria-label="Otwórz próbę: kontrola wymiaru"'],
  active:['Twoje próby','Wróć do rozpoczętych prób',studioDraftNext(),'Kontynuuj próby','data-assessment="begin"'],
  report:['Twoje próby','Zobacz, co pokazały próby','Porównaj swoje odpowiedzi z kryteriami i wybierz następne ćwiczenie.','Otwórz podsumowanie','data-assessment="report"'],
  plan:['Twój wybór w planie',title,subtitle,'Otwórz zadanie',`data-field-plan="${esc(taskId)}"`],
  finished:['Twój plan','Wszystkie zadania ukończone','Pierwsza próba pomoże Ci wybrać kolejne zadanie.','Rozwiąż próbę','data-quick="limits" aria-label="Otwórz próbę: kontrola wymiaru"'],
  pending:['Twój plan','Wróć do zaplanowanej pracy','Zobacz zadania i ich terminy w swoim planie.','Otwórz mój plan','data-field-plan=""'],
  own:['Twoja tablica',title,subtitle,'Otwórz własne zadanie',`data-field-custom="${esc(taskId)}"`]
 };
 const [tag,heading,note,cta,attr]=values[kind];
 const isDraft=kind==='active'||kind==='report';
 // SVG is decoration: the adjacent HTML names the actual task and action.
 const art=['first','finished'].includes(kind)?fieldMeasureArt():kind==='plan'&&typeof advancedMapArt==='function'?advancedMapArt(taskId):editorialTint(capabilityArt(kind==='active'||kind==='report'?'diagnosis':'planning'));
 const readout=['first','finished'].includes(kind)?fieldReadout(questionBank.samples.limits):isDraft?studioDraftReadout():'';
 const firstValid=!['first','finished'].includes(kind)||Object.hasOwn(questionBank.samples,'limits');
 return `<div class="field-lead-copy"><span class="field-kicker">${esc(tag)}</span><h2>${esc(firstValid?heading:'Sprawdź swoje umiejętności')}</h2><p>${esc(firstValid?note:'Otwórz dostępny zestaw krótkich prób.')}</p><button class="primary" type="button" ${firstValid?attr:'data-assessment="begin"'}>${esc(firstValid?cta:'Rozpocznij próby')} <span aria-hidden="true">→</span></button></div><div class="field-object">${isDraft?'':`<div class="field-lead-art" aria-hidden="true">${art||fieldMeasureArt()}</div>`}${readout}</div>`;
}
function initialLead(entries,own,active){
 if(entries.some(([,v])=>!v.done))return studioLead('pending');
 const chosen=own.find(t=>t.status==='planned');
 if(chosen)return studioLead('own',chosen.id,chosen.title,`${chosen.minutes} min · Zadanie wybrane na Twojej tablicy.`);
 if(!active)return entries.length?studioLead('finished'):studioLead('first');
 // Check the whole bank, not a transient single-skill route. A skipped
 // question has a stored null; a question not yet visited has no key.
 const answered=Object.keys(questionBank.capabilities).every(id=>Object.hasOwn(assessmentAnswers.behavior,id))&&
  Object.keys(questionBank.samples).every(id=>Object.hasOwn(assessmentAnswers.samples,id));
 return studioLead(answered?'report':'active');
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
  <section class="field-cover" aria-label="Twój następny krok">
   <div id="field-next" class="field-lead">${initialLead(entries,own,active)}</div>
   <div class="field-rail"><p class="field-kicker">Od próby do zadania</p>
    <button class="field-index" data-assessment="${active?'report':'example'}"><span class="field-index-mark" aria-hidden="true">${fieldReportMark}</span><span>${active?'Mój wynik':'Przykładowy wynik'}</span>${jumpArrow}</button>
    <button class="field-index" data-open-development><span class="field-index-mark field-branch" aria-hidden="true">${fieldBranchMark}</span><span>Kierunki rozwoju</span>${jumpArrow}</button>
    <details class="field-how"><summary>Jak działa pracownia?</summary><p>Aivadir proponuje ćwiczenia i kierunki rozwoju na podstawie Twoich odpowiedzi. Samodzielnie wybierasz, co trafi do planu.</p></details>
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
    ${latest?`<p class="studio-history-result"><strong>${attempted?correct+'/'+attempted:'Brak odpowiedzi'}</strong> ${attempted?'trafnych':''}</p><p>${attempted}/${total} wykonano · <time datetime="${esc(latest.saved_at)}">${esc(workspaceDate(latest.saved_at))}</time></p>`:'<p>Brak zapisanej próby.</p>'}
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
 if(status)status.innerHTML=graded?(studioSkillRows().some(r=>r.attempted)?'Wyniki przeliczone z odpowiedzi.':'Nie ma jeszcze odpowiedzi do przeliczenia.'):workspaceState.evidenceError?'Trafność chwilowo niedostępna. <button id="studio-retry-evidence" class="workspace-link">Ponów</button>':'Przeliczam wyniki…';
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
  const response=await fetch('/api/assessment',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload({profile:sentProfile,answers},{signal:controller.signal})),signal:controller.signal});
  await AivadirRevisionClient.check(response);
  if(!response.ok)throw Error('Brak wyniku');
  const data=await response.json();
  if(!isCurrent())return;
  if(!studioValidEvidence(data,answers))throw Error('Niezgodne dane');
  workspaceState.evidenceRows=data.skills;studioUpdateMap();studioRenderSelection();
 }catch(error){
  if(!isCurrent())return;
  if(AivadirRevisionClient.isConflict(error))AivadirRevisionClient.showConflict();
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
 <ol class="studio-path-steps studio-stage-rail" role="tablist" aria-label="Kroki zadania">${current.path.map(step=>`<li class="studio-path-step" role="presentation" data-number="${step.number}" data-task-id="${esc(step.task_id)}"><button id="studio-stage-${step.number}" class="studio-stage-tab" type="button" role="tab" data-studio-stage="${step.number}" aria-selected="false" aria-controls="studio-stage-panel" tabindex="-1"><span class="studio-stage-art">${editorialStageArt(workspaceState.selected,step.number,step.task_id)}</span><span class="studio-stage-label"><span class="studio-stage-index">${step.number}</span><b>${esc(step.title)}</b></span></button></li>`).join('')}</ol>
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
 const emphasis=entry||workspaceState.report?.attempted>0?'primary':'secondary';
 actions.innerHTML=`<button class="${emphasis}" ${entry?`data-studio-plan="${esc(suggestion.id)}"`:`data-studio-add="${esc(suggestion.id)}"`}>${entry?'Otwórz zadanie w planie':'Dodaj zadanie do planu'} <span aria-hidden="true">→</span></button>`;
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
  const response=await fetch('/api/development?focus_id='+encodeURIComponent(id),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload({profile:sentProfile,answers},{signal:controller.signal})),signal:controller.signal});
  await AivadirRevisionClient.check(response);
  if(!response.ok)throw Error('Brak ścieżki');
  const data=await response.json();
  if(!isCurrent())return;
  if(!validDevelopment(data)||data.focus_id!==id||data.bank_version!==questionBank.bank_version||data.attempted!==countAnswered(answers.samples))throw Error('Niezgodna ścieżka');
  const chosen=studioSuggestion(workspaceState.selected),returned=data.suggestions.find(item=>item.id===id);
  if(!chosen||!returned||returned.skill_id!==chosen.skill_id||returned.title!==chosen.title||returned.action!==chosen.action||returned.category!==chosen.category)throw Error('Niezgodne zadanie');
  workspaceState.path=data;workspaceState.pathError=false;studioRenderPath(chosen);
 }catch(error){
  if(!isCurrent())return;
  if(AivadirRevisionClient.isConflict(error))AivadirRevisionClient.showConflict();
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
 const stableFocusId=['studio-detail-title','studio-jump','studio-stage-panel'].includes(focused?.id)?focused.id:null;
 const refocus=()=>{
  if(focused?.isConnected)return;
  if(stableFocusId){el(stableFocusId)?.focus({preventScroll:true});return;}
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
  <button class="secondary studio-start" data-studio-start="${esc(id)}">${studioSkillLabel(id)} <span aria-hidden="true">→</span></button><button type="button" id="studio-jump" class="workspace-link" aria-label="Pokaż zadanie w obszarze: ${esc(row.label)}">Pokaż zadanie <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M8 3v10m-4-4 4 4 4-4" stroke="currentColor" fill="none" stroke-linecap="round" stroke-width="1.5"/></svg></button>`;
 delete target.dataset.taskId;delete target.dataset.category;
 if(!workspaceState.report){
  studioAnnounceResult(workspaceState.developmentError?'Kierunki niedostępne.':'Sprawdzam dostępne kierunki.');
  target.innerHTML=(workspaceState.developmentError?'<h2 id="studio-detail-title" tabindex="-1">Kierunki niedostępne</h2><p class="workspace-error" role="status">Nie można teraz pobrać zadań.</p><button id="workspace-retry-development" class="secondary">Spróbuj ponownie</button>':'<h2 id="studio-detail-title" tabindex="-1">Zadanie</h2><p class="workspace-wait" role="status">Sprawdzam dostępne kierunki…</p>')+'<section id="studio-path" class="studio-path" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>';
  studioEnsurePath(null);refocus();return;
 }
 const suggestion=studioSuggestion(id);
 if(!suggestion){
  const noAll=!workspaceState.report.suggestions.length;
  studioAnnounceResult('Brak propozycji w obszarze: '+row.label+'.');
  target.innerHTML=`<div class="studio-inspector-kicker">${esc(row.label)}</div><h2 id="studio-detail-title" tabindex="-1">${noAll?'Brak nowych propozycji':'Brak zadania w tym obszarze'}</h2><p class="studio-task-description">W aktualnych warunkach nie ma zadania do pokazania.</p><div class="studio-empty-actions"><button class="secondary" data-workspace-settings>Zmień warunki</button><button class="workspace-link" data-workspace-development="">Zobacz kierunki ${jumpArrow}</button></div><section id="studio-path" class="studio-path" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>`;
  studioEnsurePath(null);refocus();return;
 }
 target.dataset.taskId=suggestion.id;target.dataset.category=suggestion.category;
 studioAnnounceResult('Proponowane ćwiczenie: '+suggestion.title+'.');
 const scheduled=Object.hasOwn(plan,suggestion.id);
 const options=workspaceState.report.suggestions.filter(item=>item.skill_id===id);
 const grade=suggestion.attempted>0?`Podstawa propozycji: ${suggestion.correct} z ${suggestion.attempted} trafnych odpowiedzi · ${suggestion.attempted}/${suggestion.total} prób`:'To propozycja na start, nie wynik oceny Twoich umiejętności.';
 target.innerHTML=`<div class="studio-task-breadcrumb"><span>${esc(row.label)}</span><span aria-hidden="true">→</span><strong>${esc(suggestion.direction)}</strong><button class="workspace-link" data-workspace-development="${esc(suggestion.id)}">Mapa kierunków ${jumpArrow}</button></div>
 <div class="studio-task-heading"><div><p class="studio-task-status">${suggestion.attempted?'Proponowane ćwiczenie':'Przykładowe ćwiczenie'} · ${esc(suggestion.category_label)}${scheduled?' · W Twoim planie':''}</p><h2 id="studio-detail-title" tabindex="-1">${esc(suggestion.title)}</h2><span class="studio-task-meta">${suggestion.minutes} min · ${suggestion.onsite?'Na miejscu':'Także zdalnie'}</span><p class="studio-chain-basis">${esc(grade)}</p><div id="studio-actions" class="studio-actions" aria-live="polite"></div></div><figure class="studio-task-art" aria-hidden="true">${editorialTaskPlate(suggestion)}<figcaption>Ilustracja obszaru</figcaption></figure></div>
 <p class="studio-task-description" id="studio-action-preview">${esc(suggestion.action)}</p>
 ${options.length>1?`<label class="studio-other-task" for="studio-task-select"><span>Inne zadanie</span><select id="studio-task-select">${options.map(item=>`<option value="${esc(item.id)}" ${item.id===suggestion.id?'selected':''}>${esc(item.title)}</option>`).join('')}</select></label>`:''}
 <section id="studio-path" class="studio-path" aria-labelledby="studio-path-title"><h3 id="studio-path-title">Plan pracy</h3></section>`;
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
  const response=await fetch('/api/development',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload({profile:sentProfile,answers},{signal:controller.signal})),signal:controller.signal});
  await AivadirRevisionClient.check(response);
  if(!response.ok)throw Error('Brak propozycji');
  const data=await response.json();
  if(!isCurrent())return;
  if(!validDevelopment(data)||data.bank_version!==questionBank.bank_version||data.attempted!==countAnswered(answers.samples))throw Error('Nieprawidłowa odpowiedź');
  workspaceState.report=data;studioDefault();studioRenderSelection();
 }catch(error){
  if(!isCurrent())return;
  if(AivadirRevisionClient.isConflict(error))AivadirRevisionClient.showConflict();
  workspaceState.developmentError=true;studioRenderSelection();
 }
}

function workspacePlanValid(result,entries,today){
 if(!result||!['completed','total','remaining_minutes','overdue'].every(field=>Number.isInteger(result[field])&&result[field]>=0))return false;
 const ids=Object.keys(entries),pending=ids.filter(id=>!entries[id].done);
 // Mirror the small existing due-order contract: ties retain insertion order.
 const next=pending.slice().sort((a,b)=>(entries[a].due||'9999-12-31').localeCompare(entries[b].due||'9999-12-31'))[0]??null;
 return result.total===ids.length&&result.completed===ids.length-pending.length&&
  result.remaining_minutes===pending.reduce((n,id)=>n+catalog.tasks[id].minutes,0)&&
  result.overdue===pending.filter(id=>entries[id].due&&entries[id].due<today).length&&result.next_id===next;
}
async function workspacePlan(){
 const root=workspaceState.root,target=el('workspace-plan');
 if(!root||!target||assessment.hidden||!Object.keys(plan).length)return;
 workspaceState.plan?.abort();
 const controller=new AbortController();workspaceState.plan=controller;
 const ticket=workspaceState.sequence,isCurrent=()=>workspaceCurrent(root,ticket,controller);
 const entries=structuredClone(plan),today=currentDay();
 delete target.dataset.nextId;target.innerHTML='<p class="workspace-wait" role="status">Sprawdzam terminy…</p>';
 try{
  const response=await fetch('/api/plan/summary?today='+today,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({entries}),signal:controller.signal});
  if(!response.ok)throw Error('Brak podsumowania');
  const result=await response.json();
  if(!isCurrent())return;
  if(!workspacePlanValid(result,entries,today))throw Error('Nieprawidłowa odpowiedź');
  target.dataset.total=result.total;target.dataset.completed=result.completed;
  target.dataset.nextId=result.next_id??'';
  const id=result.next_id,entry=id?entries[id]:null,task=id?catalog.tasks[id]:null;
  const due=entry?.due;
  const lead=el('field-next');
  if(task&&lead){
   // A slow response must not destroy the currently focused action.
   const wasFocused=lead.contains(document.activeElement);
   lead.innerHTML=studioLead('plan',id,entry.duty?task.duty:task.title,
    [due?'Termin: '+displayDue(due):'Bez terminu',task.minutes+' min',due&&due<today?'po terminie':''].filter(Boolean).join(' · '));
   if(wasFocused)lead.querySelector('button').focus({preventScroll:true});
  }
  target.innerHTML=`<div class="workspace-plan-progress"><strong>${result.completed}<small> / ${result.total}</small></strong><div><progress aria-label="Ukończone zadania" value="${result.completed}" max="${result.total}"></progress><span>${result.remaining_minutes} min do wykonania${result.overdue?` · ${result.overdue} po terminie`:''}</span></div></div>
   ${task?`<h4>${esc(entry.duty?task.duty:task.title)}</h4><p class="workspace-direction ${due&&due<today?'workspace-overdue':''}">${due?`Termin: <time datetime="${esc(due)}">${esc(due)}</time>`:'Bez terminu'} · ${task.minutes} min</p>`:'<p class="workspace-task-action">Wszystkie zadania ukończone.</p>'}
   <button class="secondary workspace-button" data-workspace-plan="${esc(id??'')}">${task?'Przejdź do zadania':'Otwórz mój plan'} <span aria-hidden="true">→</span></button>`;
 }catch(error){
  if(!isCurrent())return;
  target.innerHTML=`<p class="workspace-local-count">${Object.values(entries).filter(v=>v.done).length}/${Object.keys(entries).length} ukończone w Twoim planie</p><p class="workspace-error" role="status">Nie można teraz sprawdzić kolejności. Plan jest bez zmian.</p><div class="workspace-retry"><button id="workspace-retry-plan" class="secondary workspace-button">Spróbuj ponownie</button><button class="workspace-link" data-workspace-plan="">Otwórz plan</button></div>`;
 }
}
function workspaceStableFocus(node){if(node){node.tabIndex=-1;node.focus({preventScroll:true});}}
function workspaceFocus(node){
 if(!node)return;
 node.tabIndex=-1;node.focus({preventScroll:true});
 node.scrollIntoView({block:'start',behavior:'instant'});
}
assessment.addEventListener('click',event=>{
 const button=event.target.closest('button');
 if(!button||button.disabled||!button.closest('#workspace-dashboard'))return;
 const d=button.dataset;
 // These dashboard controls otherwise bubble to the generic view router.
 // Move focus before waiting for a network response from the destination.
 if(Object.hasOwn(d,'openDevelopment')){event.stopPropagation();openDevelopment();workspaceFocus(el('heading'));return;}
 if(Object.hasOwn(d,'openLab')){event.stopPropagation();openPractice();workspaceFocus(el('heading'));return;}
 if(button.id==='studio-retry-evidence'){workspaceStableFocus(el('studio-evidence-status'));workspaceEvidence();return;}
 if(d.studioSkill&&Object.hasOwn(questionBank.capabilities,d.studioSkill)){workspaceState.manual=true;workspaceState.selected=d.studioSkill;workspaceState.taskChoice=null;studioResetPath();studioRenderSelection();return;}
 if(button.id==='studio-jump'){workspaceFocus(el('studio-detail-title'));return;}
 if(Object.hasOwn(d,'workspaceSettings')){viewPlan(false);const field=el('minutes');if(field){field.focus({preventScroll:true});field.scrollIntoView({block:'nearest'});}else workspaceFocus(el('heading'));return;}
 if(d.studioStart&&Object.hasOwn(questionBank.capabilities,d.studioStart)){assessment.querySelector('[data-track="'+d.studioStart+'"]')?.click();return;}
 if(d.studioStage){studioSwitchStage(Number(d.studioStage));return;}
 if(d.studioStageNav){studioSwitchStage(workspaceState.stageNumber+(d.studioStageNav==='next'?1:-1));return;}
 if(button.id==='studio-retry-path'){workspaceStableFocus(el('workspace-recommendation'));studioEnsurePath(studioSuggestion(workspaceState.selected),true);return;}
 if(d.studioAdd){
  const item=studioSuggestion(workspaceState.selected);
  if(!item||item.id!==d.studioAdd||workspaceState.path?.focus_id!==item.id||!Object.hasOwn(catalog.tasks,item.id))return;
  if(isDemo){profile=emptyProfile();showProfile();edit();}
  plan[item.id]??={done:false,due:null};plan[item.id].duty=true;viewPlan(true,item.id);workspaceFocus(el('heading'));return;
 }
 if(button.id==='workspace-retry-development'){workspaceStableFocus(el('workspace-recommendation'));workspaceDevelopment();return;}
 if(button.id==='workspace-retry-plan'){workspaceStableFocus(el('workspace-plan'));workspacePlan();return;}
 if(Object.hasOwn(d,'workspaceDevelopment')){
  // The chosen path is loaded by the same server-backed development view.
  // Its opening request is cancelled when a particular task is chosen.
  openDevelopment();workspaceFocus(el('heading'));if(Object.hasOwn(catalog.tasks,d.workspaceDevelopment))requestDevelopment(true,d.workspaceDevelopment);
  return;
 }
 if(Object.hasOwn(d,'workspacePlan')||Object.hasOwn(d,'studioPlan')||Object.hasOwn(d,'fieldPlan')){
  const taskId=d.workspacePlan??d.studioPlan??d.fieldPlan;viewPlan(true,taskId||null);
  if(taskId){
   const marker=Array.from(el('myplan').querySelectorAll('[data-toggle]')).find(item=>item.dataset.toggle===taskId);
   workspaceFocus(marker?.closest('.plan-card')?.querySelector('h3')||el('heading'));
  }else workspaceFocus(el('heading'));
  return;
 }
 if(Object.hasOwn(d,'workspaceCustom')||Object.hasOwn(d,'fieldCustom')){
  const id=d.workspaceCustom??d.fieldCustom;openCustom();
  if(id){
   if(typeof selectCustomInspector==='function'){selectCustomInspector(id,true);return;}
   const card=Array.from(customWork.querySelectorAll('[data-custom-id]')).find(item=>item.dataset.customId===id);
   workspaceFocus(card?.querySelector('h3')||el('heading'));
  }else if(customState.board.tasks.length){
   // A populated board can have no pending item; opening the board is not
   // permission to create another task.
   workspaceFocus(el('heading'));
  }else{
   el('custom-create')?.focus({preventScroll:true});customEditor();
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
