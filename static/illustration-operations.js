'use strict';
// Fixed, hand-authored contextual illustrations; these are neither source
// data nor actual equipment states or instructions. No external resources,
// reusable SVG IDs, or user-controlled strings are inserted in the artwork.
function advancedOperationsArt(skill,n) {
 if(!['planning','handover','systems'].includes(skill)||!Number.isInteger(n)||n<0||n>3)return '';
 const c={ink:'#404a46',mid:'#6c7770',muted:'#909991',paper:'#fffdf7',cream:'#f0e9dd',floor:'#e9e3d6',edge:'#cfc7b8',blue:'#b9cbcf',light:'#dfe8e6',dark:'#78929a',steel:'#55717b',sage:'#bbc9b9',sageLight:'#dce3d6',sageDark:'#82988a',ochre:'#c4a67d',kraft:'#e5d1b3',kraftDark:'#af8e65',terra:'#ad6349',terraLight:'#d89f80',shade:'#d8cfc0'};
 const f=v=>Math.round(v*10)/10;
 const pts=a=>a.map(([x,y])=>f(x)+','+f(y)).join(' ');
 const poly=(a,fill,stroke=c.ink,sw=1.35)=>'<polygon points="'+pts(a)+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const path=(d,fill='none',stroke=c.ink,sw=1.3,extras='')=>'<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'" '+extras+'/>';
 const line=(a,stroke=c.ink,sw=1.2,dash='')=>'<polyline points="'+pts(a)+'" fill="none" stroke="'+stroke+'" stroke-width="'+sw+'" '+(dash?'stroke-dasharray="'+dash+'"':'')+'/>';
 const rect=(x,y,w,h,fill=c.paper,stroke=c.ink,sw=1.3,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const circle=(x,y,r,fill=c.paper,stroke=c.ink,sw=1.3)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const g=(body,x,y,s=1,angle=0)=>'<g transform="translate('+x+' '+y+') scale('+s+') rotate('+angle+')">'+body+'</g>';
 const shadow=(x,y,rx,ry)=>'<ellipse cx="'+x+'" cy="'+y+'" rx="'+rx+'" ry="'+ry+'" fill="'+c.shade+'" opacity=".46"/>';
 // Shallow oblique camera for readable layered engineering figures.
 function iso(ox,oy,s=1) {
  const p=(x,y,z=0)=>[ox+(x-y)*.96*s,oy+(x+y)*.39*s-z*s];
  const P=a=>a.map(v=>p(...v));
  const sf=(a,fill,stroke=c.ink,sw=1.3)=>poly(P(a),fill,stroke,sw);
  const wire=(a,stroke=c.ink,sw=1.1,dash='')=>line(P(a),stroke,sw,dash);
  function box(x,y,z,w,d,h,top=c.paper,front=c.blue,side=c.dark,sw=1.35){
   return sf([[x+w,y,z],[x+w,y+d,z],[x+w,y+d,z+h],[x+w,y,z+h]],side,c.ink,sw)+sf([[x,y+d,z],[x+w,y+d,z],[x+w,y+d,z+h],[x,y+d,z+h]],front,c.ink,sw)+sf([[x,y,z+h],[x+w,y,z+h],[x+w,y+d,z+h],[x,y+d,z+h]],top,c.ink,sw);
  }
  function ground(x,y,w,d){
   let a=sf([[x-4,y,0],[x+w,y-4,0],[x+w+5,y+d,0],[x,y+d+5,0]],c.shade,'none',0);
   a+=box(x,y,0,w,d,4,c.floor,c.edge,'#bfb5a4',1.25);
   a+=wire([[x+7,y+7,4.2],[x+w-7,y+7,4.2],[x+w-7,y+d-7,4.2],[x+7,y+d-7,4.2],[x+7,y+7,4.2]],'#c8bead',.8);
   for(let k=32;k<w-15;k+=54)a+=wire([[x+k,y+8,4.3],[x+k,y+d-8,4.3]],'#d3cbbb',.65);
   return a;
  }
  function carton(x,y,z,w,d,h,tone='kraft'){
   const t=tone==='blue'?[c.light,c.blue,c.dark]:tone==='sage'?[c.sageLight,c.sage,c.sageDark]:[c.cream,c.kraft,c.kraftDark];
   let a=box(x,y,z,w,d,h,...t);
   a+=sf([[x+w*.43,y,z+h+.1],[x+w*.55,y,z+h+.1],[x+w*.55,y+d,z+h+.1],[x+w*.43,y+d,z+h+.1]],tone==='kraft'?'#bfa37a':c.paper,'none',0);
   a+=wire([[x+w/2,y,z+h+.2],[x+w/2,y+d,z+h+.2]],c.mid,.7);
   a+=sf([[x+w*.13,y+d+.1,z+h*.22],[x+w*.49,y+d+.1,z+h*.22],[x+w*.49,y+d+.1,z+h*.52],[x+w*.13,y+d+.1,z+h*.52]],c.paper,c.mid,.7);
   a+=wire([[x+w*.19,y+d+.2,z+h*.36],[x+w*.42,y+d+.2,z+h*.36]],c.muted,.7);
   return a;
  }
  function rack(x,y,z,w=87,d=33,h=95){
   let a='';
   for(const X of [x,x+w-5])a+=box(X,y,z,5,5,h,c.light,c.dark,c.steel);
   a+=wire([[x+3,y,z+6],[x+w-3,y,z+h-4]],c.dark,1.3)+wire([[x+w-3,y,z+6],[x+3,y,z+h-4]],c.dark,1.3);
   const L=[z+3,z+h*.33,z+h*.66,z+h];
   for(let i=0;i<4;i++){
    a+=box(x,y,L[i],w,d,3,c.light,c.dark,c.steel,1.3); if(i===3)continue;
    a+=carton(x+8,y+5,L[i]+3,21,d-9,Math.min(20,h/4-2),i===1?'sage':'kraft');
    if(i!==1)a+=carton(x+33,y+5,L[i]+3,17,d-9,Math.min(18,h/4-4),'blue');
    if(i!==2)a+=carton(x+w-22,y+6,L[i]+3,15,d-11,Math.min(15,h/4-6),i===1?'blue':'kraft');
   }
   for(const X of [x,x+w-5]){
    a+=box(X,y+d-5,z,5,5,h+3,c.light,c.dark,c.steel);
    for(let k=10;k<h;k+=9)a+=wire([[X+1,y+d+.2,z+k],[X+3.6,y+d+.2,z+k]],c.steel,.7);
   }return a;
  }
  function pallet(x,y,z,w=36,d=30,h=23,tone='kraft'){
   let a=box(x,y,z,w,d,4,c.kraft,c.kraftDark,c.kraftDark,1.1);
   for(let i=0;i<3;i++)a+=wire([[x+2+i*w/3,y+1,z+4.2],[x+2+i*w/3,y+d-1,z+4.2]],c.mid,.85);
   return a+carton(x+4,y+3,z+4,w-8,d-6,h,tone);
  }
  function bench(x,y,z,w=95,d=50,h=31){
   let a='';for(const X of [x+4,x+w-10])for(const Y of [y+4,y+d-10])a+=box(X,Y,z,6,6,h,c.light,c.dark,c.steel);
   return a+box(x+6,y+d-9,z+8,w-12,3,4,c.light,c.dark,c.steel)+box(x,y,z+h,w,d,5,c.paper,c.kraft,c.kraftDark);
  }
  function conveyor(x,y,z,w=133,d=34,h=24){
   let a='';for(const X of [x+5,x+w-11])for(const Y of [y+5,y+d-11])a+=box(X,Y,z,6,6,h,c.light,c.dark,c.steel);
   a+=box(x+6,y+d-7,z+7,w-12,4,4,c.blue,c.dark,c.steel)+box(x,y,z+h,w,d,6,c.dark,c.steel,c.steel);
   for(let X=x+5;X<x+w-5;X+=9)a+=box(X,y+5,z+h+5,5,d-10,3,c.light,c.blue,c.dark,.8);
   return a+box(x,y,z+h+3,w,4,6,c.light,c.dark,c.steel)+box(x,y+d-4,z+h+3,w,4,6,c.light,c.dark,c.steel)+carton(x+21,y+7,z+h+8,23,d-14,18,'kraft')+carton(x+w-37,y+8,z+h+8,22,d-16,15,'sage');
  }
  function laptop(x,y,z,w=47,d=32){
   let a=box(x,y,z,w,d,3,c.light,c.dark,c.steel);
   a+=sf([[x+3,y+7,z+3.2],[x+w-3,y+7,z+3.2],[x+w-3,y+d-7,z+3.2],[x+3,y+d-7,z+3.2]],c.sageLight,c.mid,.8);
   for(let Y=y+11;Y<y+d-10;Y+=4)for(let X=x+6;X<x+w-7;X+=6)a+=wire([[X,Y,z+3.4],[X+3.6,Y,z+3.4]],c.dark,.7);
   const h=32,y0=y+3,y1=y-4, F=(X,Z)=>[x+X,y0+(y1-y0)*Z/h,z+3+Z];
   a+=sf([F(0,0),F(w,0),F(w,h),F(0,h)],c.steel);
   a+=sf([F(3,3),F(w-3,3),F(w-3,h-3),F(3,h-3)],c.paper,c.mid,.9);
   a+=sf([F(6,h-6),F(w-6,h-6),F(w-6,h-10),F(6,h-10)],c.blue,'none',0);
   a+=sf([F(6,7),F(16,7),F(16,h-13),F(6,h-13)],c.sageLight,'none',0);
   for(let Z=8;Z<h-12;Z+=5)a+=wire([F(20,Z),F(w-7,Z)],c.muted,.9);
   return a;
  }
  function papers(x,y,z,w=26,d=33){
   let a=box(x-1,y+1,z,w+2,d,2,c.kraft,c.ochre,c.kraftDark,.9);
   a+=sf([[x,y,z+2.2],[x+w,y,z+2.2],[x+w,y+d,z+2.2],[x,y+d,z+2.2]],c.paper,c.ink,1.08);
   a+=sf([[x+3,y+3,z+2.4],[x+w-3,y+3,z+2.4],[x+w-3,y+6,z+2.4],[x+3,y+6,z+2.4]],c.blue,'none',0);
   for(let Y=y+10;Y<y+d-4;Y+=4)a+=wire([[x+3,Y,z+2.4],[x+w-4-(Y%3),Y,z+2.4]],c.muted,.75);
   return a;
  }
  function binder(x,y,z,w=21,d=30,h=8,tone='blue'){
   const col=tone==='sage'?c.sageDark:c.steel;
   return box(x,y,z,w,d,h,col,c.paper,col,1.05)+box(x,y,z+h,w,d,2,tone==='sage'?c.sage:c.blue,tone==='sage'?c.sageDark:c.dark,col,.95)+wire([[x+4,y+d+.1,z+2],[x+w-3,y+d+.1,z+2]],c.muted,.7)+sf([[x+w+.15,y+4,z+2],[x+w+.15,y+10,z+2],[x+w+.15,y+10,z+h-1],[x+w+.15,y+4,z+h-1]],c.paper,'none',0);
  }
  function tray(x,y,z,w=34,d=26){
   return box(x,y,z,w,d,3,c.blue,c.dark,c.steel,1.05)+box(x,y,z+3,w,3,7,c.light,c.blue,c.dark,1.05)+box(x+w-3,y+3,z+3,3,d-3,7,c.light,c.blue,c.dark,1.05)+box(x,y+3,z+3,3,d-3,7,c.light,c.blue,c.dark,1.05)+papers(x+6,y+5,z+3,w-12,d-9)+wire([[x+4,y+d,z+3],[x+w-4,y+d,z+3]],c.steel,1.15);
  }
  function pv(x,y,z,w=75,d=52,tone=c.steel){
   const high=25,low=11;let a='';
   for(const X of [x+8,x+w-11]){
    a+=box(X,y+5,z,4,5,high,c.light,c.dark,c.steel,1.05)+box(X,y+d-9,z,4,5,low,c.light,c.dark,c.steel,1.05);
    a+=wire([[X+2,y+7,z+3],[X+2,y+d-6,z+low-2]],c.dark,1.15)+box(X-3,y+3,z,10,11,2,c.light,c.blue,c.dark,.9)+box(X-3,y+d-11,z,10,11,2,c.light,c.blue,c.dark,.9);
   }
   const Z=Y=>z+high+(low-high)*(Y-y)/d,F=(X,Y)=>[X,Y,Z(Y)];
   a+=sf([F(x,y),F(x+w,y),F(x+w,y+d),F(x,y+d)],c.light,c.ink,1.3)+sf([F(x+2,y+2),F(x+w-2,y+2),F(x+w-2,y+d-2),F(x+2,y+d-2)],tone,c.mid,.9);
   for(let k=1;k<7;k++){const X=x+2+(w-4)*k/7;a+=wire([F(X,y+2),F(X,y+d-2)],'#adc3c9',.85);}
   for(let k=1;k<4;k++){const Y=y+2+(d-4)*k/4;a+=wire([F(x+2,Y),F(x+w-2,Y)],'#adc3c9',.85);}
   return a+wire([F(x+w*.53,y+2),F(x+w*.53,y+d-2)],c.paper,1.45);
  }
  function cabinet(x,y,z,w=37,d=24,h=65,kind='storage'){
   let a=box(x,y,z,w,d,h,c.paper,kind==='storage'?c.sageLight:c.light,kind==='storage'?c.sageDark:c.dark),Y=y+d+.1;
   const face=(X,Z,W,H,fill,stroke=c.mid,sw=.95)=>sf([[X,Y,Z],[X+W,Y,Z],[X+W,Y,Z+H],[X,Y,Z+H]],fill,stroke,sw);
   a+=face(x+3,z+4,w-6,h-8,kind==='storage'?c.sageLight:c.light);
   if(kind==='storage'){
    for(let i=1;i<4;i++){let Z=z+i*(h-11)/4+2;a+=wire([[x+4,Y+.1,Z],[x+w-4,Y+.1,Z]],c.dark,1)+face(x+w-9,Z+2,3,4,c.dark,'none',0);}
    a+=face(x+5,z+h-17,w-10,9,c.steel)+wire([[x+8,Y+.1,z+h-13],[x+w-9,Y+.1,z+h-13]],c.sageLight,.8);
   }else{
    a+=face(x+5,z+h-22,w-10,14,c.steel)+face(x+7,z+h-19,w-14,7,c.sageLight,'none',0);
    for(let k=0;k<4;k++)a+=wire([[x+6,Y+.1,z+7+k*3],[x+w-6,Y+.1,z+7+k*3]],c.muted,.8);
   }
   a+=wire([[x+w,y+5,z+9],[x+w,y+5,z+h-9]],c.steel,.85);
   for(let j=0;j<4;j++)a+=wire([[x+w+.15,y+9,z+8+j*4],[x+w+.15,y+d-5,z+8+j*4]],c.mid,.7);
   for(const X of [x+4,x+w-5])for(const Z of [z+6,z+h-5]){const [cx,cy]=p(X,Y+.2,Z);a+=circle(f(cx),f(cy),.95,c.mid,'none',0);}
   return a;
  }
  const inverter=(x,y,z,w=25,d=20,h=42)=>cabinet(x,y,z,w,d,h,'distribution');
  return {p,P,sf,wire,box,ground,carton,rack,pallet,bench,conveyor,laptop,papers,binder,tray,pv,cabinet,inverter};
 }
 // Fixed illustrative documents with no values or pass/fail marks.
 function board(kind,w=90,h=72){
  let a=rect(2,4,w,h,c.shade,c.mid,1.1,2)+rect(0,0,w,h,c.kraft,c.ink,1.5,2)+rect(4,4,w-8,h-8,c.paper,c.ink,1.05,1)+rect(w*.32,-3,w*.36,9,c.dark,c.ink,1.2,2)+path('M11 13h'+(w-22),'none',c.mid,.85);
  if(kind==='schedule'){
   const l=20,r=w-9,t=23,b=h-11,dy=(b-t)/3,dx=(r-l)/6;
   a+=rect(l,t,r-l,b-t,c.cream,c.mid,.75);
   for(let i=1;i<6;i++)a+=path('M'+f(l+i*dx)+' '+t+'V'+b,'none','#c5bcae',.7);
   for(let i=1;i<3;i++)a+=path('M'+l+' '+f(t+i*dy)+'H'+r,'none','#c1b9ab',.8);
   for(let i=0;i<3;i++){let y=t+i*dy+3,start=l+3+i*dx*.87,width=dx*(i===1?2.3:2.8);a+=rect(9,y+1,7,3,c.muted,'none',0,1)+rect(f(start),f(y),f(width),f(Math.max(4,dy-6)),i===1?c.terraLight:c.blue,c.mid,.75,1);}
  }else if(kind==='systems'){
   const x1=11,x2=w*.42,y=24;
   a+=rect(x1,y,16,19,c.blue,c.ink,1.15,1)+path('M'+(x1+8)+' '+y+'v19 M'+x1+' '+(y+9)+'h16','none',c.mid,.8)+rect(x2,y,16,19,c.sageLight,c.ink,1.15,1)+rect(x2+4,y+3,8,7,c.steel,'none',0,1)+rect(w-28,y+1,17,17,c.cream,c.ink,1.15,1)+line([[x1+16,y+9],[x2,y+9]],c.mid,1.3,'2 2')+line([[x2+16,y+9],[w-28,y+9]],c.mid,1.3,'2 2')+path('M12 '+(h-17)+'h'+(w-24)+' M12 '+(h-12)+'h'+f(w*.43),'none',c.muted,.85);
  }else if(kind==='energy'){
   const y=h-13;
   a+=path('M12 23V'+y+'H'+(w-10),'none',c.mid,1.1)+path('M15 '+(y-5)+' Q'+f(w*.32)+' 23 '+f(w*.50)+' 29 T'+(w-12)+' '+(y-4),'none',c.dark,2.1)+path('M15 '+(y-13)+' Q'+f(w*.34)+' '+(y-4)+' '+f(w*.54)+' '+(y-19)+' T'+(w-12)+' '+(y-11),'none',c.terra,1.6,'stroke-dasharray="3 2"');
  }else{
   a+=rect(11,21,w-22,8,c.light,'none',0,1);
   for(let i=0;i<3;i++){let y=34+i*9;if(y>h-9)break;a+=rect(11,y,6,5,c.paper,c.muted,.9,1)+path('M22 '+(y+1)+'h'+(w-34-(i%2)*9)+' M22 '+(y+4)+'h'+(w-42),'none',c.muted,.9);}
   a+=path('M12 '+(h-9)+'h'+(w*.29),'none',c.terra,1.2);
  }return a;
 }
 function loupe(x,y,s=1){
  return g(circle(0,0,17,'#f7f9f2',c.ink,1.8)+circle(0,0,13,'#ecf1ed',c.dark,1.1)+path('M12 12 27 27','none',c.ink,7.5,'stroke-linecap="round"')+path('M13 13 27 27','none',c.terra,4.5,'stroke-linecap="round"')+path('M-8 -8Q-4 -12 3 -12','none',c.paper,2,'stroke-linecap="round"'),x,y,s);
 }
 function transfer(x1,y1,x2,y2,lift=19){
  return path('M'+x1+' '+y1+' Q'+(x1+x2)/2+' '+(Math.min(y1,y2)-lift)+' '+x2+' '+y2,'none',c.terra,1.6,'stroke-dasharray="4 3"')+path('M'+(x2-8)+' '+(y2-4)+' '+x2+' '+y2+' '+(x2-8)+' '+(y2+3),'none',c.terra,1.65);
 }
 function planningHero(){
  const i=iso(254,154,.96);
  let a=i.ground(-141,-63,265,117)+i.rack(-130,-56,4,85,32,93)+i.conveyor(-28,-50,4,139,37,25)+i.pallet(-55,-7,4,38,33,24,'kraft')+i.pallet(-8,3,4,36,28,21,'sage')+i.pallet(75,9,4,31,26,17,'blue');
  // Dispatch board, a schedule in context without numerical times.
  return a+shadow(433,188,57,6)+g(board('schedule',106,84),371,91,1.07,-5)+g(path('M0 25 7 0 11 2 4 27 0 31Z',c.terraLight,c.ink,1.1)+path('M0 31 1 24 4 27Z',c.ink,c.ink,.65),477,154,.95,24);
 }
 function handoverHero(){
  const i=iso(248,156,.96);
  let a=i.ground(-135,-54,260,113)+i.bench(-125,-43,4,103,51,43)+i.bench(8,-43,4,103,51,43)+i.laptop(-114,-31,52,49,32)+i.binder(-63,-35,52,28,32,6,'sage')+i.papers(-63,-30,60,27,34)+i.laptop(47,-32,52,50,32)+i.tray(14,-35,52,32,34)+i.binder(15,1,52,25,26,6,'blue');
  // Two independent workplaces; paperwork is the visual bridge.
  a+=shadow(262,201,60,7)+g(board('record',95,77),193,123,1.08,-7)+transfer(172,88,334,84,38);
  return a+g(rect(0,0,32,24,c.paper,c.ink,1.2,1)+path('M5 6h22 M5 11h18 M5 16h20','none',c.muted,.9),248,61,.9,9);
 }
 function systemsHero(){
  const i=iso(250,148,.94);
  let a=i.ground(-140,-75,264,139)+i.pv(-132,-63,4,84,51)+i.pv(-132,-7,4,84,48,'#637d8c')+i.cabinet(55,-64,4,52,34,81,'storage')+i.cabinet(9,-64,4,36,30,58,'distribution')+i.inverter(-26,-55,4,28,25,47);
  // Conceptual energy route; no connection terminals or wiring instructions.
  a+=i.wire([[-43,-16,4.8],[-14,-16,4.8],[-14,-28,4.8],[22,-28,4.8],[22,-8,4.8],[75,-8,4.8],[75,-30,4.8]],c.terra,2.2,'5 4');
  return a+shadow(388,194,61,6)+g(board('systems',112,72),345,116,1.14,-4);
 }
 function planningStage(step){
  if(step===1){
   const i=iso(214,105,.72);
   return i.ground(-46,-26,87,53)+i.pallet(-35,-15,4,33,27,21,'kraft')+i.pallet(4,-11,4,29,25,17,'sage')+shadow(93,126,69,7)+g(board('schedule',104,86),25,25,1.12,-6)+loupe(135,63,.95);
  }
  if(step===2){
   const i=iso(155,99,.82);
   return i.ground(-97,-39,188,78)+i.conveyor(-82,-27,4,143,34,25)+i.pallet(-62,20,4,34,25,19,'sage')+i.pallet(-15,14,4,34,26,17,'blue')+g(board('schedule',76,59),213,43,.86,-6);
  }
  const a=iso(78,103,.51),b=iso(223,103,.51);
  return a.ground(-51,-32,101,63)+a.pallet(-40,-20,4,32,27,23,'kraft')+a.pallet(8,-13,4,30,25,15,'sage')+b.ground(-51,-32,101,63)+b.pallet(-35,-3,4,32,27,23,'kraft')+b.pallet(9,-25,4,30,25,15,'sage')+g(board('schedule',74,54),24,21,.78,-8)+g(board('schedule',74,54),195,18,.78,5)+transfer(106,45,190,43,21);
 }
 function handoverStage(step){
  if(step===1){
   const page=(right=false)=>path('M1 3 65 0 69 76 1 79Z',c.paper,c.ink,1.3)+path('M9 10h49 M9 15h38 M9 24h48 M9 30h43 M9 36h48 M9 47h38 M9 53h44 M9 61h26','none',c.muted,.85)+rect(right?61:3,18,8,14,right?c.sage:c.blue,c.mid,.85,1)+path('M11 67h18','none',c.terra,1.2);
   return shadow(120,126,83,8)+shadow(207,122,53,6)+g(path('M0 7 65 2 73 4 141 0 145 79 74 84 1 87Z',c.kraft,c.ink,1.2)+g(page(),4,3)+g(page(true),73,2)+path('M69 4 74 83 M8 80 66 77 M79 80 136 75','none',c.mid,.9),29,31,1.10,-4)+g(board('record',68,58),209,39,.8,6)+loupe(203,79,.87);
  }
  if(step===2){
   const i=iso(134,111,.89);
   return i.ground(-73,-39,154,76)+i.bench(-68,-33,4,140,61,34)+i.laptop(-57,-23,43,65,41)+i.tray(16,-26,43,37,30)+i.binder(22,4,43,30,24,7,'sage')+g(board('record',90,70),203,39,.89,-5);
  }
  const a=iso(73,110,.78),b=iso(226,110,.78);
  return a.ground(-52,-29,103,61)+a.tray(-31,-22,4,62,41)+b.ground(-52,-29,103,61)+b.binder(-35,-18,4,38,34,9,'sage')+b.binder(-30,-18,15,37,29,7,'blue')+b.papers(-29,-16,24,32,28)+g(board('record',64,51),31,24,.88,-6)+g(board('record',64,51),214,22,.86,6)+transfer(103,52,197,47,25)+g(rect(0,0,28,22,c.paper,c.ink,1.1,1)+path('M5 5h17 M5 10h14 M5 15h17','none',c.muted,.8),139,22,.85,8);
 }
 function systemsStage(step){
  if(step===1){
   const i=iso(143,98,.77);
   return i.ground(-94,-45,180,83)+i.pv(-87,-35,4,75,55)+i.inverter(1,-29,4,27,23,42)+i.cabinet(38,-35,4,39,30,62)+i.wire([[-10,-9,4.5],[14,-9,4.5],[14,9,4.5],[54,9,4.5],[54,-7,4.5]],c.terra,1.85,'4 3')+g(board('systems',82,61),203,74,.86,-4);
  }
  if(step===2){
   const i=iso(207,112,.77);
   return i.ground(-55,-37,114,64)+i.pv(-51,-26,4,60,40)+i.cabinet(20,-26,4,33,24,45,'distribution')+shadow(86,128,60,6)+g(board('energy',112,84),25,25,1.1,-7)+loupe(135,64,.85);
  }
  const a=iso(74,108,.56),b=iso(220,108,.57);
  return a.ground(-64,-39,129,71)+a.pv(-51,-29,4,72,44)+a.inverter(28,-23,4,22,18,35)+b.ground(-62,-37,125,70)+b.pv(-55,-30,4,62,44)+b.cabinet(24,-23,4,30,23,48,'storage')+g(board('systems',69,50),23,18,.73,-5)+g(board('systems',69,50),213,18,.74,5)+transfer(106,39,194,38,23);
 }
 const hero=n===0,raw=skill==='planning'?(hero?planningHero():planningStage(n)):skill==='handover'?(hero?handoverHero():handoverStage(n)):hero?systemsHero():systemsStage(n);
 // Fixed framing after actual render/getBBox checks. Strokes keep a safe
 // margin at every edge even when a plate is embedded in a small step tab.
 const frame=hero?(skill==='planning'?[18,17,.92]:skill==='handover'?[8,3,.97]:[-27,-24,1.08]):
   skill==='handover'&&n===2?[16,4,.88]:skill==='planning'&&n===2?[7,3,.93]:[0,0,1];
 const body=g(raw,...frame);
 return '<svg class="'+(hero?'editorial-task-plate scene advanced-operation-plate':'development-step-scene advanced-operation-step')+'" xmlns="http://www.w3.org/2000/svg" data-illustration="operations" data-skill="'+skill+'" data-stage="'+n+'" viewBox="'+(hero?'0 0 520 230':'0 0 300 145')+'" role="presentation" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet"><g stroke-linecap="round" stroke-linejoin="round">'+body+'</g></svg>';
}
