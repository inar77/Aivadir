'use strict';
// Optional, stateless extension of the existing practice view. No storage,
// personal profile, assessment mutation or third-party assets.
(() => {
 const host=document.getElementById('lab-workspace');
 const BASE='/api/casebook', V1='casebook.v1', V2='casebook.v2';
 // A deliberate legacy preview keeps old exercises available and testable.
 // No persistent choice, no automatic relabelling of a submitted answer.
 const requestedEdition=new URLSearchParams(location.search).get('casebook-edition')==='2'?2:3;
 const rows=['a','b','c'], decisions=['n1','n2','n3'];
 const coreKinds=['weigh','schedule','edition'], kinds=[...coreKinds,'flow','documents'];
 const isCode = label => /^Kod [MORST]$/.test(label);
 function documentKey(s) {
  return Object.fromEntries(s.facts.filter(f=>isCode(f.label)).map(f=>[f.label.slice(-1), f.value]));
 }
 const stepNames=['Wybór','Obliczenie','Wniosek'];
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const isText=s=>typeof s==='string'&&s.trim().length>0&&s.length<=1200;
 let frame=null, book=null, sheet=null, controller=null, intent='', stage=0, row=null, numberText='', decision=null, result=null, previousResult=null, busy=false;
 const live=()=>frame?.isConnected&&!host.hidden;
 function invalidate(){controller?.abort();controller=null;}
 function leave(){invalidate();if(frame?.isConnected)frame.replaceChildren();frame=null;book=null;sheet=null;stage=0;row=null;numberText='';decision=null;result=null;previousResult=null;busy=false;}
 host.addEventListener('aivadir:lab-left',leave);
 const allText = values => Array.isArray(values) && values.every(isText);
 const checkStockData = v => v.rows.every(r => r.values.every(x => /^\d+$/.test(x)));
 const minute = text => {
  const match = /^(\d{2}):(\d{2})$/.exec(text);
  if (!match) return NaN;
  const h = Number(match[1]), m = Number(match[2]);
  return h < 24 && m < 60 ? 60 * h + m : NaN;
 };
 function checkCatalog(v) {
  if (![V1,V2].includes(v?.version) || !Array.isArray(v.cases)) return false;
  // The earlier server ignores the opt-in query and returns its three known
  // dossiers. An old UI still requests the unmodified default GET endpoint.
  const allowed = v.version===V2 || v.cases.length===kinds.length ? kinds : coreKinds;
  return v.cases.length === allowed.length && allowed.every(id =>
   v.cases.some(m => m?.id === id && isText(m.title) && isText(m.domain) && m.variants === 3));
 }
 function checkPrompt(v, id, variant) {
  if (v?.version !== book?.version || v.id !== id || v.variant !== variant) return false;
  const text = ['title', 'brief', 'record_question', 'number_question', 'number_hint', 'unit', 'decision_question'];
  if (!text.every(k => isText(v[k]))) return false;
  if (!allText(v.columns) || v.columns.length < 2 || v.columns.length > 4) return false;
  if (!Array.isArray(v.rows) || v.rows.length !== rows.length ||
   !v.rows.every((r,i) => r?.id === rows[i] && isText(r.label) && allText(r.values) && r.values.length === v.columns.length)) return false;
  if (!Array.isArray(v.facts) || v.facts.length < 1 || v.facts.length > (id==='documents'?8:4) ||
   !v.facts.every(f => f && isText(f.label) && isText(f.value))) return false;
  if (!Array.isArray(v.decisions) || v.decisions.length !== decisions.length ||
   !v.decisions.every((d,i) => d?.id === decisions[i] && isText(d.text))) return false;
  if (id === 'schedule') {
   return v.rows.every(r => r.values.length === 2 && minute(r.values[0]) < minute(r.values[1])) &&
    v.facts.length === 3 && minute(v.facts[0].value) <= minute(v.facts[2].value);
  }
  if (id === 'flow') {
   return v.columns.length === 4 && v.columns.slice(1).every(t => Number.isFinite(minute(t))) &&
    v.rows.every(r => /^\d{1,3}$/.test(r.values[0]) && r.values.slice(1).every(n => /^(?:[+-]\d{1,3}|0)$/.test(n)));
  }
  if (id === 'documents') {
   const legend = documentKey(v);
   return Object.keys(legend).length === 5 && v.columns.length === 3 && v.rows.every(r =>
    /^\d{1,2}$/.test(r.values[0]) && /^[MORST](, [MORST]){0,4}$/.test(r.values[1]) &&
    /^[MORST]:\d{1,2}(, [MORST]:\d{1,2}){0,7}$/.test(r.values[2]));
  }
  return checkStockData(v);
 }
 function checkResult(v, answer) {
  return v?.version === answer.version && v.id === sheet?.id && v.variant === answer.variant &&
   v.row_id === answer.row_id && v.value === answer.value && v.decision_id === answer.decision_id &&
   Array.isArray(v.checks) && v.checks.length === 3 &&
   v.checks.every((c,i) => c?.step === ['record','calculation','decision'][i] &&
     typeof c.correct === 'boolean' && isText(c.expected) && isText(c.explanation)) &&
   v.complete === v.checks.every(c => c.correct);
 }
 function focus(selector){frame?.querySelector(selector)?.focus({preventScroll:true});const active=document.activeElement;if(frame?.contains(active)){const b=active.getBoundingClientRect();if(b.bottom>innerHeight||b.top<0)active.scrollIntoView({block:'nearest'});}}
 function mode(active){return `<div class="cbk-mode" role="group" aria-label="Rodzaj treningu"><button type="button" data-cbk-classic aria-pressed="${active===false}">Krótkie ćwiczenia</button><button type="button" data-cbk-enter aria-pressed="${active===true}">Teczki robocze</button>${typeof window.AivadirExperiments?.open==='function'?`<button type="button" data-experiments-open aria-pressed="${active==='experiments'}">Projekty</button>`:''}</div>`;}
 // Constant original editorial drawings. They do not encode a solution or
 // pretend to be a live display. All observations come separately from Python.
 function illustration(kind){
  const common='<g stroke="#a8a79a" stroke-width="1" opacity=".8" fill="none"><path d="M16 123l7-1m5 5 12-1m199-1 16-2m4 5 11-2M14 30l12-1m216-10 10-1m14 4 9-1"/></g>';
  const art={
   weigh:`<g stroke="#364c51" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 111 125 86l115 22-105 27Z" fill="#e2daca" stroke="none"/><path d="m61 84 67-16 71 15-1 24-66 16-70-16z" fill="#b7c8c0"/><path d="m61 84 70 16 68-17m-68 17 1 23" fill="none"/><path d="m136 103 43-10v10l-43 10z" fill="#3b5254"/><path d="m145 107 6-2m4-1 9-2m4-1 5-1" stroke="#f7edcf" stroke-width="1.2"/><ellipse cx="128" cy="79" rx="71" ry="17" fill="#d5ddd3"/><ellipse cx="128" cy="75" rx="72" ry="17" fill="#edf0e3"/><path d="M65 76c16 10 69 14 116 0m-102 5 9 2m64-6 7-1" stroke="#95a7a5" fill="none"/><path d="m91 43 48-12 33 12-1 32-48 12-32-14z" fill="#d7b78c"/><path d="m91 43 32 12 49-12m-49 12v32m-7-56 34 14v8l-11 3v-8l-36-14" fill="#ead3ad"/><path d="m99 54 12 5m-12-1 10 4m28 13 10-3m-10 0 10-3m3-2 2-1m-2 3 2-1" fill="none" stroke-width="1"/><g fill="#f1e7d2"><path d="m191 68 23-5 24 6v32l-23 5-24-6zM191 68l24 7 23-6m-23 6v31"/><path d="m202 66 22 7v6l-7 2v-6l-21-7" fill="#c58463"/></g><path d="M77 40c-5 7-7 14-7 21m-4-7 4 7 5-6" fill="none" stroke="#a3593d" stroke-dasharray="3 4"/><circle cx="177" cy="100" r="1" fill="#c57c5a" stroke="none"/></g>`,
   schedule:`<g stroke="#40505a" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.65"><path d="m17 113 137-25 115 19-132 29z" fill="#e2daca" stroke="none"/><path d="m39 60 63-14 108 37-1 23-68 18-100-38z" fill="#c7d2c9"/><path d="m39 60 100 37 71-14m-71 14 2 27" fill="none"/><path d="m46 65 93 34m-93-29 91 33m-81-24 64 23" stroke="#91a29d" stroke-width=".9"/><path d="m80 55 40-28 79 21-40 29z" fill="#f5ebd6"/><path d="m88 54 32-22 8 2-31 23z" fill="#a86547" stroke="none"/><path d="m102 56 24-17m-17 19 24-17m-16 19 23-16m-17 18 24-16m-17 18 24-16m-17 18 24-16m-18 17 23-15m-18 17 22-16m-41 5 43 12m-34-18 43 11" fill="none" stroke="#818f88" stroke-width="1"/><ellipse cx="220" cy="90" rx="21" ry="24" transform="rotate(12 220 90)" fill="#d3b288"/><ellipse cx="217" cy="87" rx="21" ry="24" transform="rotate(12 217 87)" fill="#fbf1db"/><path d="m216 68 1 3m15 6-2 2m3 14-3-1m-16 13 1-3m-12-14 2 1m11-12 1 11 8 5" fill="none"/><circle cx="217" cy="88" r="2" fill="#a75a3d" stroke="none"/><path d="m217 62 1-4 8 1-1 4m-3 44 3 6m-17-7-4 5" fill="none"/><path d="m49 39 15-10 15 3m-4-4 4 4-6 2" stroke="#a45b40" stroke-dasharray="3 3" fill="none"/></g>`,
   edition:`<g stroke="#394d52" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="m13 111 135-29 123 26-139 25z" fill="#e1d9c9" stroke="none"/><path d="m37 80 67-15 58 22v20l-67 16-58-20z" fill="#bdcfc4"/><path d="m37 80 59 20 66-13m-66 13-1 23" fill="none"/><path d="m41 86 48 16m-48-11 48 16m-48-11 46 16m17-10 49-11m-49 16 49-11m-49 16 49-11" fill="none" stroke="#8c9d94" stroke-width="1"/><path d="m56 64 66-15 56 19-2 16-67 17-54-18z" fill="#d3af90"/><path d="m56 64 53 18 69-14m-69 14v19" fill="none"/><path d="m62 71 38 12m-38-8 38 12m20-5 47-10m-47 15 47-11" stroke="#a68571" fill="none" stroke-width="1"/><path d="m72 45 63-15 49 17-1 19-66 16-46-17z" fill="#f7ebd8"/><path d="m72 45 45 18 67-16m-67 16v19" fill="none"/><path d="m84 47 23-6 25 8-24 6z" fill="#a26749" stroke="none"/><path d="m122 44 18-5m-13 7 19-5m-12 8 19-5m-30 20 49-11m-49 15 49-11m-49 15 49-11" stroke="#aca58f" fill="none" stroke-width="1"/><path d="m184 80 38-9 22 9v32l-40 10-21-9z" fill="#d7c6a9"/><path d="m184 80 21 9 39-9m-39 9-1 33" fill="none"/><path d="m194 76 21 11v9l8-2v-9l-20-10" fill="#b76a4b"/><path d="m215 104 15-4m-15 8 11-3" fill="none" stroke-width="1"/></g>`
  };
  art.flow = `<g stroke="#435553" stroke-linecap="round" stroke-linejoin="round" fill="none">
   <path d="m18 113 99-26 144 21-105 27z" fill="#dfdacb" stroke="none"/>
   <path d="m41 76 74-20 58 16-2 23-76 21-54-16z" fill="#a5b8ad" stroke-width="1.7"/>
   <path d="m44 75 55 15 71-18m-72 19-2 23" stroke-width="1.6"/>
   <path d="m56 70 56-15 44 14-57 15z" fill="#f3e5cb"/><path d="m57 66 56-15 44 14-57 15z" fill="#faf2dd"/>
   <path d="m60 62 55-15 46 14-58 15z" fill="#fbf4df"/><path d="m65 58 54-14 40 14-54 15z" fill="#efe2c7"/>
   <path d="m75 56 33-8m-28 11 28-7m16 2 15 5" stroke="#a9aa93"/><path d="m49 83 21 6m-20-2 12 4" stroke="#738e81"/>
   <path d="m119 83 70-18 51 15-1 25-71 21-49-17z" fill="#b8c5b7" stroke-width="1.7"/>
   <path d="m121 83 47 15 72-18m-72 18v27" stroke-width="1.6"/>
   <path d="m131 80 55-14 37 12-55 15z" fill="#f5ecd4"/><path d="m132 75 57-14 37 12-56 15z" fill="#faf2dd"/>
   <path d="m156 37 27-9 30 9-27 10z" fill="#d7b38f"/><path d="m161 36 10-3m5-2 15 5m-18 0 12 4" stroke="#a16b4b"/>
   <path d="M197 45q20 12 9 23m-6-4 6 6 6-4" stroke="#945238" stroke-width="2"/>
   <path d="M77 49Q57 44 65 24m-7 4 8-7 3 10" stroke="#526f65" stroke-width="2"/>
   <path d="m40 109 9 3m6 3 10 2m132 9 13-4m6-2 4-1" stroke="#a0a18d"/>
   </g>`;
  art.documents = `<g stroke="#465653" stroke-linecap="round" stroke-linejoin="round" fill="none">
   <path d="m18 107 109-25 128 23-111 27z" fill="#e1dac9" stroke="none"/>
   <path d="M22 64q32-20 66-14l26 7q28-20 66-15l29 50q-47-6-75 18l-5 3q-39-19-74 0z" fill="#adbbaf" stroke-width="1.8"/>
   <path d="M26 56q34-18 68-11l19 8q28-21 63-17l29 51q-36-6-73 19-33-16-75-3z" fill="#dddbc5" stroke-width="1.5"/>
   <path d="M30 50q40-18 78 0l24 51q-37-15-72-4z" fill="#f3e7d0" stroke-width="1.55"/>
   <path d="M108 50q28-22 64-18l29 50q-34-4-69 19z" fill="#fcf1d8" stroke-width="1.55"/>
   <path d="m112 51 24 48m-77 1c27-7 54-3 72 6m5-3c22-14 40-19 64-17" stroke="#9eaa99"/>
   <path d="M45 51q22-7 47 0l3 5q-26-8-46 0z" fill="#b87957" stroke="none"/>
   <path d="M51 62q19-7 43 0m-39 6q18-6 41 0m-37 6q14-5 29-1m-25 7q18-6 38 0m-34 7q14-4 26-2" stroke="#a19c87" stroke-width="1"/>
   <path d="m122 51 8-4 3 6-8 3zm6 11 8-3 4 5-9 4zm7 12 7-3 4 6-8 3z" stroke="#839486"/>
   <path d="m137 47 20-6m-15 17 20-6m-15 17 19-6" stroke="#a1a48f"/>
   <path d="m146 90 4 8 7-8 6 1-4-8z" fill="#b87653" stroke-width="1"/>
   <path d="m171 101 27-16 29 8-27 18z" fill="#eee2c9" stroke-width="1.4"/>
   <path d="m177 99 10-6m2 8 11-7m1 8 11-7" stroke="#a1a48f"/>
   <ellipse cx="198" cy="66" rx="26" ry="24" transform="rotate(-15 198 66)" fill="#b6c6b8" stroke-width="2.1"/>
   <ellipse cx="197" cy="64" rx="20" ry="18" transform="rotate(-15 197 64)" fill="#e6ebd9" stroke-width="1.55"/>
   <path d="M183 61q7-11 20-9" stroke="#fff9e6" stroke-width="2.3"/>
   <path d="m193 64 6-2 2 4-6 2zM192 71l14-4" stroke="#748878"/>
   <path d="m214 83 7 6m-2-2 5-5 25 21q2 5-3 7l-27-19z" fill="#b6805f" stroke-width="1.7"/>
   <path d="m225 89 19 16" stroke="#d4ae87"/>
   <path d="m39 107 8 1m4 0 9-1m158 4 7-3m5-1 6-2" stroke="#a1a48f" stroke-width="1"/>
   </g>`;
  return `<svg viewBox="0 0 280 140" aria-hidden="true" focusable="false">${common}${art[kind]}</svg>`;
 }
 function current(ticket){return live()&&controller===ticket&&!ticket.signal.aborted;}
 // Keep navigation cancellation distinct from the per-response deadline.
 // A timed-out active ticket can therefore restore the current editor.
 async function query(path,ticket,body){
  const request=new AbortController();let expired=false;
  const cancel=()=>request.abort();
  ticket.signal.addEventListener('abort',cancel,{once:true});
  if(ticket.signal.aborted)cancel();
  const deadline=setTimeout(()=>{expired=true;cancel();},15000);
  try{
   const r=await fetch(BASE+path,{method:body?'POST':'GET',signal:request.signal,...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
   if(!r.ok){const e=new Error('request');e.status=r.status;throw e;}
   return await r.json();
  }catch(e){if(expired&&!ticket.signal.aborted){const error=new Error('deadline');error.timeout=true;throw error;}throw e;}
  finally{clearTimeout(deadline);ticket.signal.removeEventListener('abort',cancel);}
 }
 function ticket(){invalidate();controller=new AbortController();return controller;}
 function activate(){practiceViewLeft();leave();host.innerHTML=mode(true)+'<div class="cbk-frame"></div>';frame=host.querySelector('.cbk-frame');load();}
 function errorScreen(msg,retry){if(!live())return;frame.replaceChildren();const status=document.createElement('p');status.setAttribute('role','alert');status.textContent=msg;const button=document.createElement('button');button.className='secondary';button.textContent='Spróbuj ponownie';button.onclick=retry;frame.append(status,button);focus('button');}
 // The first GET negotiates an edition. A v1-only server may return a
 // known v1 catalog or reject an unrecognized edition; only then may a new,
 // empty worksheet use the established v1 contract. Never retry a submission
 // with another version. Malformed catalogs and transport failures fail closed.
 async function readCatalog(t) {
  let catalog, negotiated=requestedEdition;
  try {catalog=await query('?edition='+requestedEdition,t);}
  catch(e) {
   if(requestedEdition!==3||![404,422].includes(e?.status)||!current(t))throw e;
   negotiated=2;catalog=await query('?edition=2',t);
  }
  if(!checkCatalog(catalog) || (negotiated===2&&catalog.version!==V1))throw Error('catalog');
  return catalog;
 }
 function detailPath(id,variant,version){return '/'+id+'?variant='+variant+(version===V2?'&edition=3':'');}
 function checkPath(id,version){return '/'+id+'/check'+(version===V2?'?edition=3':'');}
 function openFresh(id,variant){book=null;load(id,variant);}
 async function load(id=null,variant=0){const t=ticket();intent=(id||'')+':'+variant;const requested=intent;busy=false;row=null;numberText='';decision=null;result=null;previousResult=null;stage=0;sheet=null;frame.innerHTML='<p role="status">Wczytuję dane teczki…</p>';
  try{if(!book){const b=await readCatalog(t);if(!current(t))return;book=b;}
   if(id&&!book.cases.some(c=>c.id===id)){errorScreen('Ta teczka nie występuje w obecnej edycji. Możesz otworzyć pierwszą dostępną teczkę.',()=>load(null,0));return;}
   const chosen=id||book.cases[0].id;if(!kinds.includes(chosen))throw Error('case');const data=await query(detailPath(chosen,variant,book.version),t);if(!current(t)||intent!==requested)return;if(!checkPrompt(data,chosen,variant))throw Error('schema');sheet=data;render('h2');
  }catch(e){if(current(t)&&intent===requested)errorScreen(e?.timeout?'Brak odpowiedzi serwera przez 15 s. Pozostałe ćwiczenia są dostępne.':'Nie udało się otworzyć teczki. Pozostałe ćwiczenia są dostępne.',()=>openFresh(id,variant));}
 }
 const numberValid=()=>/^-?\d{1,4}$/.test(numberText.trim());
 const selectedRow=()=>sheet.rows.find(r=>r.id===row);
 const icon=(name)=>name==='ok'?'<svg aria-hidden="true" viewBox="0 0 18 18"><path d="m4 9 3.2 3.2L14 5.5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>':'<svg aria-hidden="true" viewBox="0 0 18 18"><path d="M4 9h10m-3-3 3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';
 function rail(){return `<div class="cbk-rail" role="group" aria-label="Wybór teczki">${book.cases.map((c,i)=>`<button data-cbk-id="${c.id}" type="button" aria-pressed="${c.id===sheet.id}"><span class="cbk-tab-num" aria-hidden="true">0${i+1}</span><b>${esc(c.title)}</b><span>${esc(c.domain)}</span></button>`).join('')}</div>`;}
 function hero(){return `<header class="cbk-hero"><div class="cbk-hero-copy"><span class="cbk-eyebrow">Teczka robocza <i aria-hidden="true">/</i> fikcyjne dane</span><h2 tabindex="-1">${esc(sheet.title)}</h2><p>${esc(sheet.brief)}</p></div><div class="cbk-art">${illustration(sheet.id)}</div></header>`;}
 // Scale by unit, not column: e.g. gross mass and tare use one denominator.
 function numericScales(s) {
  const all = s.rows.flatMap(r => r.values.map(Number));
  return s.columns.map((_,j) => {
   if (s.id === 'edition') return Math.max(1,...all);
   if (j === 0) return Math.max(1,...s.rows.map(r => Number(r.values[0])));
   return Math.max(1,...s.rows.flatMap(r => r.values.slice(1).map(Number)));
  });
 }
 function sourcePick(r, primary=true) {
  // Exactly one native radio per source row; a secondary raw-data table
  // synchronizes through buttons rather than creating duplicate radio groups.
  if (!primary) return `<button type="button" class="cbk-raw-pick" data-cbk-pick="${r.id}" aria-pressed="false">${esc(r.label)}</button>`;
  return `<label class="cbk-row-choice"><input type="radio" name="cbk-record" value="${r.id}" aria-label="${esc(r.label)}"><span>${esc(r.label)}</span></label>`;
 }
 function sourceTable(s) {
  const scales = ['weigh','edition'].includes(s.id) ? numericScales(s) : null;
  const header = {weigh:'Zestaw', schedule:'Sala', edition:'Tytuł', flow:'Taca', documents:'Zeszyt'}[s.id];
  const cells = r => r.values.map((v,j) => {
   const bar = scales ? `<i style="--cbk-bar:${Number(v)*100/scales[j]}%" aria-hidden="true"></i>` : '';
   return `<td>${esc(v)}${bar}</td>`;
  }).join('');
  return `<div class="cbk-source-scroll"><table class="cbk-table">
   <caption class="sr-only">Dane do teczki: ${esc(s.title)}</caption>
   <thead><tr><th scope="col">${header}</th>${s.columns.map(c=>`<th scope="col">${esc(c)}</th>`).join('')}</tr></thead>
   <tbody>${s.rows.map(r=>`<tr data-cbk-source-row="${r.id}"><th scope="row">${sourcePick(r,!['schedule','documents'].includes(s.id))}</th>${cells(r)}</tr>`).join('')}</tbody></table></div>`;
 }
 function scheduleTimeline(s) {
  const times = s.rows.map(r => r.values.map(minute));
  const ready = minute(s.facts[0].value), cutoff = minute(s.facts[2].value);
  const start = Math.min(ready, cutoff, ...times.flat()), end = Math.max(ready,cutoff,...times.flat());
  const span = Math.max(1,end - start), at = x => 100*(x-start)/span;
  const marks = `<span class="cbk-ready" style="left:${at(ready)}%"></span><span class="cbk-cutoff" style="left:${at(cutoff)}%"></span>`;
  const slots = s.rows.map((r,i) => `<div data-cbk-source-row="${r.id}">
   <div>${sourcePick(r)}</div><div class="cbk-t-line" aria-hidden="true"><i style="left:${at(times[i][0])}%;width:${100*(times[i][1]-times[i][0])/span}%"></i>${marks}</div>
   <b>${esc(r.values.join('–'))}</b></div>`).join('');
  return `<div class="cbk-timeline" role="group" aria-label="Okna na wspólnej osi czasu">${slots}</div>`;
 }
 // The flow strip shows raw signed movements, not accumulated states or
 // the maximum. All arrows share one scale; direction, sign and figures all
 // remain visible. Focusing a column compares the same moment across trays.
 function motionStrip(s) {
  const max = Math.max(1,...s.rows.flatMap(r => r.values.slice(1).map(x => Math.abs(Number(x)))));
  const arrows = r => r.values.map((raw,i) => {
   if (i===0) return `<td class="cbk-opening" data-cbk-col="0"><b>${esc(raw)}</b><span aria-hidden="true">ark.</span></td>`;
   const n = Number(raw);
   if (n === 0) return `<td data-cbk-col="${i}"><strong>0</strong><svg viewBox="0 0 34 10" aria-hidden="true"><circle cx="17" cy="5" r="2" fill="#668379"/></svg></td>`;
   const size = 8 + Math.abs(n)*22/max;
   // Positive moves right into the tray, negative moves left out.
   const to = n > 0 ? 17 + size/2 : 17 - size/2, from = 34-to, d = n>0?1:-1;
   return `<td data-cbk-col="${i}"><strong>${esc(raw.replace('-', '−'))}</strong><svg viewBox="0 0 34 10" aria-hidden="true" focusable="false"><path d="M${from} 5H${to}m${-4*d} -3  ${4*d} 3 ${-4*d} 3"/></svg></td>`;
  }).join('');
  return `<table class="cbk-motion-grid"><caption class="sr-only">Zmiany liczby arkuszy na kolejnych tacach; zaznaczenie godziny wyróżnia jej kolumnę.</caption>
   <thead><tr><th scope="col">Taca</th>${s.columns.map((h,i)=>`<th scope="col" data-cbk-col="${i}"><button type="button" aria-pressed="false" data-cbk-moment="${i}" aria-label="Wyróżnij kolumnę: ${esc(h)}">${esc(h)}</button></th>`).join('')}</tr></thead>
   <tbody>${s.rows.map(r=>`<tr data-cbk-source-row="${r.id}"><th scope="row">${sourcePick(r)}</th>${arrows(r)}</tr>`).join('')}</tbody></table>
   <p class="cbk-table-note">Strzałka pokazuje zmianę, nie stan tacy. Wybierz godzinę, żeby porównać wpisy.</p>`;
 }
 // Both documents are shown as they arrived. Do not mark missing, newer or
 // substituted files: that distinction is the learner's task.
 function dispatchLedger(s) {
  const names=documentKey(s), material=code=>esc(names[code][0].toLocaleUpperCase('pl-PL')+names[code].slice(1));
  const lines = s.rows.map(r => {
   const [issue, needs, delivered] = r.values;
   const titles = needs.split(', ').map(code => `<button type="button" data-cbk-match="${code}" aria-pressed="false" aria-label="Porównaj materiał ${material(code)}, ${esc(r.label)}">${material(code)}</button>`).join('');
   const tags = delivered.split(', ').map(slip => {
    const [code, tag] = slip.split(':');
    return `<span data-cbk-slip="${code}"><b>${material(code)}</b><small aria-label="wydanie ${esc(tag)}">w${esc(tag)}</small></span>`;
   }).join('');
   return `<div class="cbk-file-group" data-cbk-source-row="${r.id}"><div class="cbk-file-title">${sourcePick(r)}<span>wyd. ${esc(issue)}</span></div>
    <div class="cbk-file-pair"><div><small>Rejestr</small><p class="cbk-registered">${titles}</p></div><div><small>Dostawa</small><p class="cbk-delivered">${tags}</p></div></div><span class="sr-only" data-cbk-match-status role="status"></span></div>`;
  }).join('');
  return `<div class="cbk-file-ledger" role="group" aria-label="Porównanie rejestru wydań i kwitów dostawy">${lines}</div><p class="cbk-table-note">Kliknij materiał w rejestrze, by wyróżnić jego kwity. Numer wydania porównaj samodzielnie.</p>`;
 }
 function source() {
  const s = sheet, table = sourceTable(s), scheduling = s.id === 'schedule';
  const raw = (name,legend='') => '<details class="cbk-table-detail"><summary>'+name+'</summary>'+table+legend+'</details>';
  let figure;
  if (scheduling) figure = scheduleTimeline(s)+raw('Tabela godzin');
  else if (s.id === 'flow') figure = motionStrip(s);
  else if (s.id === 'documents') {
   const key = Object.entries(documentKey(s)).map(([k,v])=>esc(k)+' = '+esc(v)).join(' · ');
   figure = dispatchLedger(s)+raw('Pokaż oryginalne kody','<p class="cbk-table-note">'+key+'</p>');
  }
  else figure = table+'<p class="cbk-table-note">Paski porównują odczyty w tej samej jednostce.</p>';
  const facts = s.facts.filter(f=>s.id!=='documents'||!isCode(f.label)).map((f,i) => {
   const type = scheduling ? ['cbk-ready','','cbk-cutoff'][i] : '';
   const mark = type ? `<i class="${type}" aria-hidden="true"></i>` : '';
   return `<div><dt>${mark}${esc(f.label)}</dt><dd>${esc(f.value)}</dd></div>`;
  }).join('');
  return `<section class="cbk-source" aria-label="Dane źródłowe"><div class="cbk-source-head"><h3>Dane źródłowe</h3>
   <label>Wariant <select aria-label="Wariant teczki" data-cbk-variant>${[0,1,2].map(n=>`<option value="${n}" ${s.variant===n?'selected':''}>${n+1} z 3</option>`).join('')}</select></label></div>
   <dl class="cbk-facts">${facts}</dl><fieldset class="cbk-source-body"><legend class="cbk-source-question">${esc(s.record_question)}</legend>${figure}</fieldset></section>`;
 }
 function steps(){return `<ol class="cbk-steps" aria-label="Etapy teczki">${stepNames.map((name,i)=>`<li ${!result&&stage===i?'aria-current="step"':''} class="${i<stage||result?'cbk-done':''}"><span aria-hidden="true">${i+1}</span>${name}</li>`).join('')}</ol>`;}
 function choices(kind,opts,sel){return `<div class="cbk-options">${opts.map(o=>`<label class="cbk-option"><input type="radio" name="cbk-${kind}" value="${o.id}" ${sel===o.id?'checked':''}><span>${esc(o.label||o.text)}</span></label>`).join('')}</div>`;}
 // The scratchpad intentionally lives only in the current DOM. Stage
 // rendering never reconstructs this area; changing sheet/view removes it.
 function scratchpad(s) {
  const lines=s.rows.map(r => `<label class="cbk-pad-line"><span>${esc(r.label)}</span><input type="text" data-cbk-note="${r.id}" maxlength="120" spellcheck="false" autocomplete="off" aria-label="Notatka robocza: ${esc(r.label)}"></label>`).join('');
  return `<details class="cbk-pad"><summary><span>Brudnopis</span><small data-cbk-note-count></small></summary>
   <div><p>Twoje obliczenia lub uwagi. Nie są wysyłane. Znikną po zmianie wariantu lub wyjściu.</p>${lines}</div></details>`;
 }
 function updateNoteCount() {
  const pad=frame?.querySelector('.cbk-pad');
  if (!pad) return;
  const n=Array.from(pad.querySelectorAll('[data-cbk-note]')).filter(input=>input.value.trim()).length;
  pad.querySelector('[data-cbk-note-count]').textContent=n?(n===1?'1 wpis':n+' wpisy'):'';
 }
 window.addEventListener('pagehide',()=>{
  frame?.querySelectorAll('[data-cbk-note]').forEach(n=>{n.value='';});
  updateNoteCount();
 });
 function pickRecord(id) {
  if (!live() || !sheet || busy || result || stage!==0 || !rows.includes(id)) return;
  if (row!==id) {numberText='';decision=null;}
  row=id; reflect();
 }
 function updateReceiptMatches(button) {
  const group=button.closest('.cbk-file-group');
  if (!group) return;
  const next=button.getAttribute('aria-pressed')==='true'?null:button.dataset.cbkMatch;
  group.querySelectorAll('[data-cbk-match]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.cbkMatch===next)));
  // Deliberately match *all editions* of this material, not just correct ones.
  const receipts=Array.from(group.querySelectorAll('[data-cbk-slip]'));
  receipts.forEach(t=>t.classList.toggle('cbk-match',t.dataset.cbkSlip===next));
  const seen=receipts.filter(t=>t.dataset.cbkSlip===next).map(t=>t.querySelector('small').textContent);
  group.querySelector('[data-cbk-match-status]').textContent=next?
   button.textContent+': '+(seen.length?'kwity '+seen.join(', '):'bez kwitu o tym kodzie')+'.':'';
 }
 function selectedBrief() {
  if (!row) return '<span>Wybierz wiersz w danych źródłowych.</span>';
  const r=selectedRow(),v=r.values;
  const raw={weigh:'Plan: '+v[0]+' szt.',schedule:v[0]+'–'+v[1],edition:'Zamówiono: '+v[3]+' egz.',flow:'Otwarcie: '+v[0]+' ark.',documents:'Rejestr: wydanie '+v[0]}[sheet.id];
  return `<b>${esc(r.label)}</b><span>${esc(raw)}</span>`;
 }
 function editor(err=''){const s=sheet;if(result)return feedback();const q=[s.record_question,s.number_question,s.decision_question][stage];let controls='';
  if(stage===0)controls='<div class="cbk-selection"><small>Wskazanie w arkuszu</small><output data-cbk-selection aria-live="polite"></output></div>';else if(stage===1)controls=`<label class="cbk-numwrap"><span>Twój wynik · ${esc(selectedRow().label)}</span><span class="cbk-input-line"><input id="cbk-number" type="text" inputmode="${s.id==='schedule'?'text':'numeric'}" enterkeyhint="next" maxlength="6" value="${esc(numberText)}" autocomplete="off" aria-describedby="cbk-number-help"><b>${esc(s.unit)}</b></span></label><p class="cbk-small" id="cbk-number-help">Liczba całkowita${s.id==='schedule'?', także z minusem':''}.</p><details class="cbk-hint"><summary>Jak liczyć?</summary><p>${esc(s.number_hint)}</p></details>`;else controls=choices('decision',s.decisions,decision);
  const valid=stage===0?!!row:stage===1?numberValid():!!decision;
  return `${steps()}${revisionNotice()}<fieldset class="cbk-field"><legend tabindex="-1">${esc(q)}</legend>${controls}</fieldset><div class="cbk-actions">${stage>0?'<button type="button" class="cbk-back" data-cbk-prev>Wstecz</button>':''}<button type="button" class="primary" data-cbk-next ${!valid||busy?'disabled':''}>${busy?'Sprawdzam…':stage===0?'Dalej: obliczenie':stage===1?'Dalej: wniosek':'Sprawdź rozwiązanie'}</button></div><div class="cbk-msg" role="status">${esc(err)}</div>${previousResult?explanations(previousResult,true):''}`;
 }
 const answerRow=r=>sheet.rows.find(item=>item.id===r.row_id).label;
 function explanations(r, previous=false) {
  const title=previous?'Pełne wyjaśnienie poprzedniej próby':'Pokaż pełne wyjaśnienie';
  const items=r.checks.map((c,i)=>`<li><small>${stepNames[i]}${i===1?' · '+esc(answerRow(r)):''}</small>
   <b>${esc(c.expected)}</b><p>${esc(c.explanation)}</p></li>`).join('');
  // The key already comes from Python. Disclosure is a learning option, not
  // a security boundary or an attempt limit.
  return `<details class="cbk-explanation" ${previous?'data-cbk-prior':''}><summary>${title}</summary>
   <ol>${items}</ol></details>`;
 }
 function revisionNotice() {
  if(!previousResult)return '';
  return `<div class="cbk-revision" role="note"><svg viewBox="0 0 38 38" aria-hidden="true"><path d="M13 8 6 15l7 7M7 15h15a10 10 0 010 20H13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M22 5h10M27 1v8" stroke="#b3a68a" stroke-width="1.5" /></svg><div><b>Poprawiasz tę samą próbę</b><span>Brudnopis i pozostałe odpowiedzi zostają. Zmiana rekordu wymaga nowego obliczenia i wniosku.</span></div></div>`;
 }
 function revisit() {
  if(!result||result.complete||busy)return;
  previousResult=result;stage=result.checks.findIndex(c=>!c.correct);result=null;
  // Same sheet and same submitted values: do not re-fetch, clear the pad or
  // insert expected answers. A subsequent change of row resets dependencies.
  renderEditor(stage===0?'input[name=cbk-record]:checked':stage===1?'#cbk-number':'input[name=cbk-decision]:checked');
 }
 function feedback() {
  const r=result, chosen=answerRow(r), earliest=r.checks.findIndex(c=>!c.correct);
  const submitted=[chosen,r.value+' '+sheet.unit,sheet.decisions.find(d=>d.id===r.decision_id).text];
  const cells=r.checks.map((c,i)=>{
   const contrast=c.correct?'':`<p class="cbk-compare">${['Twój wybór','Twój wynik','Twój wniosek'][i]}: ${esc(submitted[i])}</p>`;
   // A check of arithmetic can be correct even on a wrong record. Qualify it
   // with the actual record chosen, never imply that the whole sequence passes.
   const state=c.correct?(i===1?'zgodnie z danymi · '+esc(chosen):'zgodnie z danymi'):'do poprawy';
   const own=c.correct?`<b>${esc(submitted[i])}</b>`:contrast;
   const detail=r.complete?`<b>${esc(c.expected)}</b><p>${esc(c.explanation)}</p>`:own;
   const dependency=i===1&&!r.checks[0].correct&&c.correct?'<p class="cbk-dependency">Rachunek jest poprawny dla tego rekordu. Po zmianie wyboru przeliczysz go ponownie.</p>':'';
   return `<li class="${c.correct?'good':'review'}${i===earliest?' cbk-return-point':''}"><span class="cbk-mark" aria-hidden="true">${icon(c.correct?'ok':'review')}</span><div>
    <small>${stepNames[i]} · ${state}</small>${detail}${dependency}${i===earliest?'<span class="cbk-return-label">Wrócisz tutaj</span>':''}</div></li>`;
  }).join('');
  const retry=r.complete?'':`<button class="primary" data-cbk-revise>Wróć do ${['wyboru','obliczenia','wniosku'][earliest]}</button>`;
  return `<h3 class="cbk-result-title" tabindex="-1">${r.complete?'Teczka rozwiązana':'Sprawdź rozumowanie'}</h3>
   ${r.complete?'':'<p class="cbk-result-brief">Zobacz, które czynności były zgodne z danymi. Możesz poprawić odpowiedzi lub od razu poznać wyjaśnienie.</p>'}
   <ol class="cbk-results ${r.complete?'':'cbk-review-route'}" aria-label="Weryfikacja trzech czynności">${cells}</ol><div class="cbk-actions">
    ${retry}<button class="secondary" data-cbk-repeat>Powtórz wariant</button>${sheet.variant<2?`<button class="${r.complete?'primary':'cbk-back'}" data-cbk-later>Następny wariant</button>`:''}</div>
   ${r.complete?'':explanations(r)}`;
 }
 function reflect() {
  if (!live()) return;
  const picking=stage===0&&!busy&&!result;
  frame.dataset.cbkSelecting=String(Boolean(picking));
  frame.querySelectorAll('[data-cbk-source-row]').forEach(n=>n.classList.toggle('is-chosen',n.dataset.cbkSourceRow===row));
  frame.querySelectorAll('input[name="cbk-record"]').forEach(input=>{input.checked=input.value===row;input.disabled=!picking;});
  frame.querySelectorAll('[data-cbk-pick]').forEach(b=>{b.disabled=!picking;b.setAttribute('aria-pressed',String(b.dataset.cbkPick===row));});
  const summary=frame.querySelector('[data-cbk-selection]');
  if (summary) summary.innerHTML=selectedBrief();
  const next=frame.querySelector('[data-cbk-next]');
  if (next) next.disabled=busy||!(stage===0?row:stage===1?numberValid():decision);
 }
 function render(selector,err='') {
  frame.innerHTML=rail()+hero()+`<div class="cbk-desk">${source()}<section class="cbk-editor" aria-label="Rozwiąż teczkę">
   <div class="cbk-taskbody">${editor(err)}</div>${scratchpad(sheet)}</section></div>
   <div class="cbk-foot">Trening próbny. Rozwiązanie nie zmienia oceny ani planu.${sheet.version===V2?' · Zestaw teczek, edycja 3.':requestedEdition===3?' · Starsza edycja teczek.':''}</div>`;
  reflect();if(selector)focus(selector);
 }
 function renderEditor(selector,err='') {
  const body=frame.querySelector('.cbk-taskbody');
  if (!body) return;
  body.innerHTML=editor(err);reflect();if(selector)focus(selector);
 }
 async function check(){if(!live()||!sheet||!row||!numberValid()||!decision||busy||result)return;const t=ticket(),a={version:sheet.version,variant:sheet.variant,row_id:row,value:Number(numberText),decision_id:decision};busy=true;renderEditor(null);frame.querySelector('.cbk-field').disabled=true;frame.querySelector('[data-cbk-prev]').disabled=true;
  try{const response=await query(checkPath(sheet.id,a.version),t,a);if(!current(t))return;if([V1,V2].includes(response?.version)&&response.version!==a.version){const err=Error('revision');err.status=409;throw err;}if(!checkResult(response,a))throw Error('schema');result=response;busy=false;renderEditor('.cbk-result-title');}
  catch(e){if(!current(t))return;busy=false;if([404,409,422].includes(e?.status)){const id=sheet.id,v=sheet.variant;errorScreen('Ta wersja teczki nie jest już dostępna. Wczytaj dane ponownie i rozpocznij próbę od nowa.',()=>openFresh(id,v));return;}renderEditor(null,e?.timeout?'Brak odpowiedzi serwera przez 15 s. Twoje odpowiedzi zostały tutaj; spróbuj ponownie.':'Nie otrzymano wyniku. Twoje odpowiedzi zostały tutaj; spróbuj ponownie.');focus('[data-cbk-next]');}
 }
 host.addEventListener('click',e=>{
  // A row cell is a generous pointer target; text selection, source tools
  // and list labels keep their normal behavior. Radio labels are native.
  const sourceRow=e.target.closest('[data-cbk-source-row]');
  if (sourceRow&&!e.target.closest('button,input,label,summary,a,textarea,select')&&
      window.getSelection()?.isCollapsed!==false&&live()&&stage===0&&!busy&&!result) {
   pickRecord(sourceRow.dataset.cbkSourceRow);
   sourceRow.querySelector('input[name="cbk-record"],[data-cbk-pick]')?.focus({preventScroll:true});
  }
  const b=e.target.closest('button');if(!b||b.disabled)return;if(b.hasAttribute('data-cbk-enter')){if(!live())activate();return;}if(b.hasAttribute('data-cbk-classic')){if(live())openPractice();return;}if(!live()||!sheet)return;
  if(b.hasAttribute('data-cbk-pick')){pickRecord(b.dataset.cbkPick);return;}
  if(b.hasAttribute('data-cbk-match')){updateReceiptMatches(b);return;}
  if(b.hasAttribute('data-cbk-moment')){
   const col=b.dataset.cbkMoment, wasOn=b.getAttribute('aria-pressed')==='true';
   frame.querySelectorAll('[data-cbk-moment]').forEach(x=>x.setAttribute('aria-pressed',String(!wasOn&&x===b)));
   frame.querySelectorAll('[data-cbk-col]').forEach(x=>x.classList.toggle('cbk-target-col',!wasOn&&x.dataset.cbkCol===col));return;
  }
  if(b.dataset.cbkId&&b.dataset.cbkId!==sheet.id){load(b.dataset.cbkId,0);return;}if(b.hasAttribute('data-cbk-prev')&&stage>0&&!busy&&!result){stage--;renderEditor(stage===0?'input[name=cbk-record]:checked':'#cbk-number');return;}
  if(b.hasAttribute('data-cbk-revise')){revisit();return;}if(b.hasAttribute('data-cbk-repeat')){load(sheet.id,sheet.variant);return;}if(b.hasAttribute('data-cbk-later')&&sheet.variant<2){load(sheet.id,sheet.variant+1);return;}
  if(b.hasAttribute('data-cbk-next')){if(stage===0&&row){stage=1;renderEditor('#cbk-number');}else if(stage===1&&numberValid()){stage=2;renderEditor('.cbk-field legend');}else if(stage===2){check();}}
 });
 host.addEventListener('change',e=>{if(!live()||!sheet)return;const t=e.target;if(t.hasAttribute('data-cbk-variant')){const i=Number(t.value);if(Number.isInteger(i)&&i>=0&&i<3&&i!==sheet.variant)load(sheet.id,i);return;}if(busy||result)return;if(t.name==='cbk-record')pickRecord(t.value);if(t.name==='cbk-decision'&&stage===2&&decisions.includes(t.value)){decision=t.value;reflect();}});
 host.addEventListener('input',e=>{if(live()&&e.target.hasAttribute('data-cbk-note')){updateNoteCount();return;}if(live()&&stage===1&&!result&&!busy&&e.target.id==='cbk-number'){numberText=e.target.value;reflect();}});
 host.addEventListener('keydown',e => {
  if (e.key === 'Enter' && !e.isComposing && e.target.name === 'cbk-record') {
   e.preventDefault();pickRecord(e.target.value);return;
  }
  if (e.key === 'Enter' && !e.isComposing && live() && stage === 1 && e.target.id === 'cbk-number' && numberValid()) {
   e.preventDefault(); stage=2; renderEditor('.cbk-field legend');
  }
 });
 // One narrow public hook providing markup, not application state or answers.
 window.casebookModeSwitch=mode;
})();
