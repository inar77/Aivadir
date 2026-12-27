'use strict';

let questionBank = null;
let assessmentAnswers = {behavior: {}, samples: {}};
let currentStep = -1;
let reportSequence = 0;
const assessment = el('assessment');
const answerLabels = {
 supported: 'Mocny wynik w próbach',
 partial: 'Wstępny sygnał',
 review: 'Obszar do przećwiczenia',
 missing: 'Bez wyniku próby',
};

function showAssessment() {
 selectView('assessment');
 el('heading').textContent = 'Ocena predyspozycji';
 if (!questionBank) {
  assessment.textContent = 'Wczytuję pytania…';
  api('assessment').then(bank => {
   questionBank = bank;
   showAssessmentIntro();
  }).catch(error => { assessment.textContent = error.message; });
 } else if (currentStep >= 0) {
  showAssessmentQuestion();
 } else {
  showAssessmentIntro();
 }
}

function showAssessmentIntro() {
 const attempted = Object.values(assessmentAnswers.samples).filter(value => value !== null).length;
 const active = Object.keys(assessmentAnswers.behavior).length || Object.keys(assessmentAnswers.samples).length;
 assessment.innerHTML = `
 <div class="assessment-intro">
   <div>
     <h2>W jakiej pracy wykorzystasz swoje mocne strony?</h2>
     <p>Opisz, jak reagujesz w pracy, i rozwiąż krótkie zadania. Wynik wskaże obowiązki, które możesz wypróbować w wybranej branży.</p>
     <div class="actions">
       <button class="primary" data-assessment="begin">${active?'Kontynuuj ocenę':'Rozpocznij ocenę'}</button>
       <button class="secondary" data-assessment="${active?'report':'example'}">${active?'Zobacz mój wynik':'Zobacz przykładowy wynik'}</button>
     </div>
   </div>
   <div class="art">${scene('line')}</div>
 </div>
 <div class="assessment-grid">
   <article class="card"><h3>1. Jak pracujesz</h3><p>Pięć sytuacji i preferencje dotyczące warunków pracy.</p></article>
   <article class="card"><h3>2. Co potrafisz pokazać</h3><p>Dziesięć prób z danych, organizacji pracy i komunikacji. ${attempted?attempted+' rozwiązano.':''}</p></article>
   <article class="card"><h3>3. Co możesz przejąć</h3><p>Obowiązki z uzasadnieniem i próbnym przydziałem do planu.</p></article>
 </div>`;
}

function assessmentSteps() {
 const styles = [{type: 'settings'}];
 const behaviors = Object.keys(questionBank.capabilities).map(id => ({type:'behavior', id}));
 const samples = Object.keys(questionBank.samples).map(id => ({type:'samples', id}));
 return [...styles, ...behaviors, ...samples];
}

function preferenceFields() {
 return `
 ${select('assessment-sector', catalog.sectors, profile.sector, 'Branża')}
 ${select('assessment-goal', catalog.goals, profile.goal, 'Cel')}
 <fieldset><legend>Zainteresowania</legend><div class="chips">
  ${Object.entries(catalog.topics).map(([id,label]) => `<button data-assessment-topic="${id}" aria-pressed="${profile.topics.includes(id)}">${label}</button>`).join('')}
 </div></fieldset>
 ${select('assessment-minutes', {15:'15 minut',30:'30 minut',45:'45 minut',60:'1 godzina', [profile.minutes]: profile.minutes+' minut'}, profile.minutes, 'Czas na próbny przydział')}
 <label class="check"><input id="assessment-onsite" type="checkbox" ${profile.onsite?'checked':''}>Mogę pracować na miejscu</label>
 ${catalog.style.map(([question,left,right], i) => select(
  'assessment-style-'+i, {0:left, 2:'Obie formy', 4:right, none:'Bez preferencji'},
  profile.style[i] === null ? 'none' : profile.style[i] < 2 ? 0 : profile.style[i] > 2 ? 4 : 2, question
 )).join('')}`;
}

function bindAssessmentPreferences() {
 for (const [field, parse] of [['sector', value=>value], ['goal', value=>value], ['minutes', Number]]) {
  el('assessment-'+field).onchange = e => { profile[field] = parse(e.target.value); };
 }
 el('assessment-onsite').onchange = e => { profile.onsite = e.target.checked; };
 catalog.style.forEach((_, i) => {
  el('assessment-style-'+i).onchange = e => {
   profile.style[i] = e.target.value === 'none' ? null : Number(e.target.value);
  };
 });
}

function sampleTable(sample) {
 return `<table><thead><tr>${sample.columns.map(cell=>`<th scope="col">${cell}</th>`).join('')}</tr></thead>
 <tbody>${sample.rows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}

function questionContent(step) {
 if (step.type === 'settings') {
  return `<h2>Gdzie i jak możesz pracować?</h2><p>Te ustawienia pomogą dobrać wykonalne obowiązki.</p><div class="assessment-fields">${preferenceFields()}</div>`;
 }
 const behavior = step.type === 'behavior';
 const sample = questionBank.samples[step.id];
 const category = questionBank.capabilities[behavior?step.id:sample.skill];
 const type = behavior?'behavior':'samples';
 const options = behavior?questionBank.behavior_options:sample.choices;
 const selected = assessmentAnswers[type][step.id];
 return `<div class="eyebrow">${behavior?'Samoopis':'Próba pracy'} · ${category.label}</div>
 <h2>${behavior?category.question:sample.question}</h2>
 ${behavior?`<p>${category.behavior}</p>`:`<p>${sample.prompt}</p>${sampleTable(sample)}`}
 <fieldset class="assessment-options"><legend class="sr-only">Wybierz odpowiedź</legend>
 ${options.map((option,i)=>`<label class="assessment-option"><input name="answer" type="radio" value="${i}" ${selected===i?'checked':''}><span>${option}</span></label>`).join('')}
 </fieldset>`;
}

function showAssessmentQuestion() {
 const steps = assessmentSteps();
 const step = steps[currentStep];
 if (!step) return;
 const answered = step.type === 'settings' || Number.isInteger(assessmentAnswers[step.type][step.id]);
 assessment.innerHTML = `
 <article class="assessment-panel">
  <div class="assessment-progress"><span>Krok ${currentStep+1} z ${steps.length}</span>
   <progress aria-label="Postęp oceny" max="${steps.length}" value="${currentStep+1}"></progress></div>
  ${questionContent(step)}
  <div class="actions">
    <button class="primary" data-assessment="advance" ${answered?'':'disabled'}>${currentStep===steps.length-1?'Oblicz mój wynik':'Dalej'}</button>
    ${step.type==='settings'?'':'<button class="secondary" data-assessment="skip">Pomiń</button>'}
    <button class="link" data-assessment="back">${currentStep?'Wstecz':'Wróć do wprowadzenia'}</button>
  </div>
 </article>`;
 if (step.type === 'settings') bindAssessmentPreferences();
 else assessment.querySelectorAll('input[name=answer]').forEach(input => {
  input.onchange = () => {
   assessmentAnswers[step.type][step.id] = Number(input.value);
   assessment.querySelector('[data-assessment=advance]').disabled = false;
  };
 });
 assessment.querySelector('h2').setAttribute('tabindex','-1');
 assessment.querySelector('h2').focus({preventScroll:true});
}

function exampleAnswers() {
 return {
  behavior: {diagnosis:3, precision:1, planning:2, handover:1, systems:2},
  samples: {cycle:0, batch:1, limits:0, units:0, order:1, stock:0, owner:0, instruction:2, flow:2, power:0},
 };
}

function skillCard(skill) {
 const behavior = skill.behavior === null?'Pominięto samoopis':questionBank.behavior_options[skill.behavior];
 return `<div class="skill-card ${skill.support}">
 <b>${skill.label}</b>
 <span>${answerLabels[skill.support]}${skill.attempted?' · '+skill.correct+' / '+skill.attempted:''}</span>
 <div class="sample-marks" aria-hidden="true">${[0,1].map(n=>`<i class="${n<skill.correct?'correct':n<skill.attempted?'attempted':''}"></i>`).join('')}</div>
 <small>${behavior}</small>
 </div>`;
}

function dutyCard(duty, example) {
 const matched = [...duty.interests,...duty.style];
 const kind = duty.primary_supported?'Do próbnego przydziału':'Do sprawdzenia';
 return `<article class="card duty-card">
 <div class="eyebrow">${duty.area} · ${kind}</div>
 <h3>${duty.title}</h3><p>${duty.action}</p>
 <dl>
 <dt>Wyniki prób</dt><dd>${duty.confirmed.join(', ')||'Brak dwóch trafnych odpowiedzi w wymaganym obszarze'}</dd>
 ${duty.pending.length?`<dt>Do sprawdzenia</dt><dd>${duty.pending.join(', ')}</dd>`:''}
 ${matched.length?`<dt>Preferencje</dt><dd>${matched.join(', ')}</dd>`:''}
 <dt>Próbny przydział · ${duty.minutes} min · ${duty.onsite?'na miejscu':'także zdalnie'}</dt><dd>${duty.trial}</dd>
 <dt>Kryterium ukończenia</dt><dd>${duty.success}</dd>
 </dl>
 ${example?'':`<button class="primary" data-assign="${duty.id}">Przydziel sobie do planu</button>`}
 </article>`;
}

async function showAssessmentReport(example=false) {
 currentStep = -1;
 const ticket = ++reportSequence;
 assessment.textContent = 'Obliczam wynik…';
 try {
  const relevantProfile = example?demo:profile;
  const report = await api('assessment', {profile: relevantProfile, answers: example?exampleAnswers():assessmentAnswers});
  if (ticket !== reportSequence || assessment.hidden) return;
  const strong = report.skills.filter(skill=>skill.support==='supported').map(skill=>skill.label);
  assessment.innerHTML = `
  <article class="assessment-panel assessment-report">
   <div class="eyebrow">${example?'Przykładowy raport':'Twój raport'} · ${report.attempted} z ${report.total_samples} prób</div>
   <h2>${strong.length?'Najmocniejsze wyniki w próbach':'Wyniki do dalszego sprawdzenia'}</h2>
   <p>${strong.length?strong.join(' i '):'Do wskazania mocnego wyniku w danym obszarze potrzebne są dwie trafne odpowiedzi.'}</p>
   <p class="assessment-note">Próbki sprawdzają wąskie czynności. Rzeczywiste dopasowanie sprawdzisz przez próbny przydział z kryterium ukończenia.</p>
   <div class="skill-grid">${report.skills.map(skillCard).join('')}</div>
  </article>
  <div class="row assessment-heading"><h2>Proponowane obowiązki</h2><button class="secondary" data-assessment="${example?'begin':'revise'}">${example?'Rozpocznij własną ocenę':'Zmień odpowiedzi'}</button></div>
  <section class="cards">${report.duties.length?report.duties.map(duty=>dutyCard(duty,example)).join(''):
  '<div class="empty"><p>W tej branży nie ma prób zgodnych z Twoją dostępnością. Zmień ustawienia na pierwszym ekranie oceny.</p></div>'}</section>
  ${report.review.length?`<details class="assessment-review"><summary>Sprawdź rozwiązania prób</summary><ul>${report.review.map(item=>`<li><b>${item.question}</b><p>${item.correct?'Trafna odpowiedź':'Do powtórzenia'} · ${item.choice}</p><small>${item.explanation}</small></li>`).join('')}</ul></details>`:''}`;
 } catch (error) {
  if (ticket !== reportSequence) return;
  assessment.textContent = error.message;
  const retry = document.createElement('button');
  retry.className = 'secondary';
  retry.textContent = 'Spróbuj ponownie';
  retry.onclick = () => showAssessmentReport(example);
  assessment.append(' ', retry);
 }
}

assessment.addEventListener('click', event => {
 const button = event.target.closest('button');
 if (!button || !questionBank) return;
 const assign = button.dataset.assign;
 const topic = button.dataset.assessmentTopic;
 if (topic) {
  profile.topics = profile.topics.includes(topic)?profile.topics.filter(id=>id!==topic):[...profile.topics,topic];
  button.setAttribute('aria-pressed',String(profile.topics.includes(topic)));
  return;
 }
 if (assign) {
  plan[assign] ??= {done:false,due:null};
  plan[assign].duty = true;
  viewPlan(true);
  return;
 }
 const action = button.dataset.assessment;
 if (action === 'begin' || action === 'revise') {
  if(isDemo){
   profile=emptyProfile();
   showProfile();
   edit();
  }
  const missing = action==='begin'?assessmentSteps().findIndex(step=>step.id && !Object.hasOwn(assessmentAnswers[step.type],step.id)):-1;
  currentStep = Object.keys(assessmentAnswers.behavior).length && missing>0?missing:0;
  showAssessmentQuestion();
 }
 if (action === 'report' || action === 'example') showAssessmentReport(action==='example');
 if (action === 'back') {
  currentStep--;
  if (currentStep < 0) showAssessmentIntro();
  else showAssessmentQuestion();
 }
 if (action === 'advance' || action === 'skip') {
  const steps = assessmentSteps();
  const step = steps[currentStep];
  if (action === 'skip') assessmentAnswers[step.type][step.id] = null;
  if (currentStep === 0) { showProfile(); edit(); }
  currentStep++;
  if (currentStep === steps.length) showAssessmentReport();
  else showAssessmentQuestion();
 }
});
el('assessment-tab').onclick = showAssessment;
