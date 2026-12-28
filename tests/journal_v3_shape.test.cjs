'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const v3=require('../static/journal-v3.js');
const bank={bank_version:'work-samples.v2',method_version:'evidence.v2',capabilities:{diagnosis:{}},samples:{cycle:{choices:['A','B','C']}}};
const catalog={skills:{analysis:'x'},topics:{data:'x'},goals:{explore:'x'},sectors:{all:'x'},tasks:{line:{}}};
const history={version:1,attempts:[],active_attempt_id:null};
const core={profile:{skills:{analysis:null},topics:[],goal:'explore',sector:'all',style:[null,null,null],minutes:30,onsite:false},entries:{line:{done:false,due:'2028-01-01'}},samples:{}};
const draft={encoding:'choice-index.v1',bank_version:bank.bank_version,method_version:bank.method_version,
 answers:{behavior:{diagnosis:0},samples:{cycle:1}},saved_snapshot_id:null};
const fixture=()=>structuredClone({...core,version:3,history,assessment_draft:draft,detached_drafts:[]});
const upgrade=x=>v3.upgrade(x,catalog,bank,x=>x);

test('current v3 active draft must explicitly contain both answer maps',()=>{
 assert.equal(upgrade(fixture()).status,'ready');
 for(const field of ['behavior','samples']){
  const f=fixture();delete f.assessment_draft.answers[field];
  assert.throws(()=>upgrade(f),/format pliku/);
 }
 const empty=fixture();empty.assessment_draft.answers={behavior:{},samples:{}};
 assert.equal(upgrade(empty).status,'ready'); // explicit emptiness is legitimate
});
test('each detached v3 draft also requires both maps, even unversioned ones',()=>{
 for(const versioned of [true,false]){
  for(const field of ['behavior','samples']){
   const f=fixture();f.detached_drafts=[structuredClone(draft)];
   if(!versioned){f.detached_drafts[0].bank_version=null;f.detached_drafts[0].method_version=null;}
   assert.equal(upgrade(f).file.detached_drafts.length,1);
   delete f.detached_drafts[0].answers[field];assert.throws(()=>upgrade(f),/format pliku/);
  }
 }
});
test('legacy v1/v2 may omit one map; migration preserves its raw answers only in detached state',()=>{
 for(const version of [1,2]){
  for(const answers of [{samples:{cycle:1}},{behavior:{diagnosis:null}}]){
   const input=structuredClone({...core,version,assessment:answers,...(version===2?{history}:{})});
   const result=upgrade(input);assert.equal(result.status,'legacy_unversioned');assert.equal(result.file.assessment_draft,null);
   const preserved=result.file.detached_drafts[0];assert.deepEqual(preserved.answers,{behavior:{},samples:{},...answers});
   assert.equal(preserved.bank_version,null);assert.equal(preserved.method_version,null);
  }
 }
});
