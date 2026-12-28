'use strict';

/* Read-only study journal viewer. Entry IDs, dates, labels and noncurrent skill
 * IDs never leave the browser. The only write-shaped request is a stateless
 * computation after someone explicitly confirms the two selected records. */
(() => {
  const SKILLS = ['diagnosis', 'precision', 'planning', 'handover', 'systems'];
  const PRACTICE = ['diagnosis-delay', 'precision-pieces', 'planning-slots', 'handover-check', 'systems-flow'];
  const STALE = new Set(['version_mismatch', 'unsupported_version', 'scope_mismatch']);
  const date = new Intl.DateTimeFormat('pl-PL', {day:'2-digit', month:'short', year:'numeric',
    hour:'2-digit', minute:'2-digit', timeZone:'UTC'});
  const fmt = entry => date.format(new Date(entry.saved_at)) + ' UTC';
  const signed = n => n > 0 ? '+' + n : String(n).replace('-', '−');
  const text = s => typeof s === 'string' && s.length > 0 && s.length <= 2048;
  const count = v => Number.isInteger(v) && 0 <= v && v <= 1000;
  let active = null;
  let importSuspended = false;

  function element(tag, value, cls) {
    const n = document.createElement(tag);
    if (value !== undefined) n.textContent = value;
    if (cls) n.className = cls;
    return n;
  }
  function button(label, cls) {
    const b = element('button', label, cls); b.type = 'button'; return b;
  }
  function moveFocus(n) {
    n.focus({preventScroll:true});
    const r = n.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) n.scrollIntoView({block:'nearest'});
  }
  function usableSnapshot(entry) {
    return {
      bank_version: entry.bank_version, method_version: entry.method_version,
      skills: entry.skills.filter(s => SKILLS.includes(s.id)).map(({id, attempted, correct, total}) =>
        ({id, attempted, correct, total})),
    };
  }
  function matchCounts(actual, source) {
    if (!source) return actual === null;
    return actual && ['attempted','correct','total'].every(k => count(actual[k]) && actual[k] === source[k])
      && actual.correct <= actual.attempted && actual.attempted <= actual.total && actual.total > 0;
  }
  function expectedStatus(a,b,x,y,bank,expected) {
    if (a.bank_version !== b.bank_version || a.method_version !== b.method_version) return 'version_mismatch';
    if (b.bank_version !== bank.bank_version || b.method_version !== bank.method_version) return 'unsupported_version';
    if (!x || !y || x.total !== expected || y.total !== expected) return 'scope_mismatch';
    return x.attempted === expected && y.attempted === expected ? 'comparable' : 'partial';
  }
  // Reject stale or internally inconsistent summaries rather than drawing a
  // plausible chart for different data. Python owns what to practise next.
  function validReport(data, input, bank) {
    if (!bank?.samples || !bank?.capabilities || data?.version !== 'progress.v1'
        || data.bank_version !== bank.bank_version || data.method_version !== bank.method_version
        || !text(data.note) || !Array.isArray(data.rows) || data.rows.length !== SKILLS.length) return false;
    const a = input.previous, b = input.current;
    // Python may additionally refuse an otherwise matching revision when its
    // runtime seal is invalid. The questionnaire does not disclose that state.
    // Accept ONLY the global fail-closed form, never a partial downgrade or
    // evidence-based recommendation from an unsupported revision.
    const matchingCurrent=[a,b].every(v=>v.bank_version===bank.bank_version&&v.method_version===bank.method_version);
    const unsealed=matchingCurrent&&data.rows.every(row=>row?.comparison==='unsupported_version');
    return data.rows.every((row, i) => {
      const id = SKILLS[i], x = a.skills.find(s => s.id === id), y = b.skills.find(s => s.id === id);
      if (row?.id !== id || !text(row.label) || row.label !== bank.capabilities[id]?.label ||
          !matchCounts(row.previous,x) || !matchCounts(row.current,y)) return false;
      const expected = Object.values(bank.samples).filter(s => s.skill === id).length;
      const mode = unsealed ? 'unsupported_version' : expectedStatus(a,b,x,y,bank,expected);
      if (row.comparison !== mode ||
          row.delta_correct !== (mode === 'comparable' ? y.correct - x.correct : null) ||
          row.delta_attempted !== (!STALE.has(mode) ? y.attempted - x.attempted : null)) return false;
      const step = row.next_step;
      return step && text(step.action) && text(step.success) &&
        ((step.kind === 'sample' && step.id === id) || (!unsealed && step.kind === 'practice' && step.id === PRACTICE[i]));
    });
  }

  const SVG_NS = 'http://www.w3.org/2000/svg';
  function svgEl(tag, props) {
    const el = document.createElementNS(SVG_NS, tag);
    for (const [k,v] of Object.entries(props)) el.setAttribute(k, String(v));
    return el;
  }
  function editionMark() {
    // Registration marks from a set of two offset paper records. No invented measurements.
    const svg = svgEl('svg', {viewBox:'0 0 42 36', 'aria-hidden':'true', focusable:'false', class:'pg-edition'});
    svg.append(svgEl('path',{d:'M11 3h26v23H11z',fill:'#e5e9e1',stroke:'#60767a','stroke-width':1.4}),
      svgEl('path',{d:'M4 10h26v23H4z',fill:'#fbf7ee',stroke:'#354d57','stroke-width':1.6}),
      svgEl('path',{d:'M10 17h14m-14 5h9m-9 5h11',fill:'none',stroke:'#9d553b','stroke-width':1.7}));
    return svg;
  }
  const statusLabels = {
    version_mismatch:['Różne wersje zapisów','Bank prób lub metoda uległy zmianie. Wyników nie odejmujemy.'],
    unsupported_version:['Wcześniejszy zestaw','Ta wersja banku lub metody nie jest już obsługiwana. Odczyty można zobaczyć osobno.'],
    scope_mismatch:['Inny zakres prób','Brakuje obszaru albo liczba jego prób różni się od obecnego zestawu. Nie wyliczamy różnicy.'],
  };
  function rawCounts(c) {
    return !c ? 'Brak obszaru w zapisie' :
      c.attempted === 0 ? 'Nie wykonano żadnej z ' + c.total + ' prób' :
      'Wykonane: ' + c.attempted + ' z ' + c.total + ' · trafne: ' + c.correct;
  }

  /* Two rows, one linear scale, always anchored at zero. The chart measures
   * correct answers only for complete comparable sets; otherwise it measures
   * coverage, or explicitly declines to put the records on one scale. */
  function pairedChart(row) {
    const complete = row.comparison === 'comparable';
    const a = row.previous[complete ? 'correct' : 'attempted'];
    const b = row.current[complete ? 'correct' : 'attempted'];
    const max = row.current.total, figure = element('figure',undefined,'pg-plot');
    const caption = element('figcaption',complete ? 'Trafne odpowiedzi' : 'Wykonane próby');
    const delta = complete ? row.delta_correct : row.delta_attempted;
    const tag = element('span',delta === 0 ? 'Bez zmiany' : 'Różnica: '+signed(delta),'pg-delta');
    caption.append(tag);
    // Native-size labels stay readable on a 320px phone. Relative positions
    // stretch across the real plot width without stretching any glyph.
    const chart=element('div',undefined,'pg-axis');
    chart.setAttribute('aria-hidden','true');
    const rules=element('div',undefined,'pg-guides'), scale=element('div',undefined,'pg-scale');
    const ticks=max<=8?Array.from({length:max+1},(_,i)=>i):[0,Math.floor(max/2),max];
    const pos = n=>(100*n/max)+'%';
    for (const n of ticks) {
      const guide=element('i'), tick=element('span',String(n),'pg-tick');
      guide.style.left=pos(n);tick.style.left=pos(n);rules.append(guide);scale.append(tick);
    }
    function series(n,letter) {
      const row=element('div',undefined,'pg-series');
      row.style.setProperty('--reading',pos(n));row.dataset.record=letter;
      const val=element('b',String(n),'pg-value');if(n===max)val.classList.add('at-end');
      row.append(element('b',letter,'pg-axis-label'),element('i',undefined,'pg-backline'),
        element('i',undefined,'pg-stem'),element('i',undefined,'pg-point'),val);
      return row;
    }
    chart.append(rules,series(a,'A'),series(b,'B'),scale);
    const sr=element('span',`${caption.firstChild.textContent}. A: ${a} z ${max}. B: ${b} z ${max}.`,'sr-only');
    figure.append(caption,chart,sr);
    return figure;
  }

  function detailPane(state, row) {
    const panel=element('div', undefined,'pg-reading'); panel.id='pg-reading';
    panel.dataset.progressDetail=row.id;panel.setAttribute('role','region');panel.setAttribute('aria-labelledby','pg-reading-title');
    const name=element('h4',row.label,'pg-area-title');name.id='pg-reading-title';name.tabIndex=-1;
    panel.append(name);
    if (STALE.has(row.comparison)) {
      const currentPair=row.comparison==='unsupported_version'&&[state.before,state.after].every(v=>
        v.bank_version===state.report.bank_version&&v.method_version===state.report.method_version);
      const [headline,caption]=currentPair?['Niepotwierdzona zgodność wersji','Serwer nie potwierdził zgodności zestawu. Odczyty można zobaczyć osobno, bez wyliczania różnicy.']:
        statusLabels[row.comparison];
      const separate=element('div',undefined,'pg-unpaired');
      separate.append(element('strong',headline),element('p',caption));
      panel.append(separate);
    } else if(row.comparison==='partial' && !row.current.attempted && !row.previous.attempted) {
      // The records exist, but no answers in this area exist. A zero-score
      // graphic here would falsely look like a performance observation.
      const empty=element('div',undefined,'pg-unpaired pg-no-attempts');empty.dataset.progressUnanswered='';
      empty.append(element('strong','Brak odpowiedzi w obu zapisach'),
        element('p','Nie porównujemy trafności. To nie jest wynik 0 punktów.'));
      panel.append(empty);
    } else {
      panel.append(pairedChart(row));
      const explanation = row.comparison==='comparable'
        ? 'Oba zapisy obejmują cały zestaw tego obszaru.'
        : 'Porównujemy liczbę wykonanych prób, nie trafność. Nie wiadomo, czy były to te same próby.';
      panel.append(element('p',explanation,'pg-limit'));
    }
    const step=row.next_step, next=element('div',undefined,'pg-next');
    const verb=element('button',step.kind==='sample'?'Otwórz próby obszaru':'Otwórz ćwiczenie','pg-next-action');
    verb.type='button';verb.dataset.progressNext=step.id;
    verb.onclick=()=>{
      if (step.kind==='sample' && typeof openAssessmentSkill==='function' && openAssessmentSkill(row.id)) return;
      if (step.kind==='practice' && typeof openPracticeById==='function') {openPracticeById(step.id);return;}
      state.status.textContent='Nie można otworzyć tego ćwiczenia. Twoje zapisy pozostają bez zmian.';
    };
    next.append(element('span','Następny krok','pg-mini'),element('p',step.action),verb);
    panel.append(next);
    const notes=element('details',undefined,'pg-notes');
    notes.append(element('summary','Dane i sposób odczytu'));
    const dl=element('dl');
    const tied=state.before.saved_at===state.after.saved_at;
    for (const [label,c] of [[tied?'A · Pierwszy zapis':'A · Wcześniejszy zapis',row.previous],
        [tied?'B · Drugi zapis':'B · Późniejszy zapis',row.current]]) {
      dl.append(element('dt',label),element('dd',rawCounts(c)));
    }
    notes.append(dl);if(tied)notes.append(element('p','Czas zapisu jest identyczny. A i B oznaczają tylko kolejność zestawienia.'));
    notes.append(element('p',state.report.note),element('p','Po czym poznać wykonanie kolejnego kroku: '+step.success));panel.append(notes);
    return panel;
  }

  function option(value,label) { const opt=element('option',label);opt.value=value;return opt; }
  function renderResults(state, choice) {
    const {report,root}=state;
    // Keep the catalogue order, never rank the learner. Prefer the earliest
    // listed area they actually tried in either of these two records.
    const pair=state.a+':'+state.b;
    if(choice)state.displayChoice={pair,id:choice};
    const chosen=(state.displayChoice?.pair===pair && state.displayChoice.id) ||
      report.rows.find(r=>r.previous?.attempted>0 || r.current?.attempted>0)?.id || SKILLS[0];
    const row=report.rows.find(r=>r.id===chosen);
    const sheet=element('div',undefined,'pg-result');sheet.dataset.progressResult='';
    const head=element('div',undefined,'pg-result-head');
    const titles=element('div'), label=element('h3','Porównanie prób','pg-title');
    label.tabIndex=-1;label.dataset.progressTitle='';
    titles.append(label);
    const dates=element('div',undefined,'pg-dates');
    for (const [mark,entry,index] of [['A',state.before,state.a],['B',state.after,state.b]]) {
      const span=element('span');span.append(element('b',mark),document.createTextNode('Zapis '+(index+1)+' · '+fmt(entry)));dates.append(span);
    }
    const back=button('Zmień zapisy','pg-change'); back.dataset.progressChange='';
    back.onclick=()=>{state.report=null;renderPick(state);moveFocus(root.querySelector('[data-progress-before]'));};
    titles.append(dates);head.append(titles,back);sheet.append(head);
    const body=element('div',undefined,'pg-result-body');
    const list=element('div',undefined,'pg-areas'), listLabel=element('h4','Obszary','pg-list-title');
    list.setAttribute('role','group');list.setAttribute('aria-label','Wybierz obszar porównania');
    const columns=element('div',undefined,'pg-col-head');columns.append(listLabel,element('span','Wykonane w B'));list.append(columns);
    const selector=element('div',undefined,'pg-mobile-area');
    const mobileLabel=element('label','Obszar porównania');mobileLabel.htmlFor='pg-area';
    const sel=element('select');sel.id='pg-area';sel.setAttribute('aria-controls','pg-reading');sel.dataset.progressMobile='';
    const selectRow=(id,small)=>{
      renderResults(state,id);
      const n=small?root.querySelector('[data-progress-mobile]'):root.querySelector('[data-progress-skill="'+id+'"]');
      if(n)n.focus({preventScroll:true});
    };
    for (const r of report.rows) {
      const btn=button('','pg-row');btn.dataset.progressSkill=r.id;
      btn.setAttribute('aria-pressed',String(r.id===chosen));btn.setAttribute('aria-controls','pg-reading');btn.tabIndex=r.id===chosen?0:-1;
      const coverage=r.current?r.current.attempted+' / '+r.current.total:'Brak';
      btn.append(element('span',r.label),element('small',coverage));
      btn.onclick=()=>selectRow(r.id,false);list.append(btn);
      sel.append(option(r.id,r.label));
    }
    // One Tab stop for the chooser; arrows, Home and End inspect areas
    // without re-submitting the selected snapshots.
    list.onkeydown=e=>{
      if(!e.target.matches('[data-progress-skill]')||e.altKey||e.ctrlKey||e.metaKey)return;
      const i=SKILLS.indexOf(chosen),last=SKILLS.length-1,idx={ArrowDown:(i+1)%SKILLS.length,ArrowUp:(i+last)%SKILLS.length,Home:0,End:last}[e.key];
      if(idx===undefined)return;e.preventDefault();selectRow(SKILLS[idx],false);
    };
    sel.value=chosen;sel.onchange=()=>selectRow(sel.value,true);
    selector.append(mobileLabel,sel);body.append(list,selector,detailPane(state,row));
    sheet.append(body);root.replaceChildren(sheet,state.status);state.status.textContent='';
  }

  function abort(state) {state.generation++;state.controller?.abort();state.controller=null;}
  function updateImportLock(state) {
    state.root.inert=importSuspended;
    state.root.setAttribute('aria-busy',String(importSuspended));
    const result=state.root.querySelector('[data-progress-result]');
    if(result)result.hidden=importSuspended; // restore an existing view on a failed/cancelled import.
    if(importSuspended && state.controller) {
      abort(state);state.resumePick=true;state.status.textContent='';
    } else if(!importSuspended && state.resumePick) {
      state.resumePick=false;
      const submit=state.root.querySelector('[data-progress-submit]');
      if(submit){submit.disabled=state.a==null||state.b==null||!(state.a<state.b);submit.textContent='Pokaż porównanie';}
      state.status.textContent='Wybór zachowany. Aby porównać, wybierz „Pokaż porównanie”.';
    }
  }
  function suspendForImport(lock) {
    if(importSuspended===Boolean(lock))return;
    importSuspended=Boolean(lock);if(active)updateImportLock(active);
  }
  async function submit(state) {
    if (importSuspended || state.a==null || state.b==null || !(state.a<state.b) || state.controller) return;
    state.before=state.entries[state.a];state.after=state.entries[state.b];
    // An explicit choice and confirmation generated this minimal, ephemeral computation.
    abort(state);const generation=state.generation, ctrl=new AbortController();state.controller=ctrl;
    const button=state.root.querySelector('[data-progress-submit]');button.disabled=true;
    state.status.textContent='Porównuję wybrane zapisy…';
    const isCurrent=()=>!importSuspended && active===state && generation===state.generation
      && state.root.isConnected && !state.root.closest('[hidden]') && !ctrl.signal.aborted;
    try {
      let bank=typeof questionBank!=='undefined'&&questionBank;
      if (!bank) {
        const res=await fetch('/api/assessment',{signal:ctrl.signal,credentials:'omit',cache:'no-store',redirect:'error'});
        if(!res.ok)throw Error('bank');bank=await res.json();
      }
      if(!isCurrent()) return;
      const input={previous:usableSnapshot(state.before), current:usableSnapshot(state.after)};
      // Historic revision tokens originate in editable local files and might
      // contain identifiers. Preserve equality/difference, not arbitrary text.
      for (const key of ['bank_version','method_version']) {
        const earlier=input.previous[key];
        for (const record of [input.previous,input.current]) {
          if(record[key]!==bank[key]) record[key]=record[key]===earlier?'unrecognized-a':'unrecognized-b';
        }
      }
      const res=await fetch('/api/learning-progress',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(input),signal:ctrl.signal,credentials:'omit',cache:'no-store',redirect:'error'});
      if (!res.ok) throw Error('status');const data=await res.json();if(!isCurrent())return;
      if (!validReport(data,input,bank)) throw Error('format');
      state.report=data;state.controller=null;renderResults(state);moveFocus(state.root.querySelector('[data-progress-title]'));
    } catch {
      if(!isCurrent())return;
      state.status.textContent='Nie udało się potwierdzić danych porównania. Zapisy pozostają bez zmian.';
      button.disabled=false; button.textContent='Spróbuj ponownie';state.controller=null;
    }
  }

  function renderPick(state) {
    const form=element('form',undefined,'pg-picker');form.dataset.progressPicker='';
    const top=element('div',undefined,'pg-pick-title'), title=element('h3','Wybierz dwa zapisy','pg-title');
    const close=button('Zamknij','pg-change');close.onclick=()=>{abort(state);state.a=null;state.b=null;renderIntro(state);moveFocus(state.root.querySelector('[data-progress-open]'));};
    top.append(title,close);form.append(top);
    const controls=element('div',undefined,'pg-inputs');
    function makeSelect(mark,text,attr) {
      const label=element('label');label.htmlFor='pg-'+attr;
      const txt=element('span'),badge=element('b',mark,'pg-letter');badge.setAttribute('aria-hidden','true');
      txt.append(badge,document.createTextNode(text));
      const select=element('select');select.id='pg-'+attr;select.required=true;select.dataset[attr]='';
      label.append(txt,select);controls.append(label);return select;
    }
    const sameTime=state.entries.some((e,i,a)=>i>0 && a[i-1].saved_at===e.saved_at);
    // If any timestamps are tied, don't assign chronological meaning to
    // either side. The two ordinals still identify records unambiguously.
    const earlier=makeSelect('A',sameTime?'Pierwszy zapis':'Wcześniejszy zapis','progressBefore');
    const later=makeSelect('B',sameTime?'Drugi zapis':'Późniejszy zapis','progressAfter');
    const label=(e,i)=>'Zapis '+(i+1)+' · '+fmt(e);
    earlier.append(option('',sameTime?'Wybierz pierwszy':'Wybierz wcześniejszy'));
    state.entries.slice(0,-1).forEach((entry,i)=>earlier.append(option(String(i),label(entry,i))));
    if(state.a!=null)earlier.value=String(state.a);
    const send=element('button','Pokaż porównanie','primary pg-submit');send.type='submit';send.dataset.progressSubmit='';
    const privacy=element('p','Wyślesz do Aivadir tylko liczniki i wersje tych zapisów. Bez dat, nazw i pojedynczych odpowiedzi.','pg-privacy');
    function syncLater() {
      later.replaceChildren(option('',sameTime?'Wybierz drugi':'Wybierz późniejszy'));
      state.entries.forEach((entry,i)=>{if(state.a!=null&&i>state.a)later.append(option(String(i),label(entry,i)));});
      later.disabled=state.a==null;
      if(state.b!=null && state.a!=null && state.b>state.a) later.value=String(state.b);else state.b=null;
      send.disabled=state.a==null||state.b==null;
    }
    function changed(){abort(state);state.status.textContent=''; send.textContent='Pokaż porównanie';}
    earlier.onchange=()=>{changed();state.a=earlier.value===''?null:Number(earlier.value);syncLater();};
    later.onchange=()=>{changed();state.b=later.value===''?null:Number(later.value);send.disabled=state.a==null||state.b==null;};
    syncLater();form.onsubmit=e=>{e.preventDefault();submit(state);};
    const foot=element('div',undefined,'pg-confirm');foot.append(privacy,send);
    form.append(controls,foot);state.root.replaceChildren(form,state.status);state.status.textContent='';
  }

  function renderIntro(state) {
    const intro=element('div',undefined,'pg-intro');
    const copy=element('div');copy.append(element('strong','Porównanie prób'));
    if(state.entries.length<2) {
      copy.append(element('span','Po zapisaniu drugiego wyniku możesz zestawić oba obok siebie.'));
      intro.append(editionMark(),copy);
    } else {
      copy.append(element('span','Zestaw wyniki dwóch wybranych zapisów.'));
      const open=button('Porównaj zapisy','secondary');open.dataset.progressOpen='';
      open.onclick=()=>{renderPick(state);moveFocus(state.root.querySelector('[data-progress-before]'));};
      intro.append(editionMark(),copy,open);
    }
    state.root.replaceChildren(intro,state.status);state.status.textContent='';
  }

  function mount(section,{entries}) {
    if(active) {abort(active);active.observer?.disconnect();active=null;}
    if(!Array.isArray(entries)||!entries.length)return; // History already has an empty state and CTA.
    const root=element('div',undefined,'ad-progress');root.dataset.progress='';
    const status=element('p',undefined,'pg-status');status.setAttribute('role','status');
    const state={entries:entries.slice().sort((a,b)=>a.saved_at.localeCompare(b.saved_at)),a:null,b:null,
      before:null,after:null,root,status,controller:null,generation:0,report:null};
    active=state;renderIntro(state);updateImportLock(state);
    const after=section.querySelector('.pm-history-note');if(after)after.after(root);else section.append(root);
    const plan=document.getElementById('myplan');
    if(plan) {
      const obs=new MutationObserver(()=>{
        if(!plan.contains(root)||plan.hidden) {abort(state);state.report=null;obs.disconnect();if(active===state)active=null;}
      });
      obs.observe(plan,{attributes:true,attributeFilter:['hidden'],childList:true});
      state.observer=obs;
    }
  }
  window.AivadirProgress=Object.freeze({mount,suspendForImport});
})();
