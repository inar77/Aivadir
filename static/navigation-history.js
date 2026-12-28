'use strict';
// History tracks sections, never a question, task, profile, answer or report.
(() => {
 const routes=Object.freeze({
  assessment:['#pracownia','assessment-tab'], development:['#kierunek','development-tab'],
  career:['#zawody','career-tab'], practice:['#laboratorium','lab'],
  map:['#mapa','map'], plan:['#plan','plan'], custom:['#wlasne','custom-tab']
 });
 const readRoute=()=>Object.keys(routes).find(key=>routes[key][0]===location.hash);
 const readPosition=()=>Number.isSafeInteger(history.state?.aivadirSectionPosition)&&
  history.state.aivadirSectionPosition>=0?history.state.aivadirSectionPosition:null;
 let active=null,position=0,beforeLeave;
 function write(view,replace=false){
  try{history[replace?'replaceState':'pushState']({aivadirSectionPosition:position},'',routes[view][0]);}
  catch{/* A restricted history API must not break ordinary workspace navigation. */}
 }
 function open(view,focus=false){
  document.getElementById(routes[view][1]).click();
  if(focus){
   document.getElementById(routes[view][1]).focus({preventScroll:true});
   window.scrollTo(0,0);
  }
 }
 function restore(){
  const target=readRoute()||active, entry=readPosition();
  // Cancelled traversal restores an existing managed entry, not a new one.
  if(target===active){position=entry??position+1;if(location.hash!==routes[target][0]||entry===null)write(target,true);return;}
  if(!beforeLeave()){
   if(entry!==null&&entry!==position)history.go(position-entry);
   else write(active,true); // Non-app fragment, entered manually: no known relative position.
   return;
  }
  active=target;position=entry??position+1;
  if(entry===null||location.hash!==routes[target][0])write(target,true);
  open(target,true);
 }
 function start(guard){
  if(active!==null)return;
  beforeLeave=guard;active=readRoute()||'assessment';position=readPosition()??0;
  write(active,true);
  if('scrollRestoration' in history)history.scrollRestoration='manual';
  window.addEventListener('popstate',restore);
  // Preserve native skip-link fallback without putting #work in app history.
  document.querySelector('.skip-main').addEventListener('click',event=>{
   if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
   event.preventDefault();
   const main=document.getElementById('work');main.focus();main.scrollIntoView({block:'start'});
  });
  open(active);
 }
 function track(view){
  if(active===null||active===view||!Object.hasOwn(routes,view))return;
  active=view;position++;write(view);
 }
 window.AivadirSectionHistory=Object.freeze({start,track});
})();
