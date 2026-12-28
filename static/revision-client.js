'use strict';
// Raw indices must keep the exact version from the draft, even if a newer
// questionnaire appears on the server. No silent relabeling or automatic retry.
(() => {
  const pattern=/^[a-zA-Z0-9._-]{1,40}$/;
  const valid=value=>typeof value==='string'&&pattern.exec(value)?.[0]===value;
  const message=()=>window.AivadirDraftRevision?.conflictMessage||
    'Zestaw prób się zmienił. Pobierz kopię w Moim planie i rozpocznij nową próbę.';
  function conflict(){
    const err=new Error(message());err.status=409;err.code='assessment_revision_mismatch';
    return err;
  }
  function showConflict(){
    if(typeof notify==='function')notify(message());
  }
  async function payload(body,{example=false,bank=null,signal}={}){
    const raw=body.answers;
    const hasRaw=Boolean(raw&&(Object.keys(raw.behavior||{}).length||Object.keys(raw.samples||{}).length));
    let pin;
    if(hasRaw&&!example){
      // Source object is the live draft, while payload can contain a cloned
      // request snapshot. Never infer the pin from that clone or a past report.
      pin=window.AivadirDraftRevision?.get(assessmentAnswers);
      if(!pin){throw conflict();}
    }else{
      let current=bank||questionBank;
      if(!current){
        const r=await fetch('/api/assessment',{signal,credentials:'omit',cache:'no-store'});
        if(!r.ok)throw new Error('Nie udało się potwierdzić wersji zestawu prób.');
        current=await r.json();
      }
      pin={bank_version:current.bank_version,method_version:current.method_version};
    }
    if(!pin||!valid(pin.bank_version)||!valid(pin.method_version)){
      throw conflict();
    }
    return {...body,bank_version:pin.bank_version,method_version:pin.method_version};
  }
  async function check(response){
    if(response.status===409){
      const reason=await response.json().catch(()=>({}));
      if(reason?.code==='assessment_revision_mismatch'){throw conflict();}
    }
    return response;
  }
  window.AivadirRevisionClient=Object.freeze({
    payload,check,showConflict,isConflict:e=>e?.status===409&&e?.code==='assessment_revision_mismatch',message
  });
})();
