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
function snapshot(){
 return {version:1,profile,entries:plan,samples,assessment:assessmentAnswers};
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
  const result=await api('plan/summary?today='+currentDay(),snapshot());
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
 const buttons = {map:'map', plan:'plan', assessment:'assessment-tab'};
 for(const [key,id] of Object.entries(buttons)){
  el(id).classList.toggle('selected',view===key);
  if(view===key)el(id).setAttribute('aria-current','page');
  else el(id).removeAttribute('aria-current');
 }
 $('.layout').hidden=view!=='map';
 $('.headtools').hidden=view!=='map';
 el('myplan').hidden=view!=='plan';
 el('assessment').hidden=view!=='assessment';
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
 ${ids.length?'<button class="secondary" id="print">Drukuj / PDF</button>':''}</div></div>
 <p id="next-task" hidden></p>
 ${ids.length?ids.map(taskCard).join(''):
 '<div class="empty"><h2>Wybierz pierwsze ćwiczenie</h2><p>Otwórz „Dlaczego?” przy zadaniu, aby dodać je do planu.</p><button class="primary" id="back">Zobacz zadania</button></div>'}`;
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
el('import-file').onchange=async e=>{
 const file=e.target.files[0];
 e.target.value='';
 if(!file)return;
 if(file.size>32768){notify('Plik jest za duży. Wybierz plik planu z aplikacji.');return}
 if((Object.keys(plan).length||Object.keys(assessmentAnswers.behavior).length||!isDemo)&&!confirm('Zastąpić bieżący profil i plan danymi z pliku?'))return;
 try{
  const restored=await api('plan/restore',JSON.parse(await file.text()));
  profile=restored.profile;plan=restored.entries;samples=restored.samples;
  assessmentAnswers=restored.assessment||{behavior:{},samples:{}};currentStep=-1;
  showProfile();edit();viewPlan(true);
  notify('Wczytano profil i plan.');
 }catch{notify('Nie udało się wczytać pliku. Bieżący plan jest dostępny.')}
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
<p>Serwer oblicza sugestie bez zapisu profilu. Plan możesz pobrać w formacie JSON i później wznowić z pliku. Dostępny jest też wydruk.</p>`);
el('map').onclick=()=>viewPlan(false);
el('plan').onclick=()=>viewPlan(true);
function emptyProfile(){
 return {skills:Object.fromEntries(Object.keys(catalog.skills).map(k=>[k,null])),topics:[],sector:'all',goal:'explore',style:[null,null,null],minutes:45,onsite:false};
}
function reset(){
 if((Object.keys(plan).length||Object.keys(assessmentAnswers.behavior).length)&&!confirm('Usunąć profil, próby i bieżący plan?'))return;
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
