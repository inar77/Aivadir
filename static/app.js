'use strict';
const $=s=>document.querySelector(s);
const el=id=>document.getElementById(id);
const labels=['Zaczynam','Z pomocą','Samodzielnie','Uczę innych'];
const demo={skills:{analysis:2,tech:2,detail:1,planning:1,communication:1,writing:1},topics:['robots','data'],goal:'solve',sector:'all',minutes:45,onsite:true,style:[3,1,3]};
let catalog,profile=structuredClone(demo),items=[],expanded=false,sequence=0,plan={},samples={},isDemo=true;
const dialog=el('dialog');
async function api(url,data){
 const response=await fetch('/api/'+url,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});
 if(!response.ok)throw Error('Nie udało się pobrać danych. Spróbuj ponownie.');
 return response.json();
}
function select(key,values,current,label){
 return '<label for="'+key+'">'+label+'</label><select id="'+key+'">'+Object.entries(values).map(([v,name])=>'<option value="'+v+'" '+(String(current)===v?'selected':'')+'>'+name+'</option>').join('')+'</select>';
}
function edit(){
 isDemo=false;el('status').textContent='Twój profil';refresh();
}
function showProfile(){
 const blank={...Object.fromEntries(labels.map((label,i)=>[i,label])),none:'Nie wiem'};
 el('profile').innerHTML=`
 <div class="row"><h2>Mój profil</h2><button class="link" id="edit" aria-expanded="false">Edytuj</button></div>
 <div id="fields" class="compact">
 ${select('sector',catalog.sectors,profile.sector,'Obszar pracy')}
 ${select('goal',catalog.goals,profile.goal,'Mój cel')}
 <label>Zainteresowania</label>
 <div class="chips">${Object.entries(catalog.topics).map(([k,v])=>`<button data-topic="${k}" aria-pressed="${profile.topics.includes(k)}">${v}</button>`).join('')}</div>
 <details><summary>Umiejętności</summary><p>Oceń, z jakim wsparciem wykonujesz typowe zadania. Możesz pominąć dowolną pozycję.</p>
 ${Object.entries(catalog.skills).map(([k,v])=>`<div class="row">${select(k,blank,profile.skills[k]??'none',v)}</div>`).join('')}</details>
 <details><summary>Styl pracy</summary><p>Wybierz to, co jest Ci bliższe. Środek oznacza równowagę.</p>
 ${catalog.style.map(([q,l,r],i)=>`<label for="style${i}">${q}</label><input id="style${i}" type="range" min="0" max="4" value="${profile.style[i]??2}" ${profile.style[i]===null?'disabled':''}><div class="row"><small>${l}</small><small>${r}</small></div><label class="check"><input type="checkbox" id="skip${i}" ${profile.style[i]===null?'checked':''}>Pomiń tę odpowiedź</label>`).join('')}</details>
 <details open><summary>Dostępność</summary>
 ${select('minutes',{15:'15 minut',30:'30 minut',45:'45 minut',60:'1 godzina'},profile.minutes,'Czas na jedno ćwiczenie')}
 <label class="check"><input id="onsite" type="checkbox" ${profile.onsite?'checked':''}>Mogę pracować na miejscu</label>
 </details></div>`;
 el('edit').onclick=()=>{const hide=el('fields').classList.toggle('compact');el('edit').textContent=hide?'Edytuj':'Pokaż zadania';el('edit').setAttribute('aria-expanded',!hide)};
 for(const id of ['sector','goal','minutes','onsite'])el(id).onchange=e=>{profile[id]=id==='onsite'?e.target.checked:id==='minutes'?+e.target.value:e.target.value;edit()};
 for(const id of Object.keys(catalog.skills))el(id).onchange=e=>{profile.skills[id]=e.target.value==='none'?null:+e.target.value;edit()};
 document.querySelectorAll('[data-topic]').forEach(btn=>btn.onclick=()=>{
  const id=btn.dataset.topic;
  profile.topics=profile.topics.includes(id)?profile.topics.filter(k=>k!==id):[...profile.topics,id];
  btn.setAttribute('aria-pressed',profile.topics.includes(id));edit();
 });
 catalog.style.forEach((_,i)=>{
  const range=el('style'+i);
  range.oninput=()=>{profile.style[i]=+range.value;edit()};
  el('skip'+i).onchange=e=>{range.disabled=e.target.checked;profile.style[i]=range.disabled?null:+range.value;edit()};
 });
}
const join=xs=>xs.join(', ');
const meta=t=>`<div class="meta"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M10 5v5l3 2"/></svg>${t.minutes} min · ${t.onsite?'Na miejscu':'Także zdalnie'}</div>`;
const art=t=>`<div class="art">${scene(t.id)}</div>`;
function reasons(t){
 const basis=[...t.interests];
 if(t.goal)basis.push(catalog.goals[profile.goal]);
 const development=t.practice.map(n=>n.name);
 return `<div class="reasons">
 <div class="reason"><b>Cel i zainteresowania</b>${join(basis)||'Poznaj nowy obszar'}</div>
 <div class="reason"><b>Mocne strony</b>${join(t.strengths)||'Do sprawdzenia w próbie'}</div>
 <div class="reason"><b>${development.length?'Do przećwiczenia':t.unknown.length?'Do sprawdzenia':'Styl pracy'}</b>${join(development.length?development:t.unknown.length?t.unknown:t.style)||'Porównaj z preferencjami'}</div>
 </div>`;
}
const controls=t=>`<div class="actions"><button class="primary" data-test="${t.id}">${Object.hasOwn(samples,t.id)?'Powtórz próbę':'Spróbuj zadania'} →</button><button class="secondary" data-explain="${t.id}">Dlaczego?</button></div>`;
function render(){
 const [first,...rest]=items;
 if(!first){el('results').innerHTML='<div class="empty"><h2>Brak zadań w tym zakresie</h2><p>Wydłuż dostępny czas albo wybierz inny obszar. Zadania na miejscu wymagają osobnej zgody.</p></div>';return}
 const neutral=profile.goal==='explore'&&!profile.topics.length&&!Object.values(profile.skills).some(v=>v!==null)&&profile.style.every(v=>v===null);
 el('results').innerHTML=`
 <article class="hero"><div class="intro"><div class="copy">
 <span class="badge">${neutral?'Na początek':'Propozycja dla Ciebie'}</span>
 <h2 class="title">${first.title}</h2><p>${first.brief}</p>${meta(first)}${controls(first)}
 </div><div class="art"><span class="no">${first.area}</span>${scene(first.id)}</div></div>
 ${reasons(first)}</article>
 ${rest.length?`<div class="row subtitle"><strong>Inne kierunki</strong><small>${items.length} dostępnych zadań</small></div>
 <div class="cards">${rest.slice(0,expanded?rest.length:2).map(t=>`<article class="card">
 <div class="row"><div><div class="eyebrow">${t.area}</div><h3>${t.title}</h3></div>${art(t)}</div>
 <p>${t.brief}</p>${meta(t)}${controls(t)}</article>`).join('')}</div>`:''}
 ${rest.length>2?`<button class="secondary more" id="expand">${expanded?'Pokaż mniej':'Pokaż pozostałe ('+(rest.length-2)+')'}</button>`:''}`;
 if(el('expand'))el('expand').onclick=()=>{expanded=!expanded;render()};
}
async function refresh(){
 const ticket=++sequence;
 try{
  const result=await api('suggest',profile);
  if(ticket!==sequence)return;
  items=result.items;render();
 }catch(e){if(ticket===sequence)el('results').textContent=e.message}
}
function openModal(html){
 el('body').innerHTML=html;if(!dialog.open)dialog.showModal();dialog.scrollTop=0;
}
el('close').onclick=()=>dialog.close();
const addButton=id=>`<button class="secondary" data-add="${id}">${Object.hasOwn(plan,id)?'Zobacz w planie':'+ Dodaj do planu'}</button>`;
function explain(t){
 openModal(`<div class="eyebrow">Skąd ta propozycja?</div><h2>${t.title}</h2>
 <p>${t.goal?'Ćwiczysz wybrany cel „'+catalog.goals[profile.goal]+'”. ':''}${t.interests.length?'Wspólne zainteresowania to '+join(t.interests)+'.':'Możesz poznać nowy obszar.'}</p>
 <table><tr><th>Umiejętność</th><th>Twój opis</th><th>Przyda się</th></tr>
 ${Object.entries(t.needs).map(([name,n])=>`<tr><td>${name}</td><td>${labels[profile.skills[Object.keys(catalog.skills).find(k=>catalog.skills[k]===name)]]||'Brak informacji'}</td><td>${labels[n]}</td></tr>`).join('')}</table>
 <h3>Warunki pracy</h3><p>${join(t.style)||'Brak wyraźnej zbieżności stylu.'}${t.contrast.length?' Zadanie może wymagać innego podejścia. '+join(t.contrast)+'.':''}</p>
 <p>${t.practice.length?'Warto poprosić o wsparcie w obszarze „'+t.practice[0].name+'”. ':''}To propozycja na podstawie Twoich deklaracji. Wypróbuj zadanie i porównaj je z własnymi odczuciami.</p>
 <div class="actions"><button class="primary" data-test="${t.id}">Spróbuj zadania →</button>${addButton(t.id)}</div>`);
}
function exercise(t){
 openModal(`<div class="eyebrow">Krótka próba · ${t.area}</div><h2>${t.title}</h2><p>${t.task}</p>
 <table>${t.rows.map((row,i)=>'<tr>'+row.map(cell=>i?'<td>'+cell+'</td>':'<th>'+cell+'</th>').join('')+'</tr>').join('')}</table>
 <h3>${t.question}</h3>
 ${t.choices.map((choice,i)=>`<button class="secondary option" aria-pressed="false" data-option="${i}">${choice}</button>`).join('')}
 <div id="feedback" aria-live="polite"></div><div class="actions"><button id="submit" class="primary" disabled>Sprawdź odpowiedź</button>${addButton(t.id)}</div>`);
 let choice;
 const opts=dialog.querySelectorAll('[data-option]'),submit=el('submit'),feedback=el('feedback');
 opts.forEach(btn=>btn.onclick=()=>{opts.forEach(o=>o.setAttribute('aria-pressed',o===btn));choice=+btn.dataset.option;submit.disabled=false});
 submit.onclick=async()=>{
  submit.disabled=true;opts.forEach(b=>b.disabled=true);
  try{
   const r=await api('tasks/'+t.id+'/check',{choice});
   if(!feedback.isConnected||!dialog.open)return;
   samples[t.id]=r.correct;
   feedback.innerHTML=`<div class="feedback ${r.correct?'':'retry'}"><b>${r.correct?'Dobra odpowiedź':'Spójrz jeszcze raz na dane'}</b><p>${r.explanation}</p></div><h3>Cel do wypróbowania · ${t.minutes} min</h3><p>${t.next_step}</p><small>Jedna odpowiedź nie przesądza o umiejętnościach. Samodzielnie zdecyduj, czy dodać zadanie do planu.</small>`;
   submit.hidden=true;render();feedback.scrollIntoView({block:'nearest'});
  }catch(e){submit.disabled=false;opts.forEach(b=>b.disabled=false);feedback.textContent=e.message}
 };
}
/* Private assessment journal. Only an explicit button stores a fixed, minimal
 * snapshot in this tab. The saved numbers never enter recommendation scoring. */
const HISTORY_LIMIT = 40;
let historyAttempts = [], activeAttemptId = null, historyGeneration = 0, importSequence = 0;
const uuid4 = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
const versionId = /^[a-zA-Z0-9._-]{1,40}$/;
const skillId = /^[a-z0-9][a-z0-9_-]{0,39}$/;

function matches(value, pattern) {
 // JS's $ end anchor can match before a trailing newline; require the full match.
 return typeof value === 'string' && pattern.exec(value)?.[0] === value;
}
function hasFields(obj, fields) {
 return obj !== null && typeof obj === 'object' && !Array.isArray(obj) &&
  Object.keys(obj).length === fields.length && fields.every(key => Object.hasOwn(obj, key));
}
function checkHistory(condition) {
 if (!condition) throw new Error('Niepoprawne archiwum prób.');
}
function checkSkillRow(row) {
 checkHistory(hasFields(row, ['id','label','attempted','correct','total']));
 checkHistory(matches(row.id, skillId) && typeof row.label === 'string' &&
  row.label.length > 0 && [...row.label].length <= 80 && row.label.trim() === row.label &&
  !/[\p{C}\p{Zl}\p{Zp}]/u.test(row.label));
 checkHistory([row.correct,row.attempted,row.total].every(Number.isInteger) &&
  0 <= row.correct && row.correct <= row.attempted && row.attempted <= row.total &&
  row.total >= 1 && row.total <= 1000);
}
function checkAttempt(entry) {
 checkHistory(hasFields(entry,['attempt_id','saved_at','bank_version','method_version','skills']));
 checkHistory(matches(entry.attempt_id, uuid4) && matches(entry.bank_version, versionId) &&
  matches(entry.method_version, versionId));
 checkHistory(matches(entry.saved_at,/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/) &&
  !entry.saved_at.startsWith('0000') && Number.isFinite(Date.parse(entry.saved_at)) &&
  new Date(entry.saved_at).toISOString() === entry.saved_at);
 checkHistory(Array.isArray(entry.skills) && entry.skills.length >= 1 && entry.skills.length <= 8);
 entry.skills.forEach(checkSkillRow);
 checkHistory(new Set(entry.skills.map(row => row.id)).size === entry.skills.length &&
  entry.skills.some(row => row.attempted > 0));
}
function readArchive(history) {
 checkHistory(hasFields(history,['version','active_attempt_id','attempts']) && history.version === 1 &&
  Array.isArray(history.attempts) && history.attempts.length <= HISTORY_LIMIT);
 history.attempts.forEach(checkAttempt);
 const ids = new Set(history.attempts.map(entry => entry.attempt_id));
 checkHistory(ids.size === history.attempts.length &&
  (history.active_attempt_id === null || ids.has(history.active_attempt_id)));
 return history;
}
function freshAttemptId() {
 if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
 const bytes = crypto.getRandomValues(new Uint8Array(16));
 bytes[6] = (bytes[6] & 15) | 64;
 bytes[8] = (bytes[8] & 63) | 128;
 const hex = Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('');
 return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
function newAttempt() {
 historyGeneration++;
 activeAttemptId = null;
}
function sameSummary(left, right) {
 if (left.bank_version !== right.bank_version || left.method_version !== right.method_version ||
  left.skills.length !== right.skills.length) return false;
 const previous = new Map(left.skills.map(row => [row.id, row]));
 return right.skills.every(row => {
  const match = previous.get(row.id);
  return match && row.label === match.label && row.correct === match.correct &&
   row.attempted === match.attempted && row.total === match.total;
 });
}
function prepareHistory(report, {example = false} = {}) {
 if (example || isDemo || !report || !Array.isArray(report.skills) || !report.attempted) return null;
 let id = activeAttemptId || freshAttemptId();
 let draft;
 try {
  const skills = report.skills.map(({id,label,correct,attempted,total}) => ({id,label,correct,attempted,total}));
  draft = {attempt_id:id, saved_at:new Date().toISOString(), bank_version:report.bank_version,
   method_version:report.method_version, skills};
  checkAttempt(draft);
  // Only coherent reports from this interactive assessment can be saved.
  checkHistory(report.attempted === skills.reduce((n,row) => n + row.attempted, 0) &&
   report.total_samples === skills.reduce((n,row) => n + row.total, 0));
 } catch { return null; }
 // The active draft can be resumed from a file. A retry or reopening the
 // same result is a no-op. A changed result gets a new immutable snapshot,
 // but only if explicitly saved; merely viewing it doesn't affect exports.
 const previous = historyAttempts.find(entry => entry.attempt_id === id);
 const alreadySaved = Boolean(previous && sameSummary(previous, draft));
 const earlierSnapshot = Boolean(previous && !alreadySaved);
 const generation = ++historyGeneration, previousId = id;
 activeAttemptId = previousId;
 if (earlierSnapshot) { id = freshAttemptId(); draft.attempt_id = id; }
 return {alreadySaved, earlierSnapshot, save() {
  if (generation !== historyGeneration || (activeAttemptId !== previousId && activeAttemptId !== id))
   return {ok:false,status:'stale',message:'Widok próby jest już nieaktualny. Otwórz aktualny raport.'};
  if (historyAttempts.some(entry => entry.attempt_id === id))
   return {ok:true,status:'duplicate',message:'To podsumowanie jest już w historii.'};
  if (historyAttempts.length >= HISTORY_LIMIT)
   return {ok:false,status:'full',message:'Historia mieści 40 wpisów. Pobierz kopię i usuń wybrany wpis w „Moim planie”.'};
  historyAttempts.push({...draft, saved_at:new Date().toISOString()});
  activeAttemptId = id;
  return {ok:true,status:'saved',message:earlierSnapshot ?
   'Dodano aktualne podsumowanie. Poprzedni wpis pozostał bez zmian.' :
   'Zapisano w historii tej karty. Kopię pobierzesz w „Moim planie”.'};
 }};
}
const aivadirHistory = Object.freeze({prepare:prepareHistory, newAttempt});
window.aivadirHistory = aivadirHistory;

function archiveSnapshot() {
 return {version:1, attempts:historyAttempts, active_attempt_id:
  historyAttempts.some(entry => entry.attempt_id === activeAttemptId) ? activeAttemptId : null};
}
function snapshot() {
 return {version:2,profile,entries:plan,samples,assessment:assessmentAnswers,history:archiveSnapshot()};
}
function renderHistory(container) {
 const node = (tag, text, cls) => {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  if (cls) item.className = cls;
  return item;
 };
 const section = node('section');
 section.id = 'history-section';
 section.setAttribute('aria-labelledby','history-title');
 const title = node('h2','Historia prób'); title.id = 'history-title'; section.append(title);
 section.append(node('p', 'Tylko próby, które samodzielnie zapiszesz. Po zamknięciu lub odświeżeniu karty znikną, chyba że pobierzesz plik.'));
 if (!historyAttempts.length) {
  section.append(node('p', 'Brak zapisanych prób. Po rozwiązaniu próbki możesz dodać jej raport do historii.'));
 } else {
  section.append(node('p','To Twoje notatki do nauki, nie potwierdzenie kwalifikacji. Wpisy z pliku można zmienić; pokazujemy zapisane liczby, bez ponownego przeliczania.'));
  // Insertion order breaks ties for two entries saved in the same millisecond.
  const sorted = historyAttempts.slice().reverse().sort((a,b) => b.saved_at.localeCompare(a.saved_at));
  for (const entry of sorted) {
   const details = node('details');
   const attempted = entry.skills.reduce((n,row) => n + row.attempted, 0);
   const total = entry.skills.reduce((n,row) => n + row.total, 0);
   const date = new Intl.DateTimeFormat('pl-PL', {
    dateStyle:'medium',timeStyle:'short',timeZone:'UTC'
   }).format(new Date(entry.saved_at));
   details.append(node('summary',date+' UTC · Wykonane próbki: '+attempted+' z '+total));
   const list = node('ul');
   for (const row of entry.skills) {
    list.append(node('li',row.label+': '+(row.attempted ?
     'poprawne '+row.correct+' z '+row.attempted+' wykonanych (w zestawie: '+row.total+').' :
     'nie próbowano (w zestawie: '+row.total+').')));
   }
   details.append(list,node('p','Zestaw: '+entry.bank_version+' · Metoda: '+entry.method_version));
   const remove = node('button','Usuń ten wpis','link'); remove.type = 'button';
   remove.onclick = () => {
    if (!confirm('Usunąć ten wpis z historii w tej karcie?')) return;
    historyAttempts = historyAttempts.filter(e => e.attempt_id !== entry.attempt_id);
    if (activeAttemptId === entry.attempt_id) newAttempt();
    viewPlan(true); notify('Usunięto wpis z tej karty.');
    el('history-title').focus();
   };
   details.append(remove); section.append(details);
  }
  const clear = node('button','Wyczyść historię','secondary'); clear.id = 'clear-history'; clear.type='button';
  clear.onclick = () => {
   if (!confirm('Usunąć wszystkie zapisane próby z tej karty? Plan zadań i pobrane pliki zostaną bez zmian.')) return;
   historyAttempts = []; newAttempt(); viewPlan(true); notify('Wyczyszczono historię prób w tej karcie.');
   el('history-title').focus();
  };
  section.append(clear);
 }
 title.tabIndex = -1;
 container.append(section);
}
function currentDay(){
 const now=new Date();
 const local=new Date(now.getTime()-now.getTimezoneOffset()*60000);
 return local.toISOString().slice(0,10);
}
let summaryRequest=0;
async function updatePlanSummary(){
 const id=++summaryRequest;
 try{
  const result=await api('plan/summary?today='+currentDay(),{version:1,profile,entries:plan,samples:{}});
  const summary=el('plan-summary');
  if(id!==summaryRequest||!summary||el('myplan').hidden)return;
  const text=`Ukończono ${result.completed} z ${result.total} · Pozostało ${result.remaining_minutes} min`;
  summary.textContent=text+(result.overdue?` · Po terminie: ${result.overdue}`:'');
  if(result.next_id){
   el('next-task').textContent='Następne zadanie · '+catalog.tasks[result.next_id].title;
   el('next-task').hidden=false;
  }
 }catch(e){if(id===summaryRequest&&el('plan-summary'))el('plan-summary').textContent=e.message}
}
function taskCard(id){
 const task=catalog.tasks[id],entry=plan[id];
 const outcome=Object.hasOwn(samples,id)?(samples[id]?'Poprawna odpowiedź':'Do powtórzenia'):'Jeszcze nie wykonano';
 return `<article class="card plan-card"><h3>${entry.duty?task.duty:task.title}</h3>${meta(task)}
 ${entry.duty?`<p>${task.action}</p>`:''}
 <p>${task.next_step}</p><b>Jak sprawdzić wynik?</b><p>${task.success}</p>
 <small>Ostatnia próba · ${outcome}</small>
 <label class="date">Termin ćwiczenia<input type="date" data-due="${id}" value="${entry.due||''}"></label>
 <div class="actions">
 <button class="primary" data-toggle="${id}" aria-pressed="${entry.done}">${entry.done?'Ukończono · cofnij':'Oznacz jako ukończone'}</button>
 <button class="secondary" data-remove="${id}">Usuń z planu</button></div></article>`;
}
function selectView(view){
 const labWorkspace=el('lab-workspace');
 if(view!=='practice'&&!labWorkspace.hidden&&typeof practiceViewLeft==='function')practiceViewLeft();
 const developmentWorkspace=el('development-workspace');
 if(view!=='development'&&!developmentWorkspace.hidden&&typeof developmentViewLeft==='function')developmentViewLeft();
 const customWorkspace=el('custom-workspace');
 if(view!=='custom'&&!customWorkspace.hidden&&typeof customViewLeft==='function')customViewLeft();
 const buttons = {map:'map', plan:'plan', assessment:'assessment-tab',practice:'lab',development:'development-tab',custom:'custom-tab'};
 for(const [key,id] of Object.entries(buttons)){
  el(id).classList.toggle('selected',view===key);
  if(view===key)el(id).setAttribute('aria-current','page');
  else el(id).removeAttribute('aria-current');
 }
 $('.layout').hidden=view!=='map';
 $('.headtools').hidden=view!=='map';
 el('myplan').hidden=view!=='plan';
 el('assessment').hidden=view!=='assessment';
 labWorkspace.hidden=view!=='practice';
 developmentWorkspace.hidden=view!=='development';
 customWorkspace.hidden=view!=='custom';
}
function viewPlan(on){
 selectView(on?'plan':'map');
 el('heading').textContent=on?'Mój plan':'Mapa zadań';
 el('count').textContent=Object.keys(plan).length;
 if(!on)return;
 const ids=Object.keys(plan);
 el('myplan').innerHTML=`<div class="plan-bar"><span id="plan-summary" aria-live="polite"></span>
 <div class="actions">
 <button class="secondary" id="import-plan">Wczytaj plik</button>
 <button class="secondary" id="export-plan">Pobierz plik</button>
 <button class="secondary" data-open-custom>Własne zadania</button>
 ${ids.length?'<button class="secondary" id="print">Drukuj / PDF</button>':''}</div></div>
 <p class="custom-plan-note">Własne zadania mają oddzielną tablicę i własny plik kopii; nie są częścią tego planu ani historii prób.</p>
 <p id="next-task" hidden></p>
 ${ids.length?ids.map(taskCard).join(''):
 '<div class="empty"><h2>Wybierz pierwsze ćwiczenie</h2><p>Otwórz „Dlaczego?” przy zadaniu, aby dodać je do planu.</p><button class="primary" id="back">Zobacz zadania</button></div>'}`;
 renderHistory(el('myplan'));
 el('import-plan').onclick=()=>el('import-file').click();
 el('export-plan').onclick=exportPlan;
 if(el('print'))el('print').onclick=()=>window.print();
 if(el('back'))el('back').onclick=()=>viewPlan(false);
 if(ids.length)updatePlanSummary();
}
el('myplan').addEventListener('change',e=>{
 const id=e.target.dataset.due;
 if(!id)return;
 plan[id].due=e.target.value||null;
 updatePlanSummary();
});
function exportPlan(){
 const file=new Blob([JSON.stringify(snapshot(),null,2)],{type:'application/json'});
 const url=URL.createObjectURL(file);
 const link=document.createElement('a');
 link.href=url;link.download='kierunek-plan.json';
 link.click();
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function notify(text){
 const notice=el('notice');
 notice.hidden=false;
 notice.textContent=text;
}
function hasPersonalState(){
 return !isDemo || historyAttempts.length > 0 || Object.keys(plan).length > 0 ||
  Object.keys(samples).length > 0 || Object.keys(assessmentAnswers.behavior).length > 0 ||
  Object.keys(assessmentAnswers.samples).length > 0;
}
el('import-file').onchange=async e=>{
 const file=e.target.files[0];
 e.target.value='';
 if(!file)return;
 const ticket = ++importSequence;
 if(file.size>512*1024){notify('Plik jest za duży. Wybierz plik planu do 512 KiB.');return}
 try{
  const raw=JSON.parse(await file.text());
  if(ticket!==importSequence)return;
  if(raw&&Object.hasOwn(raw,'tasks')){notify('To plik własnych zadań. Wczytaj go w osobnej tablicy „Własne zadania”.');return;}
  if(hasPersonalState()&&!confirm('Zastąpić bieżący profil, plan i historię danymi z pliku? Własne zadania pozostaną bez zmian.'))return;
  let archive={version:1,attempts:[],active_attempt_id:null};
  // History is untrusted local data. Validate locally; never send it to the API.
  if(raw?.version===2){archive=readArchive(raw.history);}
  else checkHistory(raw?.version===1 && !Object.hasOwn(raw,'history'));
  const core={...raw}; delete core.history; core.version=1;
  if(ticket!==importSequence)return;
  const restored=await api('plan/restore',core);
  if(ticket!==importSequence)return;
  profile=restored.profile;plan=restored.entries;samples=restored.samples;
  assessmentAnswers=restored.assessment||{behavior:{},samples:{}};currentStep=-1;reportSequence++;
  newAttempt();historyAttempts=archive.attempts;activeAttemptId=archive.active_attempt_id;
  el('assessment').replaceChildren();el('body').replaceChildren();
  showProfile();edit();viewPlan(true);
  notify('Wczytano profil, plan i historię prób.');
 }catch{if(ticket===importSequence)notify('Nie udało się wczytać pliku. Bieżące dane są bez zmian.')}
};
document.addEventListener('click',e=>{
 const btn=e.target.closest('button');if(!btn)return;
 const d=btn.dataset;
 if(d.test)exercise(items.find(t=>t.id===d.test));
 if(d.explain)explain(items.find(t=>t.id===d.explain));
 if(d.add){plan[d.add]??={done:false,due:null};dialog.close();viewPlan(true)}
 if(d.toggle){plan[d.toggle].done=!plan[d.toggle].done;viewPlan(true)}
 if(d.remove){delete plan[d.remove];viewPlan(true)}
});
el('help').onclick=()=>openModal(`<div class="eyebrow">Metoda</div><h2>Jak powstają rekomendacje?</h2>
<p>Najpierw wybierasz branżę, czas i możliwość pracy na miejscu. Ocena korzysta z wyników prób pracy, a przy podobnych wynikach z preferencji, celu i zainteresowań. Mapa zadań działa również przed wykonaniem oceny i korzysta z ustawień profilu.</p>
<h3>Co wpływa na kolejność?</h3>
<p>Umiejętności mają wagę 4, zainteresowania 3, cel 2, preferowany styl pracy 1. Pominięte odpowiedzi nie obniżają wyniku. Wagi są założeniem projektu.</p>
<p>Przy remisie najpierw pojawia się krótsze ćwiczenie. Możesz wybrać dowolną propozycję. Próbki pracy dają informację zwrotną, a ich wyniki nie zmieniają profilu.</p>
<h3>Granice zastosowania</h3>
<p>To samoocena rozwojowa. Nie jest testem psychologicznym ani podstawą rekrutacji, służbowego przydziału czy dopuszczenia do pracy. Zadania z logistyki i wsparcia można wykorzystać w szkoleniach cywilnych i instytucjonalnych.</p>
<p>Serwer oblicza wyniki bez zapisywania profilu. Tylko na Twoje żądanie historia trafia do pamięci tej karty. Plik JSON zawiera profil, plan, bieżące odpowiedzi i zapisane podsumowania. Przechowuj go u siebie. Przy wczytywaniu aplikacja sprawdza profil i plan z odpowiedziami przez API, a archiwalne podsumowania wyłącznie w przeglądarce.</p>`);
el('map').onclick=()=>viewPlan(false);
el('plan').onclick=()=>viewPlan(true);
function emptyProfile(){
 return {skills:Object.fromEntries(Object.keys(catalog.skills).map(k=>[k,null])),topics:[],sector:'all',goal:'explore',style:[null,null,null],minutes:45,onsite:false};
}
function reset(){
 if((hasPersonalState()||(typeof customHasState==='function'&&customHasState()))&&!confirm('Usunąć profil, odpowiedzi, historię prób, bieżący plan i własne zadania z tej karty?'))return;
 if(typeof clearPractice==='function')clearPractice();
 if(typeof clearDevelopment==='function')clearDevelopment();
 if(typeof clearCustom==='function')clearCustom();
 importSequence++;reportSequence++;historyAttempts=[];newAttempt();
 el('assessment').replaceChildren();el('myplan').replaceChildren();el('body').replaceChildren();
 profile=emptyProfile();
 plan={};samples={};assessmentAnswers={behavior:{},samples:{}};currentStep=-1;expanded=false;el('notice').hidden=true;showProfile();viewPlan(false);edit();
 el('fields').classList.remove('compact');el('edit').textContent='Pokaż zadania';el('edit').setAttribute('aria-expanded','true');
}
document.addEventListener('DOMContentLoaded',()=>{
 api('catalog').then(data=>{
  catalog=data;
  showProfile();
  el('clear').onclick=reset;
  el('reset').onclick=reset;
  refresh();
  showAssessment();
 }).catch(e=>{el('results').textContent=e.message;el('assessment').textContent=e.message});
});
