'use strict';

// Practice is an independent, temporary learning space. These requests never
// update assessment answers, the personal plan, an archived score or a profile.
const practiceWorkspace = el('lab-workspace');
const PRACTICE_V1='practice-v1', PRACTICE_V2='practice-v2';
// The URL is only an explicit legacy preview, not a stored user setting.
const practiceRequestedEdition=new URLSearchParams(location.search).get('practice-edition')==='1'?1:2;
const practicePreferReview=new URLSearchParams(location.search).get('practice-review')!=='0';
const practiceState = {
 catalog:null, id:null, variant:0, exercise:null,
 selected:null, feedback:null, busy:false, view:'diagram', sequence:0, controller:null,
};
const practiceModeSwitch = () => typeof window.casebookModeSwitch === 'function' ? window.casebookModeSwitch(false) : '';
const practiceVisible = () => !practiceWorkspace.hidden;
const practiceEscape = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const practiceId = value => typeof value==='string' && /^[a-z0-9-]+$/.test(value);
const iconNext = '<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M5 8h7M9 4l4 4-4 4" stroke="currentColor" fill="none" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const iconPrevious = '<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M11 8H4M7 4 3 8l4 4" stroke="currentColor" fill="none" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
function practiceViewLeft(){
 practiceWorkspace.dispatchEvent(new Event('aivadir:lab-left'));
 practiceState.sequence++;
 practiceState.controller?.abort();
 practiceState.controller=null;
 practiceState.busy=false;
}
function clearPractice(){
 practiceViewLeft();
 Object.assign(practiceState,{catalog:null,id:null,variant:0,exercise:null,selected:null,feedback:null,busy:false,view:'diagram'});
 practiceWorkspace.replaceChildren();
}
function practiceTicket(){
 practiceViewLeft();
 practiceState.controller=new AbortController();
 return {sequence:practiceState.sequence,signal:practiceState.controller.signal};
}
function practiceCurrent(ticket){
 return practiceVisible() && ticket.sequence===practiceState.sequence && !ticket.signal.aborted;
}
class PracticeError extends Error {
 constructor(message,status=0){super(message);this.status=status;}
}
// Navigation cancellation and a response deadline are independent. If the
// active request times out, preserve the current ticket so its caller can show
// a retry instead of silently abandoning the busy UI. Includes JSON body read.
async function practiceFetch(path,ticket,data){
 const controller=new AbortController();let expired=false;
 const cancel=()=>controller.abort();
 ticket.signal.addEventListener('abort',cancel,{once:true});
 if(ticket.signal.aborted)cancel();
 const deadline=setTimeout(()=>{expired=true;cancel();},15000);
 try{
  const response=await fetch('/api/practice'+path,{
   method:data?'POST':'GET',
   ...(data?{headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{}),
   signal:controller.signal,
  });
  if(!response.ok){
   throw new PracticeError([409,422].includes(response.status)?'Zestaw ćwiczeń się zmienił. Wczytaj ponownie aktualny wariant.':'Nie udało się połączyć z laboratorium.',response.status);
  }
  let payload;
  try{payload=await response.json();}catch{throw new PracticeError('Serwer nie zwrócił prawidłowych danych.');}
  if(!payload||typeof payload!=='object')throw new PracticeError('Serwer nie zwrócił prawidłowych danych.');
  return payload;
 }catch(error){
  if(expired&&!ticket.signal.aborted)throw new PracticeError('Brak odpowiedzi serwera przez 15 s. Spróbuj ponownie.');
  throw error;
 }finally{
  clearTimeout(deadline);ticket.signal.removeEventListener('abort',cancel);
 }
}
function practiceValidCatalog(value){
 return [PRACTICE_V1,PRACTICE_V2].includes(value.version)&&Array.isArray(value.exercises)&&
 new Set(value.exercises.map(v=>v?.id)).size===value.exercises.length&&value.exercises.every(e=>e&&practiceId(e.id)&&typeof e.title==='string'&&
 typeof e.skill==='string'&&typeof e.summary==='string'&&Number.isInteger(e.variants)&&e.variants>0&&e.variants<=50);
}
// Negotiate only while opening a new, empty exercise. A server that predates
// the edition parameter may ignore it and return v1 directly. A strict old
// server may reject it: fall back to the known, unversioned v1 catalog only.
async function practiceReadCatalog(ticket){
 let catalog,edition=practiceRequestedEdition;
 try{catalog=await practiceFetch(edition===2?'?edition=2':'',ticket);}
 catch(error){
  if(edition!==2||![404,422].includes(error?.status)||!practiceCurrent(ticket))throw error;
  edition=1;catalog=await practiceFetch('',ticket);
 }
 if(!practiceValidCatalog(catalog)||(edition===1&&catalog.version!==PRACTICE_V1))throw new PracticeError('Katalog ćwiczeń jest niedostępny.');
 return catalog;
}
function practiceDetailPath(id,variant,version){return '/'+encodeURIComponent(id)+'?variant='+variant+(version===PRACTICE_V2?'&edition=2':'');}
function practiceCheckPath(id,version,illustrated=false){const query=version===PRACTICE_V2?'?edition=2':'';return '/'+encodeURIComponent(id)+'/check'+query+(illustrated?(query?'&':'?')+'review=1':'');}
function practiceCanReview(e){return e.version===PRACTICE_V2&&practicePreferReview&&['diagnosis','precision','planning','systems'].includes(e.skill)&&typeof window.practiceReviewMarkup==='function';}
function practiceValidExercise(value,meta,variant,catalogVersion){
 return value.id===meta.id&&value.variant===variant&&value.variants===meta.variants&&value.version===catalogVersion&&value.skill===meta.skill&&
 typeof value.title==='string'&&typeof value.scenario==='string'&&typeof value.question==='string'&&
 Array.isArray(value.columns)&&value.columns.length>0&&value.columns.every(v=>typeof v==='string')&&
 Array.isArray(value.rows)&&value.rows.every(r=>Array.isArray(r)&&r.length===value.columns.length&&r.every(v=>typeof v==='string'))&&
 Array.isArray(value.choices)&&value.choices.length>1&&value.choices.every(v=>typeof v==='string');
}
function practiceMeta(){
 return practiceState.catalog?.exercises.find(e=>e.id===practiceState.id);
}
function practiceSkillLabel(id){
 return questionBank?.capabilities?.[id]?.label || ({diagnosis:'Rozpoznawanie przyczyn',precision:'Dokładność i kontrola',planning:'Planowanie i priorytety',handover:'Przekazywanie informacji',systems:'Myślenie techniczne'})[id] || 'Próba pracy';
}
function practiceFocus(selector){
 const item=practiceWorkspace.querySelector(selector);
 if(!item)return;
 item.focus({preventScroll:true});
 const bounds=item.getBoundingClientRect();
 if(bounds.top<0||bounds.bottom>innerHeight)item.scrollIntoView({block:'nearest'});
}
function openPractice(){
 selectView('practice');
 el('heading').textContent='Laboratorium praktyczne';
 practiceState.exercise=null;practiceState.selected=null;practiceState.feedback=null;practiceState.busy=false;
 if(practiceState.catalog){
  const found=practiceMeta()||practiceState.catalog.exercises[0];
  loadPracticeExercise(found.id,practiceMeta()?practiceState.variant:0,true);
 }else{
  loadPracticeCatalog(true);
 }
}
// Explicit deep link from personal progress; never substitute another exercise
// for an unavailable requested ID. A failed deep link only offers a retry.
function openPracticeById(exerciseId){
 selectView('practice');el('heading').textContent='Laboratorium praktyczne';
 practiceViewLeft();practiceState.exercise=null;practiceState.selected=null;practiceState.feedback=null;practiceState.busy=false;
 if(!practiceId(exerciseId)){
  practiceWorkspace.innerHTML=practiceModeSwitch()+'<p role="status">To ćwiczenie nie jest dostępne.</p>';return;
 }
 if(practiceState.catalog?.exercises.some(e=>e.id===exerciseId)){loadPracticeExercise(exerciseId,0,true);return;}
 loadPracticeCatalog(true,exerciseId);
}
async function loadPracticeCatalog(focus=false,requestedId=null,requestedVariant=0){
 const ticket=practiceTicket();
 practiceWorkspace.innerHTML=practiceModeSwitch()+'<div class="practice-loading" role="status">Wczytuję katalog ćwiczeń…</div>';
 try{
  const catalog=await practiceReadCatalog(ticket);
  if(!practiceCurrent(ticket))return;
  practiceState.catalog=catalog;practiceState.id=null;
  if(!catalog.exercises.length){
   practiceState.catalog=null;
   practiceWorkspace.innerHTML=practiceModeSwitch()+'<div class="practice-error"><h2>Brak dostępnych ćwiczeń</h2><p role="status">Katalog jest pusty. Wczytaj ponownie, jeśli ćwiczenia zostały dodane.</p><button id="practice-retry" class="secondary">Wczytaj katalog</button></div>';
   practiceWorkspace.querySelector('#practice-retry').onclick=()=>loadPracticeCatalog(true,requestedId,requestedVariant);return;
  }
  if(requestedId&&!catalog.exercises.some(e=>e.id===requestedId)){
   practiceWorkspace.innerHTML=practiceModeSwitch()+'<p role="status">Wybrane ćwiczenie nie jest już dostępne.</p><button id="practice-retry" class="secondary">Wczytaj ponownie</button>';
   practiceWorkspace.querySelector('#practice-retry').onclick=()=>loadPracticeCatalog(true,requestedId,requestedVariant);return;
  }
  const chosen=requestedId||catalog.exercises[0].id,meta=catalog.exercises.find(item=>item.id===chosen);
  if(!Number.isInteger(requestedVariant)||requestedVariant<0||requestedVariant>=meta.variants){
   practiceWorkspace.innerHTML=practiceModeSwitch()+'<p role="status">Wybrany wariant nie występuje w obecnej edycji.</p><button id="practice-retry" class="secondary">Wczytaj pierwszy wariant</button>';
   practiceWorkspace.querySelector('#practice-retry').onclick=()=>loadPracticeCatalog(true,chosen,0);return;
  }
  await loadPracticeExercise(chosen,requestedVariant,focus);
 }catch(error){
  if(!practiceCurrent(ticket))return;
  practiceWorkspace.innerHTML=practiceModeSwitch()+'<div class="practice-error"><h2>Laboratorium jest chwilowo niedostępne.</h2><p role="status"></p><button id="practice-retry" class="secondary">Spróbuj ponownie</button></div>';
  practiceWorkspace.querySelector('[role=status]').textContent=error instanceof PracticeError?error.message:'Nie udało się wczytać ćwiczeń. Sprawdź połączenie.';
  practiceWorkspace.querySelector('#practice-retry').onclick=()=>loadPracticeCatalog(true,requestedId,requestedVariant);
 }
}
function practiceSidebar(){
 const exercises=practiceState.catalog.exercises;
 return `<aside class="practice-side" aria-label="Wybór ćwiczenia">
  <div class="practice-side-head"><h2>Stanowiska treningowe</h2><small>${exercises.length} ćwiczeń • bez zapisu wyniku</small></div>
  <div class="practice-list">${exercises.map((e,i)=>`<button class="practice-item ${e.id===practiceState.id?'selected':''}" data-practice-id="${practiceEscape(e.id)}" ${e.id===practiceState.id?'aria-current="true"':''}><span class="practice-item-index" aria-hidden="true">${String(i+1).padStart(2,'0')}</span><span class="b-station-art" aria-hidden="true">${editorialTint(capabilityArt(e.skill))}</span><span class="practice-item-copy"><b>${practiceEscape(e.title)}</b><small>${practiceEscape(practiceSkillLabel(e.skill))}</small></span></button>`).join('')}</div>
  <div class="practice-select-wrap"><label for="practice-select">Stanowisko treningowe</label><select id="practice-select">${exercises.map(e=>`<option value="${practiceEscape(e.id)}" ${e.id===practiceState.id?'selected':''}>${practiceEscape(e.title)}</option>`).join('')}</select></div>
 </aside>`;
}
function practiceVariants(meta){
 return `<div class="practice-variants"><span class="practice-variant-label">Wariant</span><button class="secondary variant-nav" data-practice-prev aria-label="Poprzedni wariant" ${practiceState.variant===0?'disabled':''}>${iconPrevious}</button><select id="practice-variant" aria-label="Wariant ćwiczenia">${Array.from({length:meta.variants},(_,i)=>`<option value="${i}" ${i===practiceState.variant?'selected':''}>${i+1} z ${meta.variants}</option>`).join('')}</select><button class="secondary variant-nav" data-practice-next aria-label="Następny wariant" ${practiceState.variant===meta.variants-1?'disabled':''}>${iconNext}</button></div>`;
}
// Charts show source observations, not differences, calculated outcomes or
// hints about the correct choice. Full original context is always available.
function practiceBrief(e){
 let intro=e.scenario, stats=[];
 const labels=values=>values.map(([label,value])=>`<div class="lab-fact"><span>${practiceEscape(label)}</span><b>${practiceEscape(value)}</b></div>`).join('');
 if(e.skill==='diagnosis'){
  const match=/^W fikcyjnym procesie (.+?) porównujesz dwie kolejne partie z tym samym czasem odniesienia/.exec(e.scenario);
  if(match){stats=[['Przykład','Proces '+match[1]]];intro='Obie partie mają tyle samo sztuk. Porównaj czasy obu partii z czasem odniesienia dla każdego etapu. Szukasz miejsca do dalszej obserwacji.';}
 }else if(e.skill==='precision'){
  const match=/wzorcową masę (\d+) g\..*odchylenie masy netto całego zestawu wynosi ±(\d+) g/.exec(e.scenario);
  if(match){stats=[['Masa jednej części',match[1]+' g'],['Tolerancja zestawu','±'+match[2]+' g']];intro='Liczba sztuk jest planowana. Odejmij opakowanie od masy brutto; tolerancja dotyczy całego zestawu (granice włącznie).';}
 }else if(e.skill==='planning'){
  const match=/Materiał będzie gotowy o (\d{2}:\d{2}), czynność trwa (\d+) min bez przerwy, a ukończenie musi nastąpić najpóźniej o (\d{2}:\d{2})/.exec(e.scenario);
  if(match){stats=[['Materiał gotowy',match[1]],['Czas czynności',match[2]+' min'],['Koniec najpóźniej',match[3]]];intro='Rozpocznij po dostarczeniu materiału. Czynność musi zmieścić się bez przerwy w jednym oknie rezerwacji i zakończyć się najpóźniej o podanej godzinie.';}
 }else if(e.skill==='systems'){
  const match=/na początku jest (\d+) paczek/.exec(e.scenario);
  if(match){stats=[['Stan początkowy',match[1]+' paczek']];intro='W każdym okresie najpierw dodaj wszystkie nowe paczki. Potem odbierz do limitu, ale nie więcej niż jest dostępnych. Niewykorzystany limit nie przechodzi dalej.';}
 }
 return `<div class="practice-context"><span class="practice-kicker">Warunki zadania</span>${stats.length?`<div class="lab-facts">${labels(stats)}</div>`:''}<p>${practiceEscape(intro)}</p>${intro!==e.scenario?`<details class="lab-full-context"><summary>Pełny opis sytuacji</summary><p>${practiceEscape(e.scenario)}</p></details>`:''}</div>`;
}
function sourceBars(e,series,extra,unit){
 const numeric=e.rows.map(row=>series.map(i=>Number(row[i])));
 if(!numeric.length||e.rows.some(row=>series.some(i=>!/^\d+$/.test(row[i]||'')))||numeric.flat().some(v=>!Number.isSafeInteger(v)||v<0))return '';
 const max=Math.max(1,...numeric.flat());
 const label=practiceEscape;
 return `<div class="source-legend">${series.map((i,n)=>`<span><i class="series-${n}" aria-hidden="true"></i>${label(e.columns[i])}</span>`).join('')}</div>
 <div class="source-axis"><span>0</span><span>${max} ${unit}</span></div>
 <ul class="source-bars">${e.rows.map((row,i)=>`<li><div class="source-row-name"><b>${label(row[0])}</b>${extra===null?'':`<small>${label(e.columns[extra])}: ${label(row[extra])}</small>`}</div><div class="source-row-bars">${numeric[i].map((value,n)=>`<div class="source-track"><span class="sr-only">${label(e.columns[series[n]])}: </span><span class="source-bar series-${n}" style="width:${(value/max*100).toFixed(4)}%" aria-hidden="true"></span><b>${value}</b></div>`).join('')}</div></li>`).join('')}</ul>
 <p class="source-note">Wspólna skala od zera. Paski pokazują odczyty, nie wynik obliczeń.</p>`;
}
function sourceTimeline(e){
 const minutes=value=>{const m=/^(\d{2}):(\d{2})$/.exec(value||'');return m&&Number(m[1])<24&&Number(m[2])<60?Number(m[1])*60+Number(m[2]):null;};
 const ranges=e.rows.map(r=>[minutes(r[1]),minutes(r[2])]);
 if(!ranges.length||ranges.some(([a,b])=>a===null||b===null||b<=a))return '';
 const min=Math.min(...ranges.map(r=>r[0])),max=Math.max(...ranges.map(r=>r[1])),span=max-min;
 const clock=t=>String(Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0');
 // The two dashed markers are source conditions, not feasibility calculations.
 const conditions=/Materiał będzie gotowy o (\d{2}:\d{2}), czynność trwa (\d+) min bez przerwy, a ukończenie musi nastąpić najpóźniej o (\d{2}:\d{2})/.exec(e.scenario);
 const markers=conditions?[minutes(conditions[1]),minutes(conditions[3])].map((v,i)=>v!==null&&v>=min&&v<=max?`<span class="lab-time-marker marker-${i}" style="left:${((v-min)/span*100).toFixed(4)}%" aria-hidden="true"></span>`:'').join(''):'';
 return `<div class="source-legend"><span><i class="series-0" aria-hidden="true"></i>Dostępne okno</span>${markers?'<span><i class="marker-legend marker-0" aria-hidden="true"></i>Materiał gotowy</span><span><i class="marker-legend marker-1" aria-hidden="true"></i>Termin</span>':''}</div>
 <div class="time-axis"><span>${clock(min)}</span><span>${clock(min+Math.floor(span/2))}</span><span>${clock(max)}</span></div>
 <ul class="source-bars time-bars">${ranges.map(([a,b],i)=>`<li><div class="source-row-name"><b>${practiceEscape(e.rows[i][0])}</b><small>${clock(a)} – ${clock(b)}</small></div><div class="time-track" aria-hidden="true"><i style="left:${((a-min)/span*100).toFixed(4)}%;width:${((b-a)/span*100).toFixed(4)}%"></i>${markers}</div></li>`).join('')}</ul>
 <p class="source-note">Wszystkie okna na jednej osi czasu. Nie obliczono jeszcze wykonalności.</p>`;
}
function sourceHandover(e){
 if(e.columns.length!==3||!e.rows.length)return '';
 return `<ol class="handover-records" aria-label="Rejestr informacji">${e.rows.map((r,i)=>`<li class="handover-record"><span class="handover-index" aria-hidden="true">${String(i+1).padStart(2,'0')}</span><div class="handover-info"><b data-field="0">${practiceEscape(r[0])}</b><span data-field="1">${practiceEscape(r[1])}</span></div><div class="handover-state"><small>${practiceEscape(e.columns[2])}</small><span data-field="2">${practiceEscape(r[2])}</span></div></li>`).join('')}</ol><p class="source-note">Rejestr zawiera wyłącznie informacje dostępne przed przekazaniem.</p>`;
}
function practiceDiagram(e){
 if(e.skill==='diagnosis'&&e.columns.length===4&&e.columns.slice(1).every(v=>v.includes('[min]')))return sourceBars(e,[1,2,3],null,'min');
 if(e.skill==='precision'&&e.columns.length===4&&e.columns[2].includes('[g]')&&e.columns[3].includes('[g]'))return sourceBars(e,[2,3],1,'g');
 if(e.skill==='systems'&&e.columns.length===3&&e.columns[1]==='Nowe paczki'&&e.columns[2]==='Limit odbioru')return sourceBars(e,[1,2],null,'paczek');
 if(e.skill==='planning'&&e.columns.length===3&&e.columns[1]==='Początek'&&e.columns[2]==='Koniec')return sourceTimeline(e);
 if(e.skill==='handover'&&e.columns[2]==='Status')return sourceHandover(e);
 return '';
}
function practiceTable(e){
 const diagram=practiceDiagram(e);
 const showing=diagram&&practiceState.view==='diagram';
 const controls=diagram?`<div class="data-mode" role="group" aria-label="Widok danych"><button type="button" data-practice-view="diagram" aria-pressed="${!!showing}">Schemat</button><button type="button" data-practice-view="table" aria-pressed="${!showing}">Tabela</button></div>`:'<span>Przykład szkoleniowy</span>';
 const title=({diagnosis:'Czasy etapów',precision:'Masy zestawów',planning:'Okna rezerwacji',handover:'Rejestr informacji',systems:'Napływ i odbiór'})[e.skill]||'Dane do ćwiczenia';
 return `<div class="practice-data"><div class="practice-data-caption"><h3>${title}</h3>${controls}</div><div id="practice-data-table" class="sample-scroll" ${showing?'hidden':''}><table><caption class="sr-only">Dane do ćwiczenia, przykład szkoleniowy</caption><thead><tr>${e.columns.map(c=>`<th scope="col">${practiceEscape(c)}</th>`).join('')}</tr></thead><tbody>${e.rows.map(r=>`<tr>${r.map(c=>`<td>${practiceEscape(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>${diagram?`<div id="practice-data-diagram" class="source-diagram" ${showing?'':'hidden'}>${diagram}</div>`:''}</div>`;
}
function practiceBody(state,errorMessage=''){
 const e=state.exercise, meta=practiceMeta();
 const variant=practiceVariants(meta);
 const chrome=`<div class="practice-toolbar"><div class="b-lab-heading"><span class="b-lab-selected-art" aria-hidden="true">${editorialTint(capabilityArt(meta.skill))}</span><div><div class="eyebrow">${practiceEscape(practiceSkillLabel(meta.skill))}</div><h2 id="practice-focus" tabindex="-1">${practiceEscape(meta.title)}</h2></div></div>${variant}</div>`;
 if(!e){
  return chrome+`<div class="practice-task-status" role="status">${errorMessage?practiceEscape(errorMessage):'Wczytuję dane do wariantu…'}</div>${errorMessage?'<button id="practice-retry" class="secondary">Spróbuj ponownie</button>':''}`;
 }
 const result=state.feedback;
 const review=result&&typeof window.practiceReviewMarkup==='function'?window.practiceReviewMarkup(e,state.selected,result):'';
 const feedback=result?`<div class="practice-result ${result.correct?'correct':'review'}"><div class="result-head"><span class="practice-result-icon" aria-hidden="true">${result.correct?'✓':'!'}</span><b>${result.correct?'Trafna odpowiedź':'Wróć do rozwiązania'}</b></div>${review?'':`<p>${practiceEscape(result.explanation)}</p>`}${!result.correct?`<p><b>Poprawna odpowiedź:</b> ${practiceEscape(e.choices[result.correct_choice])}</p>`:''}</div>`:'';
 return chrome+`<div class="lab-bench"><section class="lab-observations" aria-label="Dane i warunki">${practiceBrief(e)}${practiceTable(e)}</section>
 <section class="lab-decision" aria-label="Twoja odpowiedź"><div class="lab-step-label">Twoja decyzja <span>Wybierz jedną odpowiedź</span></div>
 <fieldset id="practice-choices" class="assessment-options" ${state.busy||result?'disabled':''}><legend>${practiceEscape(e.question)}</legend>
 ${e.choices.map((choice,i)=>`<label class="assessment-option practice-option ${result&&i===result.correct_choice?'solved':''}"><input type="radio" name="practice-choice" value="${i}" ${i===state.selected?'checked':''}><span class="lab-choice-index" aria-hidden="true">${String.fromCharCode(65+i)}</span><span class="lab-choice-text">${practiceEscape(choice)}</span>${result&&i===result.correct_choice?'<span class="practice-correct-mark">Poprawna</span>':''}</label>`).join('')}</fieldset>
 <div class="question-actions practice-actions"><button class="primary" id="practice-check" ${state.selected===null||state.busy||result?'disabled':''}>${state.busy?'Sprawdzam…':'Sprawdź odpowiedź'}</button>
 ${result?'<button class="secondary" id="practice-repeat">Spróbuj ponownie</button>':'<button class="text-btn" data-practice-clear>Wyczyść wybór</button>'}</div>
 <div id="practice-feedback" aria-live="polite" aria-atomic="true">${feedback}${errorMessage?`<div class="practice-result review"><p>${practiceEscape(errorMessage)}</p>${state.feedback?'':'<button id="practice-retry" class="secondary">Spróbuj ponownie</button>'}</div>`:''}</div>
 ${review}${review?`<details class="pr-text"><summary>Pełne wyjaśnienie tekstowe</summary><p>${practiceEscape(result.explanation)}</p></details>`:''}
 <p class="practice-local-label">To trening. Wynik nie zmienia raportu ani historii.${e.version===PRACTICE_V2?' · Edycja 2 ćwiczeń.':practiceRequestedEdition===2?' · Starsza edycja ćwiczeń.':''}</p></section></div>`;
}
function renderPractice(focus=false,error=''){
 practiceWorkspace.innerHTML=`${practiceModeSwitch()}
 <div class="practice-layout">${practiceSidebar()}<article class="practice-main" aria-label="Aktualne ćwiczenie">${practiceBody(practiceState,error)}</article></div>`;
 if(focus)practiceFocus('#practice-focus');
}
async function loadPracticeExercise(id,variant,focus=false){
 const meta=practiceState.catalog?.exercises.find(e=>e.id===id);
 if(!meta || !Number.isInteger(variant) || variant<0 || variant>=meta.variants)return;
 const ticket=practiceTicket();
 practiceState.id=id;practiceState.variant=variant;practiceState.exercise=null;practiceState.selected=null;practiceState.feedback=null;practiceState.busy=false;practiceState.view='diagram';
 renderPractice(focus);
 try{
  const e=await practiceFetch(practiceDetailPath(id,variant,practiceState.catalog.version),ticket);
  if(!practiceCurrent(ticket))return;
  if(!practiceValidExercise(e,meta,variant,practiceState.catalog.version)){
   throw new PracticeError('Zestaw ćwiczeń lub jego dane się zmieniły. Wczytaj ponownie katalog.',409);
  }
  practiceState.exercise=e;
  // Do not steal focus while user explores the sidebar or variant control.
  // Refresh only the actual training panel.
  const headingHadFocus=document.activeElement===practiceWorkspace.querySelector('#practice-focus');
  practiceWorkspace.querySelector('.practice-main').innerHTML=practiceBody(practiceState);
  if(focus&&headingHadFocus)practiceFocus('#practice-focus');
 }catch(error){
  if(!practiceCurrent(ticket))return;
  const outdated=error instanceof PracticeError&&[409,422].includes(error.status);
  renderPractice(false,error instanceof PracticeError?error.message:'Nie udało się wczytać wariantu.');
  if(outdated)practiceWorkspace.querySelector('#practice-retry').onclick=()=>{practiceState.catalog=null;loadPracticeCatalog(true,id,variant);};
 }
}
async function checkPractice(withReview=true){
 const {exercise:e,selected}=practiceState;
 if(!e||!practiceVisible()||!Number.isInteger(selected)||selected<0||selected>=e.choices.length||practiceState.busy||practiceState.feedback)return;
 const illustrated=withReview!==false&&practiceCanReview(e);
 const ticket=practiceTicket();
 practiceState.busy=true;
 const buttons=()=>practiceWorkspace.querySelector('#practice-check');
 const options=()=>practiceWorkspace.querySelector('#practice-choices');
 buttons().disabled=true;buttons().textContent='Sprawdzam…';options().disabled=true;
 practiceWorkspace.querySelector('#practice-feedback').textContent='Sprawdzam odpowiedź…';
 try{
  const r=await practiceFetch(practiceCheckPath(e.id,e.version,illustrated),ticket,{variant:e.variant,choice:selected,version:e.version});
  if(!practiceCurrent(ticket))return;
  if([PRACTICE_V1,PRACTICE_V2].includes(r.version)&&r.version!==e.version)throw new PracticeError('Zestaw ćwiczeń się zmienił. Wczytaj ponownie aktualny wariant.',409);
  if(typeof r.correct!=='boolean'||typeof r.explanation!=='string'||r.version!==e.version||!Number.isInteger(r.correct_choice)||r.correct_choice<0||r.correct_choice>=e.choices.length||r.correct!==(selected===r.correct_choice)){
   throw new PracticeError('Serwer zwrócił niespójny wynik. Spróbuj ponownie.');
  }
  practiceState.busy=false;practiceState.feedback=r;
  const main=practiceWorkspace.querySelector('.practice-main');
  main.innerHTML=practiceBody(practiceState);
  practiceWorkspace.querySelector('#practice-feedback').tabIndex=-1;
  practiceFocus('#practice-feedback');
 }catch(error){
  if(!practiceCurrent(ticket))return;
  practiceState.busy=false;
  buttons().disabled=false;buttons().textContent='Sprawdź odpowiedź';options().disabled=false;
  const feedback=practiceWorkspace.querySelector('#practice-feedback');
  feedback.replaceChildren();
  const msg=document.createElement('p');msg.textContent=error instanceof PracticeError?error.message:'Nie udało się sprawdzić odpowiedzi. Spróbuj ponownie.';feedback.append(msg);
  const retry=document.createElement('button');retry.id='practice-retry';retry.className='secondary';retry.textContent='Spróbuj ponownie';
  const outdated=error instanceof PracticeError&&[409,422].includes(error.status);
  retry.onclick=outdated?()=>{practiceState.catalog=null;loadPracticeCatalog(true,e.id,e.variant);}:()=>checkPractice(illustrated);
  feedback.append(retry);
  // An optional explanation failure must never trap the learner. A plain
  // retry is an explicit action with exactly the same pinned revision.
  if(illustrated&&error?.status!==409){const plain=document.createElement('button');plain.id='practice-text-only';plain.className='text-btn';plain.textContent='Sprawdź tekstowo';plain.onclick=()=>checkPractice(false);feedback.append(plain);}
  if(outdated){buttons().disabled=true;options().disabled=true;}
 }
}
practiceWorkspace.addEventListener('change',event=>{
 const target=event.target;
 if(target.id==='practice-select'){loadPracticeExercise(target.value,0,true);return;}
 if(target.id==='practice-variant'){loadPracticeExercise(practiceState.id,Number(target.value),true);return;}
 if(target.name==='practice-choice'&&!practiceState.busy&&!practiceState.feedback){
  practiceState.selected=Number(target.value);
  const b=practiceWorkspace.querySelector('#practice-check');if(b)b.disabled=false;
  const f=practiceWorkspace.querySelector('#practice-feedback');if(f)f.replaceChildren();
 }
});
practiceWorkspace.addEventListener('click',event=>{
 const b=event.target.closest('button');
 if(!b||b.disabled)return;
 const mode=b.dataset.practiceView;
 if(mode==='table'||mode==='diagram'){
  const table=practiceWorkspace.querySelector('#practice-data-table'), diagram=practiceWorkspace.querySelector('#practice-data-diagram');
  if(!table||!diagram)return;
  practiceState.view=mode;
  table.hidden=mode==='diagram';diagram.hidden=mode==='table';
  practiceWorkspace.querySelectorAll('[data-practice-view]').forEach(control=>control.setAttribute('aria-pressed',String(control.dataset.practiceView===mode)));
  return;
 }
 if(b.dataset.practiceId){if(b.dataset.practiceId===practiceState.id&&practiceState.exercise){practiceFocus('#practice-focus');}else{loadPracticeExercise(b.dataset.practiceId,0,true);}return;}
 if(b.hasAttribute('data-practice-prev')){loadPracticeExercise(practiceState.id,practiceState.variant-1,true);return;}
 if(b.hasAttribute('data-practice-next')){loadPracticeExercise(practiceState.id,practiceState.variant+1,true);return;}
 if(b.id==='practice-check'){checkPractice();return;}
 if(b.id==='practice-repeat'){loadPracticeExercise(practiceState.id,practiceState.variant,true);return;}
 if(b.hasAttribute('data-practice-clear')&&!practiceState.busy&&!practiceState.feedback){
  practiceState.selected=null;practiceWorkspace.querySelectorAll('input[name=practice-choice]').forEach(v=>v.checked=false);
  practiceWorkspace.querySelector('#practice-check').disabled=true;practiceWorkspace.querySelector('#practice-feedback').replaceChildren();return;
 }
 if(b.id==='practice-retry'&&!b.onclick){loadPracticeExercise(practiceState.id,practiceState.variant,true);}
});
el('lab').onclick=openPractice;
document.addEventListener('click',event=>{
 if(event.target.closest('[data-open-lab]'))openPractice();
});
