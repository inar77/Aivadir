'use strict';
// Authored nonnumeric method illustrations: no readings, answers, controls,
// or live equipment state are represented.
function advancedTechnicalArt(skill,n) {
 if(!['diagnosis','precision'].includes(skill)||!Number.isInteger(n)||n<0||n>3)return '';
 const c={ink:'#34464a',thin:'#738589',paper:'#f7f3e8',white:'#fcfaf2',sand:'#e3dbc9',pale:'#d9e3df',blue:'#9cbbc6',mid:'#7899a6',dark:'#547582',sage:'#8ea49a',sagePale:'#c5d3c7',rust:'#ad694f',rustPale:'#d3a38b',shadow:'#d7d4ca'};
 const fmt=v=>Math.round(v*100)/100;
 const path=(d,fill='none',stroke=c.ink,sw=1.1,extra='')=>'<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'" '+extra+'/>';
 const poly=(ps,fill,stroke=c.ink,sw=1.05)=>'<polygon points="'+ps.map(p=>p.map(fmt).join(',')).join(' ')+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const ellipse=(x,y,rx,ry,fill,stroke=c.ink,sw=1.1)=>'<ellipse cx="'+fmt(x)+'" cy="'+fmt(y)+'" rx="'+rx+'" ry="'+ry+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const rect=(x,y,w,h,fill,stroke=c.ink,sw=1.1,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const group=(markup,transform='')=>'<g '+(transform?'transform="'+transform+'"':'')+'>'+markup+'</g>';
 const lines=(arr,stroke=c.thin,sw=.75)=>arr.map(d=>path(d,'none',stroke,sw)).join('');
 const shadow=(x,y,rx,ry)=>ellipse(x,y,rx,ry,c.shadow,'none',0);
 const floor=(x,y,w,h)=>poly([[x,y],[x+w*.48,y-h*.42],[x+w,y],[x+w*.53,y+h*.42]],c.white,c.sand,1);
 function axon(ox,oy,scale=1){
  const p=(x,y,z)=>[ox+scale*(x-y*.72),oy+scale*(x*.34+y*.56-z)];
  const P=(points,fill,stroke=c.ink,sw=1)=>poly(points.map(q=>p(...q)),fill,stroke,sw);
  const L=(a,b,stroke=c.ink,sw=1)=>path('M'+p(...a).map(fmt).join(' ')+'L'+p(...b).map(fmt).join(' '),'none',stroke,sw);
  const box=(x,y,z,w,d,h,top=c.white,face=c.blue,side=c.dark)=>P([[x,y+d,z],[x+w,y+d,z],[x+w,y+d,z+h],[x,y+d,z+h]],face)+P([[x+w,y,z],[x+w,y+d,z],[x+w,y+d,z+h],[x+w,y,z+h]],side)+P([[x,y,z+h],[x+w,y,z+h],[x+w,y+d,z+h],[x,y+d,z+h]],top);
  return {p,P,L,box};
 }
 function sheet(x,y,s,kind='process',rotation=-7){
  let body=rect(4,4,91,62,c.sand,c.thin,.7,1)+rect(0,0,91,62,c.white,c.ink,1.05,1)+rect(7,7,77,6,c.pale,'none',0)+path('M10 10h40','none',c.ink,1.4);
  if(kind==='process'){
   body+=lines(['M9 35H81','M16 20V43','M39 20V43','M63 20V43'],c.thin,.65)+rect(12,25,11,14,c.blue)+rect(35,25,11,14,c.sagePale)+rect(59,25,11,14,c.blue)+path('M23 32h12m11 0h13','none',c.ink,1)+lines(['M9 49H56','M9 54H75']);
  }else if(kind==='measure'){
   body+=path('M13 21H69V40H13Z','none',c.mid,1)+path('M13 30H77','none',c.ink,.8)+lines(Array.from({length:9},(_,i)=>'M'+(15+i*7)+' 30v'+(i%2?7:4)))+lines(['M13 20v-3m56 3v-3','M9 49H63','M9 54H74']);
  }else{
   body+=lines(['M9 18H82','M9 25H82','M9 32H82','M9 39H82','M9 46H82','M9 53H82','M27 18V53','M55 18V53'],c.mid,.85)+rect(29,20,20,3,c.pale,'none',0)+rect(57,27,19,3,c.sand,'none',0)+rect(31,35,15,3,c.pale,'none',0);
  }
  return group(body,'translate('+x+' '+y+') rotate('+rotation+' 45 32) scale('+s+')');
 }
 function loupe(x,y,s=1){
  return group(path('M17 16 39 38','none',c.ink,8)+path('M18 17 38 37','none',c.rust,5)+ellipse(0,0,23,23,c.white,c.dark,2)+ellipse(0,0,18.5,18.5,c.pale,c.ink,.9)+path('M-16 -3Q-14 -14 -5 -16','none',c.white,2.1)+path('M-12 8 7 -10 M-8 12 11 -7','none',c.blue,.75),'translate('+x+' '+y+') scale('+s+')');
 }
 function joint(x,y,r){
  return ellipse(x+2,y+2,r,r,c.dark,c.ink,1.1)+ellipse(x,y,r,r,c.rustPale,c.ink,1.3)+ellipse(x,y,r*.63,r*.63,c.blue,c.ink,1)+ellipse(x,y,r*.34,r*.34,c.white,c.dark,.9)+ellipse(x,y,1.5,1.5,c.ink,'none',0)+lines(['M'+(x-r*.82)+' '+y+'h3','M'+(x+r*.82)+' '+y+'h-3','M'+x+' '+(y-r*.82)+'v3','M'+x+' '+(y+r*.82)+'v-3'],c.ink,.7);
 }
 function link(a,b,w1,w2){
  const [x,y]=a,[X,Y]=b,dx=X-x,dy=Y-y,len=Math.hypot(dx,dy),nx=-dy/len,ny=dx/len;
  const p=(x,y,w)=>[x+nx*w,y+ny*w];
  const verts=[p(x,y,w1),p(X,Y,w2),p(X,Y,-w2),p(x,y,-w1)];
  return poly(verts.map(([a,b])=>[a+3,b+3]),c.dark,c.ink,1.1)+poly(verts,c.rustPale,c.ink,1.3)+poly([p(x,y,w1*.72),p(X,Y,w2*.72),p(X,Y,w2*.16),p(x,y,w1*.16)],c.rust,c.rust,.65)+path('M'+fmt(x+nx*w1*.22)+' '+fmt(y+ny*w1*.22)+'L'+fmt(X+nx*w2*.22)+' '+fmt(Y+ny*w2*.22),'none',c.paper,.85);
 }
 function lineStation(s=1,tx=0,ty=0,variation=0){
  // One coherent cell, one projection. Blank instrument housing and fixtures.
  const A=axon(71,142,.80); const {p,P,L,box}=A;
  const point=coords=>p(...coords).map(fmt);
  let a=shadow(173,190,130,13)+P([[-8,-15,-2],[258,-15,-2],[258,92,-2],[-8,92,-2]],c.white,c.sand,.8);
  for(let i=12;i<258;i+=32)a+=L([i,-14,-1],[i,91,-1],c.sand,.55);
  for(let j=10;j<91;j+=25)a+=L([-8,j,-1],[258,j,-1],c.sand,.55);
  a+=box(12,-2,0,47,25,9,c.blue,c.mid,c.dark)+box(16,1,9,38,19,72,c.pale,c.blue,c.dark);
  a+=P([[20,20,77],[46,20,77],[46,20,63],[20,20,63]],c.dark)+P([[23,20.2,74],[43,20.2,74],[43,20.2,67],[23,20.2,67]],c.pale,c.ink,.65);
  a+=box(86,-23,0,50,30,10,c.blue,c.mid,c.dark);
  const [x0,y0]=point([111,-8,10]);
  a+=ellipse(x0,y0-4,17,8,c.dark,c.ink)+rect(x0-17,y0-21,34,17,c.blue,c.ink)+ellipse(x0,y0-21,17,8,c.pale,c.ink);
  // Conveyor legs, lower tie braces and cylindrical rollers.
  for(const x of [65,142,232])for(const y of [34,76])a+=box(x,y,0,5,5,32,c.blue,c.mid,c.dark)+box(x-3,y-3,0,11,11,2,c.pale,c.blue,c.dark);
  for(const y of [35,78])a+=box(65,y,11,172,3,3,c.blue,c.mid,c.dark);
  a+=box(59,31,31,187,52,9,c.pale,c.mid,c.dark);
  for(let x=62;x<243;x+=9){a+=box(x,34,40,5,44,2,c.white,c.blue,c.mid)+L([x+2,37,42.2],[x+2,75,42.2],c.thin,.55);}
  for(const y of [29,80])a+=box(58,y,35,189,4,10,c.blue,c.mid,c.dark);
  for(const x of variation?[81,182]:[101,198]){
   a+=box(x,46,43,33,23,7,c.sagePale,c.sage,c.mid)+box(x+8,50,50,17,14,9,c.white,c.pale,c.blue);
   const [px,py]=point([x+16,57,60]);a+=ellipse(px,py,4.1,2.2,c.dark,c.ink,.8);
  }
  const shoulder=[x0,y0-28],elbow=[x0-(variation?30:20),y0-(variation?79:84)],wrist=[x0+(variation?38:52),y0-(variation?109:90)],tip=[x0+73,y0-(variation?63:47)];
  a+=link(shoulder,elbow,13,10)+link(elbow,wrist,11,8)+link(wrist,tip,8,6);
  a+=path('M'+(shoulder[0]-10)+' '+(shoulder[1]-3)+' Q'+(elbow[0]-22)+' '+(elbow[1]-4)+' '+(elbow[0]-7)+' '+(elbow[1]-15)+' T'+(wrist[0]+4)+' '+(wrist[1]-10),'none',c.dark,2.4);
  a+=joint(...shoulder,13)+joint(...elbow,12)+joint(...wrist,9)+joint(...tip,6);
  a+=path('M'+tip[0]+' '+(tip[1]+6)+'v11m-9 0h18m-18 0v9m18-9v9','none',c.ink,4)+path('M'+(tip[0]-9)+' '+(tip[1]+17)+'v9m18-9v9','none',c.blue,2);
  a+=lines(Array.from({length:8},(_,i)=>'M'+(88+i*3)+' 186l8 -3'),c.thin,.55);
  return group(a,'translate('+tx+' '+ty+') scale('+s+')');
 }
 function workpiece(x,y,s=1,variant=0){
  const bodyW=variant===1?52:variant===2?65:59;
  const q=axon(0,0,1); let art=shadow(21,27,39,7)+q.box(0,0,0,bodyW,23,8,c.sagePale,c.sage,c.mid);
  const [cx,cy]=q.p(bodyW*.53,11,8); art+=ellipse(cx,cy,10,5,c.dark,c.ink,1)+ellipse(cx-1,cy+1,7,3.3,c.paper,c.thin,.8);
  for(let i=6;i<bodyW-5;i+=5) art+=q.L([i,23,0],[i+3,23,4],c.thin,.55);
  return group(art,'translate('+x+' '+y+') scale('+s+')');
 }
 function caliper(x,y,s=1,rotation=-7){
  // Nonnumeric vernier-style instrument. No scale values or reading.
  let a=path('M15 50 220 50 220 71 15 71Z',c.dark,c.ink,1.05)+path('M12 47 217 47 217 66 12 66Z',c.blue,c.ink,1.3)+path('M12 47H217V52H12Z',c.white,c.thin,.75)+path('M12 66H217V70H12Z',c.dark,c.ink,.9);
  a+=path('M15 52V20L24 12H34V27L25 35V50Z',c.dark,c.ink,.9)+path('M15 71V112H26L33 101V82L26 76V71Z',c.dark,c.ink,.9)+path('M12 50 12 19 21 9 31 9 31 24 22 32 22 47Z',c.blue,c.ink,1.4)+path('M12 69V109H23L30 98V79L23 73V69Z',c.blue,c.ink,1.4)+path('M12 50V19L21 9M12 74V109','none',c.white,1.1);
  for(let i=0;i<32;i++)a+=path('M'+(36+i*5.45)+' 55v'+(i%5===0?8:i%2===0?5:3.2),'none',c.ink,i%5===0?.8:.55);
  a+=path('M99 46H146L154 51V75L146 80H99Z',c.dark,c.ink,.9)+path('M96 43H143L151 48V72L143 77H96Z',c.pale,c.ink,1.4)+rect(102,50,37,15,c.white,c.mid,1,1)+path('M104 60H137','none',c.ink,.9);
  for(let i=0;i<10;i++)a+=path('M'+(105+i*3.4)+' 60v'+(i%3===0?4:2.5),'none',c.dark,.65);
  a+=path('M111 43V31L102 25V11H113L121 23V43Z',c.pale,c.ink,1.4)+path('M111 77V91L104 100V109H115L123 94V77Z',c.pale,c.ink,1.4)+path('M112 78V94L105 101','none',c.white,1.2);
  a+=ellipse(146,72,8,8,c.dark,c.ink,1)+ellipse(145,70,6,6,c.rustPale,c.ink,.9)+lines(['M143 66v7','M146 65v8','M149 66v6'],c.ink,.65);
  a+=ellipse(115,43,5,5,c.mid,c.ink,1)+path('M111 43h8','none',c.white,.9);
  return group(a,'translate('+x+' '+y+') rotate('+rotation+' 114 61) scale('+s+')');
 }
 function bench(x,y,s=1){
  const q=axon(x,y,s);let a=q.box(0,0,0,194,88,7,c.white,c.blue,c.dark);
  for(let i=12;i<190;i+=13)a+=q.L([i,88,0],[i+6,88,7],c.thin,.55);
  a+=q.L([0,5,7.2],[194,5,7.2],c.sand,.75)+q.L([4,84,7.2],[190,84,7.2],c.sand,.75);
  return a;
 }
 let artwork='';
 if(skill==='diagnosis'){
  if(n===0){
   artwork=path('M33 205H490','none',c.sand,1.1)+floor(39,170,434,95)+lineStation(1.02,120,-44)+sheet(31,130,1.16,'process',-10)+path('M125 131Q153 115 185 116','none',c.thin,.9,'stroke-dasharray="3 3"')+path('M127 131l7-1-3-5','none',c.thin,.9);
  }else if(n===1){
   artwork=floor(19,111,260,48)+sheet(32,43,1.34,'process',-8)+sheet(125,29,.92,'table',7)+loupe(161,65,1.02)+path('M39 124h209','none',c.sand,.75);
  }else if(n===2){
   artwork=floor(16,110,267,59)+lineStation(.59,66,-16)+sheet(21,83,.78,'table',-12);
  }else{
   artwork=floor(9,113,282,42)+lineStation(.435,7,30,0)+lineStation(.435,143,29,1)+path('M120 32Q149 12 179 33','none',c.rust,1.55)+path('M172 25l8 9-11-1','none',c.rust,1.55)+sheet(104,88,.82,'table',0);
  }
 }else{
  if(n===0){
   artwork=floor(20,178,479,114)+bench(161,87,1.08)+sheet(360,118,1.28,'measure',9)+workpiece(180,147,1.12)+caliper(65,13,1.60,-8)+path('M345 121Q374 102 400 103','none',c.thin,.9,'stroke-dasharray="3 3"');
  }else if(n===1){
   artwork=floor(17,114,264,49)+sheet(25,56,1.2,'measure',-10)+caliper(58,1,.95,0)+loupe(186,61,.96);
  }else if(n===2){
   artwork=floor(13,116,270,42)+bench(78,50,.79)+workpiece(57,86,.79)+caliper(42,0,1.02,-4)+sheet(191,72,.69,'table',9);
  }else{
   artwork=floor(12,110,278,55)+bench(68,53,.76)+workpiece(50,86,.59,0)+workpiece(117,86,.59,1)+workpiece(182,86,.59,2)+sheet(142,12,1.03,'table',9)+caliper(35,8,.56,-12)+path('M103 32Q123 20 142 30','none',c.rust,1.6)+path('M136 24l7 7-9-1','none',c.rust,1.6);
  }
 }
 if(n>0)artwork=group(artwork,'translate(6 3) scale(.96)');
 else if(skill==='precision')artwork=group(artwork,'translate(15 10) scale(.94)');
 const cls=n===0?'editorial-task-plate scene':'development-step-scene';
 return '<svg xmlns="http://www.w3.org/2000/svg" class="'+cls+' advanced-technical-art" viewBox="0 0 '+(n===0?'520 230':'300 145')+'" aria-hidden="true" focusable="false"><g stroke-linecap="round" stroke-linejoin="round">'+artwork+'</g></svg>';
}
