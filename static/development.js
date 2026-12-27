'use strict';

// The direction view is server-authoritative, voluntary and personal. The demo
// is never submitted as a real profile or as evidence for recommendations.
const developmentWork = el('development-workspace');
const developmentState = {draft:null,report:null,sequence:0,controller:null,loading:false,filtersOpen:false};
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
 developmentState.draft=null;developmentState.report=null;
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
function renderDevelopmentFilters(d){
 const levels={none:'Nie wiem',0:'Zaczynam',1:'Z pomocą',2:'Samodzielnie',3:'Uczę innych'};
 const minutes={15:'15 minut',30:'30 minut',45:'45 minut',60:'1 godzina',[d.minutes]:d.minutes+' min'};
 return `<aside class="development-filter" aria-label="Moje warunki rozwoju">
 <div class="development-filter-head"><div><h2>Moje preferencje</h2><p>Ustaw własne warunki. Samoopis jest opcjonalny.</p></div><button id="development-filter-toggle" class="secondary" aria-controls="development-filter-fields" aria-expanded="${developmentState.filtersOpen}">${developmentState.filtersOpen?'Zwiń':'Edytuj'}</button></div><div id="development-filter-fields" class="development-filter-fields ${developmentState.filtersOpen?'':'filters-closed'}">
 ${developmentSelect('development-sector',catalog.sectors,d.sector,'Obszar pracy')}
 ${developmentSelect('development-goal',catalog.goals,d.goal,'Mój cel')}
 <fieldset><legend>Zainteresowania</legend><div class="chips">${Object.entries(catalog.topics).map(([v,name])=>`<button type="button" data-development-topic="${developmentEscape(v)}" aria-pressed="${d.topics.includes(v)}">${developmentEscape(name)}</button>`).join('')}</div></fieldset>
 ${developmentSelect('development-minutes',minutes,d.minutes,'Czas na jedno zadanie')}
 <label class="check"><input type="checkbox" id="development-onsite" ${d.onsite?'checked':''}>Mogę wykonywać zadania na miejscu</label>
 <details id="development-self-report"><summary>Jakie mam umiejętności? <small>Opcjonalnie</small></summary><p>Samoopis pomaga dobrać zadania do wypróbowania, ale nie potwierdza mocnych stron. Zostaw „Nie wiem”, jeśli nie chcesz odpowiadać.</p>
 ${Object.entries(catalog.skills).map(([id,name])=>developmentSelect('development-skill-'+id,levels,d.skills[id]??'none',name)).join('')}</details>
 <button class="primary" id="development-apply">Pokaż kierunki <span aria-hidden="true">→</span></button>
 <button class="text-btn" id="development-explore">Pokaż bez samoopisu</button></div>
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
 fields.classList.toggle('filters-closed',!open);
 toggle.setAttribute('aria-expanded',String(open));toggle.textContent=open?'Zwiń':'Edytuj';
}
function developmentEvidenceCount(item){
 return item.attempted?`<span class="development-count"><strong>${item.correct} / ${item.attempted}</strong> trafnych</span><span class="development-count">${item.attempted} / ${item.total} prób obszaru</span>`:
 `<span class="development-count">Brak rozwiązanych prób obszaru</span>`;
}
function renderDevelopmentFocus(item){
 const extraEvidence=item.evidence_note!==item.reason;
 const evidenceCount=developmentEvidenceCount(item);
 return `<article class="development-focus" data-direction-id="${developmentEscape(item.id)}" data-category="${developmentEscape(item.category)}">
 <div class="development-focus-copy"><div class="development-tagline"><span class="eyebrow">Wybrany kierunek</span>${developmentCardBasis(item)}</div>
 <h2 tabindex="-1" id="development-result-title">${developmentEscape(item.direction)}</h2>
 <div class="development-task-name"><small>Proponowane zadanie</small><h3>${developmentEscape(item.title)}</h3><span class="meta">${developmentStats(item)}</span></div>
 <p class="development-action">${developmentEscape(item.action)}</p>
 ${developmentAdd(item)}</div><figure class="development-image art">${developmentIllustration(item)}<figcaption>${developmentEscape(item.area)} · ilustracja przykładowa</figcaption></figure>
 <div class="development-evidence"><div class="focus-evidence"><div class="focus-evidence-counts">${evidenceCount}</div>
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
function renderDevelopmentPath(report){
 if(!report.path.length)return '';
 return `<section class="development-path" id="development-path" aria-labelledby="development-path-title">
 <div class="development-section-title"><div><h2 id="development-path-title">Od zadania do rozwoju</h2><p>Trzy kroki dla wybranej ścieżki</p></div><span class="development-total">Wykonujesz we własnym tempie</span></div>
 <ol class="development-rail">${report.path.map(step=>`<li class="development-step"><div class="development-step-visual"><span class="development-number">${step.number}</span>${developmentStepArt(step.number)}</div><div class="development-step-copy"><h3>${developmentEscape(step.title)}</h3><p>${developmentEscape(step.action)}</p><details><summary>Jak sprawdzić wykonanie?</summary><p>${developmentEscape(step.success)}</p></details></div></li>`).join('')}</ol>
 </section>`;
}
function renderDevelopmentSuggestions(items){
 if(!items.length)return '';
 return `<section class="development-alternatives"><div class="development-section-title"><div><h2>Pozostałe zadania</h2><p>Wybierz inną ścieżkę lub dodaj zadanie bezpośrednio do planu.</p></div><span class="development-total">${items.length} ${({one:'propozycja',few:'propozycje',many:'propozycji',other:'propozycje'})[new Intl.PluralRules('pl').select(items.length)]}</span></div><div class="development-list">
 ${items.map(item=>`<article class="development-suggestion" data-direction-id="${developmentEscape(item.id)}" data-category="${developmentEscape(item.category)}">
 <div class="development-alternative-head"><div class="development-alternative-art">${developmentIllustration(item)}</div><div>${developmentCardBasis(item)}<h3>${developmentEscape(item.title)}</h3><p>${developmentEscape(item.direction)}</p><div class="meta">${developmentStats(item)}</div></div></div>
 <div class="development-option-actions"><button class="secondary" data-development-focus="${developmentEscape(item.id)}">Zobacz ścieżkę</button>${developmentAdd(item)}</div></article>`).join('')}</div></section>`;
}
function developmentCoverage(report){
 const width=(report.attempted/report.total_samples*100).toFixed(2);
 return `<div class="development-coverage" role="group" aria-label="Wykonane próby, nie punktacja">
  <div class="development-coverage-number"><strong>${report.attempted}</strong><span> / ${report.total_samples}</span></div><div class="development-coverage-caption">Wykonane próby</div><div class="development-coverage-track" aria-hidden="true"><i style="width:${width}%"></i></div></div>`;
}
function renderDevelopmentDetail(report){
 const focus=report.suggestions.find(s=>s.id===report.focus_id);
 return focus?renderDevelopmentFocus(focus)+renderDevelopmentPath(report)+renderDevelopmentSuggestions(report.suggestions.filter(v=>v.id!==focus.id)):
 `<div class="development-empty"><h2 id="development-result-title" tabindex="-1">Nie ma zadań w tych warunkach.</h2><p>Spróbuj wydłużyć czas, zmienić obszar pracy lub uwzględnić zadania wykonywane na miejscu.</p></div>`;
}
function renderDevelopmentResult(report){
 const focus=report.suggestions.find(s=>s.id===report.focus_id);
 const basis=report.attempted?'Kierunki z wykonanych prób':'Poznawanie możliwości';
 const details=report.attempted?'Sugestie z prób i Twoich preferencji, nie ocena osobowości.':'To eksploracja na podstawie preferencji, nie potwierdzone mocne strony.';
 const map=focus&&typeof renderDevelopmentMap==='function'?renderDevelopmentMap(report):'';
 return `<div class="development-basis">${developmentCoverage(report)}<div class="development-basis-copy"><span class="development-basis-badge">${basis}</span><p>${details}</p></div><button class="secondary" id="development-assess">${report.attempted?'Uzupełnij próby':'Sprawdź się w krótkich próbach'} <span aria-hidden="true">→</span></button></div>
 ${map}<div id="development-detail">${renderDevelopmentDetail(report)}</div>
 <div class="development-footer"><p class="development-footnote">${developmentEscape(report.note)}</p><button class="secondary" data-open-custom>Własne zadania →</button></div>`;
}
function renderDevelopment(focus=false){
 developmentWork.innerHTML=`<div class="development-layout">${renderDevelopmentFilters(developmentState.draft)}<div class="development-results" aria-label="Propozycje i ścieżka rozwoju"><div id="development-output" aria-live="polite">${developmentState.report?renderDevelopmentResult(developmentState.report):'<div class="development-loading" role="status">Przygotowuję kierunki rozwoju…</div>'}</div></div></div>`;
 if(focus)developmentFocus('#development-sector');
}
async function requestDevelopment(focus=false,focusId=null){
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
  const response=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({profile:sentProfile,answers}),signal:ticket.signal});
  status=response.status;
  if(!response.ok)throw new Error('Nie udało się przygotować propozycji. Sprawdź ustawienia i spróbuj ponownie.');
  const report=await response.json();
  if(!developmentCurrent(ticket))return;
  if(!validDevelopment(report)||(focusId!==null&&report.focus_id!==focusId))throw new Error('Serwer nie zwrócił prawidłowych propozycji.');
  developmentState.report=report;
  output.innerHTML=renderDevelopmentResult(report);
  if(focus)developmentFocus('#development-result-title');
 }catch(error){
  if(!developmentCurrent(ticket))return;
  const outdated=focusId!==null&&status===422;
  target.innerHTML=`<div class="development-empty"><h2>${outdated?'Wybrana ścieżka nie jest dostępna.':'Nie udało się załadować kierunków.'}</h2><p role="status">${outdated?'Wczytaj aktualne propozycje dla swoich preferencji.':'Spróbuj ponownie. Twoje ustawienia są nadal dostępne.'}</p><button id="development-retry" class="secondary" ${!outdated&&focusId!==null?`data-focus-id="${developmentEscape(focusId)}"`:''}>${outdated?'Pokaż aktualne kierunki':'Spróbuj ponownie'}</button></div>`;
 }finally{
  if(developmentCurrent(ticket)){developmentState.loading=false;apply.disabled=false;}
 }
}
function openDevelopment(){
 if(!catalog)return;
 selectView('development');
 el('heading').textContent='Kierunek rozwoju';
 developmentState.draft=developmentSource();developmentState.report=null;developmentState.filtersOpen=false;
 renderDevelopment(false);requestDevelopment(false);
}
function changeDevelopmentDraft(){
 // Prevent an already displayed recommendation appearing to describe unsaved
 // inputs. A user must explicitly apply the new settings before a new request.
 developmentViewLeft();
 developmentState.report=null;
 const output=el('development-output');
 output.innerHTML='<div class="development-empty"><h2>Zaktualizowano preferencje</h2><p>Użyj „Pokaż kierunki”, aby otrzymać propozycje na podstawie tych ustawień.</p></div>';
 el('development-apply').disabled=false;
}
function applyDevelopment(){
 setDevelopmentFilterOpen(false);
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
 if(b.id==='development-assess'){showAssessment();return;}
 const focusId=b.dataset.developmentFocus;
 if(focusId&&developmentState.report?.suggestions.some(item=>item.id===focusId)){
  if(developmentState.report.focus_id===focusId&&!developmentState.loading&&el('development-result-title')){
   developmentFocus('#development-result-title');return;
  }
  requestDevelopment(true,focusId);return;
 }
 const id=b.dataset.developmentAdd;
 if(id&&developmentState.report?.suggestions.some(item=>item.id===id)&&Object.hasOwn(catalog.tasks,id)){
  if(isDemo){profile=structuredClone(developmentState.draft);showProfile();edit();}
  plan[id]??={done:false,due:null};plan[id].duty=true;viewPlan(true);
  el('heading').setAttribute('tabindex','-1');el('heading').focus();
 }
});
el('development-tab').onclick=openDevelopment;
document.addEventListener('click',event=>{
 if(event.target.closest('[data-open-development]'))openDevelopment();
});
