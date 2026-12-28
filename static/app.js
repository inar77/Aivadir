'use strict';
const $=s=>document.querySelector(s);
const el=id=>document.getElementById(id);
const labels=['Zaczynam','Z pomocą','Samodzielnie','Uczę innych'];
const demo={skills:{analysis:2,tech:2,detail:1,planning:1,communication:1,writing:1},topics:['robots','data'],goal:'solve',sector:'all',minutes:45,onsite:true,style:[3,1,3]};
// The example report may use demo, but personal forms and files never start from it.
let catalog,profile=null,items=[],expanded=false,sequence=0,plan={},samples={},isDemo=true;
const dialog=el('dialog');
async function api(url,data,signal){
 const response=await fetch('/api/'+url,data?{signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{signal});
 if(!response.ok){
  const error=new Error('Nie udało się pobrać danych. Spróbuj ponownie.');error.status=response.status;
  if(response.status===409){
   const reason=await response.json().catch(()=>({}));
   if(reason?.code==='assessment_revision_mismatch'){
    error.code=reason.code;error.message=window.AivadirDraftRevision.conflictMessage;
   }
  }
  throw error;
 }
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
 if(!Object.hasOwn(options,profile.minutes))options[profile.minutes]=profile.minutes+' min';
 el('profile').innerHTML=`
 <div class="pm-filter-head"><h2>Ustawienia</h2><button class="link" id="edit" aria-expanded="${mapFilterOpen}" aria-controls="fields">${mapFilterOpen?'Zwiń':'Preferencje'}</button></div>
 <div class="pm-filter-main">
 <div>${select('sector',catalog.sectors,profile.sector,'Obszar pracy')}</div>
 <div>${select('minutes',options,profile.minutes,'Czas na zadanie')}</div>
 <label class="check"><input id="onsite" type="checkbox" ${profile.onsite?'checked':''}>Mogę ćwiczyć na miejscu</label>
 </div>
 <section id="pm-map-availability" aria-label="Dostępność ćwiczeń" aria-live="polite"></section>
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
 const chosen=mapSelected===t.id,planned=Object.hasOwn(plan,t.id);
 return `<button class="pm-map-row ${chosen?'is-selected':''}" data-map-choice="${t.id}" aria-pressed="${chosen}" aria-label="${planMapEscape(t.title)}, ${planMapEscape(t.area)}, ${t.minutes} min${planned?', w planie':''}"><span><b>${planMapEscape(t.title)}</b><small>${planMapEscape(t.area)} · ${t.minutes} min</small></span><i aria-hidden="true">${planned?'✓':'›'}</i></button>`;
}
/* A fresh availability report belongs to the exact submitted filter values.
   The server owns filtering/order. Excluded counts are sequential within the
   selected sector (time first, then site); they are not measures of ability. */
let mapAvailability=null, mapPending=false;
function validMapAvailability(result,source){
 if(!result||!Array.isArray(result.items)||!result.excluded||!['time','site'].every(k=>Number.isSafeInteger(result.excluded[k])&&result.excluded[k]>=0))return false;
 if(result.items.length+result.excluded.time+result.excluded.site>Object.keys(catalog.tasks).length)return false;
 const seen=new Set();
 return result.items.every(t=>{
  const task=t&&catalog.tasks[t.id];
  if(!task||!Object.hasOwn(catalog.tasks,t.id)||seen.has(t.id)||t.title!==task.title||t.minutes!==task.minutes||t.onsite!==task.onsite||!Number.isInteger(t.minutes)||t.minutes<1||t.minutes>source.minutes||(t.onsite&&!source.onsite)||(source.sector!=='all'&&t.area!==catalog.sectors[source.sector]))return false;
  if(!['interests','style','contrast','unknown','strengths','practice'].every(k=>Array.isArray(t[k]))||typeof t.goal!=='boolean'||!t.needs||typeof t.brief!=='string')return false;
  seen.add(t.id);return true;
 });
}
function renderMapAvailability(){
 const summary=el('pm-map-availability');if(!summary)return;
 const key=JSON.stringify([mapPending,mapSuggestError,items.length,mapAvailability?.excluded]);
 if(summary.dataset.reportKey===key)return;summary.dataset.reportKey=key;
 if(mapPending||!mapAvailability){
  summary.innerHTML='<span class="pm-fit-state">'+(mapPending?'Sprawdzam dostępność…':mapSuggestError?'Nie znam dostępności. Spróbuj ponownie.':'Wczytuję katalog…')+'</span>';
  return;
 }
 const {time,site}=mapAvailability.excluded,visible=items.length,total=Object.keys(catalog.tasks).length,outside=total-visible-time-site;
 const groups=[
  {kind:'available',value:visible,label:'Dostępne'},
  {kind:'time',value:time,label:'Za mało czasu'},
  {kind:'site',value:site,label:'Tylko na miejscu'},
  {kind:'sector',value:outside,label:'Inny obszar'}
 ];
 summary.innerHTML='<div class="pm-fit-count"><strong>'+visible+' <span>/ '+total+'</span></strong><span>ćwiczeń dostępnych</span></div>'+
 '<div class="pm-fit-strip" aria-hidden="true">'+groups.filter(g=>g.value).map(g=>'<i data-fit="'+g.kind+'" style="flex-grow:'+g.value+'"></i>').join('')+'</div>'+
 '<ul class="pm-fit-legend">'+groups.filter(g=>g.value||g.kind==='available').map(g=>'<li data-fit-kind="'+g.kind+'"><i data-fit="'+g.kind+'" aria-hidden="true"></i><span>'+g.label+'</span><b>'+g.value+'</b></li>').join('')+'</ul>'+
 ((time&&site)?'<small>Czas sprawdzamy przed miejscem.</small>':'')+
 '<small>Preferencje zmieniają kolejność, nie dostępność.</small>';
}
function mapTimeFit(t,source){
 const rest=source.minutes-t.minutes;
 // The two widths exactly partition the current available time window.
 return '<div class="pm-time-fit" data-task-minutes="'+t.minutes+'" data-available-minutes="'+source.minutes+'"><div class="pm-time-head"><b>'+t.minutes+' min <span>czas z katalogu</span></b><span>Twój limit: '+source.minutes+' min</span></div>'+
 '<div class="pm-time-scale" aria-hidden="true"><i style="flex-grow:'+t.minutes+'"></i><i style="flex-grow:'+rest+'"></i></div>'+
 '<div class="pm-time-note"><span>'+(rest?'Zapas: '+rest+' min':'Wypełnia cały limit')+'</span><span class="pm-location">'+(t.onsite?'Na miejscu':'Także zdalnie')+'</span></div></div>';
}
function mapContext(t,source){
 const goal=t.goal&&source.goal!=='explore'?catalog.goals[source.goal]:null;
 const reasons=[...t.interests,...(goal?[goal]:[])];
 return '<dl class="pm-info pm-map-fit-info"><div><dt>Wspólne zainteresowania / cel</dt><dd>'+(reasons.length?reasons.map(r=>'<span class="pm-topic">'+planMapEscape(r)+'</span>').join(''):'Brak wspólnych deklaracji')+'</dd></div>'+
 '<div><dt>Obszary ćwiczenia</dt><dd>'+planMapEscape(join(Object.keys(t.needs))||'Samodzielnie sprawdź sposób pracy.')+'</dd></div></dl>'+
 '<button class="text-btn" data-explain="'+t.id+'">Kolejność i samoopis <span aria-hidden="true">›</span></button>';
}
function mapEmpty(){
 if(mapPending||!mapAvailability&&!mapSuggestError)return '<section class="pm-empty pm-map-wait" role="status"><h2>Sprawdzam dostępne ćwiczenia…</h2><p>Za chwilę pokażę wyniki dla nowych warunków.</p></section>';
 if(mapSuggestError)return '<section class="pm-empty"><h2>Nie można teraz pobrać propozycji</h2><p>Twoje ustawienia są bez zmian.</p><button class="secondary" id="pm-retry-suggest">Spróbuj ponownie</button></section>';
 const {time,site}=mapAvailability.excluded;
 return '<section class="pm-empty pm-map-empty"><h2>Brak zadań w tym zakresie</h2><p>'+((time||site)?'W wybranym obszarze żadne ćwiczenie nie mieści się w tych warunkach.':'W wybranym obszarze nie ma ćwiczeń.')+'</p>'+
 '<div class="pm-adjust">'+(time?'<button class="secondary" type="button" data-map-adjust="minutes">Zmień dostępny czas →</button>':'')+
 (site?'<button class="secondary" type="button" data-map-adjust="onsite">Sprawdź możliwość pracy na miejscu →</button>':'')+
 '<button class="text-btn" type="button" data-map-adjust="sector">Wybierz inny obszar ›</button></div></section>';
}
function render(){
 renderMapAvailability();
 const results=el('results');results.setAttribute('aria-busy',String(mapPending));
 if(mapPending||!items.length){
  results.innerHTML=mapEmpty();
  if(el('pm-retry-suggest'))el('pm-retry-suggest').onclick=refresh;
  results.querySelectorAll('[data-map-adjust]').forEach(btn=>btn.onclick=()=>el(btn.dataset.mapAdjust)?.focus());
  return;
 }
 if(!items.some(x=>x.id===mapSelected))mapSelected=items[0].id;
 const t=items.find(x=>x.id===mapSelected),selectedIndex=items.indexOf(t)+1,source=mapAvailability.source;
 results.innerHTML=`<div class="pm-map-shell">
 <div class="pm-list-pane"><div class="pm-rail-heading"><h2>Dostępne ćwiczenia</h2><span>${items.length}</span></div>
 <label class="pm-mobile-select" for="map-choice">Wybierz ćwiczenie · ${items.length} dostępnych<select id="map-choice">${items.map(row=>`<option value="${row.id}" ${row.id===t.id?'selected':''}>${planMapEscape(row.title)} · ${row.minutes} min</option>`).join('')}</select></label>
 <div class="pm-map-list">${items.map(mapItem).join('')}</div></div>
 <article class="hero pm-inspector"><div class="pm-inspector-top"><div class="copy pm-copy"><span class="pm-eyebrow">${planMapEscape(t.area)} · ${selectedIndex} z ${items.length}</span>
 <h2 tabindex="-1">${planMapEscape(t.title)}</h2><p>${planMapEscape(t.brief)}</p></div>${taskSketch(t.id)}</div>
 <div class="pm-inspector-body">${mapTimeFit(t,source)}<div class="pm-actions">
 <button class="primary" data-test="${t.id}">${Object.hasOwn(samples,t.id)?'Powtórz próbę':'Spróbuj zadania'} →</button>
 <button class="secondary" data-add="${t.id}">${Object.hasOwn(plan,t.id)?'Zobacz w planie':'+ Dodaj do planu'}</button></div>
 ${mapContext(t,source)}
 <details class="pm-criteria"><summary>Jak wypróbować zadanie?</summary><p>${planMapEscape(t.next_step)}</p><b>Kryterium wykonania</b><p>${planMapEscape(t.success)}</p></details>
 </div></article></div>`;
 el('map-choice').onchange=e=>{mapSelected=e.target.value;render();el('map-choice').focus()};
 results.querySelectorAll('[data-map-choice]').forEach(btn=>btn.onclick=()=>{
  mapSelected=btn.dataset.mapChoice;render();results.querySelector('[data-map-choice="'+mapSelected+'"]').focus();
 });
}
async function refresh(){
 const ticket=++sequence,source=structuredClone(profile);
 // Remove stale proposals (and their add/practice controls) before requesting
 // new data. Reopen/render after a stale response cannot resurrect them.
 mapPending=true;mapAvailability=null;mapSuggestError=null;items=[];render();
 try{
  const result=await api('suggest',source);
  if(ticket!==sequence)return;
  if(!validMapAvailability(result,source))throw Error('Niepoprawna odpowiedź katalogu.');
  items=result.items;mapAvailability={source,excluded:result.excluded};mapPending=false;render();
 }catch(e){if(ticket===sequence){items=[];mapAvailability=null;mapPending=false;mapSuggestError=e.message;render()}}
}
function openModal(html, mode=''){
 dialog.dataset.pmModal=mode;el('body').innerHTML=html;if(!dialog.open)dialog.showModal();dialog.scrollTop=0;
}
el('close').onclick=()=>dialog.close();
const addButton=id=>`<button class="secondary" data-add="${id}">${Object.hasOwn(plan,id)?'Zobacz w planie':'+ Dodaj do planu'}</button>`;
function explain(t){
 const source=mapAvailability?.source;if(!source)return;
 openModal(`<div class="eyebrow">Skąd ta propozycja?</div><h2>${t.title}</h2>
 <p>Mapa zadań korzysta z deklaracji, nie z wyników prób pracy.</p><p>${t.goal?'Ćwiczysz wybrany cel „'+catalog.goals[source.goal]+'”. ':''}${t.interests.length?'Wspólne zainteresowania to '+join(t.interests)+'.':'Brak zbieżnych zainteresowań.'}</p>
 <table><tr><th>Umiejętność</th><th>Deklarowany poziom</th><th>Poziom w ćwiczeniu</th></tr>
 ${Object.entries(t.needs).map(([name,n])=>`<tr><td>${name}</td><td>${labels[source.skills[Object.keys(catalog.skills).find(k=>catalog.skills[k]===name)]]||'Brak informacji'}</td><td>${labels[n]}</td></tr>`).join('')}</table>
 <h3>Warunki pracy</h3><p>${join(t.style)||'Brak wyraźnej zbieżności stylu.'}${t.contrast.length?' Zadanie może wymagać innego podejścia. '+join(t.contrast)+'.':''}</p>
 <p>${t.practice.length?'Warto poprosić o wsparcie w obszarze „'+t.practice[0].name+'”. ':''}Wypróbuj zadanie i porównaj je z własnymi odczuciami. To nie ocena kompetencji.</p>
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
let historyImportTicket=0, planImportController=null;
function lockHistoryImport(ticket=0){
 historyImportTicket=ticket;const section=el('history-section');if(section){section.inert=Boolean(ticket);section.setAttribute('aria-busy',String(Boolean(ticket)));}
 const print=el('print');if(print)print.disabled=Boolean(ticket);
 window.AivadirProgress?.suspendForImport?.(Boolean(ticket));window.AivadirStudyWeek?.suspendForImport?.(Boolean(ticket));
}
// The tab pins the questionnaire at the first personal choice, not when exporting/scoring.
 // A new attempt replaces the answers object: WeakMap prevents inheriting a previous pin.
const draftRevisions=new WeakMap();
function freezeDraftRevision(answers,source){
 if(!answers||typeof answers!=='object')return null;
 if(draftRevisions.has(answers))return draftRevisions.get(answers);
 if(!source||!matches(source.bank_version,versionId)||!matches(source.method_version,versionId))return null;
 const pair=Object.freeze({bank_version:source.bank_version,method_version:source.method_version});
 draftRevisions.set(answers,pair);return pair;
}
const conflictMessage='Zestaw prób się zmienił. Pobierz plik w Moim planie, potem odśwież kartę i wczytaj kopię. Stare odpowiedzi nie dostaną nowej oceny.';
window.AivadirDraftRevision=Object.freeze({
 get(answers){return draftRevisions.get(answers)??null;},
 pin:freezeDraftRevision,conflictMessage,
 isConflict(e){return e?.status===409&&e?.code==='assessment_revision_mismatch';}
});
document.addEventListener('change',e=>{
 if(e.target.matches?.('#assessment input[name="answer"]'))freezeDraftRevision(assessmentAnswers,questionBank);
},true);
document.addEventListener('click',e=>{
 if(e.target.closest?.('#assessment button[data-assessment="skip"]'))freezeDraftRevision(assessmentAnswers,questionBank);
},true);
let detachedDrafts = []; // Unversioned/incompatible drafts stay in downloaded files and this tab only.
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
 return AivadirJournalV3.serialize({profile:isDemo?emptyProfile():profile,entries:plan,samples},
  archiveSnapshot(),assessmentAnswers,draftRevisions.get(assessmentAnswers),detachedDrafts);
}
// The current copy and its last known recoverable snapshot live only in RAM.
// Comparing the actual export document avoids false prompts for mere viewing,
// opening an empty questionnaire, selecting tabs or checking a report.
let lastPlanCopy=null,pendingPlanCopy=null;
function rememberPlanCopy(record=snapshot()){
 lastPlanCopy=JSON.stringify(record);pendingPlanCopy=null;
}
function planCopyDirty(){
 if(!catalog||lastPlanCopy===null)return false;
 try{return JSON.stringify(snapshot())!==lastPlanCopy;}
 catch{return true;} // A malformed draft must not silently disappear.
}
function planCopyNote(){
 if(pendingPlanCopy!==null){
  try{if(JSON.stringify(snapshot())!==pendingPlanCopy)return 'Nowsze zmiany po pobraniu. Potwierdź wcześniejszy plik lub pobierz nową kopię.';}catch{}
  return 'Sprawdź, czy ostatni plik został zapisany. Własne zadania: osobna kopia.';
 }
 return (planCopyDirty()?'Zmiany bez kopii. Pobierz plik przed zamknięciem karty.':'Plan i odpowiedzi pozostają w tej karcie. Zachowaj plik.')+' Własne zadania: osobna kopia.';
}
function updatePlanCopyNote(message=planCopyNote()){
 if(el('plan-copy-message'))el('plan-copy-message').textContent=message;
 if(el('plan-copy-confirm'))el('plan-copy-confirm').hidden=pendingPlanCopy===null;
}
function confirmPlanCopy(){
 if(pendingPlanCopy===null)return;
 // Confirm exactly the latest requested download, never a newer in-memory edit.
 lastPlanCopy=pendingPlanCopy;pendingPlanCopy=null;
 el('export-plan')?.focus({preventScroll:true});
 updatePlanCopyNote(planCopyDirty()?'Potwierdzono wcześniejszy plik. Masz nowsze zmiany; pobierz nową kopię.':'Potwierdzono zapis pliku. Dane nadal są tylko w tej karcie.');
}
// Browser-native confirmation only. No localStorage, cookie, sync, network
// call or attempt to detect a completed OS-level download from this event.
window.addEventListener('beforeunload',event=>{
 if(!planCopyDirty()&&!(typeof customCopyDirty==='function'&&customCopyDirty()))return;
 event.preventDefault();event.returnValue=true;
});

function journalNode(tag,text,cls){
 const item=document.createElement(tag);if(text!==undefined)item.textContent=text;if(cls)item.className=cls;return item;
}
function renderHistory(container) {
 const node=journalNode;
 const section = node('section');section.id='history-section';section.setAttribute('aria-labelledby','history-title');section.inert=Boolean(historyImportTicket);section.setAttribute('aria-busy',String(Boolean(historyImportTicket)));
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
    const ribbon=node('span',undefined,'pm-archive-track');ribbon.setAttribute('aria-hidden','true');
    // Count proportions within one archived snapshot, not an inferred trend
    // across non-comparable banks. Never render a row for each archived trial.
    for(const [kind,n] of [['hit',row.correct],['miss',row.attempted-row.correct],['unknown',row.total-row.attempted]]){
     if(!n)continue;const part=node('i',undefined,'pm-archive-'+kind);part.style.flexGrow=String(n);ribbon.append(part);
    }
    item.className='pm-archive-skill';item.append(label,ribbon,value);list.append(item);
   }
   expanded.append(node('p','Pełny odcinek: trafne · kreskowanie: do powtórki · obrys: bez odpowiedzi.','pm-archive-key'),list,node('p','Zestaw: '+entry.bank_version+' · Metoda: '+entry.method_version));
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
 if (window.AivadirProgress) window.AivadirProgress.mount(section, {entries: historyAttempts});
 container.append(section);
}
function currentDay(){
 const now=new Date();
 const local=new Date(now.getTime()-now.getTimezoneOffset()*60000);
 return local.toISOString().slice(0,10);
}
let summaryRequest=0,summaryController=null;
async function updatePlanSummary(){
 const id=++summaryRequest;
 summaryController?.abort();
 const controller=new AbortController();summaryController=controller;
 const summary=el('plan-summary'),retry=el('plan-retry-summary'),bar=el('pm-done-progress'),next=el('next-task');
 const entries=structuredClone(plan),today=currentDay(),total=Object.keys(entries).length;
 const completed=Object.values(entries).filter(v=>v.done).length;
 const localText=`Ukończono ${completed} z ${total}`;
 const current=()=>id===summaryRequest&&summary===el('plan-summary')&&!el('myplan').hidden;
 if(!current())return;
 // Counts come from the local plan, not an old or fabricated server reply.
 summary.textContent=localText+' · Sprawdzam pozostały czas…';
 if(bar){bar.firstElementChild.style.width=(100*completed/Math.max(total,1))+'%';bar.hidden=!total;}
 if(next){next.hidden=true;next.replaceChildren();}
 if(retry){
  if(document.activeElement===retry){summary.tabIndex=-1;summary.focus({preventScroll:true});}
  retry.hidden=true;
 }
 const timer=setTimeout(()=>controller.abort(),10000);
 try{
  const result=await api('plan/summary?today='+today,{entries},controller.signal);
  if(!current())return;
  if(!workspacePlanValid(result,entries,today))throw Error('Nieprawidłowe podsumowanie');
  summary.textContent=localText+` · Pozostało ${result.remaining_minutes} min`+(result.overdue?` · Po terminie: ${result.overdue}`:'');
  if(next&&result.next_id){
   const link=document.createElement('button');link.type='button';link.className='text-btn';
   link.textContent='Następne zadanie · '+planName(result.next_id)+' →';link.onclick=()=>openPlanDetail(result.next_id);
   next.replaceChildren(link);next.hidden=false;
  }
 }catch{
  if(!current())return;
  summary.textContent=localText+' (w tej karcie) · Podsumowanie chwilowo niedostępne. Plan jest bez zmian.';
  if(retry){retry.hidden=false;retry.onclick=updatePlanSummary;}
 }finally{
  clearTimeout(timer);
  if(summaryController===controller)summaryController=null;
 }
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
// Local agenda: dates are user-entered ISO days, never generated deadlines.
const planPeriods={all:'Wszystkie',overdue:'Po terminie',today:'Dzisiaj',upcoming:'Później',unscheduled:'Bez terminu',done:'Ukończone'};
let planPeriod='all';
function planBucket(entry,today=currentDay()){
 return entry.done?'done':!entry.due?'unscheduled':entry.due<today?'overdue':entry.due===today?'today':'upcoming';
}
function planAgenda(ids){
 const today=currentDay(),byPeriod=Object.fromEntries(Object.keys(planPeriods).map(k=>[k,0]));
 for(const id of ids)byPeriod[planBucket(plan[id],today)]++;
 byPeriod.all=ids.length;
 return {byPeriod,ordered:ids.slice().sort((a,b)=>Number(plan[a].done)-Number(plan[b].done)||(plan[a].due||'9999-12-31').localeCompare(plan[b].due||'9999-12-31'))};
}
function agendaControls(byPeriod){
 // Only offer groups that actually contain a task.
 return '<div class="pm-agenda-tabs" role="group" aria-label="Pokaż zadania według terminu">'+Object.keys(planPeriods).filter(k=>byPeriod[k]).map(k=>
  `<button type="button" class="pm-agenda-tab" aria-pressed="${k===planPeriod}" data-plan-period="${k}"><b>${planPeriods[k]}</b><span>${byPeriod[k]}</span></button>`).join('')+'</div>';
}
function planPracticeAction(id){
 // Do not open a cached suggestion from a previous profile: load fresh
 // suggestions for the current settings only after an explicit request.
 return `<button type="button" class="primary pm-open-practice" data-plan-practice="${id}">${Object.hasOwn(samples,id)?'Powtórz krótką próbę':'Otwórz krótką próbę'} ${jumpArrow}</button><span class="pm-practice-note" role="status" id="pm-practice-note"></span>`;
}
async function practiceFromPlan(button,id){
 if(!Object.hasOwn(plan,id))return;
 const view=button.closest('.plan-card'),note=view.querySelector('#pm-practice-note');
 const current=()=>view.isConnected&&!el('myplan').hidden&&Object.hasOwn(plan,id)&&view.dataset.planTask===id;
 button.disabled=true;note.textContent='Wczytuję próbę…';
 try{
  const fresh=await api('suggest',structuredClone(profile));
  if(!current())return;
  const task=fresh.items.find(t=>t.id===id);
  if(!task){note.textContent='Ta próba nie mieści się w obecnych ustawieniach mapy. Twoje zadanie i jego termin pozostają w planie.';return;}
  note.textContent='';exercise(task);
  dialog.addEventListener('close',()=>{
   // Completing a short exercise does not check off the whole task.
   if(!current())return;
   openPlanDetail(id,{weekDate:view.dataset.weekDate||null,focusTarget:'[data-plan-practice]'});
  },{once:true});
 }catch{if(current())note.textContent='Nie udało się otworzyć próby. Plan się nie zmienił. Spróbuj ponownie.';}
 finally{if(current())button.disabled=false;}
}
function planTaskList(ids){
 return ids.map(id=>{
  const task=catalog.tasks[id],entry=plan[id],chosen=id===planSelected,
        overdue=!entry.done&&entry.due&&entry.due<currentDay();
  return `<button class="pm-task-row ${chosen?'is-selected':''}" data-plan-choice="${id}" aria-pressed="${chosen}"><span class="pm-task-state ${entry.done?'is-done':''}" aria-label="${entry.done?'Ukończono':'Otwarte'}">${entry.done?'✓':'○'}</span><span><b>${planMapEscape(planName(id))}</b><small class="${overdue?'pm-overdue':''}">${task.minutes} min · ${planMapEscape(displayDue(entry.due))}${overdue?' · Po terminie':''}</small></span><i aria-hidden="true">›</i></button>`;
 }).join('');
}
function taskCard(id,weekDate=null){
 const task=catalog.tasks[id],entry=plan[id];
 const outcome=Object.hasOwn(samples,id)?(samples[id]?'Poprawna odpowiedź':'Do powtórzenia'):'Jeszcze nie wykonano';
 const art=typeof advancedMapArt==='function'?advancedMapArt(id):'';
 return `<article class="card plan-card pm-plan-detail" data-plan-task="${id}"${weekDate?` data-week-date="${planMapEscape(weekDate)}"`:''}>${weekDate?`<div class="pm-week-origin"><span>Otwarto z rozkładu na <b>${planMapEscape(displayDue(weekDate))}</b></span><button type="button" class="text-btn" data-plan-week-return>Wróć do tygodnia ↓</button><small>Termin i status bez zmian.</small></div>`:''}<div class="pm-plan-detail-top${art?' pm-has-task-figure':''}"><div class="pm-plan-heading-copy">
 <span class="pm-eyebrow">${entry.done?'Ukończone':'Do wykonania'} · ${entry.duty?'Obowiązek do wypróbowania':'Ćwiczenie'}</span>
 <h3 tabindex="-1">${planMapEscape(planName(id))}</h3>${meta(task)}
 ${entry.duty?`<p>${planMapEscape(task.action)}</p>`:''}</div>${art?`<figure class="pm-plan-object-figure" aria-hidden="true">${art}</figure>`:''}</div>
 <div class="pm-plan-detail-body"><div class="pm-plan-checkpoint"><b>Co wykonasz</b><p>${planMapEscape(task.next_step)}</p></div>
 <div class="pm-plan-checkpoint"><b>Jak sprawdzisz wynik?</b><p>${planMapEscape(task.success)}</p></div>
 <div class="pm-plan-status"><small>Ostatnia próba · ${outcome}</small><label class="date">Termin ćwiczenia<input type="date" data-due="${id}" value="${planMapEscape(entry.due||'')}"></label></div>
 <div class="pm-action-row"><div class="pm-plan-practice">${planPracticeAction(id)}</div>
 <div class="pm-actions"><button class="secondary" data-toggle="${id}" aria-pressed="${entry.done}">${entry.done?'✓ Ukończono · cofnij':'Oznacz jako ukończone'}</button>
 <button class="text-btn" data-remove="${id}">Usuń z planu</button></div></div></div></article>`;
}
// Reading another task or its short exercise is not a change to the week's
// inputs. Repaint only the task panel so the active report and pair stay alive.
function bindPlanDetail(panel){
 const more=panel.querySelector('#back');if(more)more.onclick=()=>viewPlan(false);
 panel.querySelectorAll('[data-plan-period]').forEach(btn=>btn.onclick=()=>{
  planPeriod=btn.dataset.planPeriod;
  openPlanDetail(planSelected,{focusTarget:'[data-plan-period="'+planPeriod+'"]',keepFilter:true});
 });
 const practice=panel.querySelector('[data-plan-practice]');
 if(practice)practice.onclick=()=>practiceFromPlan(practice,practice.dataset.planPractice);
 panel.querySelectorAll('[data-plan-choice]').forEach(btn=>btn.onclick=()=>{
  openPlanDetail(btn.dataset.planChoice,{focusTarget:'[data-plan-choice="'+btn.dataset.planChoice+'"]'});
 });
 const back=panel.querySelector('[data-plan-week-return]');
 if(back)back.onclick=()=>{
  const card=back.closest('[data-plan-task]'),root=el('myplan');
  const target=[...root.querySelectorAll('[data-week-open-task]')].find(x=>x.dataset.weekOpenTask===card.dataset.planTask&&x.dataset.weekDate===card.dataset.weekDate);
  const fallback=root.querySelector('[data-week-jump="week"]'),dest=target||fallback;
  if(dest){dest.focus({preventScroll:true});dest.scrollIntoView({block:'center',behavior:'instant'});}
 };
}
function openPlanDetail(id,{weekDate=null,focusTarget='.plan-card h3',keepFilter=false}={}){
 const panel=el('myplan').querySelector('.pm-plan-main');
 if(!panel||el('myplan').hidden||historyImportTicket||!Object.hasOwn(plan,id))return false;
 const ids=Object.keys(plan),{byPeriod,ordered}=planAgenda(ids);
 if(!byPeriod[planPeriod]||(!keepFilter&&planPeriod!=='all'&&planBucket(plan[id])!==planPeriod))planPeriod='all';
 const shown=ordered.filter(x=>planPeriod==='all'||planBucket(plan[x])===planPeriod);
 planSelected=shown.includes(id)?id:shown[0];
 if(!planSelected)return false;
 panel.innerHTML=`${planTaskRail(ids,byPeriod,shown)}${taskCard(planSelected,weekDate)}`;
 bindPlanDetail(panel);
 const target=panel.querySelector(focusTarget)||panel.querySelector('.plan-card h3');
 if(target){target.focus({preventScroll:true});target.scrollIntoView({block:'nearest',behavior:'instant'});}
 return true;
}
function planTaskRail(ids,byPeriod,shown){
 return `<div class="pm-plan-list"><div class="pm-rail-heading"><h2>Moje ćwiczenia</h2><span>${ids.length}</span></div>
 ${ids.length>1?agendaControls(byPeriod):''}<div id="pm-plan-task-list">${planTaskList(shown)}</div><button class="text-btn pm-add-more" id="back">+ Znajdź następne zadanie</button></div>`;
}
function planPrintList(ids){
 // A separate printable document. No journal, report, profile, sample history
 // or custom-board records are read here. Task titles and criteria are public catalog data.
 const esc=planMapEscape,today=currentDay();
 const n=ids.length,open=ids.filter(id=>!plan[id].done),done=n-open.length;
 const minutes=open.reduce((sum,id)=>sum+catalog.tasks[id].minutes,0);
 const tasks=ids.map((id,index)=>{
  const task=catalog.tasks[id],entry=plan[id],overdue=!entry.done&&entry.due&&entry.due<today;
  const state=entry.done?'Ukończono':overdue?'Do wykonania · po terminie':'Do wykonania';
  return `<li class="pm-print-task"><div class="pm-print-number">${String(index+1).padStart(2,'0')}</div>
    <div><p class="pm-print-state"><b>${state}</b><span>${entry.duty?'Obowiązek do wypróbowania':'Ćwiczenie'}</span></p>
    <h2>${esc(planName(id))}</h2><p class="pm-print-meta"><span>Termin: <b>${esc(displayDue(entry.due))}</b></span><span>${task.minutes} min · ${task.onsite?'Wymaga stanowiska':'Możliwe zdalnie'}</span></p>
    ${entry.duty?`<p><b>Cel:</b> ${esc(task.action)}</p>`:''}
    <p><b>Zadanie:</b> ${esc(task.next_step)}</p><p><b>Kryterium wykonania:</b> ${esc(task.success)}</p></div></li>`;
 }).join('');
 return `<section class="pm-print-list" aria-label="Dokument do wydruku"><div class="pm-print-mast"><b>AIVADIR / MÓJ PLAN</b><span>Stan na ${esc(displayDue(today))}</span></div>
 <h1>Osobisty plan rozwoju</h1>
 ${n?`<div class="pm-print-summary"><p><b>${n}</b><span>Wszystkie zadania</span></p><p><b>${done}</b><span>Ukończone</span></p><p><b>${minutes} min</b><span>Pozostały czas</span></p></div>
 <p class="pm-print-explain">Status oznacza własne oznaczenie wykonania, nie ocenę kwalifikacji. Termin to data podana przez Ciebie; brak terminu oznacza, że nie został ustalony.</p>
 <ol class="pm-print-items">${tasks}</ol>`:
 '<p class="pm-print-empty"><b>Plan jest pusty.</b> Dodaj ćwiczenie w Aivadir, aby móc wydrukować jego termin, zadanie i kryterium wykonania.</p>'}
 <p class="pm-print-foot">Dokument zawiera tylko zadania wpisane do osobistego planu. Nie jest kopią do importu ani potwierdzeniem uprawnień.</p></section>`;
}

// A tab can be left open overnight or while a confirmed archive restore is
// awaiting a reply. Refresh only paper content at print time, never API data.
window.addEventListener('beforeprint',()=>{
 const panel=el('myplan'),paper=panel?.querySelector('.pm-print-list');
 if(!paper||panel.hidden||!catalog)return;
 paper.outerHTML=historyImportTicket
  ?'<section class="pm-print-list" aria-label="Wydruk planu"><div class="pm-print-mast"><b>AIVADIR / MÓJ PLAN</b></div><h1>Trwa wczytywanie planu.</h1><p>Poczekaj na zakończenie wczytywania, a następnie użyj przycisku Drukuj plan / PDF.</p></section>'
  :planPrintList(planAgenda(Object.keys(plan)).ordered);
});
function selectView(view){
 if(view!=='plan'&&!el('myplan').hidden){summaryRequest++;summaryController?.abort();summaryController=null;}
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
 window.AivadirSectionHistory.track(view);
}
function viewPlan(on, focusTask=null){
 selectView(on?'plan':'map');
 el('heading').textContent=on?'Mój plan':'Mapa zadań';
 el('count').textContent=Object.keys(plan).length;
 if(!on){render();return;}
 const ids=Object.keys(plan), added=ids.filter(id=>!knownPlanIds.has(id));
 const {byPeriod,ordered}=planAgenda(ids);
 if(!byPeriod[planPeriod]||focusTask&&plan[focusTask]&&planPeriod!=='all'&&planBucket(plan[focusTask])!==planPeriod)planPeriod='all';
 const shown=ordered.filter(id=>planPeriod==='all'||planBucket(plan[id])===planPeriod);
 if(ids.includes(focusTask))planSelected=focusTask;
 else if(added.length)planSelected=added[added.length-1];
 else if(!ids.includes(planSelected)){
  const priority=ids.filter(id=>!plan[id].done).sort((a,b)=>(plan[a].due||'9999-12-31').localeCompare(plan[b].due||'9999-12-31'));
  planSelected=priority[0]||ids[0]||null;
 }
 if(!shown.includes(planSelected))planSelected=shown[0]||null;
 knownPlanIds=new Set(ids);
 el('myplan').innerHTML=`<div class="pm-plan-top"><div class="pm-plan-stats">
 <span id="plan-summary" role="status" aria-live="polite">Obliczam podsumowanie…</span><span id="pm-done-progress" aria-hidden="true" hidden><i></i></span><button type="button" class="text-btn" id="plan-retry-summary" aria-label="Spróbuj ponownie obliczyć podsumowanie planu" hidden>Spróbuj ponownie</button></div>
 <div class="pm-file-tools"><button class="secondary" id="import-plan">Wczytaj plik</button>
 <button class="secondary" id="export-plan">Pobierz plik</button>
 ${ids.length?'<button class="secondary" id="print" title="Tylko zadania planu — bez historii prób i danych profilu">Drukuj plan / PDF</button>':''}<button class="text-btn" data-open-custom>Własne zadania ›</button></div></div>
 <p id="plan-copy-note" class="custom-plan-note"><span id="plan-copy-message" aria-live="polite">${planCopyNote()}</span> <button type="button" id="plan-copy-confirm" class="text-btn" ${pendingPlanCopy===null?'hidden':''}>Potwierdź zapis ostatniej kopii</button></p>
 <p id="next-task" hidden></p>
 ${ids.length?`<div class="pm-plan-main">${planTaskRail(ids,byPeriod,shown)}
 ${taskCard(planSelected)}</div>`:
 '<div class="pm-empty pm-plan-empty"><div><h2>Zacznij od jednego zadania</h2><p>Wybierz ćwiczenie z mapy albo zapisz propozycję z Pracowni. Tutaj ustalisz termin i sprawdzisz postęp.</p></div><button class="primary" id="back">Zobacz zadania →</button></div>'}${planPrintList(ordered)}`;
 if(window.AivadirStudyWeek)window.AivadirStudyWeek.mount(el('myplan'), {entries:plan,tasks:catalog.tasks,nameFor:planName,today:currentDay(),openTask:(id,date)=>openPlanDetail(id,{weekDate:date})});
 renderDetachedDrafts(el('myplan'));
 renderHistory(el('myplan'));
 el('import-plan').onclick=()=>el('import-file').click();
 el('export-plan').onclick=exportPlan;el('plan-copy-confirm').onclick=confirmPlanCopy;
 if(el('print')){el('print').disabled=Boolean(historyImportTicket);el('print').onclick=()=>{if(!historyImportTicket)window.print();};}
 if(el('back'))el('back').onclick=()=>viewPlan(false);
 const panel=el('myplan').querySelector('.pm-plan-main');if(panel)bindPlanDetail(panel);
 updatePlanSummary();
}
el('myplan').addEventListener('change',e=>{
 const id=e.target.dataset.due;
 if(!id||!Object.hasOwn(plan,id))return;
 plan[id].due=e.target.value||null;
 // The edited task may move between date groups. Keep it visible and keep
 // focus on its date field; a deadline change never completes an exercise.
 if(planPeriod!=='all')planPeriod=planBucket(plan[id]);
 viewPlan(true,id);el('myplan').querySelector('[data-due]')?.focus({preventScroll:true});

});
function renderDetachedDrafts(container){
 const node=journalNode;
 if(!detachedDrafts.length)return; // No extra panel or text on the ordinary plan.
 const details=node('details',undefined,'custom-plan-note');
 details.append(node('summary','Niewznowione szkice ('+detachedDrafts.length+')'));
 details.append(node('p','Te odpowiedzi zostają tylko w tej karcie i kopii pliku. Nie wpływają na wynik ani propozycje.'));
 const remove=node('button','Usuń niewznowione szkice','link');remove.type='button';
 remove.onclick=()=>{
  if(!confirm('Usunąć niewznowione szkice z tej karty? Plan, historia i pobrane pliki zostaną bez zmian.'))return;
  detachedDrafts=[];viewPlan(true);el('export-plan').focus();notify('Usunięto niewznowione szkice z tej karty.');
 };
 details.append(remove);container.querySelector('.custom-plan-note').after(details);
}
function exportPlan(){
 const record=snapshot();
 const file=new Blob([JSON.stringify(record,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(file);
 const link=document.createElement('a');
 link.href=url;link.download='kierunek-plan.json';
 link.click();
 pendingPlanCopy=JSON.stringify(record);updatePlanCopyNote('Rozpoczęto pobieranie. Sprawdź ostatni plik, zanim potwierdzisz zapis.');
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function notify(text){
 const notice=el('notice');
 notice.hidden=false;
 notice.textContent=text;
}
function hasPersonalState(){
 return !isDemo || detachedDrafts.length > 0 || historyAttempts.length > 0 || Object.keys(plan).length > 0 ||
  Object.keys(samples).length > 0 || Object.keys(assessmentAnswers.behavior).length > 0 ||
  Object.keys(assessmentAnswers.samples).length > 0;
}
el('import-file').onchange=async e=>{
 const file=e.target.files[0];
 e.target.value='';
 if(!file)return;
 const ticket = ++importSequence;let applied=false,timer,controller;
 planImportController?.abort();planImportController=null;lockHistoryImport();
 if(file.size>512*1024){notify('Plik jest za duży. Wybierz plik planu do 512 KiB.');return}
 try{
  const raw=AivadirJournalV3.parseFileText(await file.text());
  if(ticket!==importSequence)return;
  if(raw&&Object.hasOwn(raw,'tasks')){notify('To plik własnych zadań. Wczytaj go w osobnej tablicy „Własne zadania”.');return;}
  if(hasPersonalState()&&!confirm('Zastąpić bieżący profil, plan i historię danymi z pliku? Własne zadania pozostaną bez zmian.'))return;
  // Check again after awaiting: never replace work edited after confirmation, or apply an older import.
  const before=JSON.stringify(snapshot());
  controller=new AbortController();planImportController=controller;lockHistoryImport(ticket);
  notify('Wczytuję plik. Tydzień nauki i porównanie prób są wstrzymane.');
  timer=setTimeout(()=>controller.abort(),15000);
  // Only an explicitly versioned active draft needs the current public questionnaire.
  const bank=raw?.version===3&&raw.assessment_draft!=null?await api('assessment',null,controller.signal):null;
  if(ticket!==importSequence)return;
  const parsed=AivadirJournalV3.upgrade(raw,catalog,bank,readArchive);
  if(before!==JSON.stringify(snapshot())){notify('Dane w karcie zmieniły się podczas wczytywania. Wybierz plik ponownie.');return;}
  const reply=await api('plan/restore-v3',AivadirJournalV3.project(parsed.file),controller.signal);
  if(ticket!==importSequence)return;
  if(before!==JSON.stringify(snapshot())){notify('Dane w karcie zmieniły się podczas wczytywania. Wybierz plik ponownie.');return;}
  const {file:restored,status,reset:unlinked}=AivadirJournalV3.accept(parsed,reply);
  applied=true;profile=restored.profile;plan=restored.entries;samples=restored.samples;knownPlanIds=new Set();planSelected=null;
  if(bank)questionBank=bank;
  assessmentAnswers=restored.assessment_draft?.answers??AivadirJournalV3.blankAnswers();
  if(restored.assessment_draft)freezeDraftRevision(assessmentAnswers,restored.assessment_draft);
  currentStep=-1;routeSkill=null;assessmentReturnTask=null;reportSequence++;planPeriod='all';
  newAttempt();historyAttempts=restored.history.attempts;activeAttemptId=restored.history.active_attempt_id;detachedDrafts=restored.detached_drafts;
  el('assessment').replaceChildren();el('body').replaceChildren();
  showProfile();edit();rememberPlanCopy();viewPlan(true);
  if(['legacy_unversioned','version_mismatch','question_mismatch'].includes(status)){
   const why=status==='legacy_unversioned'?'nie znamy wersji dawnych pytań':status==='version_mismatch'?'wersja pytań lub oceny jest inna':'zestaw pytań się nie zgadza';
   notify('Wczytano plan i historię. Nie wznowiono próby: '+why+'. Stare odpowiedzi zachowasz w kopii pliku.');
  }else if(unlinked)notify('Wczytano plan i historię. Dawny zapis nie jest przypisany do aktualnej próby.');
  else notify('Wczytano profil, plan i historię prób.');
 }catch(error){if(ticket===importSequence)notify(applied?'Dane zostały wczytane. Otwórz ponownie Mój plan, aby odświeżyć widok.':error.message==='DUPLICATE_JOURNAL_KEY'?'Plik zawiera powtórzone pole. Nie wczytano go; Twoje dane są bez zmian.':error.message==='DRAFT_ARCHIVE_FULL'?'Plik ma już cztery niewznowione szkice. Zachowaj oryginał. Danych w karcie nie zmieniono.':error.name==='AbortError'?'Serwer nie odpowiedział na czas. Dane w karcie są bez zmian. Spróbuj ponownie.':'Nie udało się wczytać pliku. Bieżące dane są bez zmian.')}
 finally{clearTimeout(timer);if(planImportController===controller)planImportController=null;if(historyImportTicket===ticket)lockHistoryImport();}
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
<p>Serwer oblicza wyniki bez zapisywania profilu. Tylko na Twoje żądanie historia trafia do pamięci tej karty. Plik JSON zawiera profil, plan, bieżące odpowiedzi i zapisane podsumowania. Przechowuj go u siebie. Przy wczytywaniu serwer sprawdza profil i plan. Tylko odpowiedzi zgodne z aktualnym zestawem mogą być wznowione. Niezgodne szkice i archiwalne podsumowania nie są przesyłane podczas importu.${window.AivadirProgress?' Osobne porównanie wymaga potwierdzenia: wysyła tylko liczniki i wersje dwóch wybranych zapisów, bez dat ani identyfikatorów.':''}</p>`);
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
 importSequence++;planImportController?.abort();planImportController=null;lockHistoryImport();reportSequence++;historyAttempts=[];detachedDrafts=[];newAttempt();
 el('assessment').replaceChildren();el('myplan').replaceChildren();el('body').replaceChildren();
 profile=emptyProfile();
 plan={};samples={};knownPlanIds=new Set();planSelected=null;planPeriod='all';mapSelected=null;mapFilterOpen=false;assessmentAnswers={behavior:{},samples:{}};currentStep=-1;expanded=false;el('notice').hidden=true;rememberPlanCopy();showProfile();viewPlan(false);edit();
 mapFilterOpen=false;
}
// A failed bootstrap must never expose partly initialised controls. The retry
// repeats only this read and does not reload the tab or clear an existing draft.
// Browser traversal is possible even behind a modal or while a confirmed
// file import runs. Protect unsubmitted fields and explicitly cancel imports
// only after the user chooses to leave; ordinary tab actions stay unchanged.
function beforeSectionHistoryLeave(){
 const importing=Boolean(historyImportTicket), opened=dialog.open||el('custom-dialog').open;
 if(importing||opened){
  const warning=importing?'Przerwać wczytywanie pliku i przejść do innej zakładki? Dotychczasowe dane pozostaną.'
   :'Masz otwarte okno. Przejść do innej zakładki? Niezapisane zmiany w oknie zostaną porzucone.';
  if(!confirm(warning))return false;
 }
 if(importing){
  importSequence++;planImportController?.abort();planImportController=null;lockHistoryImport();
  notify('Przerwano wczytywanie. Dotychczasowe dane są bez zmian.');
 }
 if(dialog.open)dialog.close();
 // customViewLeft() closes its editor through the existing navigation path.
 return true;
}
let catalogLoading=false;
async function loadWorkspaceCatalog(){
 if(catalogLoading||catalog)return;
 catalogLoading=true;
 const nav=document.querySelector('header nav');
 nav.inert=true;el('clear').disabled=true;
 const start=el('assessment');start.innerHTML='<p role="status">Wczytuję pracownię…</p>';
 try{
  const data=await api('catalog');
  if(!data?.skills||!data?.tasks||!data?.style||!data?.topics)throw Error('Nie można wczytać katalogu.');
  catalog=data;profile=emptyProfile();rememberPlanCopy();
  el('status').textContent='Bez własnych ustawień';showProfile();
  el('clear').onclick=reset;el('reset').onclick=reset;
  nav.inert=false;el('clear').disabled=false;
  refresh();window.AivadirSectionHistory.start(beforeSectionHistoryLeave);
 }catch{
  catalog=null;
  start.innerHTML='<div class="workspace-start-error" role="status"><p>Nie można wczytać zestawu zadań.</p><button class="secondary" type="button" id="retry-catalog">Spróbuj ponownie</button></div>';
  el('retry-catalog').onclick=loadWorkspaceCatalog;
 }finally{catalogLoading=false;}
}
document.addEventListener('DOMContentLoaded',loadWorkspaceCatalog);
