'use strict';
// Career exploration is personal and voluntary. No occupational ranking,
// predicted suitability, or automatic task assignment is computed here.
const careerWork=el('career-workspace');
const careerPathIds=['process-analysis','quality-control','production-preparation','energy-monitoring','logistics-operations','technical-documentation','shift-coordination'];
const careerSkills=new Set(['diagnosis','precision','planning','handover','systems']);
const careerSupport=new Set(['supported','partial','review','missing']);
const careerState={sequence:0,controller:null,report:null,source:null,pathId:null,exerciseId:null,activityIndex:null};
const careerEsc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function careerViewLeft(){
 careerState.sequence++;careerState.controller?.abort();careerState.controller=null;
 // Never reuse results as if they described newly edited inputs.
 careerState.report=null;careerState.source=null;careerState.activityIndex=null;careerWork.replaceChildren();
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
  const response=await fetch('/api/career-exploration',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(source),signal:controller.signal});
  if(!response.ok)throw Error('response');
  const data=await response.json();
  if(careerWork.hidden||ticket!==careerState.sequence||controller.signal.aborted)return;
  if(!validCareer(data,source,bank))throw Error('format');
  careerState.source=source;careerState.report=data;renderCareer();
 }catch{
  if(careerWork.hidden||ticket!==careerState.sequence||controller.signal.aborted)return;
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
function renderCareer(){
 const report=careerState.report;
 if(!report)return;
 const path=report.paths.find(p=>p.id===careerState.pathId)||report.paths[0];
 careerState.pathId=path.id;
 careerWork.innerHTML='<div class="career-top"><span id="career-profile-summary">'+careerContext(careerState.source)+'</span><div class="career-tools"><button class="secondary" id="career-edit-preferences">Preferencje</button><button class="secondary" id="career-assess">Uzupełnij próby <span aria-hidden="true">→</span></button></div></div>'+
 '<div class="career-layout"><aside class="career-index" aria-label="Przykłady ścieżek zawodowych"><h2>7 obszarów pracy</h2><p>Wybierz dowolny. To nie ranking.</p><div class="career-index-list">'+report.paths.map(p=>careerPathButton(p,p.id===path.id)).join('')+'</div><details class="career-method"><summary>Jak odczytywać wyniki?</summary><p>'+careerEsc(report.note)+'</p></details></aside>'+careerDetail(path)+'</div>';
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
