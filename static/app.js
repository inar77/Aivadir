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
let mapSelected=null, planSelected=null, knownPlanIds=new Set(), mapFilterOpen=false, mapSuggestError=null;
const planMapEscape=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function showProfile(){
 const blank={...Object.fromEntries(labels.map((label,i)=>[i,label])),none:'Nie wiem'};
 const options={15:'15 minut',30:'30 minut',45:'45 minut',60:'1 godzina'};
 if(!Object.hasOwn(options,profile.minutes))options[profile.minutes]=profile.minutes+' minut';
 el('profile').innerHTML=`
 <div class="pm-filter-head"><h2>Ustawienia</h2><button class="link" id="edit" aria-expanded="${mapFilterOpen}" aria-controls="fields">${mapFilterOpen?'Zwiń':'Preferencje'}</button></div>
 <div class="pm-filter-main">
 <div>${select('sector',catalog.sectors,profile.sector,'Obszar pracy')}</div>
 <div>${select('minutes',options,profile.minutes,'Czas na zadanie')}</div>
 <label class="check"><input id="onsite" type="checkbox" ${profile.onsite?'checked':''}>Mogę ćwiczyć na miejscu</label>
 </div>
 <div id="fields" class="${mapFilterOpen?'':'compact'}">
 <div class="pm-filter-goal">${select('goal',catalog.goals,profile.goal,'Mój cel')}</div>
 <details><summary>Zainteresowania <small>${profile.topics.length||'opcjonalnie'}</small></summary>
 <div class="chips">${Object.entries(catalog.topics).map(([k,v])=>`<button data-topic="${k}" aria-pressed="${profile.topics.includes(k)}">${v}</button>`).join('')}</div></details>
 <details><summary>Umiejętności <small>opcjonalnie</small></summary>
 ${Object.entries(catalog.skills).map(([k,v])=>`<div class="pm-filter-field">${select(k,blank,profile.skills[k]??'none',v)}</div>`).join('')}</details>
 <details><summary>Styl pracy <small>opcjonalnie</small></summary>
 ${catalog.style.map(([q,l,r],i)=>`<div class="pm-filter-field"><label for="style${i}">${q}</label><input id="style${i}" type="range" min="0" max="4" value="${profile.style[i]??2}" ${profile.style[i]===null?'disabled':''}><div class="row"><small>${l}</small><small>${r}</small></div><label class="check"><input type="checkbox" id="skip${i}" ${profile.style[i]===null?'checked':''}>Pomiń tę odpowiedź</label></div>`).join('')}</details></div>`;
 el('edit').onclick=()=>{mapFilterOpen=el('fields').classList.toggle('compact')===false;el('edit').textContent=mapFilterOpen?'Zwiń':'Preferencje';el('edit').setAttribute('aria-expanded',mapFilterOpen)};
 for(const id of ['sector','goal','minutes','onsite'])el(id).onchange=e=>{profile[id]=id==='onsite'?e.target.checked:id==='minutes'?+e.target.value:e.target.value;edit()};
 for(const id of Object.keys(catalog.skills))el(id).onchange=e=>{profile.skills[id]=e.target.value==='none'?null:+e.target.value;edit()};
 document.querySelectorAll('[data-topic]').forEach(btn=>btn.onclick=()=>{
  const id=btn.dataset.topic;
  profile.topics=profile.topics.includes(id)?profile.topics.filter(k=>k!==id):[...profile.topics,id];
  btn.setAttribute('aria-pressed',profile.topics.includes(id));btn.closest('details').querySelector('small').textContent=profile.topics.length||'opcjonalnie';edit();
 });
 catalog.style.forEach((_,i)=>{
  const range=el('style'+i);
  range.oninput=()=>{profile.style[i]=+range.value;edit()};
  el('skip'+i).onchange=e=>{range.disabled=e.target.checked;profile.style[i]=range.disabled?null:+range.value;edit()};
 });
}
const join=xs=>xs.join(', ');
const meta=t=>`<div class="meta"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M10 5v5l3 2"/></svg>${t.minutes} min · ${t.onsite?'Na miejscu':'Także zdalnie'}</div>`;
/* Line illustrations: original task-specific educational sketches, not live readings.
   They deliberately encode no answer to the corresponding exercise. */
function taskSketch(id){
 const frames={
 line:['Przenośnik · trzy etapy', '<path d="M23 91h174v25H23z" fill="#e1e9e7"/><path d="M31 116v10m158-10v10M38 104h14m13 0h14m13 0h14m13 0h14m13 0h14m13 0h14"/><path d="M43 91V57h34v34m24 0V57h34v34m24 0V57h34v34" fill="#fafaf6"/><path d="M52 73h16m42 0h16m42 0h16" stroke="#a64827" stroke-width="4"/><path d="M80 45h18m-5-4 5 4-5 4m44-4h18m-5-4 5 4-5 4"/>'],
 quality:['Przyrząd pomiarowy · tuleja','<ellipse cx="145" cy="87" rx="26" ry="15" fill="#d7e2e4"/><path d="M119 87v21c0 20 52 20 52 0V87m-52 0c0 19 52 19 52 0" fill="#d7e2e4"/><ellipse cx="145" cy="87" rx="14" ry="8" fill="#f3f4f0"/><path d="M25 25h150v12H49v77H38V37H25zm79-5h31v22h-19v72h-12V42H95V20z" fill="#fafaf6"/><path d="M55 25v6m8-6v8m8-8v6m8-6v8m8-8v6m52-6v6m8-6v8m8-8v6m8-6v8" stroke="#83979c"/><path d="M66 70h28m-6-4 6 4-6 4M58 70l6-4v8z" stroke="#a64827"/>'],
 bench:['Elementy · mata stanowiskowa','<path d="M26 31h168v100H26z" fill="#e1e9e7"/><path d="M82 31v100m56-100v100" stroke-dasharray="4 4"/><rect x="49" y="46" width="10" height="65" rx="5" fill="#c6d5d9"/><circle cx="109" cy="57" r="14" fill="#fafaf6"/><circle cx="109" cy="57" r="5"/><circle cx="109" cy="99" r="14" fill="#fafaf6"/><circle cx="109" cy="99" r="5"/><ellipse cx="165" cy="60" rx="12" ry="7" fill="#fafaf6"/><path d="M153 60v40c0 10 24 10 24 0V60" fill="#d3dddf"/><path d="M37 139h143" stroke="#a64827" stroke-dasharray="3 5"/>'],
 solar:['Instalacja · dwie sekcje PV','<circle cx="168" cy="35" r="13" stroke="#a64827"/><path d="M168 15v-7m0 54v-7m20-20h7m-54 0h7" stroke="#a64827"/><path d="M20 95 39 48h79L99 95z M107 95l19-47h79l-19 47z" fill="#c9dce1"/><path d="M51 48 32 95m45-47L58 95m45-47L84 95m55-47-19 47m45-47-19 47m45-47-19 47M30 71h79m8 0h79M40 95v20m59-20v20m28-20v20m59-20v20m-146 0h146" stroke="#53656c"/><path d="M69 118v12h82v-12" stroke="#a64827"/>'],
 ev:['Energia · odbiorniki i ładowanie','<rect x="25" y="29" width="40" height="93" rx="4" fill="#e0e7e5"/><rect x="34" y="40" width="22" height="20" fill="#fafaf6"/><path d="M43 71h4v11h-4z" fill="#a64827"/><path d="M66 60h15c7 0 10 8 10 15v30h16" stroke="#a64827"/><path d="M103 101 116 71h63l17 30v17h-93Z" fill="#d9e3e3"/><path d="M125 78h44l12 23h-63z" fill="#fafaf6"/><circle cx="122" cy="118" r="11" fill="#263d4b"/><circle cx="180" cy="118" r="11" fill="#263d4b"/><path d="M147 27v18m-8-18v18m0-10h8m-4 10v17" stroke="#a64827"/>'],
 stock:['Ewidencja · regał magazynowy','<path d="M40 27v108m140-108v108m-140-85h140m-140 35h140m-140 35h140" stroke-width="3"/><path d="M51 28h32v22H51zM96 35h26v15H96zM135 27h34v23h-34z M51 63h46v22H51z M106 62h26v23h-26zM142 60h29v25h-29z M52 96h33v24H52zM97 96h37v24H97z" fill="#dae4e3"/><path d="M151 109h14m-7-7v14" stroke="#a64827" stroke-width="2.5"/>'],
 brief:['Informacja · dziennik zmiany','<path d="M42 34h74v105H42z" fill="#e3e9e6"/><path d="M55 21h49v24H55z" fill="#fafaf6"/><path d="M55 66h48m-48 18h48m-48 18h48m-48 18h38"/><path d="M134 53h44v26h-44zM134 94h44v26h-44z" fill="#fafaf6"/><path d="M149 80v14m-4-5 4 5 4-5" stroke="#a64827"/><path d="M115 66h18m-4-4 4 4-4 4" stroke="#a64827" />'],
 guide:['Instrukcja · etapy dokumentacji','<path d="M29 22h90l20 20v91H29z" fill="#fafaf6"/><path d="M119 22v20h20"/><path d="M44 54h38m-38 12h72m-72 26h72m-72 26h55"/><path d="M149 39h42v24h-42zM149 76h42v24h-42zM149 113h42v24h-42z" fill="#dbe5e4"/><path d="M170 63v13m-4-4 4 4 4-4m-4 24v13m-4-4 4 4 4-4" stroke="#a64827" stroke-width="2"/>']
 };
 const [caption,shapes]=frames[id]||frames.guide;
 const advanced=advancedMapArt(id);
 if(advanced)return `<figure class="pm-sketch">${advanced}<figcaption>${caption}</figcaption></figure>`;
 return `<figure class="pm-sketch"><svg role="img" aria-label="${caption}" viewBox="0 0 220 153" xmlns="http://www.w3.org/2000/svg"><g fill="none" stroke="#253e49" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${shapes}</g></svg><figcaption>${caption}</figcaption></figure>`;
}
function mapItem(t){
 const chosen=mapSelected===t.id;
 return `<button class="pm-map-row ${chosen?'is-selected':''}" data-map-choice="${t.id}" aria-pressed="${chosen}"><span><b>${planMapEscape(t.title)}</b><small>${planMapEscape(t.area)} · ${t.minutes} min</small></span><i aria-hidden="true">${Object.hasOwn(plan,t.id)?'✓':'›'}</i></button>`;
}
function render(){
 if(!items.length){el('results').innerHTML=`<section class="pm-empty"><h2>${mapSuggestError?'Nie można teraz pobrać propozycji':'Brak zadań w tym zakresie'}</h2><p>${mapSuggestError?'Twoje ustawienia są bez zmian.':'Wydłuż dostępny czas, wybierz inny obszar lub zmień warunki ćwiczeń.'}</p>${mapSuggestError?'<button class="secondary" id="pm-retry-suggest">Spróbuj ponownie</button>':''}</section>`;if(el('pm-retry-suggest'))el('pm-retry-suggest').onclick=refresh;return}
 if(!items.some(x=>x.id===mapSelected))mapSelected=items[0].id;
 const t=items.find(x=>x.id===mapSelected),selectedIndex=items.indexOf(t)+1;
 const goal=t.goal?catalog.goals[profile.goal]:null;
 const basis=[...t.interests,...(goal?[goal]:[])];
 const practice=t.practice.map(n=>n.name);
 el('results').innerHTML=`<div class="pm-map-shell">
 <div class="pm-list-pane"><div class="pm-rail-heading"><h2>Zadania</h2><span>${items.length}</span></div>
 <label class="pm-mobile-select" for="map-choice">Wybierz ćwiczenie<select id="map-choice">${items.map(row=>`<option value="${row.id}" ${row.id===t.id?'selected':''}>${planMapEscape(row.title)}</option>`).join('')}</select></label>
 <div class="pm-map-list">${items.map(mapItem).join('')}</div></div>
 <article class="hero pm-inspector"><div class="pm-inspector-top"><div class="copy pm-copy"><span class="pm-eyebrow">${planMapEscape(t.area)} · ${selectedIndex} z ${items.length}</span>
 <h2 tabindex="-1">${planMapEscape(t.title)}</h2><p>${planMapEscape(t.brief)}</p>${meta(t)}</div>${taskSketch(t.id)}</div>
 <div class="pm-inspector-body"><div class="pm-actions">
 <button class="primary" data-test="${t.id}">${Object.hasOwn(samples,t.id)?'Powtórz próbę':'Spróbuj zadania'} →</button>
 <button class="secondary" data-add="${t.id}">${Object.hasOwn(plan,t.id)?'Zobacz w planie':'+ Dodaj do planu'}</button></div>
 <dl class="pm-info"><div><dt>Dlaczego warto spróbować?</dt><dd>${planMapEscape(join(basis)||'Poznaj nowy obszar.')}</dd></div>
 <div><dt>Co przećwiczyć?</dt><dd>${planMapEscape(join(practice.length?practice:t.unknown.length?t.unknown:t.strengths)||'Samodzielnie sprawdź sposób pracy.')}</dd></div></dl>
 <button class="text-btn" data-explain="${t.id}">Dlaczego? <span aria-hidden="true">›</span></button>
 <details class="pm-criteria"><summary>Jak wypróbować zadanie?</summary><p>${planMapEscape(t.next_step)}</p><b>Kryterium wykonania</b><p>${planMapEscape(t.success)}</p></details>
 </div></article></div>`;
 el('map-choice').onchange=e=>{mapSelected=e.target.value;render();el('map-choice').focus()};
 el('results').querySelectorAll('[data-map-choice]').forEach(btn=>btn.onclick=()=>{
  mapSelected=btn.dataset.mapChoice;render();el('results').querySelector('[data-map-choice="'+mapSelected+'"]').focus();
 });
}
async function refresh(){
 const ticket=++sequence;
 try{
  const result=await api('suggest',profile);
  if(ticket!==sequence)return;
  items=result.items;mapSuggestError=null;render();
 }catch(e){if(ticket===sequence){items=[];mapSuggestError=e.message;render()}}
}
function openModal(html, mode=''){
 dialog.dataset.pmModal=mode;el('body').innerHTML=html;if(!dialog.open)dialog.showModal();dialog.scrollTop=0;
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
 <div class="actions"><button class="primary" data-test="${t.id}">Spróbuj zadania →</button>${addButton(t.id)}</div>`,'map-explain');
}
function exercise(t){
 openModal(`<div class="eyebrow">Krótka próba · ${t.area}</div><h2>${t.title}</h2><p>${t.task}</p>
 <table>${t.rows.map((row,i)=>'<tr>'+row.map(cell=>i?'<td>'+cell+'</td>':'<th>'+cell+'</th>').join('')+'</tr>').join('')}</table>
 <h3>${t.question}</h3>
 ${t.choices.map((choice,i)=>`<button class="secondary option" aria-pressed="false" data-option="${i}">${choice}</button>`).join('')}
 <div id="feedback" aria-live="polite"></div><div class="actions"><button id="submit" class="primary" disabled>Sprawdź odpowiedź</button>${addButton(t.id)}</div>`,'map-practice');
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
 const section = node('section');section.id='history-section';section.setAttribute('aria-labelledby','history-title');
 const top=node('div',undefined,'pm-history-head');
 const title=node('h2','Historia prób');title.id='history-title';title.tabIndex=-1;
 const count=node('span',historyAttempts.length+' / '+HISTORY_LIMIT+' wpisów');
 top.append(title,count);section.append(top);
 const bookNote=node('p','Tylko jawnie zapisane podsumowania. Pobierz plik, aby zachować je po zamknięciu karty.','pm-history-note');
 section.append(bookNote);
 if(!historyAttempts.length){
  const empty=node('div',undefined,'pm-history-empty');
  empty.append(node('p','Brak zapisanych prób. Po rozwiązaniu próbki możesz dodać jej raport do historii.'));
  const open=node('button','Przejdź do Pracowni','secondary');open.type='button';open.onclick=()=>showAssessment();
  empty.append(open);section.append(empty);
 } else {
  const rows=node('div',undefined,'pm-history-list');
  const sorted=historyAttempts.slice().reverse().sort((a,b)=>b.saved_at.localeCompare(a.saved_at));
  for (const entry of sorted){
   const details=node('details',undefined,'pm-history-row');
   const attempted=entry.skills.reduce((n,row)=>n+row.attempted,0),
         total=entry.skills.reduce((n,row)=>n+row.total,0),correct=entry.skills.reduce((n,row)=>n+row.correct,0);
   const date=new Intl.DateTimeFormat('pl-PL',{dateStyle:'medium',timeStyle:'short',timeZone:'UTC'}).format(new Date(entry.saved_at));
   const summary=node('summary'); const time=node('span',date+' UTC','pm-history-date');const data=node('span',attempted+' / '+total+' prób','pm-history-coverage');
   const right=node('span',correct+' z '+attempted+' trafnych','pm-history-correct');
   summary.append(time,data,right);
   const expanded=node('div',undefined,'pm-history-detail');
   const list=node('ul');
   for(const row of entry.skills) {
    const item=node('li'),label=node('span',row.label),value=node('span',row.attempted?
     'poprawne '+row.correct+' z '+row.attempted+' wykonanych (w zestawie: '+row.total+').' :
     'nie próbowano (w zestawie: '+row.total+').');
    item.append(label,value);list.append(item);
   }
   expanded.append(list,node('p','Zestaw: '+entry.bank_version+' · Metoda: '+entry.method_version));
   const remove=node('button','Usuń ten wpis','link');remove.type='button';
   remove.onclick=()=>{
    if(!confirm('Usunąć ten wpis z historii w tej karcie?'))return;
    historyAttempts=historyAttempts.filter(e=>e.attempt_id!==entry.attempt_id);
    if(activeAttemptId===entry.attempt_id)newAttempt();
    viewPlan(true);notify('Usunięto wpis z tej karty.');el('history-title').focus();
   };
   expanded.append(remove);details.append(summary,expanded);rows.append(details);
  }
  section.append(rows);
  const end=node('div',undefined,'pm-history-foot');
  end.append(node('p','To notatki do nauki, nie dowód kwalifikacji. Wpisy z pliku można zmienić; nie przeliczamy zapisanych wyników.'));
  const clear=node('button','Wyczyść historię','link');clear.id='clear-history';clear.type='button';
  clear.onclick=()=>{
   if(!confirm('Usunąć wszystkie zapisane próby z tej karty? Plan zadań i pobrane pliki zostaną bez zmian.'))return;
   historyAttempts=[];newAttempt();viewPlan(true);notify('Wyczyszczono historię prób w tej karcie.'); el('history-title').focus();
  };
  end.append(clear);section.append(end);
 }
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
  const bar=el('pm-done-progress');if(bar){bar.firstElementChild.style.width=(100*result.completed/Math.max(result.total,1))+'%';bar.hidden=result.total===0;}
  const next=el('next-task');if(next)next.hidden=true;
  if(result.next_id){
   const link=document.createElement('button');link.type='button';link.className='text-btn';
   link.textContent='Następne zadanie · '+planName(result.next_id)+' →';link.onclick=()=>{viewPlan(true,result.next_id);el('myplan').querySelector('.plan-card h3')?.focus()};
   next.replaceChildren(link);next.hidden=false;
  }
 }catch(e){if(id===summaryRequest&&el('plan-summary'))el('plan-summary').textContent=e.message}
}
function displayDue(due){
 if(!due)return 'Bez terminu';
 const parsed=new Date(due+'T12:00:00Z');
 if(!Number.isFinite(parsed.getTime()))return due;
 return new Intl.DateTimeFormat('pl-PL',{dateStyle:'medium',timeZone:'UTC'}).format(parsed);
}
function planName(id){
 return plan[id].duty?catalog.tasks[id].duty:catalog.tasks[id].title;
}
function planTaskList(ids){
 return ids.map(id=>{
  const task=catalog.tasks[id],entry=plan[id],chosen=id===planSelected,
        overdue=!entry.done&&entry.due&&entry.due<currentDay();
  return `<button class="pm-task-row ${chosen?'is-selected':''}" data-plan-choice="${id}" aria-pressed="${chosen}"><span class="pm-task-state ${entry.done?'is-done':''}" aria-label="${entry.done?'Ukończono':'Otwarte'}">${entry.done?'✓':'○'}</span><span><b>${planMapEscape(planName(id))}</b><small class="${overdue?'pm-overdue':''}">${task.minutes} min · ${planMapEscape(displayDue(entry.due))}${overdue?' · Po terminie':''}</small></span><i aria-hidden="true">›</i></button>`;
 }).join('');
}
function taskCard(id){
 const task=catalog.tasks[id],entry=plan[id];
 const outcome=Object.hasOwn(samples,id)?(samples[id]?'Poprawna odpowiedź':'Do powtórzenia'):'Jeszcze nie wykonano';
 return `<article class="card plan-card pm-plan-detail" data-plan-task="${id}"><div class="pm-plan-detail-top">
 <span class="pm-eyebrow">${entry.done?'Ukończone':'Do wykonania'} · ${entry.duty?'Obowiązek do wypróbowania':'Ćwiczenie'}</span>
 <h3 tabindex="-1">${planMapEscape(planName(id))}</h3>${meta(task)}
 ${entry.duty?`<p>${planMapEscape(task.action)}</p>`:''}</div>
 <div class="pm-plan-detail-body"><div class="pm-plan-checkpoint"><b>Co wykonasz</b><p>${planMapEscape(task.next_step)}</p></div>
 <div class="pm-plan-checkpoint"><b>Jak sprawdzisz wynik?</b><p>${planMapEscape(task.success)}</p></div>
 <div class="pm-plan-status"><small>Ostatnia próba · ${outcome}</small><label class="date">Termin ćwiczenia<input type="date" data-due="${id}" value="${planMapEscape(entry.due||'')}"></label></div>
 <div class="pm-actions"><button class="primary" data-toggle="${id}" aria-pressed="${entry.done}">${entry.done?'✓ Ukończono · cofnij':'Oznacz jako ukończone'}</button>
 <button class="text-btn" data-remove="${id}">Usuń z planu</button></div></div></article>`;
}
function planPrintList(ids){
 return `<div class="pm-print-list"><h2>Wszystkie zadania</h2>${ids.map(id=>{const task=catalog.tasks[id],entry=plan[id];return `<article><h3>${planMapEscape(planName(id))}</h3><p>${entry.done?'Ukończono':'Do wykonania'} · ${task.minutes} min · ${planMapEscape(displayDue(entry.due))}</p>${entry.duty?`<p>${planMapEscape(task.action)}</p>`:''}<p>${planMapEscape(task.next_step)}</p><p><b>Kryterium:</b> ${planMapEscape(task.success)}</p></article>`}).join('')}</div>`;
}
function selectView(view){
 const labWorkspace=el('lab-workspace');
 if(view!=='practice'&&!labWorkspace.hidden&&typeof practiceViewLeft==='function')practiceViewLeft();
 const developmentWorkspace=el('development-workspace');
 if(view!=='development'&&!developmentWorkspace.hidden&&typeof developmentViewLeft==='function')developmentViewLeft();
 const customWorkspace=el('custom-workspace');
 if(view!=='custom'&&!customWorkspace.hidden&&typeof customViewLeft==='function')customViewLeft();
 const careerWorkspace=el('career-workspace');
 if(view!=='career'&&!careerWorkspace.hidden&&typeof careerViewLeft==='function')careerViewLeft();
 const buttons = {career:'career-tab',map:'map', plan:'plan', assessment:'assessment-tab',practice:'lab',development:'development-tab',custom:'custom-tab'};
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
 careerWorkspace.hidden=view!=='career';
}
function viewPlan(on, focusTask=null){
 selectView(on?'plan':'map');
 el('heading').textContent=on?'Mój plan':'Mapa zadań';
 el('count').textContent=Object.keys(plan).length;
 if(!on){render();return;}
 const ids=Object.keys(plan), added=ids.filter(id=>!knownPlanIds.has(id));
 if(ids.includes(focusTask))planSelected=focusTask;
 else if(added.length)planSelected=added[added.length-1];
 else if(!ids.includes(planSelected)){
  const priority=ids.filter(id=>!plan[id].done).sort((a,b)=>(plan[a].due||'9999-12-31').localeCompare(plan[b].due||'9999-12-31'));
  planSelected=priority[0]||ids[0]||null;
 }
 knownPlanIds=new Set(ids);
 el('myplan').innerHTML=`<div class="pm-plan-top"><div class="pm-plan-stats">
 <span id="plan-summary" role="status" aria-live="polite">Obliczam podsumowanie…</span><span id="pm-done-progress" aria-hidden="true" hidden><i></i></span></div>
 <div class="pm-file-tools"><button class="secondary" id="import-plan">Wczytaj plik</button>
 <button class="secondary" id="export-plan">Pobierz plik</button>
 ${ids.length?'<button class="secondary" id="print">Drukuj / PDF</button>':''}<button class="text-btn" data-open-custom>Własne zadania ›</button></div></div>
 <p class="custom-plan-note">Własne zadania: osobna tablica i osobny plik kopii.</p>
 <p id="next-task" hidden></p>
 ${ids.length?`<div class="pm-plan-main"><div class="pm-plan-list"><div class="pm-rail-heading"><h2>Moje ćwiczenia</h2><span>${ids.length}</span></div>
 <div id="pm-plan-task-list">${planTaskList(ids)}</div><button class="text-btn pm-add-more" id="back">+ Znajdź następne zadanie</button></div>
 ${taskCard(planSelected)}</div>${planPrintList(ids)}`:
 '<div class="pm-empty pm-plan-empty"><div><h2>Zacznij od jednego zadania</h2><p>Wybierz ćwiczenie z mapy albo zapisz propozycję z Pracowni. Tutaj ustalisz termin i sprawdzisz postęp.</p></div><button class="primary" id="back">Zobacz zadania →</button></div>'}`;
 renderHistory(el('myplan'));
 el('import-plan').onclick=()=>el('import-file').click();
 el('export-plan').onclick=exportPlan;
 if(el('print'))el('print').onclick=()=>window.print();
 if(el('back'))el('back').onclick=()=>viewPlan(false);
 el('myplan').querySelectorAll('[data-plan-choice]').forEach(btn=>btn.onclick=()=>{viewPlan(true,btn.dataset.planChoice);el('myplan').querySelector('[data-plan-choice="'+btn.dataset.planChoice+'"]').focus()});
 updatePlanSummary();
}
el('myplan').addEventListener('change',e=>{
 const id=e.target.dataset.due;
 if(!id||!Object.hasOwn(plan,id))return;
 plan[id].due=e.target.value||null;
 // Keep focus on the active date field while reflecting the deadline in the list and print.
 const list=el('pm-plan-task-list');
 const old=list?.querySelector('[data-plan-choice="'+id+'"]');
 if(old){
  const replacement=document.createElement('template');replacement.innerHTML=planTaskList([id]);const btn=replacement.content.firstElementChild;
  btn.onclick=()=>{viewPlan(true,id);el('myplan').querySelector('[data-plan-choice="'+id+'"]').focus()};old.replaceWith(btn);
 }
 const print=el('myplan').querySelector('.pm-print-list');if(print)print.outerHTML=planPrintList(Object.keys(plan));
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
  profile=restored.profile;plan=restored.entries;samples=restored.samples;knownPlanIds=new Set();planSelected=null;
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
 if(d.test&&items.some(t=>t.id===d.test))exercise(items.find(t=>t.id===d.test));
 if(d.explain&&items.some(t=>t.id===d.explain))explain(items.find(t=>t.id===d.explain));
 if(d.add&&Object.hasOwn(catalog.tasks,d.add)){plan[d.add]??={done:false,due:null};dialog.close();viewPlan(true,d.add);el('myplan').querySelector('.plan-card h3')?.focus()}
 if(d.toggle&&Object.hasOwn(plan,d.toggle)){plan[d.toggle].done=!plan[d.toggle].done;viewPlan(true,d.toggle);el('myplan').querySelector('[data-toggle]')?.focus()}
 if(d.remove&&Object.hasOwn(plan,d.remove)){delete plan[d.remove];viewPlan(true);(el('myplan').querySelector('.plan-card h3')||el('back'))?.focus()}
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
 if(typeof clearCareer==='function')clearCareer();
 importSequence++;reportSequence++;historyAttempts=[];newAttempt();
 el('assessment').replaceChildren();el('myplan').replaceChildren();el('body').replaceChildren();
 profile=emptyProfile();
 plan={};samples={};knownPlanIds=new Set();planSelected=null;mapSelected=null;mapFilterOpen=false;assessmentAnswers={behavior:{},samples:{}};currentStep=-1;expanded=false;el('notice').hidden=true;showProfile();viewPlan(false);edit();
 mapFilterOpen=false;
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
