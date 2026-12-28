'use strict';
// Career exploration is personal and voluntary. No occupational ranking,
// predicted suitability, or automatic task assignment is computed here.
const careerWork=el('career-workspace');
const careerPathIds=['process-analysis','quality-control','production-preparation','energy-monitoring','logistics-operations','technical-documentation','shift-coordination'];
const careerSkills=new Set(['diagnosis','precision','planning','handover','systems']);
const careerSupport=new Set(['supported','partial','review','missing']);
const careerState={sequence:0,controller:null,report:null,source:null,pathId:null,exerciseId:null,activityIndex:null,comparison:newCareerComparison()};
const careerEsc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function careerViewLeft(){
 careerState.sequence++;careerState.controller?.abort();careerState.controller=null;
 // Never reuse results as if they described newly edited inputs.
 careerState.report=null;careerState.source=null;careerState.activityIndex=null;careerState.comparison=newCareerComparison();careerWork.replaceChildren();
}
function clearCareer(){careerViewLeft();careerState.pathId=null;careerState.exerciseId=null;}
function careerSource(){
 return {profile:isDemo?emptyProfile():structuredClone(profile),answers:isDemo?{behavior:{},samples:{}}:structuredClone(assessmentAnswers)};
}
function validCareer(data,source,bank){
 const texts=a=>Array.isArray(a)&&a.every(s=>typeof s==='string');
 const validCount=s=>Number.isInteger(s.correct)&&Number.isInteger(s.attempted)&&Number.isInteger(s.total)&&s.total>0&&s.total<=100&&0<=s.correct&&s.correct<=s.attempted&&s.attempted<=s.total;
 if(!data||data.version!=='career.v1'||typeof data.bank_version!=='string'||data.bank_version!==bank?.bank_version||!bank?.samples||!bank?.capabilities||typeof data.note!=='string'||!Array.isArray(data.paths)||data.paths.length!==careerPathIds.length)return false;
 const seenEvidence=new Map();
 return data.paths.every((p,i)=>{
  if(!p||p.id!==careerPathIds[i]||!['title','summary','evidence_note','next_step'].every(k=>typeof p[k]==='string')||!['roles','activities','interests','preferences'].every(k=>texts(p[k]))||!p.roles.length||p.activities.length!==3||!Array.isArray(p.skills)||!p.skills.length||p.skills.length>5||!Array.isArray(p.exercises))return false;
  const skills=new Set(),exercises=new Set();
  return p.skills.every(s=>{
   if(!s||!careerSkills.has(s.id)||skills.has(s.id)||typeof s.label!=='string'||typeof s.primary!=='boolean'||!careerSupport.has(s.support)||!validCount(s))return false;
   const cases=Object.entries(bank.samples).filter(([,sample])=>sample.skill===s.id);
   const attempted=cases.filter(([id])=>Number.isInteger(source.answers.samples[id])).length;
   const support=s.total>=2&&s.correct===s.total?'supported':s.correct?'partial':s.attempted?'review':'missing';
   if(s.total!==cases.length||s.attempted!==attempted||s.support!==support||s.label!==bank.capabilities[s.id]?.label)return false;
   const evidence=[s.attempted,s.correct,s.total,s.support].join(':');
   if(seenEvidence.has(s.id)&&seenEvidence.get(s.id)!==evidence)return false;
   seenEvidence.set(s.id,evidence);skills.add(s.id);return true;
  })&&p.exercises.every(e=>{
   if(!e||!Object.hasOwn(catalog.tasks,e.id)||exercises.has(e.id)||!['title','action','success'].every(k=>typeof e[k]==='string')||typeof e.eligible!=='boolean'||typeof e.onsite!=='boolean'||!Number.isInteger(e.minutes)||e.minutes<1||!texts(e.blockers)||e.eligible!==(e.blockers.length===0))return false;
   const task=catalog.tasks[e.id];
   if(e.title!==task.duty||e.minutes!==task.minutes||e.onsite!==task.onsite||e.action!==task.next_step||e.success!==task.success)return false;
   if(e.eligible&&(e.minutes>source.profile.minutes||(e.onsite&&!source.profile.onsite)))return false;
   exercises.add(e.id);return true;
  });
 });
}
function careerFocus(selector){
 const el=careerWork.querySelector(selector);if(!el)return;
 el.focus({preventScroll:true});
 if(el.getBoundingClientRect().top<0||el.getBoundingClientRect().bottom>innerHeight)el.scrollIntoView({block:'nearest'});
}
function openCareer(){
 if(!catalog)return;
 selectView('career');
 el('heading').textContent='Ścieżki zawodowe';
 requestCareer();
}
async function requestCareer(){
 if(careerWork.hidden)return;
 careerViewLeft();const ticket=careerState.sequence;
 const controller=new AbortController();careerState.controller=controller;
 const source=careerSource();
 careerWork.innerHTML='<div class="career-loading" role="status">Przygotowuję przykłady ścieżek zawodowych…</div>';
 try{
  let bank=questionBank;
  if(!bank){
   const bankResponse=await fetch('/api/assessment',{signal:controller.signal});
   if(!bankResponse.ok)throw Error('bank');
   bank=await bankResponse.json();
  }
  if(careerWork.hidden||ticket!==careerState.sequence||controller.signal.aborted)return;
  const response=await fetch('/api/career-exploration',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(await AivadirRevisionClient.payload(source,{bank,signal:controller.signal})),signal:controller.signal});
  await AivadirRevisionClient.check(response);
  if(!response.ok)throw Error('response');
  const data=await response.json();
  if(careerWork.hidden||ticket!==careerState.sequence||controller.signal.aborted)return;
  if(!validCareer(data,source,bank))throw Error('format');
  careerState.source=source;careerState.report=data;renderCareer();
 }catch(error){
  if(careerWork.hidden||ticket!==careerState.sequence||controller.signal.aborted)return;
  if(AivadirRevisionClient.isConflict(error)){careerWork.innerHTML='<div class="career-loading"><h2>Zestaw prób się zmienił</h2><p role="status"></p><button class="secondary" id="career-save-draft">Otwórz Mój plan</button></div>';careerWork.querySelector('[role=status]').textContent=error.message;el('career-save-draft').onclick=()=>viewPlan(true);return;}
  careerWork.innerHTML='<div class="career-loading"><h2>Nie udało się wczytać ścieżek.</h2><p role="status">Twój profil, próby i plan są bez zmian.</p><button class="secondary" id="career-retry">Spróbuj ponownie</button></div>';
 }
}
function careerPrimary(path){return (path.skills.find(s=>s.primary)||path.skills[0]).id;}
function careerArt(path){
 const item={skill_id:careerPrimary(path),id:path.exercises[0]?.id||''};
 return editorialTaskPlate(item);
}
function careerContext(source){
 const p=source.profile;
 return [catalog.sectors[p.sector],catalog.goals[p.goal],p.minutes+' min',p.onsite?'Także na miejscu':'Zdalnie'].filter(Boolean).map(careerEsc).join(' · ');
}
// Concise labels for the versioned teaching examples, never a rank or score.
const careerShortPaths={
 'process-analysis':'Analiza procesów','quality-control':'Kontrola jakości',
 'production-preparation':'Przygotowanie produkcji','energy-monitoring':'Energia i OZE',
 'logistics-operations':'Logistyka','technical-documentation':'Dokumentacja',
 'shift-coordination':'Koordynacja zmiany'
};
const careerShortActivities={
 'process-analysis':['Porównuj czasy','Obserwuj proces','Zapisuj fakty'],
 'quality-control':['Sprawdzaj wymiary','Zapisuj odchylenia','Wyodrębniaj próbki'],
 'production-preparation':['Kompletuj części','Porównuj ilości','Kontroluj zestaw'],
 'energy-monitoring':['Porównuj odczyty PV','Bilansuj energię','Wskazuj odchylenia'],
 'logistics-operations':['Porównuj ruchy','Obliczaj różnice','Planuj przeliczenie'],
 'technical-documentation':['Porządkuj kroki','Określaj kryteria','Sprawdzaj instrukcje'],
 'shift-coordination':['Zbieraj informacje','Przekazuj zadania','Wskazuj wątpliwości']
};
const careerTaskPrompt={
 line:'Porównaj cykle i zapisz hipotezę.',quality:'Przygotuj kartę wymiarów.',
 bench:'Skompletuj makietę z opiekunem.',solar:'Narysuj wykresy uzysku.',
 ev:'Ułóż plan ładowania.',stock:'Przygotuj arkusz ruchów.',
 brief:'Przeprowadź krótką odprawę.',guide:'Przygotuj ilustrowaną instrukcję.'
};
function careerPathButton(path,selected){
 return '<button type="button" class="career-path-button'+(selected?' selected':'')+'" data-career-path="'+careerEsc(path.id)+'" aria-label="'+careerEsc(path.title)+'" aria-pressed="'+selected+'"><span class="career-path-title">'+careerEsc(careerShortPaths[path.id]||path.title)+'</span><span class="career-path-arrow" aria-hidden="true">→</span></button>';
}
function careerEvidence(s){
 // Decorative marks summarize exact counts from API, not answer order.
 const marks=Array.from({length:s.total},(_,i)=>'<i class="'+(i<s.correct?'correct':i<s.attempted?'review':'missing')+'">'+(i<s.correct?'✓':i<s.attempted?'×':'·')+'</i>').join('');
 const label=s.attempted?'Trafne '+s.correct+'/'+s.attempted+' · Próby '+s.attempted+'/'+s.total:'Próby 0/'+s.total;
 return '<div class="career-evidence" data-skill-id="'+careerEsc(s.id)+'" data-attempted="'+s.attempted+'" data-correct="'+s.correct+'" data-total="'+s.total+'" data-support="'+careerEsc(s.support)+'"><b>'+careerEsc(s.label)+'</b><span class="career-count-marks" aria-hidden="true">'+marks+'</span><span class="career-count-label">'+careerEsc(label)+'</span></div>';
}
const careerTextList=(values,empty)=>values.length?'<ul>'+values.map(v=>'<li>'+careerEsc(v)+'</li>').join('')+'</ul>':'<p class="career-muted">'+careerEsc(empty)+'</p>';
function careerActivities(path){
 const labels=careerShortActivities[path.id]||path.activities;
 return '<div class="career-activity-strip">'+path.activities.map((activity,i)=>{
  const scene=typeof careerActivityArt==='function'?careerActivityArt(path.id,i):'';
  const illustration=scene||editorialStageArt(careerPrimary(path),i+1);
  return '<button class="career-activity" type="button" data-career-activity="'+i+'" aria-label="'+careerEsc(activity)+'" aria-expanded="false" aria-controls="career-activity-detail"><span class="career-activity-art">'+illustration+'</span><span class="career-activity-label">'+careerEsc(labels[i]||activity)+' <span aria-hidden="true">+</span></span></button>';
 }).join('')+'</div><div id="career-activity-detail" class="career-activity-detail" role="status" hidden></div>';
}
function careerExerciseButton(e,selected){
 const planned=Object.hasOwn(plan,e.id);
 return '<button type="button" class="career-exercise'+(selected?' selected':'')+'" data-career-exercise="'+careerEsc(e.id)+'" data-exercise-id="'+careerEsc(e.id)+'" data-eligible="'+e.eligible+'" aria-pressed="'+selected+'"><span><b>'+careerEsc(e.title)+'</b><small>'+e.minutes+' min · '+(e.onsite?'Na miejscu':'Także zdalnie')+'</small></span><span class="career-exercise-state">'+(planned?'W planie':e.eligible?'Dostępne':'Poza warunkami')+' <span aria-hidden="true">→</span></span></button>';
}
function careerPracticeDetail(p){
 const item=p.exercises.find(e=>e.id===careerState.exerciseId)||p.exercises[0];
 careerState.exerciseId=item?.id||null;
 if(!item)return '<div id="career-practice-detail"><p>'+careerEsc(p.next_step)+'</p></div>';
 const planned=Object.hasOwn(plan,item.id);
 return '<div id="career-practice-detail" data-exercise-id="'+careerEsc(item.id)+'"><p class="career-short-prompt">'+careerEsc(careerTaskPrompt[item.id]||item.title)+'</p>'+
 (!item.eligible?'<div class="career-blockers"><b>Poza Twoimi warunkami:</b> '+item.blockers.map(careerEsc).join(' · ')+'</div>':'')+
 '<div class="career-practice-foot">'+((item.eligible||planned)?'<button class="primary" data-career-add="'+careerEsc(item.id)+'">'+(planned?'Zobacz w planie':'Dodaj do planu')+' <span aria-hidden="true">→</span></button>':'<button class="secondary" data-career-preferences>Zmień warunki ćwiczeń</button>')+'</div>'+
 '<details id="career-practice-instructions"><summary>Instrukcja i kryterium</summary><div class="career-practice-copy"><div><h4>Co zrobić?</h4><p>'+careerEsc(item.action)+'</p></div><div><h4>Jak sprawdzić wynik?</h4><p>'+careerEsc(item.success)+'</p></div></div></details>'+
 '<details id="career-next-step"><summary>Sugerowany pierwszy krok</summary><p>'+careerEsc(p.next_step)+'</p></details></div>';
}
function careerDetail(p){
 const roles=p.roles.map(r=>'<li>'+careerEsc(r)+'</li>').join('');
 const rows=p.skills.map(careerEvidence).join('');
 const exercise=p.exercises.find(e=>e.id===careerState.exerciseId)||p.exercises[0];
 return '<article id="career-detail" data-path-id="'+careerEsc(p.id)+'" aria-labelledby="career-path-title"><div class="career-hero"><div><span class="career-kicker">Przykładowy kierunek</span><h2 id="career-path-title">'+careerEsc(p.title)+'</h2><p class="career-main-role">'+careerEsc(p.roles[0])+'</p><details id="career-role-detail"><summary>Inne role i opis</summary><ul>'+roles+'</ul><p>'+careerEsc(p.summary)+'</p></details></div><figure class="career-art">'+careerArt(p)+'</figure></div>'+
 '<section class="career-activities" aria-labelledby="career-activities-heading"><h3 id="career-activities-heading">Codzienna praca <span>· wybierz ilustrację</span></h3>'+careerActivities(p)+'</section>'+
 '<div class="career-two-columns"><section class="career-evidence-panel" aria-labelledby="career-evidence-heading"><h3 id="career-evidence-heading">Twoje próby</h3>'+rows+
 '<div class="career-legend" aria-hidden="true"><span><i class="correct">✓</i>Trafna</span><span><i class="review">×</i>Do powtórki</span><span><i class="missing">·</i>Brak próby</span></div><p class="career-evidence-note">To nie ocena przydatności do zawodu.</p></section>'+
 '<section class="career-practice" aria-labelledby="career-practice-title"><h3 id="career-practice-title">Wypróbuj zadanie</h3>'+
 (p.exercises.length?'<div class="career-exercise-list" aria-label="Wybierz ćwiczenie">'+p.exercises.map(e=>careerExerciseButton(e,e.id===exercise?.id)).join('')+'</div>'+careerPracticeDetail(p):careerPracticeDetail(p))+
 '</section></div>'+
 '<details class="career-context" id="career-context"><summary>Preferencje i niewiadome <span>Zainteresowania: '+p.interests.length+' · Deklaracje: '+p.preferences.length+'</span></summary><div class="career-context-grid"><div id="career-interests"><h4>Zainteresowania dotyczące obszaru</h4>'+careerTextList(p.interests,'Brak zadeklarowanych zainteresowań dla tego obszaru.')+'</div><div id="career-preferences"><h4>Twoje preferencje (samoopis)</h4>'+careerTextList(p.preferences,'Nie podano dodatkowych preferencji.')+'</div></div>'+
 '<div class="career-unknowns"><h4>Czego jeszcze nie wiemy?</h4><p>'+careerEsc(p.evidence_note)+'</p><p>Krótka próbka pracy nie mówi, czy masz kwalifikacje, doświadczenie lub predyspozycje do danego zawodu.</p></div></details>'+
 '</article>';
}
/* A comparison is voluntary and kept only in the open career view. Both
   columns come from the same validated server report, in the same context.
   It compares the work; it neither scores people nor orders career paths. */
function newCareerComparison(){return {open:false,pair:[null,null],view:'activities',example:0};}
const comparisonLenses={activities:'Czynności',exercises:'Ćwiczenia',skills:'Obszary prób'};
const comparisonPositions=['Pierwsza ścieżka','Druga ścieżka'];
const comparisonSides=['A','B'];
const ccSelectorTitle=p=>p.id==='production-preparation'?'Produkcja i montaż':ccShort(p);
function careerComparePath(side){
 return careerState.report?.paths.find(path=>path.id===careerState.comparison.pair[side])||null;
}
function careerCompareSelect(side){
 const c=careerState.comparison,other=c.pair[1-side],paths=careerState.report.paths;
 return `<label class="cc-selector" data-side="${side}"><span><i aria-hidden="true">${comparisonSides[side]}</i>${comparisonPositions[side]}</span><select id="career-compare-${side}" data-compare-side="${side}">${c.pair[side]?'':'<option value="" selected disabled>Wybierz drugi obszar…</option>'}${paths.map(p=>`<option value="${careerEsc(p.id)}" ${p.id===c.pair[side]?'selected':''} ${p.id===other?'disabled':''}>${careerEsc(ccSelectorTitle(p))}</option>`).join('')}</select></label>`;
}
function ccShort(p){return careerShortPaths[p.id]||p.title;}
function ccArt(p,n){return typeof careerActivityArt==='function'?careerActivityArt(p.id,n):editorialStageArt(careerPrimary(p),n+1);}
function ccColumnHead(p,side){
 return `<div class="cc-path-head"><span class="cc-letter" aria-hidden="true" data-side="${side}">${comparisonSides[side]}</span><div><h4>${careerEsc(ccShort(p))}</h4><p>${careerEsc(p.roles[0])}</p></div></div>`;
}
function ccActivities(paths){
 const c=careerState.comparison,n=c.example;
 return `<section class="cc-content" aria-labelledby="cc-activity-title"><div class="cc-section-head"><h3 id="cc-activity-title">Jak wygląda praca?</h3>
 <div class="cc-stepper" role="group" aria-label="Wybierz parę przykładowych czynności"><span>Przykład</span>${[0,1,2].map(i=>`<button type="button" aria-pressed="${n===i}" data-compare-example="${i}" aria-label="Przykład ${i+1} z 3">${i+1}</button>`).join('')}</div></div>
 <div class="cc-columns cc-works">${paths.map((p,i)=>`<figure class="cc-work" data-compare-path="${careerEsc(p.id)}">${ccColumnHead(p,i)}<div class="cc-illustration">${ccArt(p,n)}</div><figcaption>${careerEsc(p.activities[n])}</figcaption></figure>`).join('')}</div></section>`;
}
function ccExercises(paths){
 const shared=paths[0].exercises.filter(a=>paths[1].exercises.some(b=>a.id===b.id)).length;
 const overlap=shared?('Wspólne ćwiczenia: '+shared+'.'):'Inne ćwiczenia w obu ścieżkach.';
 return `<section class="cc-content" aria-labelledby="cc-ex-title"><div class="cc-section-head"><h3 id="cc-ex-title">Co możesz przećwiczyć?</h3><span class="cc-overlap">${overlap}</span></div>
 <div class="cc-columns cc-exercises">${paths.map((p,i)=>`<div class="cc-ex-path" data-compare-path="${careerEsc(p.id)}">${ccColumnHead(p,i)}
 ${p.exercises.length?`<ul>${p.exercises.map(e=>`<li data-compare-ex-id="${careerEsc(e.id)}" data-eligible="${e.eligible}"><button type="button" data-compare-open-ex="${careerEsc(e.id)}" data-origin-path="${careerEsc(p.id)}" aria-label="Otwórz ćwiczenie: ${careerEsc(e.title)}, ${careerEsc(ccShort(p))}"><span>${careerEsc(e.title)}</span><i aria-hidden="true">→</i></button><div class="cc-where"><b>${e.minutes} min</b><span>${e.onsite?'Na miejscu':'Także zdalnie'}</span></div>
 <p class="cc-availability ${e.eligible?'can':'blocked'}">${e.eligible?'W Twoich warunkach':'Poza warunkami: '+e.blockers.map(careerEsc).join(' · ')}</p></li>`).join('')}</ul>`:'<p>Brak przykładu w katalogu.</p>'}
 </div>`).join('')}</div></section>`;
}
function ccSkills(paths){
 // Presence in the teaching catalogue, not aptitude or similarity scores.
 const ids=[...careerSkills].filter(id=>paths.some(p=>p.skills.some(s=>s.id===id)));
 return `<section class="cc-content" aria-labelledby="cc-skill-title"><div class="cc-section-head"><h3 id="cc-skill-title">Czego dotyczą ćwiczenia?</h3></div>
 <table class="cc-skills"><caption class="sr-only">Obszary prób w dwóch wybranych ścieżkach</caption><thead><tr><th scope="col">Obszar prób</th>${paths.map((p,i)=>`<th scope="col"><i class="cc-letter" aria-hidden="true" data-side="${i}">${comparisonSides[i]}</i><span>${careerEsc(ccShort(p))}</span></th>`).join('')}</tr></thead>
 <tbody>${ids.map(id=>{const combined=paths.map(p=>p.skills.find(s=>s.id===id));return `<tr data-compare-skill="${careerEsc(id)}"><th scope="row">${careerEsc(combined.find(Boolean).label)}</th>${combined.map(s=>`<td data-in-catalog="${Boolean(s)}"><span aria-hidden="true" class="${s?'in':'out'}">${s?'●':'—'}</span><span class="sr-only">${s?'Ten obszar występuje w ćwiczeniach.':'Ta ścieżka nie ma ćwiczeń z tego obszaru.'}</span></td>`).join('')}</tr>`}).join('')}</tbody></table>
 <p class="cc-note"><span aria-hidden="true">●</span> Obszar występuje w ćwiczeniach. To nie wymagania zawodowe.</p></section>`;
}
function ccEmpty(first){
 return `<div class="cc-empty"><div class="cc-empty-art" aria-hidden="true">${ccArt(first,0)}</div><div><h3>Z czym porównać ten obszar?</h3><p>Wybierz drugą ścieżkę powyżej.</p></div></div>`;
}
function ccPanel(){
 const c=careerState.comparison,a=careerComparePath(0),b=careerComparePath(1);
 if(!a)return '';
 const paths=[a,b];
 return `<div class="cc-intro"><div><h2 id="career-compare-heading" tabindex="-1">Porównaj dwa rodzaje pracy</h2><p>Sprawdź, co robi się na co dzień i czego możesz spróbować.</p></div>
 <button type="button" class="cc-back" id="career-compare-close"><span aria-hidden="true">←</span> Wróć do ścieżki</button></div>
 <div class="cc-selectors">${careerCompareSelect(0)}${careerCompareSelect(1)}</div>
 ${!b?ccEmpty(a):`<div class="cc-lenses" role="group" aria-label="Zakres porównania">${Object.entries(comparisonLenses).map(([v,label])=>`<button type="button" aria-controls="cc-body" data-compare-view="${v}" aria-pressed="${c.view===v}">${label}</button>`).join('')}</div>
 <div id="cc-body">${c.view==='activities'?ccActivities(paths):c.view==='exercises'?ccExercises(paths):ccSkills(paths)}</div>
 <div class="cc-foot" role="group" aria-label="Otwórz ścieżkę osobno">${paths.map((p,i)=>`<button type="button" data-compare-open-path="${careerEsc(p.id)}"><span class="cc-letter" data-side="${i}" aria-hidden="true">${comparisonSides[i]}</span><span>Otwórz: <b>${careerEsc(ccShort(p))}</b></span><i aria-hidden="true">→</i></button>`).join('')}</div>`}`;
}
function updateCareerCompare(focusSelector=null){
 const panel=el('career-compare-panel'), layout=careerWork.querySelector('.career-layout'),toggle=el('career-compare-toggle');
 if(!panel||!layout||!toggle||!careerState.report)return;
 const c=careerState.comparison;
 panel.hidden=!c.open;layout.hidden=c.open;toggle.setAttribute('aria-expanded',String(c.open));
 if(c.open)panel.innerHTML=ccPanel();else panel.replaceChildren();
 if(focusSelector)careerFocus(focusSelector);
}
function toggleCareerCompare(open){
 const c=careerState.comparison;
 if(!careerState.report)return;
 if(open){
  c.open=true;c.pair[0]=careerState.pathId;
  // A path is introduced by an explicit user choice only. Reopening retains
  // a previously chosen second direction unless it is now the same path.
  if(c.pair[1]===c.pair[0])c.pair[1]=null;
  else if(!careerState.report.paths.some(p=>p.id===c.pair[1]))c.pair[1]=null;
  c.view='activities';c.example=0;
 }else c.open=false;
 updateCareerCompare(open?(c.pair[1]?'#career-compare-heading':'#career-compare-1'):'#career-compare-toggle');
}
function openComparedPath(pathId,exerciseId=null){
 const c=careerState.comparison,p=careerState.report?.paths.find(p=>p.id===pathId);
 if(!c.open||!p||!c.pair.includes(p.id)||(exerciseId!==null&&!p.exercises.some(e=>e.id===exerciseId)))return;
 c.open=false;updateCareerCompare();careerSwitchPath(p.id);
 if(exerciseId!==null){careerSwitchExercise(exerciseId);careerFocus('[data-career-exercise="'+CSS.escape(exerciseId)+'"]');}
 else {const h=el('career-path-title');if(h)h.tabIndex=-1;careerFocus('#career-path-title');}
}
function careerCompareClick(btn){
 const c=careerState.comparison;
 if(btn.id==='career-compare-toggle'){toggleCareerCompare(!c.open);return true;}
 if(!c.open)return false;
 if(btn.id==='career-compare-close'){toggleCareerCompare(false);return true;}
 if(btn.hasAttribute('data-compare-view')){
  const view=btn.dataset.compareView;if(!Object.hasOwn(comparisonLenses,view)||!careerComparePath(1))return true;
  c.view=view;updateCareerCompare('[data-compare-view="'+view+'"]');return true;
 }
 if(btn.hasAttribute('data-compare-example')){
  const n=Number(btn.dataset.compareExample);if(c.view!=='activities'||!Number.isInteger(n)||n<0||n>2)return true;
  c.example=n;updateCareerCompare('[data-compare-example="'+n+'"]');return true;
 }
 if(btn.hasAttribute('data-compare-open-path')){openComparedPath(btn.dataset.compareOpenPath);return true;}
 if(btn.hasAttribute('data-compare-open-ex')){openComparedPath(btn.dataset.originPath,btn.dataset.compareOpenEx);return true;}
 return false;
}
careerWork.addEventListener('change',event=>{
 const select=event.target.closest('select[data-compare-side]'), c=careerState.comparison;
 if(!select||!c.open||careerWork.hidden)return;
 const side=Number(select.dataset.compareSide), id=select.value;
 if((side!==0&&side!==1)||!careerState.report?.paths.some(p=>p.id===id)||c.pair[1-side]===id)return;
 c.pair[side]=id;c.example=0;
 updateCareerCompare('#career-compare-'+side);
});

function renderCareer(){
 const report=careerState.report;
 if(!report)return;
 const path=report.paths.find(p=>p.id===careerState.pathId)||report.paths[0];
 careerState.pathId=path.id;
 careerWork.innerHTML='<div class="career-top"><span id="career-profile-summary">'+careerContext(careerState.source)+'</span><div class="career-tools"><button type="button" class="secondary cc-entry" id="career-compare-toggle" aria-expanded="false" aria-controls="career-compare-panel"><svg viewBox="0 0 24 20" width="21" height="18" aria-hidden="true" focusable="false"><path d="M2.5 4.5h8v11h-8zm11-2h8v11h-8z" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M4.6 8h4m-4 3h3m8-5h4m-4 3h3" stroke="currentColor" fill="none"/></svg>Porównaj ścieżki</button><button class="secondary" id="career-edit-preferences">Preferencje</button><button class="secondary" id="career-assess">Uzupełnij próby <span aria-hidden="true">→</span></button></div></div>'+
 '<div class="career-layout"><aside class="career-index" aria-label="Przykłady ścieżek zawodowych"><h2>7 obszarów pracy</h2><p>Wybierz dowolny. To nie ranking.</p><div class="career-index-list">'+report.paths.map(p=>careerPathButton(p,p.id===path.id)).join('')+'</div><details class="career-method"><summary>Jak odczytywać wyniki?</summary><p>'+careerEsc(report.note)+'</p></details></aside>'+careerDetail(path)+'</div><section id="career-compare-panel" aria-labelledby="career-compare-heading" hidden></section>';
}
function careerSwitchActivity(index){
 const path=careerState.report?.paths.find(p=>p.id===careerState.pathId);
 if(!path||!Number.isInteger(index)||!path.activities[index])return;
 careerState.activityIndex=careerState.activityIndex===index?null:index;
 const detail=el('career-activity-detail');
 for(const btn of careerWork.querySelectorAll('[data-career-activity]')){
  btn.setAttribute('aria-expanded',String(Number(btn.dataset.careerActivity)===careerState.activityIndex));
 }
 if(detail){
  detail.hidden=careerState.activityIndex===null;
  detail.replaceChildren();
  if(careerState.activityIndex!==null){
   // Larger view on narrow devices; the exact text stays independently visible.
   const zoom=document.createElement('span');zoom.className='career-activity-zoom';zoom.setAttribute('aria-hidden','true');
   zoom.innerHTML=typeof careerActivityArt==='function'?careerActivityArt(path.id,careerState.activityIndex):'';
   const description=document.createElement('span');description.textContent=path.activities[careerState.activityIndex];
   detail.append(zoom,description);
  }
 }
}
function careerSwitchPath(id,focus=false){
 const path=careerState.report?.paths.find(p=>p.id===id);
 if(!path)return;
 careerState.pathId=id;careerState.exerciseId=null;careerState.activityIndex=null;
 for(const btn of careerWork.querySelectorAll('[data-career-path]')){
  const selected=btn.dataset.careerPath===id;btn.setAttribute('aria-pressed',String(selected));btn.classList.toggle('selected',selected);
 }
 const old=el('career-detail');if(!old)return;
 old.outerHTML=careerDetail(path);
 if(focus)careerFocus('[data-career-path="'+id+'"]');
}
function careerSwitchExercise(id){
 const path=careerState.report?.paths.find(p=>p.id===careerState.pathId);
 if(!path?.exercises.some(e=>e.id===id))return;
 careerState.exerciseId=id;
 for(const btn of careerWork.querySelectorAll('[data-career-exercise]')){
  const selected=btn.dataset.careerExercise===id;btn.setAttribute('aria-pressed',String(selected));btn.classList.toggle('selected',selected);
 }
 el('career-practice-detail').outerHTML=careerPracticeDetail(path);
}
function careerEditPreferences(){
 openDevelopment();
 setDevelopmentFilterOpen(true);
 developmentFocus('#development-sector');
}
careerWork.addEventListener('click',event=>{
 const btn=event.target.closest('button');
 if(!btn||btn.disabled||careerWork.hidden)return;
 if(careerCompareClick(btn))return;
 if(btn.id==='career-retry'){requestCareer();return;}
 if(btn.id==='career-edit-preferences'||btn.hasAttribute('data-career-preferences')){careerEditPreferences();return;}
 if(btn.id==='career-assess'){showAssessment();return;}
 if(btn.hasAttribute('data-career-activity')){careerSwitchActivity(Number(btn.dataset.careerActivity));return;}
 if(btn.hasAttribute('data-career-path')){careerSwitchPath(btn.dataset.careerPath);return;}
 if(btn.hasAttribute('data-career-exercise')){careerSwitchExercise(btn.dataset.careerExercise);return;}
 if(btn.hasAttribute('data-career-add')){
  const path=careerState.report?.paths.find(p=>p.id===careerState.pathId),item=path?.exercises.find(e=>e.id===careerState.exerciseId&&e.id===btn.dataset.careerAdd);
  if(!item||!Object.hasOwn(catalog.tasks,item.id)||!careerState.source)return;
  if(Object.hasOwn(plan,item.id)){viewPlan(true,item.id);el('myplan').querySelector('.plan-card h3')?.focus();return;}
  if(!item.eligible)return;
  if(isDemo){profile=structuredClone(careerState.source.profile);showProfile();edit();}
  plan[item.id]={done:false,due:null,duty:true};
  viewPlan(true,item.id);el('myplan').querySelector('.plan-card h3')?.focus();
 }
});
el('career-tab').onclick=openCareer;
document.addEventListener('click',event=>{if(event.target.closest('[data-open-career]'))openCareer();});
