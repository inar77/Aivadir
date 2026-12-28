'use strict';

let questionBank = null;
let assessmentAnswers = {behavior: {}, samples: {}};
let currentStep = -1;
let reportSequence = 0;
let routeSkill = null;
let assessmentReturnTask = null;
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
 ++reportSequence;assessmentReturnTask=null;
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
// Names are short handles for the current exercise bank, not new assessment criteria.
const sampleNames={cycle:'Czas cyklu',batch:'Rolka etykiet',limits:'Kontrola wymiaru',units:'Odczyt wagi',order:'Zależności zadań',stock:'Zapas złączy',owner:'Przekazanie dostawy',instruction:'Zapis w aplikacji',flow:'Podział przepływu',power:'Bilans mocy',reject_rate:'Odrzucone etykiety',missing_readings:'Luka w odczytach',receipt_ledger:'Rejestr przyjęć',revision_window:'Wersje tolerancji',parallel_path:'Dwie kontrole',one_station:'Jedno stanowisko',cause_or_note:'Notatka ze zmiany',handover_branch:'Potwierdzenie odbioru',buffer_backlog:'Bufor linii',grid_intervals:'Energia w czasie'};
const sampleName=(id,s)=>questionBank?.bank_version==='work-samples.v2'&&sampleNames[id]||s.question;

// Raw, comparable measurements only: don't reveal differences, tolerances,
// dependency order, percentages or the correct answer on the drawing.
const assessmentBarColumns={cycle:[1,2],batch:[1,2],stock:[1],flow:[1],power:[1],buffer_backlog:[2,3],grid_intervals:[2,3]};
function rawNumber(value){
 const match=String(value).match(/^(\d+(?:[.,]\d+)?)(?:\s.*)?$/);
 return match?Number(match[1].replace(',','.')):NaN;
}
function rawPlot(s,id,cols){
 if(!cols?.length||!s.rows.every(r=>r.length===s.columns.length))return '';
 const numbers=s.rows.flatMap(row=>cols.map(c=>rawNumber(row[c])));
 const max=Math.max(...numbers);
 if(!(max>0)||numbers.some(v=>!Number.isFinite(v)))return '';
 const readWidth=Math.min(18,Math.max(4,...s.rows.flatMap(row=>cols.map(c=>String(row[c]).length+1))));
 const pickStage=id==='cycle'&&s.rows.every(row=>s.choices.includes(row[0]));
 const supplemental=s.columns.map((_,c)=>c).filter(c=>c!==0&&!cols.includes(c));
 return `<div class="as-bars" style="--reading-width:${readWidth}ch"><div class="as-plot-key">${cols.map((c,i)=>`<span><i data-series="${i}" aria-hidden="true"></i>${esc(s.columns[c])}</span>`).join('')}</div>
 ${s.rows.map(row=>{
  const option=s.choices.indexOf(row[0]);
  const start=pickStage?`<button type="button" class="as-plot-row as-plot-pick" data-answer-figure="${option}" aria-label="Wybierz etap: ${esc(row[0])}" aria-pressed="${assessmentAnswers.samples[id]===option}">`:'<div class="as-plot-row">';
  return `${start}<span class="as-plot-name">${esc(row[0])}${supplemental.map(c=>`<small>${esc(s.columns[c])}: ${esc(row[c])}</small>`).join('')}</span><span class="as-plot-samples">${cols.map((c,i)=>`<span class="as-plot-line"><span class="as-plot-rule" aria-hidden="true"><i data-series="${i}" style="width:${100*rawNumber(row[c])/max}%"></i></span><b><span class="sr-only">${esc(s.columns[c])}: </span>${esc(row[c])}</b></span>`).join('')}</span>${pickStage?'</button>':'</div>'}`}).join('')}
 <p class="as-caption">${pickStage?'Wskaż etap na wykresie. ':''}Wspólna skala od zera.</p></div>`;
}
// Deliberately identical plates: these are labelled specimens, not a visual
// comparison of real tolerances. The readings alone distinguish the parts.
function sleevePlate(mark){
 return '<svg class="as-part-print" viewBox="0 0 124 90" aria-hidden="true" focusable="false"><g fill="none" stroke-linejoin="round" stroke-linecap="round"><path d="m18 64 59-18 25 8-54 21Z" fill="#ddd4c2" opacity=".7" stroke="none"/><path d="M37 67c-7-1-12-10-12-20 0-5 2-9 5-11l54-15c7-2 16 6 19 16s1 18-5 20L40 68Z" fill="#d7c6a9" stroke="#514b43" stroke-width="1.45"/><path d="m30 37 53-15c6-1 12 3 16 9L46 47c-6-8-10-10-16-10Z" fill="#f3e7d2" stroke="none"/><path d="m47 59 56-16m-55 19 53-16m-53 19 52-16m-11-25 4 2m4 8 3 7" stroke="#726656" stroke-width=".75"/><ellipse cx="37" cy="52.5" rx="10.6" ry="16.3" transform="rotate(-20 37 52.5)" fill="#e1cfad" stroke="#514b43" stroke-width="1.4"/><ellipse cx="37" cy="52.5" rx="5.6" ry="10" transform="rotate(-20 37 52.5)" fill="#594f44" stroke="#4b453c"/><path d="M39 44c-3 4-2 12 3 16-2 3-5 3-8-1-4-7-3-14 0-16 2-1 3-1 5 1Z" fill="#91816c" stroke="none"/><path d="m16 30 55-16m-53 12-1 9m54-26-1 9m-45 3 2 4m34-15 2 4" stroke="#8f7761" stroke-width=".8"/><path d="m18 30 6-3m-6 3 7 0m44-16-6 1m6-1-5 4" stroke="#79593e" stroke-width=".9"/></g><text x="66" y="46" transform="rotate(-16 66 46)" font-size="9" font-family="Georgia,serif" fill="#725f4c">'+esc(mark)+'</text></svg>';
}
function paperStamp(kind){
 const paths=kind==='scale'?'<path d="M9 29 29 21l17 6-19 9Z" fill="#c6b296"/><path d="M9 29v15l18 6V36Zm18 7 19-9v14l-19 9" fill="#dfcfaf"/><path d="m15 26 12-4 12 4-12 5Z" fill="#faf6e9"/><path d="m30 39 11-4v4l-11 4Z" fill="#6f746a"/>':'<path d="m13 13 27 3-4 33-27-3Z" fill="#e7d6b8"/><path d="m16 11 26 3-4 33-27-3Z" fill="#faf2dd"/><path d="m22 13 13 1 .3 4-13-1Z" fill="#b7a187"/><path d="m17 24 18 2m-19 3 16 2m-17 3 14 2"/>';
 return `<svg viewBox="0 0 54 56" aria-hidden="true" focusable="false"><g stroke="#635647" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none">${paths}</g></svg>`;
}
function sourceLedger(s,id){
 const facts=['reject_rate','owner','instruction','cause_or_note','handover_branch','order','parallel_path','one_station','missing_readings','revision_window','receipt_ledger'].includes(id);
 if(!facts)return '';
 return `<div class="as-ledger"><div class="as-ledger-top" aria-hidden="true">${paperStamp('sheet')}<span>${esc(sampleName(id,s))}</span></div><dl>${s.rows.map(r=>`<div><dt><span class="sr-only">${esc(s.columns[0])}: </span>${esc(r[0])}</dt><dd>${r.slice(1).map((v,i)=>`<span><small${r.length===2?' class="sr-only"':''}>${esc(s.columns[i+1])}: </small>${esc(v)}</span>`).join('')}</dd></div>`).join('')}</dl></div>`;
}
// The branch connects the two *parallel* paths from the prompt. Flow labels
// are values from distinct branches, not a series chain or a solved total.
function parallelFlow(s){
 return `<div class="as-flow-figure"><svg viewBox="0 0 300 92" aria-hidden="true" focusable="false">
 <g stroke="#cabfa9" stroke-width="1" fill="none"><path d="M22 75h251M37 67v11m112-11v11m118-11v11" stroke-dasharray="3 4"/></g>
 <g fill="none" stroke="#656153" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 43h38q7 0 7-7v-9q0-9 10-9h150q10 0 10 10v10q0 5 7 5h52"/><path d="M57 42v17q0 9 10 9h149q11 0 11-11V42"/></g>
 <g fill="#e1cfad" stroke="#665c4d" stroke-width="1.5"><rect x="98" y="12" width="17" height="12" rx="3"/><rect x="98" y="62" width="17" height="12" rx="3"/><path d="M0 37h15v12H0m283-12h14v12h-14Z"/></g>
 <g fill="#f3eddf" stroke="#765c48" stroke-width="1.3"><circle cx="158" cy="18" r="13"/><circle cx="158" cy="68" r="13"/></g>
 <g text-anchor="middle" fill="#534d42" font-size="13" font-weight="650">${s.rows.map((r,i)=>`<text x="158" y="${i===0?22:72}">${esc(r[0])}</text>`).join('')}</g>
 </svg><div class="as-flow-readings">${s.rows.map(r=>`<div><span>${esc(s.columns[0])} ${esc(r[0])}</span><b>${esc(r[1])}</b></div>`).join('')}</div></div>`;
}
function branchRecord(s){
 return `<div class="as-branch-record"><div class="as-branch-head"><span>${esc(s.columns[0])}</span><span>${esc(s.columns[1])}</span></div><div class="as-branch-rows">${s.rows.map(r=>`<div><strong>${esc(r[0])}</strong><i aria-hidden="true">→</i><span>${esc(r[1])}</span></div>`).join('')}</div></div>`;
}

function samplePlate(s,id){
 if(questionBank?.bank_version!=='work-samples.v2'||!Array.isArray(s.rows)||!s.rows.length||!s.rows.every(r=>Array.isArray(r)&&r.length===s.columns.length))return '';
 if(id==='flow'&&s.rows.length===2&&s.columns.length===2)return parallelFlow(s);
 if(id==='handover_branch'&&s.columns.length===2)return branchRecord(s);
 if(id==='limits'&&s.columns.length===2&&s.rows.length===3&&s.rows.every(row=>s.choices.includes(row[0]))){
  return `<div class="as-dimension-plate"><div class="as-specimens" role="group" aria-label="Wskaż część na rysunku">${s.rows.map(row=>{
   const option=s.choices.indexOf(row[0]);
   return `<button type="button" class="as-choice-specimen" data-answer-figure="${option}" aria-label="Wybierz część ${esc(row[0])}: ${esc(row[1])}" aria-pressed="${assessmentAnswers.samples[id]===option}">${sleevePlate(row[0])}<span class="as-spec-caption"><span>${esc(s.columns[0])} ${esc(row[0])}</span><b>${esc(row[1])}</b></span></button>`}).join('')}</div><p class="as-caption">Wskaż część na rysunku. Szkic bez skali.</p></div>`;
 }
 if(id==='units'&&s.columns.length===2&&s.rows.length===2)return `<div class="as-documents">${s.rows.map((r,i)=>`<figure>${paperStamp(i===0?'scale':'sheet')}<figcaption><span>${esc(r[0])}</span><b>${esc(r[1])}</b></figcaption></figure>`).join('')}</div>`;
 return rawPlot(s,id,assessmentBarColumns[id])||sourceLedger(s,id);
}
function sampleTable(s,id){
 const plate=samplePlate(s,id);
 const label=id==='limits'||id==='units'?'Rysunek':id==='flow'||id==='handover_branch'?'Schemat':assessmentBarColumns[id]?'Wykres':'Karta';
 return `<div class="assessment-data" data-source-sample="${esc(id)}"><div class="assessment-data-head"><h3>Dane do zadania</h3>${plate?`<div class="as-source-toggle" role="group" aria-label="Widok danych"><button type="button" aria-pressed="true" data-source-view="diagram" aria-controls="as-diagram">${esc(label)}</button><button type="button" aria-pressed="false" data-source-view="table" aria-controls="as-source">Tabela</button></div>`:''}</div>
 ${plate?`<div id="as-diagram" class="as-plate">${plate}</div>`:''}
 <div id="as-source" class="sample-scroll" ${plate?'hidden':''}><table><caption class="sr-only">Dane do zadania</caption><thead><tr>${s.columns.map(v=>`<th scope="col">${esc(v)}</th>`).join('')}</tr></thead>
 <tbody>${s.rows.map(r=>`<tr>${r.map((v,i)=>i===0?`<th scope="row">${esc(v)}</th>`:`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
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
 const backToTask=step.type==='samples'&&assessmentReturnTask?.sample===step.id?`<button type="button" class="as-task-return" data-return-to-task aria-label="Wróć do zadania: ${esc(assessmentReturnTask.title)}"><span aria-hidden="true">←</span> Wróć do zadania</button>`:'';
 assessment.innerHTML=`<article class="assessment-panel question-work assessment-segment question-sheet" data-step-type="${step.type}">
 <div class="assessment-progress"><span>${backToTask}${routeSkill?'Wybrany obszar':'Cała ścieżka'} <span aria-hidden="true">/</span> Krok ${currentStep+1} z ${steps.length}</span>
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
  assessment.querySelectorAll('[data-answer-figure]').forEach(node=>node.setAttribute('aria-pressed',String(node.dataset.answerFigure===input.value)));
  assessment.querySelector('[data-assessment=advance]').disabled=false;
 });
 questionFocus();
}
function exampleAnswers(){
 const behavior={diagnosis:3,precision:1,planning:2,handover:1,systems:2};
 const samples={cycle:0,batch:1,limits:0,units:0,order:1,stock:0,owner:0,instruction:2,flow:2,power:0};
 return {behavior:Object.fromEntries(Object.entries(behavior).filter(([id])=>id in questionBank.capabilities)),samples:Object.fromEntries(Object.entries(samples).filter(([id])=>id in questionBank.samples))};
}
function assessmentCasebook(skill,report){
 if(questionBank?.bank_version!==report.bank_version)return [];
 const samples=skillSamples(skill.id), byId=new Map(report.review.filter(item=>item.skill===skill.id).map(item=>[item.id,item]));
 if(samples.length!==skill.total||byId.size!==skill.attempted||
  [...byId.values()].filter(item=>item.correct===true).length!==skill.correct||
  [...byId.keys()].some(id=>!samples.some(([sampleId])=>sampleId===id)))return [];
 return samples.map(([id,sample])=>({id,sample,record:byId.get(id)}));
}
const caseState=c=>!c.record?'open':c.record.correct?'correct':'reviewed';
const caseStates={open:['○','Bez odpowiedzi'],correct:['✓','Trafna odpowiedź'],reviewed:['×','Do przećwiczenia']};
function assessmentMarks(correct,attempted,total,cases=[]){
 const kinds=cases.length?cases.map(caseState):Array.from({length:total},(_,i)=>i<correct?'correct':i<attempted?'reviewed':'open');
 return `<span class="sample-marks" aria-hidden="true">${kinds.map(k=>`<i class="${k}">${caseStates[k][0]}</i>`).join('')}</span>`;
}
function skillCard(s,active,report){
 const total=s.total??skillSamples(s.id).length,cases=assessmentCasebook(s,report);
 return `<li class="evidence-row"><button type="button" class="report-skill-choice" data-report-skill="${esc(s.id)}" aria-pressed="${s.id===active}" aria-controls="report-skill-detail" aria-label="${esc(s.label)}. Poprawne odpowiedzi: ${s.correct}. Wykonane próby: ${s.attempted} z ${total}.">
 <span class="report-skill-label">${esc(s.label)}</span>
 <span class="evidence-mark">${assessmentMarks(s.correct,s.attempted,total,cases)}<small>${s.attempted} z ${total} wykonano</small></span>
 <span class="report-skill-arrow" aria-hidden="true">›</span></button></li>`;
}
function caseReading(c,example){
 const status=caseStates[caseState(c)],choice=example?'Odpowiedź w przykładzie':'Twoja odpowiedź';
 return `<article id="report-sample-reading" class="as-case-reading" data-case-id="${esc(c.id)}"><p class="as-case-question">${esc(c.sample.question)}</p>
 ${c.record?`<p class="as-case-choice"><b>${choice}:</b> ${esc(c.record.choice)}</p><details class="as-case-explain"><summary>Wyjaśnienie</summary><p>${esc(c.record.explanation)}</p></details>`:`<p class="as-case-choice">${status[1]}.</p>`}
 <button type="button" class="as-link" data-quick="${esc(c.id)}">${example?'Otwórz własną próbę':c.record?'Wróć do tej próby':'Rozwiąż tę próbę'} <span aria-hidden="true">↗</span></button></article>`;
}
function skillDetail(s,report,example){
 const total=s.total??skillSamples(s.id).length, cases=assessmentCasebook(s,report);
 const self=Number.isInteger(s.behavior)?questionBank.behavior_options[s.behavior]:'Nie podano';
 // Put an actual answered sample first in the inspector, not necessarily
 // the first position in a bank; keep all four buttons in bank order.
 const selected=cases.find(c=>c.record)||cases[0];
 return `<div class="report-skill-heading"><div><p class="assessment-small-cap">Próby w obszarze</p><h4>${esc(s.label)}</h4></div></div>
 <div class="report-skill-stats as-skill-stats" aria-label="Podsumowanie obszaru"><div><b>${s.correct}</b><span>trafne</span></div><div><b>${s.attempted-s.correct}</b><span>do przećwiczenia</span></div><div><b>${total-s.attempted}</b><span>bez odpowiedzi</span></div></div>
 ${!s.attempted?'<p class="report-skill-summary as-empty-caption">Brak odpowiedzi nie oznacza braku umiejętności.</p>':''}
 ${selected?`<div class="as-case-list" role="group" aria-label="Wybierz próbę do wglądu">${cases.map(c=>{const state=caseState(c),status=caseStates[state];return `<button type="button" data-report-case="${esc(c.id)}" aria-controls="report-sample-reading" aria-pressed="${c===selected}"><i class="as-case-dot ${state}" aria-hidden="true">${status[0]}</i><span>${esc(sampleName(c.id,c.sample))}</span><span class="sr-only">: ${status[1]}</span></button>`}).join('')}</div>${caseReading(selected,example)}`:''}
 <details class="as-self-note"><summary>Samoopis · osobna deklaracja</summary><p>${esc(self)}</p></details>
 <button class="secondary report-skill-start" data-track="${esc(s.id)}">Ćwicz ten obszar <span aria-hidden="true">→</span></button>`;
}
function mountSkillDetail(rows,report,example,initial){
 const buttons=assessment.querySelectorAll('[data-report-skill]'),detail=el('report-skill-detail');let current=initial;
 buttons.forEach(button=>button.addEventListener('click',()=>{
  const selected=rows.find(row=>row.id===button.dataset.reportSkill);if(!selected)return;
  buttons.forEach(item=>item.setAttribute('aria-pressed',String(item===button)));
  current=selected;detail.innerHTML=skillDetail(selected,report,example);
  if(matchMedia('(max-width: 600px)').matches&&detail.getBoundingClientRect().top>innerHeight-90)detail.scrollIntoView({block:'start'});
 }));
 detail.addEventListener('click',e=>{
  const button=e.target.closest('[data-report-case]');if(!button||!current)return;
  const item=assessmentCasebook(current,report).find(c=>c.id===button.dataset.reportCase);
  if(!item)return;
  detail.querySelectorAll('[data-report-case]').forEach(node=>node.setAttribute('aria-pressed',String(node===button)));
  detail.querySelector('#report-sample-reading').outerHTML=caseReading(item,example);
 });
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
 assessmentReturnTask=null;
 el('heading').textContent=example?'Przykładowy wynik':'Twój wynik';
 currentStep=-1;
 const ticket=++reportSequence;
 assessment.innerHTML='<p class="loading-note" role="status">Przygotowuję podsumowanie odpowiedzi…</p>';
 try{
  const report=await api('assessment',await AivadirRevisionClient.payload({profile:example?demo:profile,answers:example?exampleAnswers():assessmentAnswers},{example}));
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
  const nextSection=`<section class="duty-section assessment-next report-next-pane"><h2>${example?'Ćwiczenia z przykładu':attempted?'Ćwiczenia z całego wyniku':'Ćwiczenia do wyboru'}</h2>
  ${selection.length?`${dutyCard(selection[0],example)}
  ${selection.length>1?`<details class="other-duties"><summary>Inne propozycje (${selection.length-1})</summary>${selection.slice(1).map(d=>dutyCard(d,example)).join('')}</details>`:''}`:`<p>${attempted?'Brak zadań w wybranych warunkach. Możesz zmienić ustawienia lub zajrzeć do mapy zadań.':'Najpierw wykonaj próbę, żeby otrzymać propozycję opartą na Twojej odpowiedzi. Mapę zadań możesz przejrzeć w każdej chwili.'}</p>`}</section>`;

  assessment.innerHTML=`<section class="report-sheet assessment-segment report-segment"><div class="report-intro"><div><div class="folio"><i aria-hidden="true"></i> ${example?'Raport przykładowy':'Twój raport'}</div>
  <h2 data-focus tabindex="-1">${attempted?'Co pokazały próby?':'Nie ma jeszcze wyników prób.'}</h2>
  <p>${attempted?'Wynik wykonanych ćwiczeń, nie ocena osobowości.':'Brak odpowiedzi nie oznacza braku umiejętności. Samoopis nie zastępuje próby.'}</p>
  </div><div class="coverage-stamp"><b>${esc(attempted)} <span>/ ${esc(total)}</span></b><small>wykonane próby</small></div></div>
  <div class="assessment-result-counts" aria-label="Wynik prób"><div><strong>${correct}</strong><span><i class="correct" aria-hidden="true">✓</i> Trafne odpowiedzi</span></div><div><strong>${attempted-correct}</strong><span><i class="reviewed" aria-hidden="true">×</i> Do przećwiczenia</span></div><div><strong>${total-attempted}</strong><span><i aria-hidden="true">·</i> Bez odpowiedzi</span></div></div>
  <div class="report-controls">${example?`<button class="primary" data-assessment="begin">${countAnswered(assessmentAnswers.samples)||countAnswered(assessmentAnswers.behavior)?'Wróć do mojej próby':'Rozpocznij własną próbę'} <span aria-hidden="true">→</span></button><button class="secondary" data-open-development>Poznaj kierunki rozwoju</button>`:`<button class="primary" data-open-development>Kierunek rozwoju <span aria-hidden="true">→</span></button><button class="secondary" data-assessment="begin">${attempted===total?'Przejrzyj odpowiedzi':'Wróć do ćwiczeń'}</button>${history}
  <button class="text-btn" data-assessment="revise">Zmień odpowiedzi</button><button class="text-btn" data-assessment="new">Nowa próba</button>`}</div>
  <div class="evidence-head"><h3>Obszary prób</h3>${selfCount?`<span>Samoopisy: ${selfCount}/${order.length}</span>`: ''}</div>
  <div class="assessment-evidence-layout"><ul class="evidence-rows" aria-label="Obszary prób">${rows.map(s=>skillCard(s,focusSkill?.id,report)).join('')}</ul>
  <section id="report-skill-detail" class="report-skill-detail" aria-live="polite">${focusSkill?skillDetail(focusSkill,report,example):''}</section>${nextSection}</div>
  <div class="marks-legend" aria-label="Legenda znaczników"><span><i class="correct" aria-hidden="true">✓</i> Trafna odpowiedź</span><span><i class="reviewed" aria-hidden="true">×</i> Do przećwiczenia</span><span><i aria-hidden="true">·</i> Brak próby</span></div>
  ${report.review.length?`<details class="assessment-review"><summary>Sprawdź rozwiązania prób (${report.review.length})</summary><ol>${report.review.map(item=>`<li><b>${esc(item.question)}</b><small>${item.correct?'Trafna odpowiedź':'Do przećwiczenia'}: ${esc(item.choice)}</small><details class="assessment-review-explanation"><summary>Dlaczego?</summary><p>${esc(item.explanation)}</p></details></li>`).join('')}</ol></details>`:''}</section>`;
  mountSkillDetail(rows,report,example,focusSkill);
  if(receipt){
   const b=assessment.querySelector('[data-action-save]'), status=assessment.querySelector('[data-save-message]');
   b.onclick=()=>{const r=receipt.save();status.className='save-message';status.textContent=r.message;if(r.ok||r.status==='duplicate'){b.disabled=true;b.textContent='Zapisano w historii';}};
  }
  questionFocus();
 }catch(error){
  if(ticket!==reportSequence||assessment.hidden)return;
  assessment.replaceChildren(document.createTextNode(error.message+' '));
  const b=document.createElement('button');b.className='secondary';const conflict=AivadirRevisionClient.isConflict(error);if(conflict)AivadirRevisionClient.showConflict();b.textContent=conflict?'Otwórz Mój plan':'Spróbuj ponownie';b.onclick=conflict?()=>viewPlan(true):()=>showAssessmentReport(example);assessment.append(b);
 }
}

function ensurePersonal(){
 if(isDemo){profile=emptyProfile();showProfile();edit();}
}
// Shared, bounded entry point. Merely viewing a sample records no answer,
// attempt, plan item or history. Invalid or not-yet-loaded IDs do nothing.
function openAssessmentSkill(skillId,quickId=null,origin=null){
 if(!questionBank||typeof skillId!=='string'||!Object.hasOwn(questionBank.capabilities,skillId))return false;
 if(quickId!==null&&(typeof quickId!=='string'||!Object.hasOwn(questionBank.samples,quickId)||questionBank.samples[quickId].skill!==skillId))return false;
 assessmentReturnTask=quickId&&origin&&typeof origin.id==='string'&&Object.hasOwn(catalog.tasks,origin.id)&&Number.isInteger(origin.stage)&&origin.stage>=1&&origin.stage<=3
  ?{id:origin.id,stage:origin.stage,title:String(origin.title||catalog.tasks[origin.id].title),sample:quickId}:null;
 selectView('assessment');ensurePersonal();routeSkill=skillId;
 const st=assessmentSteps();
 currentStep=quickId!==null?st.findIndex(v=>v.type==='samples'&&v.id===quickId):st.findIndex(v=>!Object.hasOwn(assessmentAnswers[v.type],v.id));
 if(currentStep<0)currentStep=0;
 showAssessmentQuestion();return true;
}
assessment.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b||b.disabled||!questionBank)return;
 if(b.hasAttribute('data-return-to-task')&&assessmentReturnTask){
  const origin=assessmentReturnTask;assessmentReturnTask=null;openDevelopment(origin);return;
 }
 if(b.hasAttribute('data-answer-figure')){
  const step=currentStep>=0?assessmentSteps()[currentStep]:null;
  if(step?.type!=='samples'||!['limits','cycle'].includes(step.id))return;
  const input=[...assessment.querySelectorAll('input[name=answer]')].find(n=>n.value===b.dataset.answerFigure);
  if(input&&!input.disabled){input.checked=true;input.dispatchEvent(new Event('change',{bubbles:true}));}
  return;
 }
 if(b.dataset.sourceView){
  const host=b.closest('.assessment-data'), diagram=host?.querySelector('#as-diagram'), table=host?.querySelector('#as-source');
  if(!diagram||!table)return;
  host.querySelectorAll('[data-source-view]').forEach(node=>node.setAttribute('aria-pressed',String(node===b)));
  diagram.hidden=b.dataset.sourceView!=='diagram';table.hidden=b.dataset.sourceView!=='table';return;
 }
 const {assign,assessmentTopic:topic,track,quick}=b.dataset;
 if(topic){profile.topics=profile.topics.includes(topic)?profile.topics.filter(k=>k!==topic):[...profile.topics,topic];b.setAttribute('aria-pressed',String(profile.topics.includes(topic)));return;}
 if(assign){plan[assign]??={done:false,due:null};plan[assign].duty=true;viewPlan(true,assign);el('heading').setAttribute('tabindex','-1');el('heading').focus();return;}
 if(track||quick){openAssessmentSkill(track||questionBank.samples[quick]?.skill,quick||null);return;}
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
