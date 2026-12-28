'use strict';
// Render only a verified post-answer explanation. The diagrams encode the
// exact source data and independently check the server's review metadata.
// This does not submit, score, persist, track or reveal anything beforehand.
(()=>{
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const int=value=>Number.isSafeInteger(value)&&Math.abs(value)<=100000;
 const num=value=>typeof value==='string'&&/^\d{1,4}$/.test(value)?Number(value):NaN;
 const minute=value=>{const m=/^(\d\d):(\d\d)$/.exec(value||'');return m&&+m[1]<24&&+m[2]<60?+m[1]*60+(+m[2]):NaN;};
 const clock=value=>`${String(Math.floor(value/60)).padStart(2,'0')}:${String(value%60).padStart(2,'0')}`;
 const sign=value=>value===0?'0':`${value>0?'+':'−'}${Math.abs(value)}`;
 const fmt=value=>Number(value.toFixed(3));
 const uniqueKey=(e,result,matched)=>matched.length===1&&matched[0]===e.choices[result.correct_choice];
 const rowsMatch=(e,rows)=>Array.isArray(rows)&&rows.length===3&&e.rows.length===3&&rows.every((r,i)=>r&&r.label===e.rows[i][0]);
 function validReview(e,choice,result){
  const r=result?.review;
  if(!r||r.revision!=='practice-review.v1'||r.practice_version!==e.version||r.id!==e.id||r.variant!==e.variant||r.choice!==choice||r.correct_choice!==result.correct_choice)return null;
  const d=r.data;if(!d||d.kind!==e.skill||!rowsMatch(e,d.rows))return null;
  if(d.kind==='diagnosis'&&e.id==='diagnosis-delay'){
   if(!d.rows.every((row,i)=>{const [,b,f,s]=e.rows[i],d1=num(f)-num(b),d2=num(s)-num(b);return [row.first_change,row.second_change,row.total].every(int)&&row.first_change===d1&&row.second_change===d2&&row.total===d1+d2;}))return null;
   const max=Math.max(...d.rows.map(row=>row.total));return uniqueKey(e,result,d.rows.filter(row=>row.total===max).map(row=>row.label))?d:null;
  }
  if(d.kind==='precision'&&e.id==='precision-pieces'){
   const mass=/wzorcową masę (\d{1,4}) g/.exec(e.scenario),tol=/±(\d{1,4}) g/.exec(e.scenario);
   if(!mass||!tol||!int(d.per_piece)||!int(d.tolerance)||d.per_piece!==+mass[1]||d.tolerance!==+tol[1])return null;
   if(!d.rows.every((row,i)=>{const [,n,g,t]=e.rows[i],target=num(n)*d.per_piece,net=num(g)-num(t),delta=net-target;return [row.target,row.net,row.difference].every(int)&&row.net===net&&row.target===target&&row.difference===delta&&row.within===(Math.abs(delta)<=d.tolerance);}))return null;
   return uniqueKey(e,result,d.rows.filter(r=>!r.within).map(r=>r.label))?d:null;
  }
  if(d.kind==='planning'&&e.id==='planning-slots'){
   const m=/Materiał będzie gotowy o (\d\d:\d\d), czynność trwa (\d{1,4}) min bez przerwy, a ukończenie musi nastąpić najpóźniej o (\d\d:\d\d)/.exec(e.scenario);
   if(!m||![d.ready,d.deadline,d.duration].every(int)||d.ready!==minute(m[1])||d.duration!==+m[2]||d.deadline!==minute(m[3]))return null;
   if(!d.rows.every((row,i)=>{const [,lo,hi]=e.rows[i],a=minute(lo),b=minute(hi),start=Math.max(a,d.ready),limit=Math.min(b,d.deadline),finish=start+d.duration,margin=limit-finish;return [row.window_start,row.window_end,row.start,row.finish,row.limit,row.margin].every(int)&&row.window_start===a&&row.window_end===b&&row.start===start&&row.finish===finish&&row.limit===limit&&row.margin===margin&&row.fits===(margin>=0);}))return null;
   return uniqueKey(e,result,d.rows.filter(r=>r.fits).map(r=>r.label))?d:null;
  }
  if(d.kind==='systems'&&e.id==='systems-flow'){
   const m=/na początku jest (\d{1,4}) paczek/.exec(e.scenario);if(!m||!int(d.initial)||d.initial!==+m[1])return null;
   let opening=d.initial;
   for(let i=0;i<d.rows.length;i++){
    const row=d.rows[i],[,arr,cap]=e.rows[i],incoming=num(arr),capacity=num(cap),available=opening+incoming,received=Math.min(available,capacity),closing=available-received,unused=capacity-received;
    if(![row.opening,row.incoming,row.capacity,row.available,row.received,row.closing,row.unused].every(int)||row.opening!==opening||row.incoming!==incoming||row.capacity!==capacity||row.available!==available||row.received!==received||row.closing!==closing||row.unused!==unused)return null;
    opening=closing;
   }
   return e.choices[result.correct_choice]===`${opening} szt.`?d:null;
  }
  return null;
 }
 const svg=(body,height=30)=>`<svg class="pr-svg" viewBox="0 0 280 ${height}" preserveAspectRatio="none" aria-hidden="true" focusable="false">${body}</svg>`;
 const line=(x,y1=2,y2=28,cls='pr-axis-mark')=>`<line x1="${fmt(x)}" x2="${fmt(x)}" y1="${y1}" y2="${y2}" class="${cls}" vector-effect="non-scaling-stroke"/>`;
 const rect=(x1,x2,y,h,cls)=>x2>x1?`<rect x="${fmt(x1)}" y="${y}" width="${fmt(x2-x1)}" height="${h}" class="${cls}" vector-effect="non-scaling-stroke"/>`:'';
 const heading=(row,e,choice,result,label='Właściwy wybór')=>{
  const chosen=e.choices[choice]===row.label,key=e.choices[result.correct_choice]===row.label;
  return `<span class="pr-row-name">${esc(row.label)}</span>${key?`<span class="pr-label pr-key-label">${esc(label)}</span>`:''}${chosen&&!key?'<span class="pr-label pr-own">Twój wybór</span>':''}`;
 };
 function diagnosis(d,e,choice,result){
  const m=Math.max(1,...d.rows.flatMap(r=>[Math.abs(r.first_change),Math.abs(r.second_change),Math.abs(r.total)]));
  const pos=x=>140+134*x/m;
  const rows=d.rows.map(r=>{
   const z=pos(0),to=pos(r.total),bar=rect(Math.min(z,to),Math.max(z,to),7,12,r.total<0?'pr-negative':'pr-total');
   const endpoint=`<circle class="pr-endpoint" cx="${fmt(to)}" cy="13" r="3" vector-effect="non-scaling-stroke"/>`;
   return `<li class="pr-row ${e.choices[result.correct_choice]===r.label?'pr-target':''}"><div class="pr-row-head">${heading(r,e,choice,result,'Największa suma')}</div>
    <div class="pr-calculation" data-pr-value="${r.total}"><b>${sign(r.first_change)}</b> ${r.second_change<0?'−':'+'} ${Math.abs(r.second_change)} = <strong>${sign(r.total)} min</strong></div>
    ${svg(`<rect x="6" y="7" width="268" height="12" class="pr-track"/>${bar}${line(z,2,24)}${endpoint}`,26)}</li>`;
  }).join('');
  return `<div class="pr-heading"><h3>Łączna zmiana czasu</h3><p>Zmiana partii 1 + zmiana partii 2 względem odniesienia.</p></div>
   <div class="pr-axis-labels"><span>−${m} min</span><span>0</span><span>+${m} min</span></div><ul class="pr-rows">${rows}</ul>`;
 }
 function precision(d,e,choice,result){
  const m=Math.max(1,d.tolerance,...d.rows.map(r=>Math.abs(r.difference))),pos=x=>140+131*x/m;
  const rows=d.rows.map(r=>{
   const lo=pos(-d.tolerance),hi=pos(d.tolerance),z=pos(0),at=pos(r.difference),within=r.within;
   const marker=within?`<circle class="pr-in-marker" cx="${fmt(at)}" cy="15" r="4" vector-effect="non-scaling-stroke"/>`:`<path class="pr-out-marker" d="M${fmt(at)} 9l6 6-6 6-6-6Z" vector-effect="non-scaling-stroke"/>`;
   return `<li class="pr-row ${!within?'pr-target':''}"><div class="pr-row-head">${heading(r,e,choice,result,'Do sprawdzenia')}</div>
    <div class="pr-calculation" data-pr-value="${r.difference}"><strong>${sign(r.difference)} g</strong><span>${within?(Math.abs(r.difference)===d.tolerance?'Na granicy · w zakresie':'W zakresie'):'Poza zakresem'}</span></div>
    ${svg(`<rect x="9" y="8" width="262" height="14" class="pr-track"/>${rect(lo,hi,8,14,'pr-band')}${line(lo,3,27,'pr-bound')}${line(hi,3,27,'pr-bound')}${line(z,10,20,'pr-zero')}${marker}`)}</li>`;
  }).join('');
  const idx=e.rows.findIndex(row=>row[0]===e.choices[choice]),r=d.rows[idx],src=e.rows[idx];
  return `<div class="pr-heading"><h3>Odchylenie od planu</h3><p>Zakres dopuszczalny: <b>−${d.tolerance} do +${d.tolerance} g</b>, z granicami.</p></div>
   <div class="pr-axis-labels"><span>−${m} g</span><span>0 = plan</span><span>+${m} g</span></div><ul class="pr-rows">${rows}</ul>
   <p class="pr-own-equation"><b>${esc(r.label)}:</b> Netto ${esc(src[2])} − ${esc(src[3])} = ${r.net} g; plan ${esc(src[1])} × ${d.per_piece} = ${r.target} g.</p>`;
 }
 function planning(d,e,choice,result){
  const min=Math.min(d.ready,d.deadline,...d.rows.map(r=>r.window_start),...d.rows.map(r=>r.start)),max=Math.max(d.ready,d.deadline,...d.rows.map(r=>r.window_end),...d.rows.map(r=>r.finish)),span=Math.max(1,max-min),pos=x=>6+268*(x-min)/span;
  const rows=d.rows.map(r=>{
   const a=pos(r.window_start),b=pos(r.window_end),start=pos(r.start),finish=pos(r.finish),limit=pos(r.limit),goodEnd=Math.max(start,Math.min(finish,limit)),badStart=Math.max(start,limit);
   const bars=`${rect(a,b,5,7,'pr-window')}${rect(start,goodEnd,15,12,'pr-valid-work')}${rect(badStart,finish,15,12,'pr-overrun')}`;
   return `<li class="pr-row ${r.fits?'pr-target':''}"><div class="pr-row-head">${heading(r,e,choice,result,'Wykonalne')}</div>
    <div class="pr-calculation" data-pr-value="${r.margin}"><strong>${r.margin===0?'Dokładnie na czas':r.margin>0?`Zapas ${r.margin} min`:`Brakuje ${-r.margin} min`}</strong><span>${clock(r.start)}–${clock(r.finish)} · limit ${clock(r.limit)}</span></div>
    ${svg(`${bars}${line(pos(d.ready),1,30,'pr-ready')}${line(pos(d.deadline),1,30,'pr-deadline')}${line(limit,13,28,'pr-limit')}`,32)}</li>`;
  }).join('');
  return `<div class="pr-heading"><h3>Praca w dostępnym czasie</h3><p>Gotowość ${clock(d.ready)} · odbiór ${clock(d.deadline)} · praca ${d.duration} min</p></div>
   <div class="pr-time-key"><span><i class="pr-key-window"></i>Okno</span><span><i class="pr-key-work"></i>Praca</span><span><i class="pr-key-overrun"></i>Po limicie</span><span><i class="pr-key-ready"></i>Gotowość</span><span><i class="pr-key-deadline"></i>Odbiór</span></div>
   <div class="pr-axis-labels"><span>${clock(min)}</span><span>${clock(max)}</span></div><ul class="pr-rows">${rows}</ul>`;
 }
 function systems(d){
  const max=Math.max(1,...d.rows.flatMap(r=>[r.available,r.capacity])),pos=x=>6+268*x/max;
  const rows=d.rows.map(r=>{
   const bars=`${rect(pos(0),pos(r.received),7,14,'pr-received')}${rect(pos(r.received),pos(r.available),7,14,'pr-remaining')}${rect(pos(r.available),pos(r.capacity),7,14,'pr-unused')}`;
   return `<li class="pr-row"><div class="pr-row-head"><span class="pr-row-name">Okres ${esc(r.label)}</span><span>Limit ${r.capacity}</span></div>
    <div class="pr-calculation" data-pr-value="${r.closing}"><strong>${r.opening} + ${r.incoming} − ${r.received} = ${r.closing}</strong><span>Stan końcowy: ${r.closing}</span></div>
    ${svg(`<rect x="6" y="7" width="268" height="14" class="pr-track"/>${bars}`,28)}
    ${r.unused?`<span class="pr-unused-note">Niewykorzystany limit: ${r.unused} · nie przechodzi dalej</span>`:''}</li>`;
  }).join('');
  return `<div class="pr-heading"><h3>Bilans kolejki</h3><p>Stan z poprzedniego okresu + nowe − faktycznie odebrane.</p></div>
   <div class="pr-time-key"><span><i class="pr-key-received"></i>Odebrane</span><span><i class="pr-key-remaining"></i>Zostały</span><span><i class="pr-key-unused"></i>Niewykorzystany limit</span></div>
   <div class="pr-axis-labels"><span>0</span><span>${max} szt.</span></div><ul class="pr-rows">${rows}</ul>
   <p class="pr-queue-final">W kolejce po trzech okresach <strong>${d.rows[d.rows.length-1].closing} szt.</strong></p>`;
 }
 window.practiceReviewMarkup=(exercise,choice,feedback)=>{
  try{
   const data=validReview(exercise,choice,feedback);if(!data)return '';
   const render={diagnosis,precision,planning,systems}[data.kind];if(!render)return '';
   return `<section class="practice-visual-review" aria-label="Omówienie obliczeń" data-pr-kind="${data.kind}">${render(data,exercise,choice,feedback)}</section>`;
  }catch{return '';}
 };
})();
