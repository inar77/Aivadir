'use strict';

// The direction view is server-authoritative, voluntary and personal. The demo
// is never submitted as a real profile or as evidence for recommendations.
const developmentWork = el('development-workspace');
const developmentState = {draft:null,report:null,chosenFocusId:null,sequence:0,controller:null,loading:false,filtersOpen:false,stageNumber:1,allStagesOpen:false};
let developmentBridgeReturn=null;
el('lab-workspace').addEventListener('aivadir:lab-left',()=>{developmentBridgeReturn=null;});
const developmentEscape = value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const developmentVisible=()=>!developmentWork.hidden;
const developmentCategories=new Set(['strength','develop','explore']);
function developmentViewLeft(){
 developmentState.sequence++;
 developmentState.controller?.abort();
 developmentState.controller=null;
 developmentState.loading=false;
}
function clearDevelopment(){
 developmentViewLeft();
 developmentState.draft=null;developmentState.report=null;developmentState.chosenFocusId=null;developmentBridgeReturn=null;developmentState.stageNumber=1;developmentState.allStagesOpen=false;
 developmentWork.replaceChildren();
}
function developmentTicket(){
 developmentViewLeft();
 developmentState.controller=new AbortController();
 return {sequence:developmentState.sequence,signal:developmentState.controller.signal};
}
function developmentCurrent(t){return developmentVisible()&&t.sequence===developmentState.sequence&&!t.signal.aborted;}
function developmentSource(){
 return isDemo?emptyProfile():structuredClone(profile);
}
function developmentAnswers(){
 return isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers);
}
function developmentFocus(selector){
 const item=developmentWork.querySelector(selector);
 if(!item)return;
 item.focus({preventScroll:true});
 const bounds=item.getBoundingClientRect();
 if(bounds.top<0||bounds.bottom>innerHeight)item.scrollIntoView({block:'nearest'});
}
function validDevelopment(data){
 if(!data||typeof data!=='object'||data.method_version!=='development.v1'||typeof data.bank_version!=='string'||
  typeof data.note!=='string'||!Number.isInteger(data.attempted)||data.attempted<0||!Number.isInteger(data.total_samples)||data.total_samples<=0||data.attempted>data.total_samples||
  typeof data.coverage!=='number'||data.coverage<0||data.coverage>1||!Array.isArray(data.suggestions)||!Array.isArray(data.path))return false;
 const known=new Set(), strings=['title','direction','area','category_label','reason','skill_id','skill_label','action','success','evidence_note'];
 for(const row of data.suggestions){
  if(!row||!Object.hasOwn(catalog.tasks,row.id)||known.has(row.id)||!developmentCategories.has(row.category)||
   !strings.every(key=>typeof row[key]==='string')||!Number.isInteger(row.minutes)||row.minutes<1||typeof row.onsite!=='boolean'||
   !Number.isInteger(row.correct)||!Number.isInteger(row.attempted)||!Number.isInteger(row.total)||row.correct<0||row.correct>row.attempted||row.attempted>row.total||
   !Array.isArray(row.preferences)||row.preferences.some(v=>typeof v!=='string')||(!data.attempted&&row.category!=='explore'))return false;
  known.add(row.id);
 }
 if(data.focus_id===null)return data.path.length===0&&!data.suggestions.length;
 if(!known.has(data.focus_id)||data.path.length!==3)return false;
 return data.path.every((v,i)=>v&&v.number===i+1&&v.task_id===data.focus_id&&['title','action','success'].every(key=>typeof v[key]==='string'));
}
function developmentSelect(id,options,current,label){
 return `<label for="${id}">${developmentEscape(label)}</label><select id="${id}">${Object.entries(options).map(([v,text])=>`<option value="${developmentEscape(v)}" ${String(current)===v?'selected':''}>${developmentEscape(text)}</option>`).join('')}</select>`;
}
function developmentFilterSummary(d){
 return [catalog.sectors[d.sector],d.minutes+' min',d.onsite?'Także na miejscu':'Zdalnie',d.topics.length?'Tematy: '+d.topics.length:null].filter(Boolean).join(' · ');
}
function renderDevelopmentFilters(d){
 const levels={none:'Nie wiem',0:'Zaczynam',1:'Z pomocą',2:'Samodzielnie',3:'Uczę innych'};
 const minutes={15:'15 minut',30:'30 minut',45:'45 minut',60:'1 godzina',[d.minutes]:d.minutes+' min'};
 return `<aside class="development-filter" aria-label="Moje warunki rozwoju">
 <div class="development-filter-head"><div class="dev-preference-summary"><h2>Moje preferencje</h2><p id="development-filter-summary">${developmentEscape(developmentFilterSummary(d))}</p></div><button id="development-filter-toggle" class="secondary" aria-controls="development-filter-fields" aria-expanded="${developmentState.filtersOpen}">${developmentState.filtersOpen?'Zwiń':'Edytuj preferencje'}</button></div><div id="development-filter-fields" class="development-filter-fields ${developmentState.filtersOpen?'':'filters-closed'}" ${developmentState.filtersOpen?'':'hidden'}>
 <div class="dev-filter-field">${developmentSelect('development-sector',catalog.sectors,d.sector,'Obszar pracy')}</div>
 <div class="dev-filter-field">${developmentSelect('development-goal',catalog.goals,d.goal,'Mój cel')}</div>
 <div class="dev-filter-field">${developmentSelect('development-minutes',minutes,d.minutes,'Czas na jedno zadanie')}</div>
 <fieldset><legend>Zainteresowania</legend><div class="chips">${Object.entries(catalog.topics).map(([v,name])=>`<button type="button" data-development-topic="${developmentEscape(v)}" aria-pressed="${d.topics.includes(v)}">${developmentEscape(name)}</button>`).join('')}</div></fieldset>
 <label class="check"><input type="checkbox" id="development-onsite" ${d.onsite?'checked':''}>Mogę wykonywać zadania na miejscu</label>
 <details id="development-self-report"><summary>Jakie mam umiejętności? <small>Opcjonalnie</small></summary><p>Samoopis pomaga dobrać zadania do wypróbowania, ale nie potwierdza mocnych stron. Zostaw „Nie wiem”, jeśli nie chcesz odpowiadać.</p>
 <div class="dev-self-fields">${Object.entries(catalog.skills).map(([id,name])=>`<div>${developmentSelect('development-skill-'+id,levels,d.skills[id]??'none',name)}</div>`).join('')}</div></details>
 <div class="dev-filter-actions"><button class="primary" id="development-apply">Pokaż kierunki <span aria-hidden="true">→</span></button>
 <button class="text-btn" id="development-explore">Pokaż bez samoopisu</button></div></div>
 </aside>`;
}
function developmentCardBasis(item){
 const kind=developmentEscape(item.category);
 return `<span class="development-category cat-${kind}">${developmentEscape(item.category_label)}</span>`;
}
function developmentStats(item){
 return `<span>${developmentEscape(item.area)}</span> <span class="dot-separator" aria-hidden="true">·</span> <span>${item.minutes} min</span> <span class="dot-separator" aria-hidden="true">·</span> <span>${item.onsite?'Na miejscu':'Także zdalnie'}</span>`;
}
function developmentAdd(item){
 return `<button class="primary" data-development-add="${developmentEscape(item.id)}">${Object.hasOwn(plan,item.id)?'Zobacz w moim planie':'Dodaj zadanie do planu'} <span aria-hidden="true">→</span></button>`;
}
function developmentIllustration(item){
 return ['line','solar','ev','stock'].includes(item.id)?scene(item.id):capabilityArt(item.skill_id);
}
function setDevelopmentFilterOpen(open){
 developmentState.filtersOpen=open;
 const fields=el('development-filter-fields'),toggle=el('development-filter-toggle');
 if(!fields||!toggle)return;
 fields.classList.toggle('filters-closed',!open);fields.hidden=!open;
 toggle.setAttribute('aria-expanded',String(open));toggle.textContent=open?'Zwiń':'Edytuj preferencje';
}
function developmentEvidenceCount(item){
 return item.attempted?`<span class="development-count"><strong>${item.correct} / ${item.attempted}</strong> trafnych</span><span class="development-count">${item.attempted} / ${item.total} prób obszaru</span>`:
 `<span class="development-count">Brak rozwiązanych prób obszaru</span>`;
}
/* Selection makes it possible to open the very sample behind a direction.
   These marks mean answered/open, never correct/incorrect: the development
   response carries only counts, not a per-sample answer key. */
function developmentSamples(item,report){
 if(!questionBank||questionBank.bank_version!==report.bank_version)return [];
 const samples=skillSamples(item.skill_id);
 const personal=isDemo?{}:assessmentAnswers.samples;
 if(samples.length!==item.total||samples.filter(([id])=>Number.isInteger(personal[id])).length!==item.attempted)return [];
 return samples.map(([id,sample])=>({id,name:sampleName(id,sample),answered:Number.isInteger(personal[id])}));
}
function developmentSampleStrip(item,report){
 const samples=developmentSamples(item,report);
 if(!samples.length)return '';
 return `<div class="dev-proof-strip"><div class="dev-proof-title"><strong>Próby tego obszaru</strong><span>Z odpowiedzią: ${item.attempted} z ${item.total}</span></div>
 <div class="dev-proof-points" role="group" aria-label="Otwórz próbę związaną z kierunkiem">${samples.map(s=>`<button type="button" class="dev-proof-point" data-direction-sample="${developmentEscape(s.id)}" aria-label="Otwórz próbę: ${developmentEscape(s.name)} (${s.answered?'z odpowiedzią':'bez odpowiedzi'})"><i aria-hidden="true" class="${s.answered?'answered':''}">${s.answered?'●':'○'}</i><span>${developmentEscape(s.name)}</span><b aria-hidden="true">↗</b></button>`).join('')}</div></div>`;
}
function directionProjectLink(item){
 if(!window.AivadirExperiments?.supportsFocus?.(item.skill_id))return '';
 return `<button type="button" class="workspace-link dev-project-link" data-direction-project="${developmentEscape(item.skill_id)}" ${developmentState.chosenFocusId===item.id?'':'hidden'}>Wypróbuj projekt w tym obszarze <span aria-hidden="true">→</span></button>`;
}
// Local equality guard for a directly linked Projects roundtrip only.
// It is never passed to the experiment module, persisted or sent.
function directionBridgeSignature(){
 return JSON.stringify([isDemo,developmentSource(),developmentAnswers(),questionBank?.bank_version,questionBank?.method_version,
  window.AivadirDraftRevision?.get?.(assessmentAnswers)]);
}
function renderDevelopmentFocus(item,report){
 const extraEvidence=item.evidence_note!==item.reason;
 const strip=developmentSampleStrip(item,report);
 const evidenceCount=strip?(item.attempted?`<span class="development-count">Trafne odpowiedzi: <strong>${item.correct} z ${item.attempted}</strong></span>`:'<span class="development-count">Bez danych z prób</span>'):developmentEvidenceCount(item);
 return `<article class="development-focus" data-direction-id="${developmentEscape(item.id)}" data-category="${developmentEscape(item.category)}">
 <div class="development-focus-copy"><button type="button" class="dev-mobile-jump" data-dev-jump-map>Zmień zadanie <span aria-hidden="true">↓</span></button><div class="development-tagline"><span class="dev-direction-label">${developmentEscape(item.skill_label)} <span aria-hidden="true">→</span> <b>${developmentEscape(item.direction)}</b></span></div>
 <div class="development-task-name">${developmentCardBasis(item)}<h2 tabindex="-1" id="development-result-title">${developmentEscape(item.title)}</h2><span class="meta">${developmentStats(item)}</span>${directionProjectLink(item)}</div></div><figure class="development-image art" aria-hidden="true">${editorialTaskPlate(item)}</figure>
 <div class="development-evidence">${strip}<div class="focus-evidence"><div class="focus-evidence-counts">${evidenceCount}</div>
 <details><summary>Dlaczego ta propozycja?</summary><p>${developmentEscape(item.reason)}</p>${extraEvidence?`<p>${developmentEscape(item.evidence_note)}</p>`:''}${item.preferences.length?`<p><b>Twoje preferencje:</b> ${item.preferences.map(developmentEscape).join(' · ')}</p>`:''}<p><b>Jak sprawdzić wykonanie:</b> ${developmentEscape(item.success)}</p></details></div></div></article>`;
}
// Each authored plate depicts a distinct stage of the learning process, not
// a rating or a purportedly real measurement. The actual actions below come
// exclusively from the backend's focused three-step path.
function developmentStepArt(number){
 const base='<svg viewBox="0 0 196 98" class="development-step-scene" aria-hidden="true" focusable="false"><g stroke="#192f45" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">';
 const end='</g></svg>';
 const plate='<path d="M22 69 92 34 174 59 105 93Z" fill="#dce8f1"/><path d="M22 69v5l83 24v-5Z" fill="#9bb6cb"/><path d="M105 93v5l69-34v-5Z" fill="#527495"/>';
 if(number===1)return base+plate+'<path d="m45 54 56-38 48 21-55 38Z" fill="#b5cbe0"/><path d="m45 54 49 21v9L45 64Z" fill="#90acc3"/><path d="m94 75 55-38v10L94 84z" fill="#527495"/><path d="m52 48 49-33 42 19-49 34z" fill="#fff"/><path d="m64 47 29 13 13-9-29-13z" fill="#dce8f1"/><path d="m74 40 22 10m-13-17 42 0m-23-8 22 10" stroke="#7192ad" fill="none"/><circle cx="130" cy="21" r="13" fill="#eef5fc"/><circle cx="130" cy="21" r="9" fill="#c6d9e8"/><path d="m139 31 12 13" stroke="#192f45" stroke-width="6"/><path d="m139 31 12 13" stroke="#fc6736" stroke-width="3"/>'+end;
 if(number===2)return base+plate+'<path d="m43 52 66-33 41 16-65 33Z" fill="#d0dfeb"/><path d="M43 52v26l42 16V68Z" fill="#90acc3"/><path d="m85 68 65-33v27L85 94Z" fill="#527495"/><path d="m54 51 55-28 30 12-55 28z" fill="#f3f8fb"/><path d="m62 51 22 9 10-5-22-9z M80 42l22 9 10-5-22-9z M98 33l22 9 10-5-22-9z" fill="#aac4d9"/><path d="m105 36 15 6 10-5-15-6z" fill="#fc6736"/><path d="M54 74 68 80v8l-14-6Z" fill="#fff"/><path d="M113 63l19-9v8l-19 9z" fill="#192f45"/><path d="m151 13 12 6-14 8-12-6z" fill="#fc6736"/><path d="m151 27-9 12m3-10-3 10 10-3" stroke="#fc6736" stroke-width="2.4" fill="none"/>'+end;
 return base+plate+'<path d="m40 47 46-27 35 14-45 27z" fill="#fff"/><path d="m76 61 45-27v15L76 76Z" fill="#527495"/><path d="m40 47 36 14v15L40 63Z" fill="#9bb6cb"/><path d="m105 69 41-24 28 12-41 24z" fill="#fff"/><path d="m105 69 28 12v11l-28-11z" fill="#9bb6cb"/><path d="m133 81 41-24v11l-41 24z" fill="#527495"/><path d="m53 49 31-18m-23 23 31-18m-24 4 25 10" fill="none" stroke="#7798b4"/><path d="m117 69 22-13m-13 18 22-13m-13 18 22-13" fill="none" stroke="#7798b4"/><path d="M102 39Q139 22 152 42" stroke="#fc6736" stroke-width="3" fill="none"/><path d="m144 38 8 4 2-8" stroke="#fc6736" stroke-width="3" fill="none"/>'+end;
}
function developmentStageContent(step){
 return `<div class="dev-stage-instruction"><h4>Co zrobić?</h4><p class="development-stage-action">${developmentEscape(step.action)}</p></div><div class="dev-stage-criterion"><h4>Kryterium wykonania</h4><p class="development-stage-success">${developmentEscape(step.success)}</p></div>`;
}
function renderDevelopmentPath(report){
 if(!report.path.length)return '';
 const step=report.path.find(item=>item.number===developmentState.stageNumber)||report.path[0];
 developmentState.stageNumber=step.number;
 return `<section class="development-path" id="development-path" data-focus-id="${developmentEscape(report.focus_id)}" data-task-id="${developmentEscape(report.focus_id)}" aria-labelledby="development-path-title">
 <div class="dev-path-head"><h3 id="development-path-title">Plan pracy</h3></div>
 <ol class="development-rail dev-stage-rail" role="tablist" aria-label="Kroki zadania">${report.path.map(item=>`<li class="development-step${item.number===step.number?' selected':''}" role="presentation" data-number="${item.number}" data-task-id="${developmentEscape(item.task_id)}"><button id="development-stage-${item.number}" class="dev-stage-tab" type="button" role="tab" data-development-stage="${item.number}" aria-selected="${item.number===step.number}" aria-controls="development-stage-panel" tabindex="${item.number===step.number?0:-1}"><span class="dev-stage-art">${editorialStageArt(report.suggestions.find(s=>s.id===report.focus_id)?.skill_id,item.number,item.task_id)}</span><span class="dev-stage-label"><span class="dev-stage-index">${item.number}</span><b>${developmentEscape(item.title)}</b></span></button></li>`).join('')}</ol>
 <section id="development-stage-panel" class="dev-stage-panel" data-number="${step.number}" data-task-id="${developmentEscape(step.task_id)}" role="tabpanel" aria-labelledby="development-stage-${step.number}" tabindex="0">${developmentStageContent(step)}</section>
 <div class="dev-stage-nav"><button id="development-stage-prev" class="secondary" type="button" data-development-stage-nav="prev" ${step.number===1?'disabled':''}><span aria-hidden="true">←</span> Wstecz</button><span id="development-stage-position" role="status">Krok ${step.number} z ${report.path.length}</span><button id="development-stage-next" class="secondary" type="button" data-development-stage-nav="next" ${step.number===report.path.length?'disabled':''}>Dalej <span aria-hidden="true">→</span></button><div class="dev-task-actions">${developmentAdd(report.suggestions.find(s=>s.id===report.focus_id))}</div></div>
 <details id="development-all-stages" class="dev-all-stages" ${developmentState.allStagesOpen?'open':''}><summary>Cała instrukcja</summary><ol>${report.path.map(item=>`<li class="development-full-step" data-number="${item.number}" data-task-id="${developmentEscape(item.task_id)}"><h4>${item.number}. ${developmentEscape(item.title)}</h4><p class="development-full-action">${developmentEscape(item.action)}</p><div class="dev-full-criterion"><b>Kryterium:</b><p class="development-full-success">${developmentEscape(item.success)}</p></div></li>`).join('')}</ol></details>
 <p class="dev-stage-note">Nawigacja nie zapisuje wykonania.</p>
 </section>`;
}
function developmentSwitchStage(number,focusTab=false){
 const report=developmentState.report,path=el('development-path'),panel=el('development-stage-panel');
 if(!report||!path||!panel||path.dataset.focusId!==report.focus_id||!Number.isInteger(number))return;
 const step=report.path.find(item=>item.number===number);
 if(!step)return;
 const active=document.activeElement;
 developmentState.stageNumber=step.number;
 panel.dataset.number=String(step.number);panel.dataset.taskId=step.task_id;panel.setAttribute('aria-labelledby','development-stage-'+step.number);panel.innerHTML=developmentStageContent(step);
 for(const tab of path.querySelectorAll('[data-development-stage]')){
  const selected=Number(tab.dataset.developmentStage)===step.number;
  tab.setAttribute('aria-selected',String(selected));tab.tabIndex=selected?0:-1;
  tab.closest('.development-step')?.classList.toggle('selected',selected);
 }
 const prev=el('development-stage-prev'),next=el('development-stage-next'),position=el('development-stage-position');
 if(prev)prev.disabled=step.number===1;
 if(next)next.disabled=step.number===report.path.length;
 if(position)position.textContent=`Krok ${step.number} z ${report.path.length}`;
 if(focusTab||active?.disabled)el('development-stage-'+step.number)?.focus({preventScroll:true});
}

function developmentCoverage(report){
 const width=(report.attempted/report.total_samples*100).toFixed(2);
 return `<div class="development-coverage" role="group" aria-label="Wykonane próby, nie punktacja">
  <div class="development-coverage-number"><strong>${report.attempted}</strong><span> / ${report.total_samples}</span></div><div class="development-coverage-caption">Wykonane próby</div><div class="development-coverage-track" aria-hidden="true"><i style="width:${width}%"></i></div></div>`;
}
function renderDevelopmentDetail(report){
 const focus=report.suggestions.find(s=>s.id===report.focus_id);
 return focus?renderDevelopmentFocus(focus,report)+renderDevelopmentPath(report):
 `<div class="development-empty"><h2 id="development-result-title" tabindex="-1">Nie ma zadań w tych warunkach.</h2><p>Spróbuj wydłużyć czas, zmienić obszar pracy lub uwzględnić zadania wykonywane na miejscu.</p></div>`;
}
function renderDevelopmentResult(report){
 const focus=report.suggestions.find(s=>s.id===report.focus_id);
 const basis=report.attempted?'Kierunki z wykonanych prób':'Poznawanie możliwości';
 const details=report.attempted?'':'Preferencje, nie potwierdzone mocne strony.';
 const map=focus&&typeof renderDevelopmentMap==='function'?renderDevelopmentMap(report):'';
 return `<div class="development-basis">${developmentCoverage(report)}<div class="development-basis-copy"><span class="development-basis-badge">${basis}</span>${details?`<p>${details}</p>`:''}</div><button class="secondary" id="development-assess">${report.attempted===report.total_samples?'Podsumowanie':report.attempted?'Uzupełnij próby':'Sprawdź się w krótkich próbach'} <span aria-hidden="true">→</span></button></div>
 <div class="dev-desk ${map?'':'dev-desk-empty'}">${map}<div id="development-detail">${renderDevelopmentDetail(report)}</div></div>
 <div class="development-footer"><details class="dev-method"><summary>Jak powstają propozycje?</summary><p class="development-footnote">${developmentEscape(report.note)}</p></details><button class="workspace-link" data-open-career>Ścieżki zawodowe →</button><button class="workspace-link" data-open-custom>Własne zadania →</button></div>`;
}
function renderDevelopment(focus=false){
 developmentWork.innerHTML=`<div class="development-layout">${renderDevelopmentFilters(developmentState.draft)}<div class="development-results" aria-label="Propozycje i ścieżka rozwoju"><div id="development-output" aria-live="polite">${developmentState.report?renderDevelopmentResult(developmentState.report):'<div class="development-loading" role="status">Przygotowuję kierunki rozwoju…</div>'}</div></div></div>`;
 if(focus)developmentFocus('#development-sector');
}
async function requestDevelopment(focus=false,focusId=null){
 developmentState.chosenFocusId=focusId;
 const previousFocus=developmentState.report?.focus_id;
 const retained=focusId!==null&&developmentState.report&&el('development-detail');
 const ticket=developmentTicket(), sentProfile=structuredClone(developmentState.draft), answers=developmentAnswers();
 if(!retained)developmentState.report=null;
 developmentState.loading=true;
 const output=developmentWork.querySelector('#development-output');
 const target=retained?el('development-detail'):output;
 target.innerHTML=`<div class="development-loading" role="status">${retained?'Wczytuję wybraną ścieżkę…':'Przygotowuję kierunki rozwoju…'}</div>`;
 const apply=el('development-apply');apply.disabled=true;
 let status=0;
 try{
  const endpoint='/api/development'+(focusId!==null?'?focus_id='+encodeURIComponent(focusId):'');
  const response=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload({profile:sentProfile,answers},{signal:ticket.signal})),signal:ticket.signal});
  status=response.status;await AivadirRevisionClient.check(response);
  if(!response.ok)throw new Error('Nie udało się przygotować propozycji. Sprawdź ustawienia i spróbuj ponownie.');
  const report=await response.json();
  if(!developmentCurrent(ticket))return;
  if(!validDevelopment(report)||(focusId!==null&&report.focus_id!==focusId))throw new Error('Serwer nie zwrócił prawidłowych propozycji.');
  if(!retained||previousFocus!==report.focus_id){developmentState.stageNumber=1;developmentState.allStagesOpen=false;}
  developmentState.report=report;
  output.innerHTML=renderDevelopmentResult(report);
  if(focus)developmentFocus('#development-result-title');
 }catch(error){
  if(!developmentCurrent(ticket))return;
  if(AivadirRevisionClient.isConflict(error)){target.innerHTML='<div class="development-empty"><h2>Zestaw prób się zmienił</h2><p role="status"></p><button class="secondary" id="development-save-draft">Otwórz Mój plan</button></div>';target.querySelector('[role=status]').textContent=error.message;el('development-save-draft').onclick=()=>viewPlan(true);return;}
  const outdated=focusId!==null&&status===422;
  target.innerHTML=`<div class="development-empty"><h2>${outdated?'Wybrana ścieżka nie jest dostępna.':'Nie udało się załadować kierunków.'}</h2><p role="status">${outdated?'Wczytaj aktualne propozycje dla swoich preferencji.':'Spróbuj ponownie. Twoje ustawienia są nadal dostępne.'}</p><button id="development-retry" class="secondary" ${!outdated&&focusId!==null?`data-focus-id="${developmentEscape(focusId)}"`:''}>${outdated?'Pokaż aktualne kierunki':'Spróbuj ponownie'}</button></div>`;
 }finally{
  if(developmentCurrent(ticket)){developmentState.loading=false;apply.disabled=false;}
 }
}
async function openDevelopment(origin=null){
 if(!catalog)return;
 const returning=origin&&typeof origin.id==='string'&&Object.hasOwn(catalog.tasks,origin.id)&&Number.isInteger(origin.stage)&&origin.stage>=1&&origin.stage<=3;
 const bridge=!returning&&developmentBridgeReturn&&window.AivadirExperiments?.isLinkedOpen?.()&&
  !developmentState.loading&&developmentState.report===developmentBridgeReturn.report&&
  developmentState.chosenFocusId===developmentState.report?.focus_id&&directionBridgeSignature()===developmentBridgeReturn.signature;
 developmentBridgeReturn=null;
 selectView('development');
 el('heading').textContent='Kierunek rozwoju';
 // Projects never changes the profile or answers. An immediate, verified
 // roundtrip can show precisely the already selected report without another POST.
 if(bridge){renderDevelopment(false);return;}
 developmentState.draft=developmentSource();developmentState.report=null;developmentState.chosenFocusId=null;developmentState.filtersOpen=false;developmentState.stageNumber=1;developmentState.allStagesOpen=false;
 renderDevelopment(false);
 const pending=requestDevelopment(Boolean(returning),returning?origin.id:null),sequence=developmentState.sequence;
 await pending;
 // Answers may have changed: reopen only an eligible, freshly returned
 // task. If the task vanished, requestDevelopment offers current directions.
 if(returning&&developmentVisible()&&developmentState.sequence===sequence&&developmentState.report?.focus_id===origin.id&&origin.stage!==1)developmentSwitchStage(origin.stage);
}
function changeDevelopmentDraft(){
 // Prevent an already displayed recommendation appearing to describe unsaved
 // inputs. A user must explicitly apply the new settings before a new request.
 developmentViewLeft();
 developmentState.report=null;developmentState.chosenFocusId=null;developmentBridgeReturn=null;
 const summary=el('development-filter-summary');if(summary)summary.textContent=developmentFilterSummary(developmentState.draft);
 const output=el('development-output');
 output.innerHTML='<div class="development-empty"><h2>Zaktualizowano preferencje</h2><p>Użyj „Pokaż kierunki”, aby otrzymać propozycje na podstawie tych ustawień.</p></div>';
 el('development-apply').disabled=false;
}
function applyDevelopment(){
 setDevelopmentFilterOpen(false);
 const summary=el('development-filter-summary');if(summary)summary.textContent=developmentFilterSummary(developmentState.draft);
 // Clicking Apply makes these explicit personal preferences available across
 // the workspace; no synthetic demo data become part of the actual profile.
 profile=structuredClone(developmentState.draft);
 showProfile();edit();
 requestDevelopment(true);
}
developmentWork.addEventListener('change',event=>{
 const target=event.target,d=developmentState.draft;if(!d)return;
 const property=({ 'development-sector':'sector','development-goal':'goal','development-minutes':'minutes','development-onsite':'onsite' })[target.id];
 if(property){d[property]=property==='onsite'?target.checked:property==='minutes'?Number(target.value):target.value;changeDevelopmentDraft();return;}
 if(target.id.startsWith('development-skill-')){
  const id=target.id.slice('development-skill-'.length);
  if(Object.hasOwn(d.skills,id)){d.skills[id]=target.value==='none'?null:Number(target.value);changeDevelopmentDraft();}
 }
});
developmentWork.addEventListener('click',event=>{
 const b=event.target.closest('button');
 if(!b||b.disabled)return;
 const d=developmentState.draft,topic=b.dataset.developmentTopic;
 if(topic&&d&&Object.hasOwn(catalog.topics,topic)){
  d.topics=d.topics.includes(topic)?d.topics.filter(v=>v!==topic):[...d.topics,topic];
  b.setAttribute('aria-pressed',String(d.topics.includes(topic)));changeDevelopmentDraft();return;
 }
 if(b.dataset.developmentStage){developmentSwitchStage(Number(b.dataset.developmentStage));return;}
 if(b.dataset.developmentStageNav){developmentSwitchStage(developmentState.stageNumber+(b.dataset.developmentStageNav==='next'?1:-1));return;}
 if(b.dataset.directionProject){
  const report=developmentState.report,item=report?.suggestions.find(s=>s.id===report.focus_id);
  if(!item||developmentState.loading||developmentState.chosenFocusId!==item.id||item.skill_id!==b.dataset.directionProject||
    !window.AivadirExperiments?.supportsFocus?.(item.skill_id))return;
  const signature=directionBridgeSignature();
  if(window.AivadirExperiments.open(item.skill_id))developmentBridgeReturn={report,signature};
  return;
 }
 if(b.dataset.directionSample){
  const report=developmentState.report, item=report?.suggestions.find(s=>s.id===report.focus_id);
  if(!item||developmentState.loading||!developmentSamples(item,report).some(s=>s.id===b.dataset.directionSample))return;
  openAssessmentSkill(item.skill_id,b.dataset.directionSample,{id:item.id,title:item.title,stage:developmentState.stageNumber});return;
 }
 if(b.hasAttribute('data-dev-jump-focus')){developmentFocus('#development-result-title');return;}
 if(b.hasAttribute('data-dev-jump-map')){developmentFocus('.dm-node[aria-pressed=true]');return;}
 if(b.id==='development-filter-toggle'){setDevelopmentFilterOpen(!developmentState.filtersOpen);return;}
 if(b.id==='development-apply'){applyDevelopment();return;}
 if(b.id==='development-explore'&&d){
  d.skills=Object.fromEntries(Object.keys(catalog.skills).map(id=>[id,null]));
  // Retain intentional preferences, but no self-declared levels.
  clearDevelopment();
  developmentState.draft=d;
  renderDevelopment(false);applyDevelopment();return;
 }
 if(b.id==='development-retry'){requestDevelopment(true,b.dataset.focusId||null);return;}
 if(b.id==='development-assess'){
  const report=developmentState.report;
  // Do not route a completed examination to a new exercise; this is the
  // same report of the current draft. Otherwise go directly to a missing
  // actual sample, preferably in the currently selected direction.
  if(report?.attempted===report?.total_samples&&report?.total_samples>0){
   selectView('assessment');showAssessmentReport();return;
  }
  const bank=questionBank?.samples;
  const preferred=report?.suggestions.find(item=>item.id===report.focus_id)?.skill_id;
  if(bank){
   const missing=Object.entries(bank).filter(([id])=>!Number.isInteger(assessmentAnswers.samples[id]));
   const next=missing.find(([,sample])=>sample.skill===preferred)||missing[0];
   if(next&&openAssessmentSkill(next[1].skill,next[0]))return;
   if(!missing.length){selectView('assessment');showAssessmentReport();return;}
  }
  showAssessment();return;
 }
 const focusId=b.dataset.developmentFocus;
 if(focusId&&developmentState.report?.suggestions.some(item=>item.id===focusId)){
  if(developmentState.report.focus_id===focusId&&!developmentState.loading&&el('development-result-title')){
   developmentState.chosenFocusId=focusId;
   const link=developmentWork.querySelector('[data-direction-project]');if(link)link.hidden=false;
   developmentFocus('#development-result-title');return;
  }
  requestDevelopment(true,focusId);return;
 }
 const id=b.dataset.developmentAdd;
 if(id&&developmentState.report?.suggestions.some(item=>item.id===id)&&Object.hasOwn(catalog.tasks,id)){
  if(isDemo){profile=structuredClone(developmentState.draft);showProfile();edit();}
  plan[id]??={done:false,due:null};plan[id].duty=true;viewPlan(true,id);
  el('heading').setAttribute('tabindex','-1');el('heading').focus();
 }
});
el('development-tab').onclick=openDevelopment;
document.addEventListener('click',event=>{
 if(event.target.closest('[data-open-development]'))openDevelopment();
});

developmentWork.addEventListener('keydown',event=>{
 const tab=event.target.closest('[data-development-stage]');
 if(!tab||!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
 const report=developmentState.report;if(!report)return;
 const n=Number(tab.dataset.developmentStage),count=report.path.length;
 const target=event.key==='Home'?1:event.key==='End'?count:event.key==='ArrowRight'?(n%count)+1:((n+count-2)%count)+1;
 event.preventDefault();developmentSwitchStage(target,true);
});
developmentWork.addEventListener('toggle',event=>{
 if(event.target.id==='development-all-stages'&&event.target.isConnected&&event.target.closest('#development-path')?.dataset.focusId===developmentState.report?.focus_id)developmentState.allStagesOpen=event.target.open;
},true);
