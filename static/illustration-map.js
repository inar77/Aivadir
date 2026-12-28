'use strict';
// Hand-built editorial workplace plates. The geometry is illustrative only:
// no scale values, measurements, answer choices or actual device states.
function advancedMapArt(id){
 if(!['line','quality','bench','solar','ev','stock','brief','guide'].includes(id))return '';
 const ink='#3c423f',paper='#fffdf9',cream='#f3eee4',blue='#a9b9be',light='#cbd7d8',
  steel='#627b83',sage='#9eafa2',leaf='#c1cbbd',terra='#aa6148',shadow='#d7d0c3',faint='#a7a69b';
 const p=(x,y,z=0)=>[106+.99*x-.74*y,97+.34*x+.42*y-z].map(v=>Math.round(v*100)/100);
 const pts=vs=>vs.map(v=>p(...v).join(',')).join(' ');
 const poly=(vs,fill=paper,w=1.1,c=ink)=>'<polygon points="'+pts(vs)+'" fill="'+fill+'" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round"/>';
 const line=(vs,w=.9,c=ink,extra='')=>'<polyline points="'+pts(vs)+'" fill="none" stroke="'+c+'" stroke-width="'+w+'" stroke-linejoin="round" stroke-linecap="round" '+extra+'/>';
 const ln=(a,b,w=.9,c=ink,extra='')=>line([a,b],w,c,extra);
 const circle=(q,r,fill=paper,w=1,c=ink)=>'<circle cx="'+p(...q)[0]+'" cy="'+p(...q)[1]+'" r="'+r+'" fill="'+fill+'" stroke="'+c+'" stroke-width="'+w+'"/>';
 const shape=(d,stroke=ink,w=1.2,fill='none',extra='')=>'<path d="'+d+'" stroke="'+stroke+'" stroke-width="'+w+'" fill="'+fill+'" stroke-linejoin="round" stroke-linecap="round" '+extra+'/>';
 const box=(x,y,z,w,d,h,top=paper,left=blue,right=steel,stroke=ink)=>{
  const X=x+w,Y=y+d,Z=z+h;
  return poly([[x,Y,z],[X,Y,z],[X,Y,Z],[x,Y,Z]],left,1.05,stroke)+
   poly([[X,y,z],[X,Y,z],[X,Y,Z],[X,y,Z]],right,1.05,stroke)+
   poly([[x,y,Z],[X,y,Z],[X,Y,Z],[x,Y,Z]],top,1.05,stroke);
 };
 const plate=(x,y,w,d,h=4,top=cream)=>box(x,y,0,w,d,h,top,shadow,'#a8a095','#888d85');
 const rect=(x,y,z,w,d,fill='none',c=ink,sw=.75)=>poly([[x,y,z],[x+w,y,z],[x+w,y+d,z],[x,y+d,z]],fill,sw,c);
 const hatch=(x,y,z,w,d,n=7,c=faint)=>Array.from({length:n},(_,i)=>ln([x+i*w/n,y,z],[x+(i+.72)*w/n,y+d,z],.55,c)).join('');
 const rim=(q,r,axis='z',a=0,b=2*Math.PI,n=32)=>Array.from({length:n+1},(_,i)=>{
  const t=a+(b-a)*i/n,u=r*Math.cos(t),v=r*Math.sin(t);
  return axis==='z'?[q[0]+u,q[1]+v,q[2]]:axis==='x'?[q[0],q[1]+u,q[2]+v]:[q[0]+u,q[1],q[2]+v];
 });
 const disk=(q,r,axis,fill=paper,c=ink,w=.9)=>poly(rim(q,r,axis),fill,w,c);
 function tube(x,y,z,r,h,wall=0,axis='z',top=paper,side=blue){
  const A=[x,y,z],B=[x,y,z]; B[axis==='x'?0:axis==='y'?1:2]+=h;
  const start=axis==='z'?-.14:axis==='x'?Math.PI:0;
  let shell=poly([...rim(A,r,axis,start,start+Math.PI,24),...rim(B,r,axis,start,start+Math.PI,24).reverse()],side,1);
  if(wall){
   const outline=v=>'M'+v.map(q=>p(...q).join(',')).join(' L')+'Z';
   shell+=disk(B,r-wall,axis,'#7c9190')+shape(outline(rim(B,r,axis))+outline(rim(B,r-wall,axis)),ink,1,top,'fill-rule="evenodd"');
   shell+=line(rim(B,r-wall,axis,.05,Math.PI*.98,16),.65,paper);
  }else shell+=disk(B,r,axis,top);
  return shell;
 }
 const bolts=qs=>qs.map(q=>circle(q,1.5,cream,.7)).join('');
 function sheet(x,y,z,w,d,chart=false){
  let s=box(x,y,z,w,d,1.7,paper,shadow,'#bdb3a3');const Z=z+1.9;
  s+=ln([x+6,y+7,Z],[x+w*.64,y+7,Z],1.7,steel);
  if(chart){
   s+=rect(x+6,y+13,Z,w-12,d*.42,cream,faint);
   const X=x+w*.29,Y=y+13+d*.21,U=x+w*.7;
   s+=rect(X-6,Y-5,Z+.05,12,10,blue,steel)+rect(U-7,Y-4,Z+.05,14,8,leaf,steel)+ln([X+6,Y,Z],[U-7,Y,Z]);
  }
  for(let i=0;i<5;i++){const Y=y+(chart?d*.66:14)+i*5.4;if(Y<y+d-5)s+=ln([x+6,Y,Z],[x+w-7-(i%3)*6,Y,Z],.65,faint);}
  return s;
 }
 let b='';
 if(id==='line'){
  b+=plate(0,0,180,102)+hatch(7,73,4.2,165,23,14);
  for(const x of [12,65,123,166])for(const y of [19,69])b+=box(x,y,4,7,7,3,cream,shadow,steel)+box(x+1.5,y+1,7,5,5,21,light,steel,ink);
  b+=box(8,19,28,164,56,8,light,steel,'#52676b')+rect(14,25,36.3,152,43,'#73868a');
  for(let x=16;x<166;x+=7)b+=ln([x,25,36.5],[x,68,36.5],.65,'#bfceca');
  b+=box(8,18,36,164,3,6,paper,steel,blue)+box(8,70,36,164,3,6,paper,steel,blue);
  b+=box(65,13,4,6,6,70,paper,blue,steel)+box(65,76,4,6,6,70,paper,blue,steel)+box(63,12,74,10,72,5,paper,blue,steel)+box(65,39,68,6,18,6,sage,steel,ink)+box(67,44,55,2,7,14,steel,steel,ink);
  const arm=(a,c,w,f)=>ln(a,c,w+2,ink)+ln(a,c,w,f)+ln([a[0],a[1],a[2]+1],[c[0],c[1],c[2]+1],1,paper);
  b+=tube(137,15,4,13,9,0,'z',light,steel)+tube(137,15,13,7,17,0,'z',paper,sage);
  const A=[137,15,30],B=[147,19,79],C=[127,45,91],D=[111,44,70];
  b+=arm(A,B,12,sage)+arm(B,C,9,blue)+arm(C,D,6,terra);
  for(const q of [A,B,C,D])b+=circle(q,5,paper,1.1)+circle(q,1.8,steel,.8);
  b+=ln([109,44,70],[109,44,58],4)+ln([113,44,70],[113,44,58],4);
  b+=box(156,84,4,20,12,43,light,blue,steel)+poly([[158,96,26],[174,96,26],[174,96,40],[158,96,40]],cream)+ln([161,96,33],[171,96,33],.8,faint)+bolts([[11,20,42.4],[169,20,42.4],[11,71,42.4],[169,71,42.4]]);
 }else if(id==='quality'){
  b+=plate(0,2,183,102,4,cream)+rect(7,8,4.2,169,90,'#e6e9e1','#c4c6b8')+hatch(12,82,4.4,156,11,15,'#bbbcb0');
  // Gauge shown beside the sleeve, with no numerical readout.
  b+=box(9,24,18,150,13,4,light,steel,blue);
  for(let x=17;x<150;x+=6)b+=ln([x,24,22.2],[x,24+(x%12===5?7:4),22.2],.73);
  b+=box(9,35,18,13,49,4,paper,blue,steel)+box(87,21,17,28,21,7,sage,steel,blue)+box(103,42,18,13,42,4,paper,blue,steel);
  b+=rect(90,25,24.3,19,12,cream)+ln([93,31,24.6],[106,31,24.6],1.2,faint)+tube(98,18,21,4,3,0,'z',cream,steel)+circle([98,18,24.4],1.2,terra,.6);
  b+=tube(59,73,5,25,24,8,'z',paper,blue)+ln([13,87,18],[22,87,18],1.3,terra)+ln([103,86,18],[116,86,18],1.3,terra)+sheet(132,47,5,42,47);
  b+=ln([164,51,9],[170,78,12],5)+ln([164,51,9],[170,78,12],3,terra)+ln([170,78,12],[171,81,13],1.4);
 }else if(id==='bench'){
  b+=plate(2,1,181,99,5,'#e2e7df')+rect(7,6,5.2,171,89,'#d7e1d8','#a7b5a7');
  for(const x of [19,72,125])b+=rect(x,19,5.3,44,62,cream,'#87988d')+hatch(x,72,5.4,42,7,5,'#bcbdb3');
  b+=ln([41,49,7],[41,49,105],.7,terra,'stroke-dasharray="3 4"')+tube(41,49,17,10,5,0,'z',light,blue)+tube(41,49,21,8,61,0,'z',paper,steel);
  b+=tube(91,46,9,20,5,8,'z',paper,steel)+tube(147,50,5,21,37,8,'z',paper,blue)+line(rim([147,50,42.1],15,'z',0,Math.PI*.66),1.2,steel);
  b+=poly([[154,82,7],[164,73,7],[174,78,7],[166,87,7],[177,94,7],[171,100,7],[159,92,7],[151,95,7],[145,90,7]],light)+ln([151,90,7.2],[166,84,7.2],1.3,steel);
 }else if(id==='solar'){
  b+=plate(1,2,181,102,4,'#e5e9dd')+hatch(8,7,4.3,165,94,16,'#c7cdbc');
  function panels(x,y){
   for(const X of [x+5,x+59])b+=box(X,y+6,4,3,3,36,paper,steel,steel)+box(X,y+50,4,3,3,8,paper,steel,steel);
   const surf=(X,Y)=>[x+X,y+Y,44-Y*.58];
   b+=poly([surf(0,0),surf(69,0),surf(69,56),surf(0,56)],'#48646f',1.45)+poly([surf(2,2),surf(67,2),surf(67,54),surf(2,54)],'#778f98',.7,light);
   for(let a=1;a<6;a++)b+=ln(surf(a*69/6,2),surf(a*69/6,54),.65,paper);
   for(let j=1;j<5;j++)b+=ln(surf(2,j*56/5),surf(67,j*56/5),.65,paper);
   b+=ln(surf(1,1),surf(68,1),1.65,paper);
  }
  panels(9,15);panels(88,15);
  b+=box(159,72,4,13,19,37,paper,blue,steel)+poly([[160,91,20],[170,91,20],[170,91,32],[160,91,32]],'#c5d0ca',.8)+ln([165,91,22],[165,91,26],.7,steel);
  b+=line([[159,78,7],[146,78,7],[146,83,7],[62,83,7],[62,72,7]],1.3,terra)+line([[146,83,7],[121,83,7],[121,72,7]],1.3,terra);
  b+='<circle cx="263" cy="27" r="13" fill="#eadaca" stroke="'+terra+'" stroke-width=".95"/>'+shape('M263 6v5m0 32v5m-21-21h5m32 0h5m-36-15 4 4m22 22 4 4m0-30-4 4m-22 22-4 4',terra,.85);
 }else if(id==='ev'){
  b+=plate(1,0,182,105,4,'#dce2dc')+rect(11,42,4.2,158,54,'#edf0e9','#acb9ae')+line([[19,46,4.4],[19,92,4.4],[163,92,4.4],[163,46,4.4]],1.3,paper);
  b+=box(100,6,4,75,29,59,cream,'#d4c8b7','#b8b2a7')+poly([[104,3,63],[178,3,63],[178,36,63],[104,36,63]],'#879ea2');
  for(let x=114;x<178;x+=13)b+=ln([x,4,63.4],[x,36,63.4],.65,light);
  for(let y=13;y<36;y+=9)b+=ln([105,y,63.4],[178,y,63.4],.65,light);
  b+=poly([[109,35,5],[131,35,5],[131,35,45],[109,35,45]],'#9baaad')+poly([[139,35,33],[167,35,33],[167,35,48],[139,35,48]],paper)+ln([153,35,34],[153,35,48],.7,steel);
  b+=box(16,23,4,25,19,8,cream,shadow,steel)+box(19,25,12,18,14,61,paper,blue,steel);
  b+=poly([[22,39,44],[34,39,44],[34,39,60],[22,39,60]],light,.9)+ln([25,39,51],[31,39,51],.8,steel)+poly([[22,39,28],[34,39,28],[34,39,39],[22,39,39]],cream,.8)+circle([28,39,34],2.7,terra,.8);
  const slices=[{x:48,y:52,w:37,lo:13,hi:22},{x:65,y:51,w:39,lo:12,hi:29},{x:88,y:54,w:33,lo:13,hi:45},{x:127,y:55,w:31,lo:13,hi:42},{x:148,y:51,w:39,lo:12,hi:26},{x:166,y:54,w:33,lo:12,hi:20}];
  const near=slices.map(q=>[q.x,q.y+q.w,q.hi]),far=slices.map(q=>[q.x,q.y,q.hi]);
  b+=poly([...slices.map(q=>[q.x,q.y+q.w,q.lo]),...near.slice().reverse()],blue,1.25);
  for(let i=0;i<slices.length-1;i++)b+=poly([far[i],far[i+1],near[i+1],near[i]],i===2?'#7b959c':paper,1);
  b+=poly([far.at(-1),near.at(-1),[166,87,12],[166,54,12]],steel);
  b+=poly([[87,87,43],[127,87,40],[136,89,29],[78,88,29]],'#819aa0',.85)
   +ln([109,87,41],[109,88,29],1.2,ink)+ln([103,89,21],[128,89,21],.85,steel)+ln([124,86,28],[132,86,28],1.1,cream);
  for(const x of [70,145])b+=disk([x,91,14],10,'y',ink)+disk([x,92,14],5,'y',light);
  b+=ln([65,90,22],[57,88,21],1.8,terra);
  const a=p(37,34,41),c=p(43,54,12),d=p(61,90,20);
  const spline='M'+a.join(',')+' C'+(a[0]+22)+' '+(a[1]+21)+','+(c[0]-22)+' '+(c[1]+15)+','+c.join(',')+' S'+(d[0]-12)+' '+(d[1]+18)+','+d.join(',');
  b+=shape(spline,ink,3.8)+shape(spline,terra,1.8);
 }else if(id==='stock'){
  b+=plate(3,3,178,101,4,cream);
  const x0=37,y0=7,w=120,d=44;
  // Frame in back-to-front order, with neutral cartons and blank labels.
  for(const x of [x0,x0+w])b+=box(x,y0,4,5,5,117,light,steel,ink);
  for(const z of [8,46,84]){
   b+=box(x0,y0,z,w+5,d+5,4,light,steel,'#7c8f92')+ln([x0+2,y0+d+5,z+2],[x0+w+4,y0+d+5,z+2],.75,paper);
   for(const [x,y,a,l,h] of (z===8?[[43,15,43,27,25],[97,11,53,30,29]]:z===46?[[46,12,47,33,26],[99,16,48,25,19]]:[[58,15,30,28,27],[93,13,49,30,21]])){
    b+=box(x,y,z+4,a,l,h,'#e9dfc9','#ccbda5','#b4a691')+poly([[x+2,y+l,z+9],[x+a*.48,y+l,z+9],[x+a*.48,y+l,z+17],[x+2,y+l,z+17]],paper,.65,faint)+ln([x+a/2,y,z+4+h+.1],[x+a/2,y+l,z+4+h+.1],.8,terra);
   }
  }
  for(const x of [x0,x0+w])b+=box(x,y0+d,4,5,5,117,light,steel,ink);
  b+=ln([40,10,121],[159,10,121],2.5,steel)+ln([40,55,121],[159,55,121],2.5,steel)+box(5,69,4,52,25,18,light,blue,steel)+sheet(9,71,22,44,22)+ln([12,90,24],[44,90,24],.8,terra);
  b+=tube(129,77,5,15,20,6,'z',paper,blue);
  for(let i=0;i<6;i++)b+=ln([115+i*4,84,8],[115+i*4,84,22],.6,steel);
 }else if(id==='brief'){
  b+=plate(0,1,181,105,4,cream);
  function openLedger(x,y,z,w,d){
   let s=box(x-2,y-2,z,w+4,d+4,4,steel,steel,ink)+box(x,y,z+4,w,d,3,cream,'#c4b8a5','#c6bdab');
   const m=x+w/2;
   s+=poly([[x,y,z+8],[m,y,z+11],[m,y+d,z+10],[x,y+d,z+8]],paper)+poly([[m,y,z+11],[x+w,y,z+8],[x+w,y+d,z+8],[m,y+d,z+10]],paper)+ln([m,y,z+9],[m,y+d,z+9],2.1,shadow);
   for(let i=0;i<6;i++){const Y=y+14+i*9.5;s+=ln([x+8,Y,z+8.8],[m-7,Y,z+10.5],.65,faint)+ln([m+7,Y,z+10.4],[x+w-8,Y,z+8.8],.65,faint);}
   return s+ln([x+8,y+7,z+8.9],[m-8,y+7,z+10.5],1.8,steel)+ln([m+7,y+7,z+10.5],[x+w-9,y+7,z+8.8],1.8,steel);
  }
  b+=openLedger(4,17,4,121,70)+sheet(124,51,5,48,47)+box(125,53,6.8,45,3,2,paper,terra,steel);
  b+=box(138,6,5,27,34,65,steel,steel,'#46585b')+box(143,10,70,4,7,4,ink,ink,ink)+ln([143,15,74],[143,15,103],3.7)+box(155,15,70,5,6,4,sage,steel,ink);
  b+=poly([[141,40,44],[162,40,44],[162,40,58],[141,40,58]],light,.8)+ln([145,40,52],[158,40,52],.75,faint);
  for(let i=0;i<4;i++)b+=ln([142,40,30-i*4],[161,40,30-i*4],.85,cream);
  b+=circle([151,40,13],3.5,terra,.8)+ln([78,89,13],[104,65,15],6)+ln([78,89,13],[104,65,15],3.7,terra)+ln([104,65,15],[108,61,15.2],1.5);
 }else if(id==='guide'){
  b+=plate(2,1,181,103,4,cream)+box(14,14,4,75,72,2.1,cream,shadow,'#b9b2a1')+sheet(9,9,7,76,75,true)+sheet(92,30,5,74,69,true);
  b+=box(119,4,6,47,23,18,light,blue,steel)+rect(124,10,24.2,37,11,'#677d7e',steel)+rect(127,12,24.5,31,7,leaf,steel)+rect(130,13,24.7,8,5,light,steel)+rect(147,13,24.7,8,5,paper,steel)+ln([138,15,24.8],[147,15,24.8],1.2,terra)+bolts([[122,7,24.4],[163,7,24.4],[122,24,24.4],[163,24,24.4]])+box(122,7,37,41,17,4,paper,sage,steel);
  for(const X of [126,158])for(const Y of [10,21])b+=ln([X,Y,24.6],[X,Y,37],.7,terra,'stroke-dasharray="2 3"')+circle([X,Y,41.4],1.3,cream,.7);
  b+=ln([81,80,10],[111,62,12],5.5)+ln([81,80,10],[111,62,12],3.4,terra)+ln([111,62,12],[115,60,12],1.3);
 }
 const framing={line:'translate(2 -7)',quality:'translate(-4 -26) scale(1.025)',bench:'translate(-3 -12) scale(1.018)',solar:'translate(8 3) scale(.95)',ev:'translate(1 -8)',stock:'translate(25 26) scale(.84)',brief:'translate(0 -14)',guide:'translate(-4 -27) scale(1.025)'};
 const backdrop='<path d="M22 182H300" stroke="#ded7cb" stroke-width=".8" fill="none"/><path d="M28 178H293" stroke="#ded7cb" stroke-width=".5" stroke-dasharray="1 6"/><path d="M19 31v-9h9m273 157v9h-9" fill="none" stroke="#b9b8af" stroke-width=".75"/>';
 return '<svg class="advanced-map-art" viewBox="0 0 320 210" xmlns="http://www.w3.org/2000/svg" role="presentation" aria-hidden="true" focusable="false"><g>'+backdrop+'<g transform="'+framing[id]+'">'+b+'</g></g></svg>';
}
