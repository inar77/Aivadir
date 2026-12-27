// Orthographic projections for the three miniature training stations.
function scene(key){
 const ink='#192f45',orange='#fc6736',w='#f5f9fa',b='#98b4ce',d='#516f90',a='#cedfeb';
 const pt=(x,y,z)=>[209+(x-y)*1.12,208+(x+y)*.49-z];
 const poly=(ps,fill)=>'<polygon points="'+ps.map(p=>pt(...p).join(',')).join(' ')+'" fill="'+fill+'"/>';
 function box(x,y,z,l,h,t,top=w,left=b,right=d){
  const u=x+l,v=y+h,k=z+t;
  return poly([[x,v,z],[u,v,z],[u,v,k],[x,v,k]],left)+
         poly([[u,y,z],[u,v,z],[u,v,k],[u,y,k]],right)+
         poly([[x,y,k],[u,y,k],[u,v,k],[x,v,k]],top);
 }
 const circ=(x,y,r,f)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+f+'"/>';
 const bar=(x,y,u,v,r,f)=>[ink,f].map((c,i)=>'<path d="M'+x+' '+y+' L'+u+' '+v+'" stroke="'+c+'" stroke-width="'+(r-i*4)+'" stroke-linecap="round"/>').join('');
 const solar=['solar','ev'].includes(key),stock=['stock','brief','guide'].includes(key);
 let s=box(-91,-66,-9,182,132,9,a,b,d);
 for(let i=-80;i<90;i+=20)s+=box(i,-62,0,1,125,.3,a,a,a);
 if(solar){
  for(let i=0;i<3;i++) {
   let x=i*56-84;
   s+=box(x+5,-53,0,37,5,50)+box(x+5,18,0,37,5,9);
   s+=poly([[x,-60,62],[x+52,-60,62],[x+52,30,9],[x,30,9]],w);
   for(let j=0;j<4;j++)for(let k=0;k<6;k++){
    let L=x+2+j*12,R=L+11,H=60-k*8.46,Y=-57+k*14.35;
    s+=poly([[L,Y,H],[R,Y,H],[R,Y+13,H-7.7],[L,Y+13,H-7.7]],key==='solar'&&i===1&&k===2?orange:'#32669a');
   }
  }
  s+=box(49,31,0,30,26,65,w,w,d)+box(53,57,38,21,1,16,d,ink,d)+box(58,58,43,12,1,4,orange,orange,orange);
  s+=circ(301,62,24,orange);
 }else if(stock){
  for(let i=0;i<3;i++){
   let x=-80+i*54;
   for(let y of [-51,-17])s+=box(x,y,0,4,4,119,d,d,ink);
   for(let j=0;j<3;j++){
    s+=box(x,-50,j*39+6,53,36,4,orange,orange,orange);
    if(i===2&&j===2)continue;
    s+=box(x+7,-45,j*39+10,38,29,25,w,j===1?orange:b,d)+box(x+12,-16,j*39+19,16,1,9,w,w,w);
   }
  }
  s+=box(82,-51,0,4,4,119,d,d,ink)+box(82,-17,0,4,4,119,d,d,ink);
  s+=box(-10,14,0,73,43,6,w,d,d)+box(2,18,6,47,35,31,orange,'#ec5624','#b33e1a')+box(9,53,16,18,1,12,w,w,w);
 }else{
  s+=box(-67,-36,0,62,52,10,w,d,ink)+box(-60,-30,10,48,42,18,orange,orange,'#c34721');
  for(let i of [-65,53])for(let j of [22,52])s+=box(i,j,0,7,5,32,w,d,ink);
  s+=box(-77,16,30,156,45,10,ink,d,ink);
  for(let i=-75;i<76;i+=8)s+=box(i,17,40,6,44,3,w,b,d);
  s+=box(-76,58,35,155,4,9,w,a,d);
  for(let i of [-50,39])s+=box(i,23,43,26,26,19,w,b,d)+box(i+5,49,49,12,1,7,w,w,w);
  const [x,y]=pt(-36,-9,34);
  s+=bar(x,y,120,86,40,orange)+bar(120,86,224,53,32,orange)+bar(224,53,251,103,23,orange);
  s+=bar(143,162,100,81,8,d)+bar(136,63,212,37,6,d);
  for(let [X,Y,R] of [[x,y,23],[120,86,22],[224,53,17],[251,103,12]]){
   s+=circ(X,Y,R,orange)+circ(X,Y,R*.66,ink)+circ(X,Y,R*.43,a)+circ(X,Y,R*.16,d);
  }
  s+=bar(251,114,251,129,15,d)+bar(233,132,268,132,10,ink)+bar(233,135,233,150,7,ink)+bar(268,135,268,150,7,ink);
  s+=box(-11+62,9,83,20,20,19,'#ffb082',orange,'#bd4827');
 }
 return '<svg class="scene" viewBox="0 0 425 300" aria-hidden="true"><g stroke="'+ink+'" stroke-width="1.6" stroke-linejoin="round">'+s+'</g></svg>';
}

// Authored diagram of three measurements on one shared scale. Caption and
// accessible equivalents live in assessment.js (no animated/live readings).
function inspectionPlate(sample){
 const spec=/([0-9]+(?:[,.][0-9]+)?)\s*±\s*([0-9]+(?:[,.][0-9]+)?)\s*(mm)\b/u.exec(sample.prompt||'');
 if(!spec||!Array.isArray(sample.rows)||sample.rows.length!==3)return null;
 const n=v=>Number(v.replace(',','.'));
 const centre=n(spec[1]),tol=n(spec[2]),low=centre-tol,high=centre+tol;
 const precision=Math.min(5,Math.max(1,(spec[2].split(/[,.]/)[1]||'').length));
 const step=10**-precision;
 const entries=sample.rows.map(row=>{
  const m=/^(-?\d+(?:[,.]\d+)?)\s*mm$/u.exec(row[1]||'');
  return m&&/^[A-Z]$/.test(row[0])?[row[0],n(m[1])]:null;
 });
 if(entries.some(v=>!v)||tol<=0)return null;
 const min=Math.floor((Math.min(low,...entries.map(([,v])=>v))-step*1.25)/step)*step;
 const max=Math.ceil((Math.max(high,...entries.map(([,v])=>v))+step*.75)/step)*step;
 const pos=v=>Math.round((60+(v-min)/(max-min)*403)*100)/100;
 const num=v=>v.toFixed(precision).replace('.',',');
 const labels=[min,low,centre,high,max].map(v=>`<text x="${pos(v)}" y="169" text-anchor="middle">${num(v)}</text>`).join('');
 const ticks=Array.from({length:21},(_,i)=>`<path d="M${60+i*20.15},121v${i%2===0?13:7}"/>`).join('');
 const art=`<svg class="inspection-plate" viewBox="0 0 530 201" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" focusable="false">
 <g stroke="#8aa5bd" fill="none" stroke-width="1"><path d="M31 19v13m-7-6h14m455-7v13m-7-6h14M31 169v13m-7-6h14m455-7v13m-7-6h14"/></g>
 <path d="M${pos(low)} 99H${pos(high)}v37H${pos(low)}z" fill="#dceaf6"/>
 <g stroke="#526f89" fill="none" stroke-width="1.2"><path d="M60 121H463"/>${ticks}</g>
 <g class="scale-labels" fill="#192f45" font-family="ui-monospace,monospace" font-size="12">${labels}</g>
 <g fill="none" stroke="#6d8ca8" stroke-width="1" stroke-dasharray="3 4"><path d="M${pos(low)} 74V151 M${pos(high)} 74V151"/></g>
 <g font-family="ui-monospace,monospace" font-size="15" font-weight="600" text-anchor="middle">
 ${entries.map(([v,n])=>`<g transform="translate(${pos(n)} 0)"><path d="M0 64v35" fill="none" stroke="#9c481e" stroke-width="1.5"/><path d="m-4.5 98 4.5 7 4.5-7" fill="#d75022"/><circle cy="52" r="13" fill="#192f45" stroke="#a0b7cb"/><text y="57" fill="#f8fbff">${v}</text></g>`).join('')}
 </g></svg>`;
 return {art,spec:spec[0],caption:entries.map(([label,value])=>label+' '+num(value)).join(' · ')+' mm'};
}

// Five purpose-made workshop illustrations in the original orthographic
// navy / steel / safety-orange style. Geometry, not pictogram libraries.
function capabilityArt(key){
 const ink='#192f45',steel='#a8c0d7',dark='#527495',pale='#edf4f8',mid='#d7e5ef',orange='#fc6736';
 const start='<svg class="module-scene" viewBox="0 0 240 147" aria-hidden="true" focusable="false"><g stroke="'+ink+'" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">';
 const end='</g></svg>';
 const plate='<path d="M22 98 103 58 221 98 142 138Z" fill="'+mid+'"/><path d="M22 98v7l120 40v-7Z" fill="'+steel+'"/><path d="M142 138v7l79-40v-7Z" fill="'+dark+'"/><path d="m43 105 81-40m-59 47 81-40m-59 47 81-40m-59 47 81-40" fill="none" stroke="#92aec6" stroke-width="1"/>';
 if(key==='diagnosis'){
  // Keep the familiar industrial robot, now as a smaller module picture.
  return scene('line').replace('class="scene"','class="module-scene"');
 }
 if(key==='precision'){
  // Thickness inspection: a calibrated scale, opposing jaws and part.
  const graduations=Array.from({length:15},(_,i)=>'<path d="M'+(45+i*9)+' 53v'+(i%5===0?10:5)+'" stroke="'+dark+'"/>').join('');
  return start+plate+'<path d="m134 82 24-12 44 14-24 13Z" fill="'+pale+'"/><path d="M134 82v24l44 14V97Z" fill="'+steel+'"/><path d="m178 97 24-13v23l-24 13Z" fill="'+dark+'"/><path d="M34 41h173v28H79v40H58V67H34Z" fill="'+pale+'"/><path d="M79 69h8v36l-8 4Z" fill="'+steel+'"/><path d="M34 41l7-7h173l-7 7Z" fill="'+mid+'"/><path d="M207 41l7-7v30l-7 5Z" fill="'+dark+'"/>'+graduations+'<path d="M112 35h53v44h-3v37h-21V79h-29Z" fill="'+steel+'"/><path d="M141 79h21v37h-21" fill="'+pale+'"/><rect x="121" y="46" width="36" height="22" rx="2" fill="'+ink+'"/><text x="139" y="61" fill="#d0e6f4" stroke="none" font-family="monospace" font-size="12" text-anchor="middle">12.00</text><path d="m93 90 23 0m-4-4 4 4-4 4" stroke="'+orange+'" stroke-width="3" fill="none"/><circle cx="158" cy="75" r="3" fill="'+orange+'"/>'+end;
 }
 if(key==='planning'){
  return start+plate+'<path d="M43 37 165 17l30 19-30 20-122 17z" fill="'+pale+'"/><path d="M43 37v71l122-20V17z" fill="'+mid+'"/><path d="M165 17l9 5v67l-9-1Z" fill="'+dark+'"/><path d="m43 37 122-20m-82 14v68m39-75v70" stroke="'+dark+'" fill="none"/><path d="m51 49 24-4v12l-24 4z" fill="'+orange+'"/><path d="m92 65 23-5v12l-23 4z" fill="'+steel+'"/><path d="m130 77 25-4v12l-25 4z" fill="'+steel+'"/><path d="m72 54 14-2v18l6-1m21 0 9-2v16l8-2" stroke="'+ink+'" fill="none"/><path d="m51 65 24-4v11l-24 4z" fill="'+steel+'"/><path d="m92 41 23-5v12l-23 4z" fill="'+pale+'"/><path d="m130 48 25-4v11l-25 4z" fill="'+pale+'"/><path d="m181 99 30-14v13l-30 15z" fill="'+orange+'"/>'+end;
 }
 if(key==='handover'){
  // Raised angled clipboard, paper under a spring clip; a pencil along
  // the lower edge completes a distinctive physical handover workstation.
  const corners='M52 93 118 16 195 52 130 127Z';
  const base='<path d="'+corners+'" fill="'+steel+'"/><path d="M52 93v6l78 35v-7Z" fill="'+dark+'"/><path d="M130 127v7l65-76v-6Z" fill="'+dark+'"/>';
  const sheet='<path d="M60 91 120 22 185 52 126 116Z" fill="'+pale+'"/><path d="m140 94 13-15-1 14-13 12" fill="'+mid+'"/>';
  const clamp='<path d="m112 28 14-16 29 13-14 16Z" fill="'+dark+'"/><path d="m119 24 6-7 22 10-6 7Z" fill="'+orange+'"/>';
  const rows='<path d="m112 41 36 16m-54-3 43 20m-53-8 43 20m-53-8 43 20m-45-6 31 14" stroke="'+dark+'" fill="none" stroke-width="1.1"/><path d="m101 41 7 3-6 7-7-3Z M90 54l7 3-6 7-7-3Z M80 66l7 3-6 7-7-3Z" fill="white"/><path d="m102 46 2 3 6-7m-17 18 2 3 6-7" fill="none" stroke="'+orange+'" stroke-width="2.4"/>';
  const pencil='<path d="m161 113 39-45 5 2-38 46Z" fill="'+orange+'"/><path d="m161 113 6 3-10 5Z" fill="'+pale+'"/><path d="m157 121 3-5 2 2Z" fill="'+ink+'"/>';
  return start+plate+base+sheet+clamp+rows+pencil+end;
 }
 if(key==='systems') return scene('solar').replace('class="scene"','class="module-scene"');
 return scene('line').replace('class="scene"','class="module-scene"');
}
