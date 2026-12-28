'use strict';

/* A scratchpad for one learner. Starting over, navigating away or changing
 * the source plan invalidates the ephemeral result. No calendar is written. */
(() => {
  const V = 'study-week.v1', MAX_DAYS = 7, MAX_TASKS = 8, MAX_MIN = 480;
  const MAX_START = '9999-12-25';
  const DAYS = ['Nd','Pn','Wt','Śr','Cz','Pt','Sb'];
  const REASONS = {
    before_window:'Termin przed tym okresem', onsite_unavailable:'Brak wskazanego stanowiska',
    no_minutes:'Brak czasu w wybranych dniach', short_day:'Potrzebna dłuższa sesja',
    capacity_taken:'Pozostały czas nie wystarcza',
  };
  const fullDate = new Intl.DateTimeFormat('pl-PL',{weekday:'long',day:'numeric',month:'long',timeZone:'UTC'});
  const shortDate = new Intl.DateTimeFormat('pl-PL',{day:'numeric',month:'short',timeZone:'UTC'});
  let active;
  let importSuspended=false;
  const utc = d => new Date(d+'T12:00:00Z');
  const short = d => shortDate.format(utc(d));
  // Deadlines may be outside the displayed week or even another year.
  const deadline = d => short(d)+' '+d.slice(0,4);
  const dayname = d => fullDate.format(utc(d));
  const weekRange = (a,b) => short(a)+(a.slice(0,4)!==b.slice(0,4)?' '+a.slice(0,4):'')+' – '+short(b)+' '+b.slice(0,4);
  const integer = (n,lo,hi) => Number.isInteger(n) && n>=lo && n<=hi;
  const str = s => typeof s === 'string' && s.length>0 && s.length<=2048;
  function dates(start) {
    if(!/^\d{4}-\d{2}-\d{2}$/.test(start)||start<'0001-01-01'||start>MAX_START)return [];
    const d=utc(start);
    if(!Number.isFinite(d.getTime()) || d.toISOString().slice(0,10)!==start)return [];
    return Array.from({length:MAX_DAYS},(_,i)=>new Date(d.getTime()+i*86400000).toISOString().slice(0,10));
  }
  function el(tag,txt,cls) {
    const n=document.createElement(tag);if(txt!==undefined)n.textContent=txt;if(cls)n.className=cls;return n;
  }
  function button(label,cls,act){
    const n=el('button',label,cls);n.type='button';if(act)n.onclick=act;return n;
  }
  function focus(n){
    n?.focus({preventScroll:true});if(!n)return;
    const r=n.getBoundingClientRect();if(r.top<0||r.bottom>innerHeight)n.scrollIntoView({block:'nearest'});
  }
  function dayArrowKeys(group,selector){
    group.onkeydown=e=>{
      if(!e.target.matches(selector)||e.altKey||e.ctrlKey||e.metaKey)return;
      const list=[...group.querySelectorAll(selector)],i=list.indexOf(e.target),last=list.length-1;
      const pos={ArrowRight:(i+1)%list.length,ArrowDown:(i+1)%list.length,ArrowLeft:(i+last)%list.length,ArrowUp:(i+last)%list.length,Home:0,End:last}[e.key];
      if(pos===undefined)return;e.preventDefault();list[pos].click();focus(group.querySelector('[aria-pressed="true"]'));
    };
  }
  function cancel(s){s.generation++;s.controller?.abort();s.controller=null;}
  function clearStatus(s){s.status.textContent='';}
  function drawing(){
    const n=document.createElementNS('http://www.w3.org/2000/svg','svg');
    n.setAttribute('viewBox','0 0 124 77');n.setAttribute('class','sw-drawing');
    n.setAttribute('aria-hidden','true');n.setAttribute('focusable','false');
    // Authored stationery illustration, not a fictional calendar result.
    n.innerHTML='<g stroke-linejoin="round" stroke-linecap="round"><path d="M4 62 25 12 103 10 101 17 111 19 98 68 18 73Z" fill="#e1dccd" stroke="#667476"/><path d="M7 64 24 10 102 7 87 60Z" fill="#fffdf7" stroke="#344e53" stroke-width="1.8"/><path d="M20 24 98 21M15 42l80-3M11 53l80-4M37 24l-9 37M54 23l-9 37M70 23l-9 36M86 22l-9 35" fill="none" stroke="#aab4aa"/><path d="m31 8-2 8m16-9-2 8m16-9-2 8m16-8-2 8m16-9-2 8" stroke="#455c60" stroke-width="2.4"/><path d="m37 31 26-1-2 7-26 1Z" fill="#bc7959"/><path d="m56 44 24-1-1 5-24 2Z" fill="#718a8c"/><path d="m79 65 29-46 6 4-29 46-8 5Z" fill="#ddbb7c" stroke="#5d5244"/><path d="m108 19 2-3 6 4-2 3m-35 42 6 4-8 5Z" fill="#657477" stroke="#45585c"/><path d="m91 58 20-32" stroke="#806c4b"/></g>';
    return n;
  }
  function chosen(s){return s.items.filter(x=>s.ids.has(x.id));}
  function intro(s){
    cancel(s);clearStatus(s);s.ids.clear();s.days.clear();s.start=s.today;s.day=s.start;s.last=null;s.lastInput=null;s.baseline=null;
    const box=el('div',undefined,'sw-intro'), copy=el('div',undefined,'sw-intro-copy');
    copy.append(el('h2','Tydzień nauki'),el('p','Sprawdź, które zadania zmieszczą się w Twoim czasie.'));
    const open=button('Rozplanuj tydzień','secondary sw-open',()=>{selectTasks(s);focus(s.root.querySelector('.sw-title'));});
    open.dataset.weekOpen='';box.append(drawing(),copy,open);s.root.replaceChildren(box,s.status);
  }
  function frame(s, title,subtitle) {
    const wrapper=el('div',undefined,'sw-sheet'), top=el('div',undefined,'sw-sheet-head');
    const text=el('div'), t=el('h2',title,'sw-title');t.tabIndex=-1;
    text.append(t);if(subtitle)text.append(el('p',subtitle,'sw-subtitle'));
    const close=button('Zamknij podgląd','sw-link',()=>{intro(s);focus(s.root.querySelector('[data-week-open]'));});close.dataset.weekClose='';
    top.append(text,close);wrapper.append(top);s.root.replaceChildren(wrapper,s.status);clearStatus(s);return wrapper;
  }
  function selectTasks(s){
    cancel(s);s.last=null;s.lastInput=null;s.baseline=null;
    const box=frame(s,'Które zadania rozplanować?','Zaznacz zadania ze swojego planu. Ich terminy się nie zmienią.');
    box.dataset.weekPick='';
    const list=el('fieldset',undefined,'sw-tasks'),legend=el('legend','Wybór zadań','sr-only');list.append(legend);
    const change=()=>{
      const selection=chosen(s),remaining=selection.filter(x=>!x.done);
      summary.textContent='Wybrane: '+selection.length+' · '+remaining.reduce((n,x)=>n+x.minutes,0)+' min do rozłożenia';
      next.disabled=!selection.length;
      for(const check of list.querySelectorAll('input'))check.disabled=!check.checked&&s.ids.size>=MAX_TASKS;
    };
    for(const item of s.items){
      const label=el('label',undefined,'sw-task'),check=el('input');check.type='checkbox';check.checked=s.ids.has(item.id);check.dataset.weekTask=item.id;
      const name=el('span',item.title,'sw-task-name'),meta=[item.minutes+' min'];
      if(item.done)meta.push('ukończone');if(item.onsite)meta.push('stanowisko');if(item.due)meta.push('do '+deadline(item.due));
      label.append(check,name,el('small',meta.join(' · ')));
      check.onchange=()=>{if(check.checked)s.ids.add(item.id);else s.ids.delete(item.id);change();};
      list.append(label);
    }
    const foot=el('div',undefined,'sw-foot'),summary=el('span',undefined,'sw-count');
    const next=button('Dalej: wybierz dni','primary',()=>{editWeek(s);focus(s.root.querySelector('.sw-title'));});next.dataset.weekContinue='';
    foot.append(summary,next);box.append(list,foot);change();
  }
  function budgetOK(v){return v && integer(v.minutes,0,MAX_MIN) && typeof v.onsite==='boolean';}
  function prepare(s){
    const selected=chosen(s),span=dates(s.start);
    if(!selected.length||selected.length>MAX_TASKS||!span.length||!s.days.size)return null;
    const days=[];
    for(const d of span)if(s.days.has(d)){
      const v=s.days.get(d);if(!budgetOK(v))return null;
      days.push({date:d,minutes:v.minutes,onsite:v.onsite});
    }
    if(!days.length||days.length!==s.days.size)return null;
    return {entries:selected.map(({id,done,due,duty})=>({id,done,due,duty})),days};
  }
  function editWeek(s){
    cancel(s);s.last=null;
    const comparing=!!s.baseline;
    const view=frame(s,comparing?'Wariant B: zmień dostępność':'Ile czasu masz na naukę?',comparing?
      'Te same zadania i ten sam tydzień co w A. Zmień minuty, dni lub dostęp do stanowiska.' :
      'Wybierz dni, minuty i ewentualny dostęp do stanowiska.');
    view.dataset.weekBudget='';
    const base=el('div',undefined,'sw-budget-top'), dateLab=el('label','Pierwszy dzień'), d=el('input');
    d.type='date';d.id='sw-window';d.min='0001-01-01';d.max=MAX_START;d.value=s.start;d.dataset.weekStart='';dateLab.htmlFor=d.id;
    dateLab.append(d);
    const selectedLabel=button('Zmień wybór zadań','sw-link',()=>{selectTasks(s);focus(s.root.querySelector('.sw-title'));});
    if(comparing){
      const cancelB=button('Wróć do wariantu A','sw-link',()=>restoreBaseline(s));cancelB.dataset.weekReturnA='';
      base.append(el('span',weekRange(s.start,dates(s.start)[6]),'sw-count'),cancelB);
    }else base.append(dateLab,selectedLabel);
    view.append(base);
    const timeline=el('div',undefined,'sw-day-chooser');timeline.setAttribute('role','group');timeline.setAttribute('aria-label','Wybierz dzień do opisania');
    const inspector=el('div',undefined,'sw-editor');
    const foot=el('div',undefined,'sw-foot'),copy=el('div'),summary=el('span',undefined,'sw-count'),privacy=el('p',undefined,'sw-privacy');
    privacy.textContent='Do obliczeń wyślesz tylko wybrane zadania (stan i termin), dni, minuty i dostęp do stanowiska. Bez profilu i historii.';
    const send=button('Pokaż propozycję','primary',()=>submit(s));send.dataset.weekSubmit='';copy.append(summary,privacy);foot.append(copy,send);
    view.append(timeline,inspector,foot);
    function totals(){
      const vs=[...s.days.values()], v=vs.reduce((a,x)=>a+(budgetOK(x)?x.minutes:0),0);
      const input=prepare(s),same=sameBudget(s,input);
      if(!s.controller)send.textContent=comparing?'Porównaj z wariantem A':'Pokaż propozycję';
      summary.textContent='Wybrane dni: '+vs.length+' · '+v+' min'+(same?' · jak w A':'');send.disabled=!input||same||!!s.controller;
    }
    function dayButtons(){
      const spans=dates(s.start);timeline.replaceChildren();
      for(const day of spans){
        const date=utc(day),value=s.days.get(day),b=button('','sw-day-btn');
        b.dataset.weekDay=day;b.setAttribute('aria-pressed',String(day===s.day));b.tabIndex=day===s.day?0:-1;
        const count=value?(budgetOK(value)?value.minutes+' min':'Uzupełnij'):'Brak wpisu';
        b.setAttribute('aria-label',dayname(day)+', '+count);
        b.append(el('span',DAYS[date.getUTCDay()]),el('b',String(date.getUTCDate())),el('small',value?(budgetOK(value)?value.minutes+' min':'?'):'—'));
        b.onclick=()=>{cancel(s);clearStatus(s);s.day=day;dayButtons();dayEditor();totals();focus(timeline.querySelector('[aria-pressed=true]'));};
        timeline.append(b);
      }
    }
    function dayEditor(){
      inspector.replaceChildren();if(!dates(s.start).length){inspector.append(el('p','Wybierz prawidłowy dzień początkowy.'));return;}
      const day=s.day,val=s.days.get(day),label=el('label',undefined,'sw-include'),on=el('input');
      on.type='checkbox';on.checked=!!val;on.dataset.weekInclude='';label.append(on,el('span','Uwzględnij ten dzień'));
      const head=el('div',undefined,'sw-editor-head');head.append(el('h3',dayname(day)),label);inspector.append(head);
      on.onchange=()=>{cancel(s);clearStatus(s);if(on.checked)s.days.set(day,{minutes:0,onsite:false});else s.days.delete(day);
        dayButtons();dayEditor();totals();focus(inspector.querySelector('[data-week-include]'));};
      const controls=el('div',undefined,'sw-day-controls'), ml=el('label','Czas (min)'),minutes=el('input');
      ml.htmlFor='sw-minutes';minutes.id='sw-minutes';minutes.dataset.weekMinutes='';minutes.type='number';minutes.min='0';minutes.max=String(MAX_MIN);minutes.step='1';
      minutes.value=val?(val.minutes==null?'':String(val.minutes)):'0';minutes.disabled=!val;ml.append(minutes);
      const presets=el('div',undefined,'sw-presets');presets.setAttribute('role','group');presets.setAttribute('aria-label','Szybkie ustawienie minut');
      const onsite=el('input');onsite.type='checkbox';onsite.id='sw-onsite';onsite.disabled=!val;onsite.checked=val?.onsite??false;onsite.dataset.weekOnsite='';
      const ol=el('label',undefined,'sw-onsite');ol.append(onsite,el('span','Mam dostęp do stanowiska'));
      const err=el('span',undefined,'sw-error');err.id='sw-minutes-note';minutes.setAttribute('aria-describedby',err.id);
      function set(v){
        cancel(s);clearStatus(s);val.minutes=v;dayButtons();totals();
        const valid=budgetOK(val);err.textContent=valid?'':'Podaj pełną liczbę od 0 do 480 minut.';
        minutes.setAttribute('aria-invalid',String(!valid));
        for(const p of presets.querySelectorAll('button'))p.setAttribute('aria-pressed',String(valid&&Number(p.dataset.weekPreset)===v));
      }
      minutes.oninput=()=>set(Number.isFinite(minutes.valueAsNumber)?minutes.valueAsNumber:null);
      for(const n of [15,30,45,60]){
        const p=button(n+' min','sw-preset');p.disabled=!val;p.dataset.weekPreset=String(n);
        p.setAttribute('aria-pressed',String(!!val&&val.minutes===n));p.onclick=()=>{minutes.value=String(n);set(n);};presets.append(p);
      }
      onsite.onchange=()=>{cancel(s);clearStatus(s);val.onsite=onsite.checked;totals();};
      if(val&&!budgetOK(val)){err.textContent='Podaj pełną liczbę od 0 do 480 minut.';minutes.setAttribute('aria-invalid','true');}
      controls.append(ml,presets,ol);inspector.append(controls,err);
    }
    d.onchange=()=>{
      cancel(s);clearStatus(s);const next=dates(d.value),dropped=[...s.days.keys()].filter(x=>!next.includes(x));
      for(const x of dropped)s.days.delete(x);s.start=d.value;s.day=next.includes(s.day)?s.day:(next[0]||'');
      dayButtons();dayEditor();totals();
      if(dropped.length)s.status.textContent='Dni spoza nowego zakresu pominięto. Nie przenosimy dostępności na inne daty.';
    };
    dayArrowKeys(timeline,'[data-week-day]');dayButtons();dayEditor();totals();
  }

  function verified(data,input,items) {
    if(data?.version!==V||!Array.isArray(data.days)||!Array.isArray(data.conflicts)||!Array.isArray(data.completed_ids)||!str(data.note)
       ||data.days.length!==input.days.length||!data.summary)return false;
    const selected=new Map(input.entries.map(e=>[e.id,e])), metadata=new Map(items.map(e=>[e.id,e]));
    const all=new Set(),matched=new Map(),sources=new Map(input.days.map(d=>[d.date,d]));
    const claim=id=>selected.has(id)&&!all.has(id)&&all.add(id);
    const slot=t=>{
      const entry=selected.get(t?.id),model=metadata.get(t?.id);
      return entry&&!entry.done&&model&&t.title===model.title&&t.minutes===model.minutes&&t.onsite===model.onsite&&t.due===model.due;
    };
    if(!data.completed_ids.every(id=>selected.get(id)?.done&&claim(id)))return false;
    let used=0,available=0,count=0;
    for(let i=0;i<data.days.length;i++){
      const d=data.days[i],source=sources.get(d?.date);
      if(!source||d.date!==input.days[i].date||d.minutes!==source.minutes||d.onsite!==source.onsite||!Array.isArray(d.tasks))return false;
      let sum=0;
      for(const task of d.tasks){
        if(!slot(task)||!claim(task.id)||(task.onsite&&!d.onsite)||(task.due&&d.date>task.due))return false;
        sum+=task.minutes;count++;
      }
      if(sum!==d.used_minutes||d.free_minutes!==d.minutes-sum||sum>d.minutes)return false;
      used+=sum;available+=d.minutes;matched.set(d.date,d);
    }
    for(const c of data.conflicts){
      if(!slot(c)||!claim(c.id)||!Object.hasOwn(REASONS,c.reason)||!str(c.detail)||!Array.isArray(c.related_ids))return false;
      if(c.best_day===null){
        if(c.extra_minutes!==null||c.related_ids.length||!['before_window','onsite_unavailable'].includes(c.reason))return false;
      }else{
        const day=matched.get(c.best_day);
        if(!day||c.onsite&&!day.onsite||c.due&&day.date>c.due||!integer(c.extra_minutes,1,MAX_MIN)||c.extra_minutes!==c.minutes-day.free_minutes||
            c.related_ids.length!==day.tasks.length||c.related_ids.some((id,i)=>id!==day.tasks[i].id))return false;
      }
    }
    const m=data.summary;return all.size===selected.size&&m.selected===all.size&&m.scheduled===count&&
      m.completed===data.completed_ids.length&&m.unscheduled===data.conflicts.length&&
      m.available_minutes===available&&m.scheduled_minutes===used&&m.free_minutes===available-used;
  }
  function updateImportLock(s){
    s.root.inert=importSuspended;s.root.setAttribute('aria-busy',String(importSuspended));
    const result=s.root.querySelector('[data-week-result]');
    if(result)result.hidden=importSuspended;
    if(importSuspended && s.controller){
      cancel(s);s.resumeBudget=true;clearStatus(s);
    }else if(!importSuspended && s.resumeBudget){
      s.resumeBudget=false;
      const go=s.root.querySelector('[data-week-submit]'),input=prepare(s);
      if(go){go.disabled=!input||sameBudget(s,input);go.textContent=s.baseline?'Porównaj z wariantem A':'Pokaż propozycję';}
      s.status.textContent='Wybór dni i minut zachowany. Oblicz ponownie, kiedy zechcesz.';
    }
  }
  function suspendForImport(lock){
    if(importSuspended===Boolean(lock))return;
    importSuspended=Boolean(lock);if(active)updateImportLock(active);
  }
  async function submit(s) {
    const input=prepare(s);if(importSuspended||!input||sameBudget(s,input)||s.controller)return;
    cancel(s);const ticket=s.generation,c=new AbortController();s.controller=c;
    const b=s.root.querySelector('[data-week-submit]');b.disabled=true;s.status.textContent='Układam propozycję…';
    const current=()=>!importSuspended&&active===s&&s.generation===ticket&&s.root.isConnected&&!s.root.closest('[hidden]')&&!c.signal.aborted;
    try{
      const response=await fetch('/api/study-week',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(input),
        signal:c.signal,credentials:'omit',cache:'no-store',redirect:'error'});
      if(!response.ok)throw Error('http');const json=await response.json();if(!current())return;
      if(!verified(json,input,s.items))throw Error('format');
      s.last=json;s.lastInput=input;s.controller=null;
      s.resultDay=json.days.find(d=>d.tasks.length)?.date||json.days[0].date;
      showWeek(s);focus(s.root.querySelector('.sw-title'));
    }catch{if(!current())return;s.controller=null;b.disabled=false;b.textContent='Spróbuj ponownie';s.status.textContent='Nie udało się potwierdzić propozycji. Wpisane dni nie zniknęły, a plan się nie zmienił.';}
  }
  function sameBudget(s,input){
    return !!s.baseline&&!!input&&JSON.stringify(input.days)===JSON.stringify(s.baseline.input.days);
  }
  function restoreBaseline(s){
    const base=s.baseline;if(!base)return;cancel(s);s.baseline=null;s.last=base.report;s.lastInput=base.input;
    s.resultDay=base.day;s.days=new Map(base.input.days.map(d=>[d.date,{minutes:d.minutes,onsite:d.onsite}]));
    showWeek(s);focus(s.root.querySelector('.sw-title'));
  }
  function taskLocations(report){
    const map=new Map();
    for(const d of report.days)for(const task of d.tasks)map.set(task.id,{key:'day:'+d.date,label:short(d.date)});
    for(const c of report.conflicts)map.set(c.id,{key:[c.reason,c.best_day,c.extra_minutes].join(':'),label:REASONS[c.reason]+(c.extra_minutes?' · brakuje '+c.extra_minutes+' min':'')});
    for(const id of report.completed_ids)map.set(id,{key:'done',label:'Już ukończone'});
    return map;
  }
  function variantComparison(s){
    const a=s.baseline.report,b=s.last,first=taskLocations(a),second=taskLocations(b);
    const changed=chosen(s).filter(entry=>first.get(entry.id).key!==second.get(entry.id).key);
    const panel=el('section',undefined,'sw-ab');panel.dataset.weekComparison='';panel.setAttribute('aria-label','Porównanie budżetów');
    const chart=el('table',undefined,'sw-ab-summary'),head=el('thead'),hr=el('tr');
    const caption=el('caption','Ten sam wybór zadań, dwa budżety');chart.append(caption);
    for(const label of ['Mój budżet','Zadania w rozkładzie','Podany czas','Zostało']){const th=el('th',label);th.scope='col';hr.append(th);}
    head.append(hr);chart.append(head);const tbody=el('tbody');
    for(const [mark,result] of [['A',a],['B',b]]){const tr=el('tr'),th=el('th','Wariant '+mark),sum=result.summary;th.scope='row';
      tr.append(th,el('td',String(sum.scheduled)),el('td',sum.available_minutes+' min'),el('td',sum.free_minutes+' min'));tbody.append(tr);}
    chart.append(tbody);panel.append(chart);
    if(changed.length){
      const diff=el('details',undefined,'sw-ab-changes');diff.append(el('summary','Co zmieniło się dla zadań? ('+changed.length+')'));
      const dl=el('dl');
      for(const entry of changed){const dt=el('dt',entry.title),dd=el('dd');dt.dataset.weekShift=entry.id;
        dd.append(el('span','A: '+first.get(entry.id).label),el('span','B: '+second.get(entry.id).label));dl.append(dt,dd);}
      diff.append(dl);panel.append(diff);
    }else panel.append(el('p','Żadne zadanie nie zmieniło dnia ani przyczyny pominięcia.','sw-ab-unchanged'));
    return panel;
  }
  function showWeek(s){
    const data=s.last,sum=data.summary,span=dates(s.start),open=sum.selected-sum.completed,byDate=new Map(data.days.map(d=>[d.date,d]));
    const view=frame(s,s.baseline?'Budżety A i B':'Twój tydzień nauki','Propozycja na '+weekRange(span[0],span[6])+'. Nie zapisuje terminów ani nie rezerwuje stanowiska.');
    view.dataset.weekResult='';
    if(s.baseline)view.append(variantComparison(s));
    const overview=el('div',undefined,'sw-overview'),total=el('p',undefined,'sw-result-numbers');
    if(open)total.append(el('span',s.baseline?'Rozkład B: ':'Zadania w rozkładzie: '),el('b',sum.scheduled+' / '+open));
    else total.textContent='Wybrane zadania są już ukończone. Nie zajmują czasu w rozkładzie.';
    const tune=button('Zmień dni i czas','secondary',()=>{editWeek(s);focus(s.root.querySelector('.sw-title'));});tune.dataset.weekChange='';
    overview.append(total,tune);view.append(overview);
    const timeline=el('div',undefined,'sw-week-grid');timeline.setAttribute('role','group');timeline.setAttribute('aria-label','Rozkład minut w tygodniu; wybierz dzień');
    const details=el('div',undefined,'sw-detail');const max=Math.max(1,...data.days.map(d=>d.minutes));
    const guide=el('div',undefined,'sw-key');guide.append(el('span','Zadania','sw-key-used'),el('span','Wolny czas','sw-key-free'),el('span','Bez wpisu','sw-key-absent'));
    const repaint=day=>{
      s.resultDay=day;
      for(const b of timeline.querySelectorAll('button')){const on=b.dataset.weekResultDay===day;b.setAttribute('aria-pressed',String(on));b.tabIndex=on?0:-1;}
      const d=byDate.get(day);details.replaceChildren();details.dataset.weekDetail=day;
      const name=el('h3',day===s.today?'Dzisiaj · '+dayname(day):dayname(day));name.id='sw-detail-title';details.append(name);
      if(!d){details.append(el('p','Na ten dzień nie podano czasu. Nie brał udziału w obliczeniu.'));return;}
      const line=el('p',d.used_minutes+' z '+d.minutes+' min na zadania · '+d.free_minutes+' min wolnych','sw-day-summary');details.append(line);
      if(d.tasks.length){
        const ul=el('ul',undefined,'sw-slots');for(const task of d.tasks){const li=el('li');li.dataset.weekScheduled=task.id;
          const sx=[task.minutes+' min'];if(task.onsite)sx.push('stanowisko');if(task.due)sx.push('do '+deadline(task.due));
          if(typeof s.openTask==='function'){
            const action=button('','sw-task-open',()=>{if(!importSuspended&&active===s&&s.root.isConnected&&s.last===data)s.openTask(task.id,day);});
            action.dataset.weekOpenTask=task.id;action.dataset.weekDate=day;
            const copy=el('span',undefined,'sw-task-label');copy.append(el('b',task.title),el('small',sx.join(' · ')));
            const hint=el('span',undefined,'sw-task-action');hint.append(el('span','Zobacz zadanie'),el('span','→','sw-task-arrow'));
            action.append(copy,hint);action.setAttribute('aria-label','Zobacz zadanie: '+task.title);li.append(action);
          }else li.append(el('b',task.title),el('small',sx.join(' · ')));
          ul.append(li);
        }details.append(ul);
      }else details.append(el('p',d.minutes?'W tej propozycji nie ma tu zadań.':'Ten dzień ma zerowy budżet czasu.'));
    };
    for(const date of span){
      const d=byDate.get(date),dt=utc(date),b=button('','sw-result-day');
      b.dataset.weekResultDay=date;b.dataset.dayKind=!d?'missing':d.minutes===0?'zero':'given';
      const desc=d?(d.minutes?(d.used_minutes+' z '+d.minutes+' minut'+(d.tasks.length?', liczba zadań: '+d.tasks.length:'')):'Zadeklarowano zero minut'):'Nie podano dostępności';b.setAttribute('aria-label',dayname(date)+', '+desc);
      if(d?.tasks.length)b.title=d.tasks.map(t=>t.title+' ('+t.minutes+' min)').join(' · ');
      const stamp=el('span',undefined,'sw-stamp');stamp.append(el('b',date===s.today?'Dziś':DAYS[dt.getUTCDay()]),el('small',short(date)));if(date===s.today)b.dataset.weekToday='';
      const track=el('span',undefined,'sw-track');track.setAttribute('aria-hidden','true');
      if(d&&d.minutes>0){
        const shell=el('i',undefined,'sw-capacity');shell.style.setProperty('--extent',(100*d.minutes/max)+'%');
        const fill=el('i',undefined,'sw-used');fill.style.setProperty('--extent',(100*d.used_minutes/d.minutes)+'%');
        // Each notch separates whole exercises. Its position is based on actual
        // durations, never on nominal hours or a presumed start time.
        let running=0;
        for(const t of d.tasks.slice(0,-1)){running+=t.minutes;const mark=el('span',undefined,'sw-divide');
          mark.style.setProperty('--at',(100*running/d.used_minutes)+'%');fill.append(mark);}
        shell.append(fill);track.append(shell);
      }else track.append(el('i',undefined,d?'sw-zero':'sw-missing'));
      const number=el('span',!d?'Brak wpisu':!d.minutes?'0 min':d.used_minutes+' / '+d.minutes,'sw-used-number');
      b.append(stamp,track,number);b.onclick=()=>repaint(date);b.setAttribute('aria-controls','sw-day-detail');timeline.append(b);
    }
    dayArrowKeys(timeline,'[data-week-result-day]');details.id='sw-day-detail';details.setAttribute('role','region');details.setAttribute('aria-labelledby','sw-detail-title');details.setAttribute('aria-live','polite');details.setAttribute('aria-atomic','true');view.append(timeline,guide,details);repaint(s.resultDay);
    if(data.conflicts.length){
      const outside=el('div',undefined,'sw-outside');outside.dataset.weekConflicts='';outside.append(el('h3','Nie zmieściły się: '+data.conflicts.length));
      for(const c of data.conflicts){
        const det=el('details',undefined,'sw-conflict');det.dataset.weekConflict=c.id;
        const summary=el('summary');summary.append(el('b',c.title),el('span',REASONS[c.reason]));det.append(summary,el('p',c.detail));
        if(c.best_day){const tasks=c.related_ids.map(id=>s.items.find(t=>t.id===id).title);
          det.append(el('p','W tym układzie '+short(c.best_day)+' brakuje '+c.extra_minutes+' min.'+(tasks.length?' Czas zajmują: '+tasks.join(', ')+'.':'')));}
        outside.append(det);
      }view.append(outside);
    }
    if(data.completed_ids.length){
      const completed=el('details',undefined,'sw-completed');completed.append(el('summary','Już ukończone: '+sum.completed+' (bez przydziału czasu)'),
        el('p',data.completed_ids.map(id=>s.items.find(t=>t.id===id).title).join(' · ')));view.append(completed);
    }
    if(open>0&&!s.baseline){
      const alternative=button('Sprawdź inny budżet','sw-alt-open',()=>{s.baseline={report:s.last,input:s.lastInput,day:s.resultDay};editWeek(s);focus(s.root.querySelector('.sw-title'));});
      alternative.dataset.weekAlternative='';
      const ab=el('div',undefined,'sw-alt-invite');ab.append(alternative,el('small','Porównasz dwa układy bez zmiany planu.'));view.append(ab);
    }else if(s.baseline){
      const keep=button('Wróć do jednego widoku: B','sw-link',()=>{s.baseline=null;showWeek(s);focus(s.root.querySelector('.sw-title'));});
      keep.dataset.weekOnlyB='';view.append(keep);
    }
    const note=el('details',undefined,'sw-method');note.append(el('summary','Dlaczego taki rozkład?'),el('p',data.note));view.append(note);
  }
  function planJumps(container){
    const tasks=container.querySelector('.pm-plan-main');
    if(!tasks || container.querySelector('[data-plan-jumps]'))return;
    // In-page jumps do not consent to an action, set a filter, change the
    // URL, or preselect a record. The history is mounted after this hook.
    const group=el('div',undefined,'sw-jumps');group.dataset.planJumps='';
    group.setAttribute('role','group');group.setAttribute('aria-label','Przejdź do części mojego planu');
    const label=el('span','Na tej stronie');label.setAttribute('aria-hidden','true');group.append(label);
    for(const [key,caption,selector] of [
      ['tasks','Ćwiczenia','.pm-plan-main .pm-rail-heading h2'],
      ['week','Tydzień nauki','[data-week-open], [data-study-week] .sw-title'],
      ['history','Historia prób','#history-title']
    ]){
      const jump=button(caption,'sw-jump',()=>{
        const destination=container.querySelector(selector);if(!destination)return;
        if(!destination.matches('button,input,select,[tabindex]'))destination.tabIndex=-1;
        destination.focus({preventScroll:true});destination.scrollIntoView({block:'center',behavior:'instant'});
      });
      jump.dataset.weekJump=key;group.append(jump);
    }
    tasks.before(group);
  }
  function mount(container,{entries,tasks,nameFor,today,openTask}){
    const previous=active&&(active.last||active.baseline)?active.items:null;
    if(active){cancel(active);active.obs?.disconnect();active=null;}
    if(!entries||!tasks||typeof nameFor!=='function'||!dates(today).length)return;
    const items=Object.entries(entries).filter(([id])=>Object.hasOwn(tasks,id)).map(([id,e])=>({id,
      title:nameFor(id),done:e.done===true,duty:e.duty===true,due:e.due||null,minutes:tasks[id].minutes,onsite:tasks[id].onsite===true}));
    if(!items.length)return; // The empty plan already has its own add-task CTA.
    const root=el('section',undefined,'ad-study-week');root.setAttribute('aria-label','Tydzień nauki');root.dataset.studyWeek='';
    const status=el('p',undefined,'sw-status');status.setAttribute('role','status');
    const s={root,status,items,today,openTask,start:today,day:today,ids:new Set(),days:new Map(),last:null,controller:null,generation:0};
    active=s;container.append(root);intro(s);updateImportLock(s);planJumps(container);
    if(previous&&JSON.stringify(previous)!==JSON.stringify(items)){
      status.textContent='Plan się zmienił. Oblicz nowy rozkład, gdy będziesz gotowy.';
    }
    const obs=new MutationObserver(()=>{if(!container.contains(root)||container.hidden){cancel(s);obs.disconnect();if(active===s)active=null;}});
    obs.observe(container,{attributes:true,attributeFilter:['hidden'],childList:true});s.obs=obs;
  }
  window.AivadirStudyWeek=Object.freeze({mount,suspendForImport});
})();
