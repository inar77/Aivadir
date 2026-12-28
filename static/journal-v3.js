/* Private plan file (v1–v3). Never infer a revision from a date, an ID or a past result.
 * Portable snapshots/old choices stay in memory and in the owner's downloaded file.
 * This module performs no network request and never reads storage. */
'use strict';
(() => {
 const VERSION=3, ENCODING='choice-index.v1', MAX_OLD=4, MAX_KEYS=128;
 const revision=/^[a-zA-Z0-9._-]{1,40}$/, question=/^[a-z0-9][a-z0-9_-]{0,39}$/;
 const uuid=/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
 const own=(obj,key)=>Object.hasOwn(obj,key), object=v=>v!==null&&typeof v==='object'&&!Array.isArray(v);
 const match=(v,p)=>typeof v==='string'&&p.exec(v)?.[0]===v;
 const bounded=(v,max)=>Number.isInteger(v)&&v>=0&&v<=max;
 const required=(v,m='Niepoprawny format pliku planu.')=>{if(!v)throw new Error(m)};
 // Native JSON.parse validates the grammar. In valid JSON only a property name
 // is a string followed by optional JSON whitespace and a colon. Track each
 // open object's decoded names; arrays need no frame. No recursive traversal.
 function parseFileText(text){
  const limit=512*1024;
  required(typeof text==='string'&&text.length<=limit&&new TextEncoder().encode(text).byteLength<=limit);
  const data=JSON.parse(text),objects=[];
  for(let i=0;i<text.length;){
   const c=text[i++];
   if(c==='{'){objects.push(null);continue;}
   if(c==='}'){objects.pop();continue;}
   if(c!=='"')continue;
   const start=i-1;
   while(i<text.length){const part=text[i++];if(part==='\\')i++;else if(part==='"')break;}
   const end=i;
   while(i<text.length&&' \t\r\n'.includes(text[i]))i++;
   if(text[i]!==':')continue;
   const key=JSON.parse(text.slice(start,end));
   const seen=(objects[objects.length-1]??=new Set());
   if(seen.has(key))throw new Error('DUPLICATE_JOURNAL_KEY');
   seen.add(key);
  }
  return data;
 }
 const fields=(v,req,opt=[])=>object(v)&&req.every(k=>own(v,k))&&Object.keys(v).every(k=>req.includes(k)||opt.includes(k));
 const lookup=(index,k)=>typeof k==='string'&&own(index,k);
 const blankAnswers=()=>({behavior:{},samples:{}});
 const blankHistory=()=>({version:1,attempts:[],active_attempt_id:null});
 const hasAnswers=a=>Object.keys(a.behavior).length>0||Object.keys(a.samples).length>0;
 const restorableDay=v=>{
  if(!match(v,/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/)||v.startsWith('0000-'))return false;
  const d=new Date(v+'T00:00:00.000Z');return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===v;
 };
 function checkCore(raw,catalog) {
  const {profile:p,entries,samples}=raw;
  required(fields(p,['skills','topics','goal','sector','style','minutes','onsite']));
  required(fields(p.skills,Object.keys(catalog.skills))&&Object.values(p.skills).every(x=>x===null||bounded(x,3)));
  required(Array.isArray(p.topics)&&p.topics.length<=Object.keys(catalog.topics).length&&new Set(p.topics).size===p.topics.length&&p.topics.every(k=>lookup(catalog.topics,k)));
  required(lookup(catalog.goals,p.goal)&&lookup(catalog.sectors,p.sector)&&bounded(p.minutes,480)&&p.minutes>=1&&typeof p.onsite==='boolean');
  required(Array.isArray(p.style)&&p.style.length===3&&p.style.every(x=>x===null||bounded(x,4)));
  required(object(entries)&&Object.keys(entries).every(k=>lookup(catalog.tasks,k))&&object(samples)&&Object.keys(samples).every(k=>lookup(catalog.tasks,k)&&typeof samples[k]==='boolean'));
  for(const entry of Object.values(entries)){
   required(fields(entry,[],['done','duty','due'])&&['done','duty'].every(k=>!own(entry,k)||typeof entry[k]==='boolean')&&(!own(entry,'due')||entry.due===null||restorableDay(entry.due)));
  }
  return {version:VERSION,profile:p,entries,samples};
 }
 function readAnswers(raw){
  required(fields(raw,[],['behavior','samples']));
  const out=blankAnswers();
  for(const [section,max] of [['behavior',3],['samples',2]]){
   const map=own(raw,section)?raw[section]:{};
   required(object(map)&&Object.keys(map).length<=MAX_KEYS);
   for(const [k,v] of Object.entries(map)) {
    required(match(k,question)&&!['constructor','prototype','__proto__'].includes(k)&&(v===null||bounded(v,max)));
   }
   out[section]={...map};
  }
  return out;
 }
 function readDraft(d,old=false){
  required(fields(d,['encoding','bank_version','method_version','answers','saved_snapshot_id']));
  // Only legacy v1/v2 assessment maps may be omitted. A v3 draft is an
  // explicit complete envelope; a missing map may mean a truncated export.
  required(fields(d.answers,['behavior','samples']));
  required(d.encoding===ENCODING&&(d.saved_snapshot_id===null||match(d.saved_snapshot_id,uuid)));
  required((old&&d.bank_version===null&&d.method_version===null)||(match(d.bank_version,revision)&&match(d.method_version,revision)));
  return {...d,answers:readAnswers(d.answers)};
 }
 function versions(bank){return {bank_version:bank.bank_version,method_version:bank.method_version};}
 function status(draft,bank){
  if(!draft)return 'empty';
  required(bank&&match(bank.bank_version,revision)&&match(bank.method_version,revision)&&object(bank.capabilities)&&object(bank.samples),'Brak aktualnego zestawu prób.');
  if(bank.bank_version!==draft.bank_version||bank.method_version!==draft.method_version)return 'version_mismatch';
  const lost=Object.keys(draft.answers.behavior).some(id=>!own(bank.capabilities,id))||
     Object.entries(draft.answers.samples).some(([id,i])=>!own(bank.samples,id)||(i!==null&&(!Array.isArray(bank.samples[id].choices)||i>=bank.samples[id].choices.length)));
  return lost?'question_mismatch':'ready';
 }
 function detach(file,d){
  if(file.detached_drafts.length>=MAX_OLD)throw new Error('DRAFT_ARCHIVE_FULL');
  file.detached_drafts=[...file.detached_drafts,d];file.assessment_draft=null;
  file.history={...file.history,active_attempt_id:null};
 }
 function upgrade(raw,catalog,bank,readArchive){
  required(object(raw));const core=checkCore(raw,catalog);
  if(raw.version===1||raw.version===2){
   const hasHistory=raw.version===2;
   required(fields(raw,['version','profile','entries','samples',...(hasHistory?['history']:[])],['assessment']));
   const history=hasHistory?readArchive(raw.history):blankHistory();
   const file={...core,assessment_draft:null,detached_drafts:[],history:{...history,active_attempt_id:null}};
   if(raw.assessment!=null){
    const answers=readAnswers(raw.assessment);
    if(hasAnswers(answers)||history.active_attempt_id!==null){
     file.detached_drafts=[{encoding:ENCODING,bank_version:null,method_version:null,answers,saved_snapshot_id:history.active_attempt_id}];
    }
   }
   return {file,status:file.detached_drafts.length?'legacy_unversioned':'empty',reset:history.active_attempt_id!==null};
  }
  required(raw.version===VERSION&&fields(raw,['version','profile','entries','samples','history','assessment_draft','detached_drafts']));
  const history=readArchive(raw.history);
  required(Array.isArray(raw.detached_drafts)&&raw.detached_drafts.length<=MAX_OLD);
  const old=raw.detached_drafts.map(d=>readDraft(d,true));
  const d=raw.assessment_draft===null?null:readDraft(raw.assessment_draft);
  required(history.active_attempt_id===(d?.saved_snapshot_id??null));
  const file={...core,history,assessment_draft:d,detached_drafts:old};
  const result=status(d,bank);let reset=false;
  if(d&&result!=='ready'){reset=history.active_attempt_id!==null;detach(file,d);}
  else if(d?.saved_snapshot_id){
   const snapshot=history.attempts.find(a=>a.attempt_id===d.saved_snapshot_id);
   if(snapshot.bank_version!==d.bank_version||snapshot.method_version!==d.method_version){
    file.assessment_draft={...d,saved_snapshot_id:null};file.history={...history,active_attempt_id:null};reset=true;
   }
  }
  return {file,status:result,reset};
 }
 function project(file){
  const d=file.assessment_draft;
  return {version:VERSION,profile:file.profile,entries:file.entries,samples:file.samples,
   assessment_draft:d?{encoding:d.encoding,bank_version:d.bank_version,method_version:d.method_version,answers:d.answers}:null};
 }
 const same=(a,b)=>a===b||((object(a)&&object(b)||Array.isArray(a)&&Array.isArray(b))&&
  Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>own(b,k)&&same(a[k],b[k])));
 function canonicalEntries(entries){
  return Object.fromEntries(Object.entries(entries).map(([id,e])=>[id,{done:e.done??false,duty:e.duty??false,due:e.due??null}]));
 }
 function accept(prepared,response){
  const f=prepared.file,d=f.assessment_draft;
  required(fields(response,['version','profile','entries','samples','assessment_draft','draft_status'])&&response.version===VERSION&&same(f.profile,response.profile)&&same(canonicalEntries(f.entries),response.entries)&&same(f.samples,response.samples));
  if(!d){required(response.draft_status==='empty'&&response.assessment_draft===null);}
  else if(response.draft_status==='ready'){required(same(response.assessment_draft,project(f).assessment_draft));}
  else{
   required(['version_mismatch','question_mismatch'].includes(response.draft_status)&&response.assessment_draft===null);
   prepared.reset=f.history.active_attempt_id!==null;detach(f,d);prepared.status=response.draft_status;
  }
  f.entries=response.entries;return prepared;
 }
 function serialize(core,history,answers,bank,old){
  const include=hasAnswers(answers)||history.active_attempt_id!==null;
  // A working tab only acquires raw choices after rendering a known questionnaire.
  if(include)required(bank&&match(bank.bank_version,revision)&&match(bank.method_version,revision),'Brak rewizji aktywnej próby.');
  return {...core,version:VERSION,entries:canonicalEntries(core.entries),history,
    assessment_draft:include?{encoding:ENCODING,...versions(bank),answers,saved_snapshot_id:history.active_attempt_id}:null,detached_drafts:old};
 }
 const adapter=Object.freeze({parseFileText,upgrade,project,accept,serialize,blankAnswers,hasAnswers});
 if(typeof module!=='undefined'&&module.exports)module.exports=adapter;
 else globalThis.AivadirJournalV3=adapter;
})();
