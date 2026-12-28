'use strict';

let questionBank = null;
let assessmentAnswers = {behavior: {}, samples: {}};
let currentStep = -1;
let reportSequence = 0;
let routeSkill = null;
const assessment = el('assessment');
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const trialLabel = n => n+' '+({one:'próba',few:'próby',many:'prób',other:'próby'})[new Intl.PluralRules('pl').select(n)];
const countAnswered = group => Object.values(group).filter(Number.isInteger).length;
const skillSamples = id => Object.entries(questionBank.samples).filter(([,sample])=>sample.skill===id);
const jumpArrow = '<svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M3 13 13 3M5 3h8v8" stroke="currentColor" fill="none" stroke-linecap="round" stroke-width="1.6"/></svg>';
const historyApi = () => typeof aivadirHistory === 'undefined' ? null : aivadirHistory;
const introTitles = {
 diagnosis:'Porównaj przyczyny spadku wydajności.',
 precision:'Odczytaj wymiar i sprawdź tolerancję.',
 planning:'Ułóż kolejność przy ograniczonych zasobach.',
 handover:'Przekaż sprawę tak, by można ją było przejąć.',
 systems:'Przewidź, co zmieni się w układzie.',
};

function questionFocus(){
 const title=assessment.querySelector('[data-focus]');
 if(!title) return;
 title.focus({preventScroll:true});
 const bounds=title.getBoundingClientRect();
 if(bounds.top<0 || bounds.bottom>innerHeight) title.scrollIntoView({block:'start'});
}
function showAssessment(){
 selectView('assessment');
 el('heading').textContent='Pracownia';
 if(!questionBank){
  const ticket=++reportSequence;
  assessment.innerHTML='<p role="status">Wczytuję próbki pracy…</p>';
  api('assessment').then(bank=>{
   if(ticket!==reportSequence) return;
   questionBank=bank;
   if(!assessment.hidden) showAssessmentIntro();
  }).catch(error=>{
   if(ticket!==reportSequence||assessment.hidden)return;
   assessment.replaceChildren(document.createTextNode(error.message+' '));
   const b=document.createElement('button');b.className='secondary';b.textContent='Spróbuj ponownie';b.onclick=showAssessment;assessment.append(b);
  });
 } else if(currentStep>=0) showAssessmentQuestion();
 else showAssessmentIntro();
}

function showAssessmentIntro(focus=false){
 ++reportSequence;
 el('heading').textContent='Dopasuj zadania do swoich mocnych stron';
 assessment.innerHTML=workspaceMarkup();
 workspaceMount();
 if(focus)questionFocus();
}

function assessmentSteps(){
 const caps=Object.keys(questionBank.capabilities);
 if(routeSkill && caps.includes(routeSkill))return [{type:'behavior',id:routeSkill},...skillSamples(routeSkill).map(([id])=>({type:'samples',id}))];
 return [{type:'settings'},...caps.map(id=>({type:'behavior',id})),...Object.keys(questionBank.samples).map(id=>({type:'samples',id}))];
}
function preferenceFields(){
 return `<div class="field-pair"><div>${select('assessment-sector',catalog.sectors,profile.sector,'Obszar pracy')}</div><div>${select('assessment-goal',catalog.goals,profile.goal,'Cel ćwiczeń')}</div></div>
 <fieldset><legend>Zainteresowania <small>opcjonalnie</small></legend><div class="chips">
 ${Object.entries(catalog.topics).map(([id,label])=>`<button type="button" data-assessment-topic="${esc(id)}" aria-pressed="${profile.topics.includes(id)}">${esc(label)}</button>`).join('')}</div></fieldset>
 <div class="field-pair"><div>${select('assessment-minutes',{15:'15 minut',30:'30 minut',45:'45 minut',60:'60 minut',[profile.minutes]:profile.minutes+' minut'},profile.minutes,'Czas na pojedyncze ćwiczenie')}</div>
 <label class="check"><input id="assessment-onsite" type="checkbox" ${profile.onsite?'checked':''}>Mogę ćwiczyć na miejscu</label></div>
 <details class="style-preferences"><summary>Sposób pracy <small>opcjonalnie</small></summary>${catalog.style.map(([q,l,r],i)=>select('assessment-style-'+i,
 {0:l,2:'Obie formy',4:r,none:'Bez preferencji'},profile.style[i]===null?'none':profile.style[i]<2?0:profile.style[i]>2?4:2,q)).join('')}</details>`;
}
function bindAssessmentPreferences(){
 for(const [field,parse] of [['sector',v=>v],['goal',v=>v],['minutes',Number]]){
  el('assessment-'+field).onchange=e=>{profile[field]=parse(e.target.value)};
 }
 el('assessment-onsite').onchange=e=>{profile.onsite=e.target.checked;};
 catalog.style.forEach((_,i)=>el('assessment-style-'+i).onchange=e=>{profile.style[i]=e.target.value==='none'?null:Number(e.target.value);});
}
// A common zero-origin scale is used only for comparable, raw input values.
// No derived difference, ratio, threshold, dependency order or answer key here.
const assessmentBarColumns={cycle:[1,2],batch:[1,2],stock:[1],flow:[1],power:[1],buffer_backlog:[2,3],grid_intervals:[2,3]};
function rawNumber(value){
 const match=String(value).match(/^(\d+(?:[.,]\d+)?)(?:\s.*)?$/);
 return match?Number(match[1].replace(',','.')):NaN;
}
function sampleTable(s,id){
 const columns=assessmentBarColumns[id]||[];
 const inputs=columns.flatMap(column=>s.rows.map(row=>rawNumber(row[column])));
 const max=inputs.length&&inputs.every(Number.isFinite)?Math.max(...inputs):0;
 const rawBars=max>0?columns:[];
 return `<div class="assessment-data"><div class="assessment-data-head"><h3>Dane do zadania</h3>${rawBars.length?'<span>Wspólna skala wartości od zera</span>':''}</div>
 <div class="sample-scroll"><table class="${rawBars.length?'has-raw-scale':''}"><caption class="sr-only">Dane do zadania</caption><thead><tr>${s.columns.map(v=>`<th scope="col">${esc(v)}</th>`).join('')}</tr></thead>
 <tbody>${s.rows.map(r=>`<tr>${r.map((v,i)=>i===0?`<th scope="row">${esc(v)}</th>`:`<td class="${rawBars.includes(i)?'assessment-raw-cell':''}"><span>${esc(v)}</span>${rawBars.includes(i)?`<span class="assessment-raw-track" aria-hidden="true"><i style="width:${rawNumber(v)*100/max}%"></i></span>`:''}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
}
function questionContent(step){
 if(step.type==='settings')return `<div class="assessment-question-head"><div class="eyebrow">Ustawienia ćwiczeń</div><h2 data-focus tabindex="-1">Jak chcesz ćwiczyć?</h2>
 <p class="question-lead">Wybierz wygodne warunki. Te odpowiedzi nie są oceniane.</p></div><div class="assessment-fields">${preferenceFields()}</div>`;
 const b=step.type==='behavior', s=questionBank.samples[step.id], c=questionBank.capabilities[b?step.id:s.skill], options=b?questionBank.behavior_options:s.choices;
 const selected=assessmentAnswers[step.type][step.id];
 return `<div class="assessment-question-head"><div class="eyebrow">${b?'Samoopis':'Próba pracy'} <span aria-hidden="true">/</span> ${esc(c.label)}</div>
 <h2 data-focus tabindex="-1">${esc(b?c.question:s.question)}</h2>
 <p class="question-lead">${esc(b?c.behavior:s.prompt)}</p></div>
 <div class="assessment-question-body ${b?'is-self-description':''}">
 ${b?`<aside class="assessment-self-context"><p class="assessment-small-cap">Twoja deklaracja</p><p>Wybierz opis, który najlepiej oddaje Twój sposób pracy. Możesz pominąć.</p><span>Nie jest to wynik próby.</span></aside>`:sampleTable(s,step.id)}
 <fieldset class="assessment-options"><legend>${b?'Jak zwykle wykonujesz tę czynność?':'Wybierz odpowiedź'}</legend>
 ${options.map((opt,i)=>`<label class="assessment-option"><input name="answer" type="radio" value="${i}" ${selected===i?'checked':''}><span class="assessment-option-copy">${esc(opt)}</span></label>`).join('')}
 </fieldset></div>`;
}
function showAssessmentQuestion(){
 el('heading').textContent='Sprawdź się w praktyce';
 ++reportSequence;
 const steps=assessmentSteps(),step=steps[currentStep];if(!step)return;
 const answered=step.type==='settings'||Number.isInteger(assessmentAnswers[step.type][step.id]);
 assessment.innerHTML=`<article class="assessment-panel question-work assessment-segment question-sheet" data-step-type="${step.type}">
 <div class="assessment-progress"><span>${routeSkill?'Wybrany obszar':'Cała ścieżka'} <span aria-hidden="true">/</span> Krok ${currentStep+1} z ${steps.length}</span>
 <progress aria-label="Pozycja na ścieżce" max="${steps.length}" value="${currentStep+1}"></progress></div>
 ${questionContent(step)}<div class="question-actions">
 <button class="primary" data-assessment="advance" ${answered?'':'disabled'}>${currentStep===steps.length-1?'Zobacz wynik':'Dalej'} <span aria-hidden="true">→</span></button>
 ${step.type==='settings'?'':'<button class="secondary" data-assessment="skip">Pomiń</button>'}
 <button class="text-btn" data-assessment="back">${currentStep?'Wstecz':'Wstęp'}</button>
 ${step.type!=='settings'&&currentStep!==steps.length-1?'<button class="early-report" data-assessment="report">Podsumuj teraz</button>':''}
 </div></article>`;
 if(step.type==='settings')bindAssessmentPreferences();
 else assessment.querySelectorAll('input[name=answer]').forEach(input=>input.onchange=()=>{
  assessmentAnswers[step.type][step.id]=Number(input.value);
  assessment.querySelector('[data-assessment=advance]').disabled=false;
 });
 questionFocus();
}
function exampleAnswers(){
 const behavior={diagnosis:3,precision:1,planning:2,handover:1,systems:2};
 const samples={cycle:0,batch:1,limits:0,units:0,order:1,stock:0,owner:0,instruction:2,flow:2,power:0};
 return {behavior:Object.fromEntries(Object.entries(behavior).filter(([id])=>id in questionBank.capabilities)),samples:Object.fromEntries(Object.entries(samples).filter(([id])=>id in questionBank.samples))};
}
function assessmentMarks(correct,attempted,total){
 return `<span class="sample-marks" aria-hidden="true">${Array.from({length:total},(_,i)=>`<i class="${i<correct?'correct':i<attempted?'reviewed':''}">${i<correct?'✓':i<attempted?'×':'·'}</i>`).join('')}</span>`;
}
function skillCard(s,active){
 const total=s.total??skillSamples(s.id).length;
 return `<li class="evidence-row"><button type="button" class="report-skill-choice" data-report-skill="${esc(s.id)}" aria-pressed="${s.id===active}" aria-controls="report-skill-detail">
 <span class="report-skill-label">${esc(s.label)}</span>
 <span class="evidence-mark">${assessmentMarks(s.correct,s.attempted,total)}<small>${s.attempted? `${s.correct}/${s.attempted} trafnych`:'Brak prób'} <span aria-hidden="true">·</span> ${s.attempted}/${total} wykonano</small></span>
 <span class="report-skill-arrow" aria-hidden="true">›</span></button></li>`;
}
function skillDetail(s){
 const total=s.total??skillSamples(s.id).length;
 const self=Number.isInteger(s.behavior)?questionBank.behavior_options[s.behavior]:'Nie podano';
 const attempted=s.attempted,correct=s.correct;
 const summary=!attempted?'Brak odpowiedzi nie oznacza braku umiejętności.':correct===attempted?'Wszystkie udzielone odpowiedzi są trafne.':correct?'Część odpowiedzi jest trafna.':'Warto wrócić do rozwiązania.';
 return `<div class="report-skill-heading"><div><p class="assessment-small-cap">Wybrany obszar</p><h4>${esc(s.label)}</h4></div>${assessmentMarks(correct,attempted,total)}</div>
 <div class="report-skill-stats"><div><b>${correct}</b><span>Trafne</span></div><div><b>${attempted-correct}</b><span>Do przećwiczenia</span></div><div><b>${total-attempted}</b><span>Bez odpowiedzi</span></div></div>
 <p class="report-skill-summary">${esc(summary)}</p>
 <div class="self-note"><b>Samoopis · osobna deklaracja</b><span>${esc(self)}</span></div>
 <button class="secondary report-skill-start" data-track="${esc(s.id)}">Ćwicz ten obszar <span aria-hidden="true">→</span></button>`;
}
function mountSkillDetail(rows){
 const buttons=assessment.querySelectorAll('[data-report-skill]'),detail=el('report-skill-detail');
 buttons.forEach(button=>button.addEventListener('click',()=>{
  const selected=rows.find(row=>row.id===button.dataset.reportSkill);if(!selected)return;
  buttons.forEach(item=>item.setAttribute('aria-pressed',String(item===button)));
  detail.innerHTML=skillDetail(selected);
  if(matchMedia("(max-width: 850px)").matches&&detail.getBoundingClientRect().top>innerHeight-90)detail.scrollIntoView({block:"start"});
 }));
}
function dutyCard(d,example){
 const kind=({sample:'Na podstawie próby',practice:'Do przećwiczenia',explore:'Do odkrycia'})[d.basis] || (d.primary_supported?'Na podstawie próby':'Do odkrycia');
 const basis=d.reasons?.length?d.reasons:[...(d.confirmed||[]).map(s=>'Wspólny obszar prób: '+s),...(d.pending||[]).map(s=>'Do sprawdzenia: '+s)];
 const actions=`<dl><dt>Pierwszy krok</dt><dd>${esc(d.trial)}</dd><dt>Po czym poznasz, że zadanie jest wykonane?</dt><dd>${esc(d.success)}</dd></dl>`;
 return `<article class="duty-card"><div class="duty-summary"><div><div class="eyebrow">${esc(kind)} · ${esc(d.area)}</div><h3>${esc(d.title)}</h3><p>${esc(d.action)}</p>
 </div><span class="duty-time">${esc(d.minutes)} min <small>${d.onsite?'Na miejscu':'Także zdalnie'}</small></span></div>
 <details><summary>Jak wypróbować i dlaczego?</summary>${basis.length?`<ul>${basis.map(v=>`<li>${esc(v)}</li>`).join('')}</ul>`:''}${actions}</details>
 ${example?'':`<button class="secondary add-duty" data-assign="${esc(d.id)}">${Object.hasOwn(plan,d.id)?'Zobacz w planie':'+ Dodaj do mojego planu'}</button>`}</article>`;
}
async function showAssessmentReport(example=false){
 el('heading').textContent=example?'Przykładowy wynik':'Twój wynik';
 currentStep=-1;
 const ticket=++reportSequence;
 assessment.innerHTML='<p class="loading-note" role="status">Przygotowuję podsumowanie odpowiedzi…</p>';
 try{
  const report=await api('assessment',{profile:example?demo:profile,answers:example?exampleAnswers():assessmentAnswers});
  if(ticket!==reportSequence||assessment.hidden)return;
  const {attempted,total_samples:total}=report;
  const order=Object.keys(questionBank.capabilities);
  const rows=report.skills.slice().sort((a,b)=>order.indexOf(a.id)-order.indexOf(b.id));
  const selfCount=rows.filter(s=>Number.isInteger(s.behavior)).length;
  const correct=rows.reduce((n,row)=>n+row.correct,0);
  const focusSkill=rows.find(row=>row.attempted)||rows[0];
  const selection=attempted?report.duties:[];
  const receipt=!example&&attempted?historyApi()?.prepare?.(report,{example:false}):null;
  const history=receipt?`<button class="secondary" data-action-save ${receipt.alreadySaved?'disabled':''}>${receipt.alreadySaved?'Zapisano w historii':receipt.earlierSnapshot?'Zapisz aktualne podsumowanie':'Zapisz tę próbę w historii'}</button><span class="sr-only" data-save-message role="status"></span>`:'';
  const nextSection=`<section class="duty-section assessment-next report-next-pane"><div class="eyebrow">Twój kolejny krok</div><h2>Ćwiczenia do wyboru</h2>
  ${selection.length?`<p>Ty wybierasz zadanie do planu.</p>${dutyCard(selection[0],example)}
  ${selection.length>1?`<details class="other-duties"><summary>Inne propozycje (${selection.length-1})</summary>${selection.slice(1).map(d=>dutyCard(d,example)).join('')}</details>`:''}`:`<p>${attempted?'Brak zadań w wybranych warunkach. Możesz zmienić ustawienia lub zajrzeć do mapy zadań.':'Najpierw wykonaj próbę, żeby otrzymać propozycję opartą na Twojej odpowiedzi. Mapę zadań możesz przejrzeć w każdej chwili.'}</p>`}</section>`;

  assessment.innerHTML=`<section class="report-sheet assessment-segment report-segment"><div class="report-intro"><div><div class="folio"><i aria-hidden="true"></i> ${example?'Raport przykładowy':'Twój raport'}</div>
  <h2 data-focus tabindex="-1">${attempted?'Co pokazały próby?':'Nie ma jeszcze wyników prób.'}</h2>
  <p>${attempted?'Wynik wykonanych ćwiczeń, nie ocena osobowości.':'Brak odpowiedzi nie oznacza braku umiejętności. Samoopis nie zastępuje próby.'}</p>
  </div><div class="coverage-stamp"><b>${esc(attempted)} <span>/ ${esc(total)}</span></b><small>wykonane próby</small></div></div>
  <div class="assessment-result-counts" aria-label="Wynik prób"><div><strong>${correct}</strong><span><i class="correct" aria-hidden="true">✓</i> Trafne odpowiedzi</span></div><div><strong>${attempted-correct}</strong><span><i class="reviewed" aria-hidden="true">×</i> Do przećwiczenia</span></div><div><strong>${total-attempted}</strong><span><i aria-hidden="true">·</i> Bez odpowiedzi</span></div></div>
  <div class="report-controls"><button class="primary" data-open-development>Kierunek rozwoju <span aria-hidden="true">→</span></button>${example?`<button class="secondary" data-assessment="begin">${countAnswered(assessmentAnswers.samples)||countAnswered(assessmentAnswers.behavior)?'Wróć do mojej próby':'Rozpocznij własną próbę'}</button>`:`<button class="secondary" data-assessment="begin">${attempted===total?'Przejrzyj odpowiedzi':'Wróć do ćwiczeń'}</button>${history}
  <button class="text-btn" data-assessment="revise">Zmień odpowiedzi</button><button class="text-btn" data-assessment="new">Nowa próba</button>`}</div>
  <div class="evidence-head"><h3>Próby i samoopis</h3><span>Udzielone samoopisy: ${selfCount}/${order.length}</span></div>
  <div class="assessment-evidence-layout"><ul class="evidence-rows" aria-label="Obszary prób">${rows.map(s=>skillCard(s,focusSkill?.id)).join('')}</ul>
  <section id="report-skill-detail" class="report-skill-detail" aria-live="polite">${focusSkill?skillDetail(focusSkill):''}</section>${nextSection}</div>
  <div class="marks-legend" aria-label="Legenda znaczników"><span><i class="correct" aria-hidden="true">✓</i> Trafna odpowiedź</span><span><i class="reviewed" aria-hidden="true">×</i> Do przećwiczenia</span><span><i aria-hidden="true">·</i> Brak próby</span></div>
  ${report.review.length?`<details class="assessment-review"><summary>Sprawdź rozwiązania prób (${report.review.length})</summary><ol>${report.review.map(item=>`<li><b>${esc(item.question)}</b><small>${item.correct?'Trafna odpowiedź':'Do przećwiczenia'}: ${esc(item.choice)}</small><details class="assessment-review-explanation"><summary>Dlaczego?</summary><p>${esc(item.explanation)}</p></details></li>`).join('')}</ol></details>`:''}</section>`;
  mountSkillDetail(rows);
  if(receipt){
   const b=assessment.querySelector('[data-action-save]'), status=assessment.querySelector('[data-save-message]');
   b.onclick=()=>{const r=receipt.save();status.className='save-message';status.textContent=r.message;if(r.ok||r.status==='duplicate'){b.disabled=true;b.textContent='Zapisano w historii';}};
  }
  questionFocus();
 }catch(error){
  if(ticket!==reportSequence||assessment.hidden)return;
  assessment.replaceChildren(document.createTextNode(error.message+' '));
  const b=document.createElement('button');b.className='secondary';b.textContent='Spróbuj ponownie';b.onclick=()=>showAssessmentReport(example);assessment.append(b);
 }
}

function ensurePersonal(){
 if(isDemo){profile=emptyProfile();showProfile();edit();}
}
assessment.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b||b.disabled||!questionBank)return;
 const {assign,assessmentTopic:topic,track,quick}=b.dataset;
 if(topic){profile.topics=profile.topics.includes(topic)?profile.topics.filter(k=>k!==topic):[...profile.topics,topic];b.setAttribute('aria-pressed',String(profile.topics.includes(topic)));return;}
 if(assign){plan[assign]??={done:false,due:null};plan[assign].duty=true;viewPlan(true,assign);el('heading').setAttribute('tabindex','-1');el('heading').focus();return;}
 if(track||quick){
  const skill=track||questionBank.samples[quick]?.skill;if(!Object.hasOwn(questionBank.capabilities,skill))return;
  ensurePersonal();routeSkill=skill;
  const st=assessmentSteps();
  currentStep=quick?st.findIndex(v=>v.type==='samples'&&v.id===quick):st.findIndex(v=>!Object.hasOwn(assessmentAnswers[v.type],v.id));
  if(currentStep<0)currentStep=0;showAssessmentQuestion();return;
 }
 const act=b.dataset.assessment;
 if(act==='new'){
  if((countAnswered(assessmentAnswers.samples)||countAnswered(assessmentAnswers.behavior))&&!confirm('Rozpocząć nową próbę od zera? Bieżące odpowiedzi zostaną wyczyszczone. Plan i zapisana historia pozostaną bez zmian.'))return;
  historyApi()?.newAttempt?.();assessmentAnswers={behavior:{},samples:{}};routeSkill=null;currentStep=0;ensurePersonal();showAssessmentQuestion();return;
 }
 if(act==='begin'||act==='revise'){
  ensurePersonal();routeSkill=null;const steps=assessmentSteps();
  const next=steps.findIndex(s=>s.id&&!Object.hasOwn(assessmentAnswers[s.type],s.id));
  currentStep=act==='begin'&&(Object.keys(assessmentAnswers.samples).length||Object.keys(assessmentAnswers.behavior).length)&&next>=0?next:0;
  showAssessmentQuestion();return;
 }
 if(act==='report'||act==='example'){showAssessmentReport(act==='example');return;}
 if(act==='back'){currentStep--;if(currentStep<0)showAssessmentIntro(true);else showAssessmentQuestion();return;}
 if(act==='advance'||act==='skip'){
  const steps=assessmentSteps(),s=steps[currentStep];if(!s)return;
  if(act==='skip'&&s.id)assessmentAnswers[s.type][s.id]=null;
  if(s.type==='settings'){showProfile();edit();}
  currentStep++;if(currentStep===steps.length)showAssessmentReport();else showAssessmentQuestion();
 }
});
el('assessment-tab').onclick=showAssessment;
// Aivadir is a client-side workspace: navigating home must not reload the
// document and discard the current in-memory assessment, plan or history.
document.querySelector('.brand').addEventListener('click',event=>{
 if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||!catalog)return;
 event.preventDefault();
 currentStep=-1;
 selectView('assessment');
 el('heading').textContent='Pracownia';
 if(questionBank)showAssessmentIntro(true);else showAssessment();
});
