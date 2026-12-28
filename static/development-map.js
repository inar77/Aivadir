'use strict';

// Draw a route from observed practice to available tasks, never a personality
// score or a new recommendation. The server alone determines eligibility.
function renderDevelopmentMap(report) {
 const escape = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
 const categories = {strength:'Komplet trafnych prób', develop:'Do rozwoju', explore:'Do poznania'};
 const groups = new Map(), taskIds = new Set();
 const isCount = n => Number.isSafeInteger(n) && n >= 0;
 if (!Array.isArray(report?.suggestions) || !report.suggestions.length) return '';
 for (const item of report.suggestions) {
  if (!item || typeof item.id !== 'string' || taskIds.has(item.id)
   || typeof item.skill_id !== 'string' || typeof item.direction !== 'string'
   || typeof item.skill_label !== 'string' || typeof item.title !== 'string'
   || !Object.hasOwn(categories,item.category)
   || ![item.correct,item.attempted,item.total,item.minutes].every(isCount)
   || !item.total || item.correct > item.attempted || item.attempted > item.total) return '';
  taskIds.add(item.id);
  const group = groups.get(item.skill_id);
  if (group) {
   // A group represents one evidence basis, not the sum of duplicate results
   // appearing in several eligible suggestions.
   if (['correct','attempted','total','direction','skill_label','category'].some(k => item[k] !== group.basis[k])) return '';
   group.tasks.push(item);
  } else groups.set(item.skill_id,{basis:item,tasks:[item]});
 }
 const summaryLabel = (good, incorrect, skipped) =>
  `Poprawne: ${good}; do powtórki: ${incorrect}; bez odpowiedzi: ${skipped}`;
 const segments = (good, incorrect, skipped) =>
  [['correct',good],['incorrect',incorrect],['unattempted',skipped]]
   .filter(([,n])=>n>0).map(([kind,n])=>
    `<span aria-hidden="true" class="dm-fragment dm-fragment--${kind}" style="flex-grow:${n}"></span>`).join('');
 const renderGroup = ([skill, {basis, tasks}]) => {
  const active = tasks.some(task=>task.id===report.focus_id);
  const incorrect = basis.attempted-basis.correct, skipped = basis.total-basis.attempted;
  return `<li class="dm-route${active?' dm-route--active':''}" data-map-skill="${escape(skill)}" data-map-category="${escape(basis.category)}">
  <div class="dm-evidence" data-correct="${basis.correct}" data-incorrect="${incorrect}" data-unattempted="${skipped}">
   <div class="dm-evidence-copy">
    <span class="dm-skill">${escape(basis.skill_label)}</span>
    <div class="dm-figures">
     <span class="dm-chart" role="img" aria-label="${summaryLabel(basis.correct,incorrect,skipped)}">
      ${segments(basis.correct,incorrect,skipped)}
     </span>
     <span class="dm-counts" aria-hidden="true">
      <span class="dm-counter-good">✓${basis.correct}</span>
      <span class="dm-counter-repeat">×${incorrect}</span>
      <span class="dm-counter-open">○${skipped}</span>
     </span>
    </div>
   </div>
  </div>
  <div class="dm-direction"><span class="dm-terminal" aria-hidden="true"></span>
   <span class="dm-direction-copy"><strong>${escape(basis.direction)}</strong><small>${categories[basis.category]}</small></span>
  </div>
  <ul class="dm-nodes">
  ${tasks.map(task => {
   const chosen = task.id===report.focus_id;
   return `<li class="dm-branch${chosen?' dm-branch--active':''}">
    <button class="dm-node" type="button" data-map-task-id="${escape(task.id)}" data-development-focus="${escape(task.id)}" ${chosen?'':`data-direction-id="${escape(task.id)}" data-category="${escape(task.category)}"`}
     aria-pressed="${chosen}">
     <span class="dm-node-title">${escape(task.title)}</span>
     <span class="dm-node-minute">${task.minutes} min</span><span class="dm-node-arrow" aria-hidden="true">${chosen?'▸':'›'}</span>
    </button>${chosen?'':`<button class="dm-add" type="button" data-development-add="${escape(task.id)}" aria-label="${Object.hasOwn(plan,task.id)?'Zobacz w planie: ':'Dodaj do planu: '}${escape(task.title)}" title="${Object.hasOwn(plan,task.id)?'Zobacz w planie':'Dodaj do planu'}">${Object.hasOwn(plan,task.id)?'›':'+'}</button>`}
   </li>`;
  }).join('')}
  </ul>
  </li>`;
 };
 return `<section class="development-map" aria-labelledby="development-map-title">
 <div class="dm-head">
  <div class="dm-title"><h2 id="development-map-title">Kierunki i zadania</h2><span>${report.suggestions.length} ${({one:'zadanie',few:'zadania',many:'zadań',other:'zadań'})[new Intl.PluralRules('pl').select(report.suggestions.length)]}</span></div>
  <ul class="dm-legend" aria-label="Znaczenie wyników prób">
   <li><i class="dm-fragment dm-fragment--correct" aria-hidden="true"></i><span><span aria-hidden="true">✓ </span>Poprawne</span></li>
   <li><i class="dm-fragment dm-fragment--incorrect" aria-hidden="true"></i><span><span aria-hidden="true">× </span>Do powtórki</span></li>
   <li><i class="dm-fragment dm-fragment--unattempted" aria-hidden="true"></i><span><span aria-hidden="true">○ </span>Bez odpowiedzi</span></li>
  </ul>
 </div>
 <button type="button" class="dev-mobile-jump" data-dev-jump-focus>Wróć do wybranego zadania <span aria-hidden="true">↑</span></button>
 <ul class="dm-routes">${Array.from(groups.entries(),renderGroup).join('')}</ul>
 </section>`;
}
