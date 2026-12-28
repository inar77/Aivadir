'use strict';
// Illustrative scenes for the fixed, voluntary career exploration catalog.
// Every scene visualizes a type of activity, not the user's performance,
// a scored answer, a measured quantity, or the real state of equipment.
// The activity's complete authored wording is rendered separately in HTML.
function careerActivityArt(pathId,index){
 const ids=['process-analysis','quality-control','production-preparation','energy-monitoring','logistics-operations','technical-documentation','shift-coordination'];
 if(!ids.includes(pathId)||!Number.isInteger(index)||index<0||index>2)return '';
 const c={ink:'#43514d',mid:'#747e76',muted:'#939d93',paper:'#fffdf8',ivory:'#f1eadd',floor:'#e7dfd1',edge:'#c6beae',blue:'#b6c8cd',light:'#e0e9e7',dark:'#78929a',steel:'#557480',sage:'#bbc9b8',sageLight:'#e2e8de',sageDark:'#879b88',sand:'#e7cda9',ochre:'#bea17e',terra:'#ad654c',warm:'#d8a488',shadow:'#d8cebf'};
 const round=v=>Math.round(v*10)/10;
 const pts=a=>a.map(([x,y])=>round(x)+','+round(y)).join(' ');
 const poly=(a,fill,stroke=c.ink,sw=1.35)=>'<polygon points="'+pts(a)+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const path=(d,fill='none',stroke=c.ink,sw=1.3,extras='')=>'<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'" '+extras+'/>';
 const line=(a,stroke=c.ink,sw=1.3,dash='')=>'<polyline points="'+pts(a)+'" fill="none" stroke="'+stroke+'" stroke-width="'+sw+'" '+(dash?'stroke-dasharray="'+dash+'"':'')+'/>';
 const rect=(x,y,w,h,fill=c.paper,stroke=c.ink,sw=1.35,r=1.7)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const circle=(x,y,r,fill=c.paper,stroke=c.ink,sw=1.3)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+sw+'"/>';
 const g=(a,x,y,s=1,angle=0)=>'<g transform="translate('+x+' '+y+') scale('+s+') rotate('+angle+')">'+a+'</g>';
 const shadow=(x,y,rx,ry)=>'<ellipse cx="'+x+'" cy="'+y+'" rx="'+rx+'" ry="'+ry+'" fill="'+c.shadow+'" opacity=".60"/>';
 const arrow=(x,y,xx,yy,accent=c.terra,dash='')=>{let a=Math.atan2(yy-y,xx-x),l=7,b=.65;return line([[x,y],[xx,yy]],accent,1.8,dash)+line([[xx-l*Math.cos(a-b),yy-l*Math.sin(a-b)],[xx,yy],[xx-l*Math.cos(a+b),yy-l*Math.sin(a+b)]],accent,1.8);};
 const curve=(x,y,xx,yy,accent=c.terra)=>path('M'+x+' '+y+'Q'+(x+xx)/2+' '+(Math.min(y,yy)-16)+' '+xx+' '+yy,'none',accent,1.7,'stroke-dasharray="4 3"')+line([[xx-7,yy-5],[xx,yy],[xx-8,yy+3]],accent,1.7);
 const question=(x,y,s=1)=>g(circle(0,0,10,c.paper,c.mid,1.2)+path('M-3 -3Q-3 -8 2 -6T3 0L0 3','none',c.terra,1.65)+circle(0,6,.8,c.terra,'none',0),x,y,s);

 // Perspective objects share one shallow oblique direction and tonal faces.
 function block(x,y,w,d,h,top=c.paper,front=c.blue,side=c.dark){
  const u=d*.63,v=d*.36;
  return poly([[x+w,y],[x+w+u,y-v],[x+w+u,y-v-h],[x+w,y-h]],side)+poly([[x,y],[x+w,y],[x+w,y-h],[x,y-h]],front)+poly([[x,y-h],[x+w,y-h],[x+w+u,y-v-h],[x+u,y-v-h]],top);
 }
 function floor(x,y,w,d){
  return block(x,y,w,d,3,c.floor,c.edge,'#b7ac9a')+line([[x+5,y-3.3],[x+w-6,y-3.3],[x+w-6+d*.63,y-3.3-d*.36],[x+5+d*.63,y-3.3-d*.36],[x+5,y-3.3]],'#ccc2b2',.8);
 }
 function carton(x,y,w=37,d=24,h=26,color='sand'){
  const cols=color==='blue'?[c.light,c.blue,c.dark]:color==='sage'?[c.sageLight,c.sage,c.sageDark]:[c.ivory,c.sand,c.ochre],u=.63*d,v=.36*d;
  return block(x,y,w,d,h,...cols)+poly([[x+w*.43,y-h],[x+w*.57,y-h],[x+w*.57+u,y-h-v],[x+w*.43+u,y-h-v]],'#d2b998','none',0)+rect(x+5,y-h+7,w*.34,9,c.paper,c.mid,.8,1)+path('M'+(x+7)+' '+(y-h+10)+'h'+w*.21,'none',c.muted,.9);
 }
 function tray(x,y,w=74,d=33){return block(x,y,w,d,9,c.blue,c.dark,c.steel)+line([[x+4,y-8],[x+w-4,y-8],[x+w-4+d*.63,y-8-d*.36]],c.light,1.4);}
 function part(type,x,y,s=1){
  if(type==='ring')return g(circle(0,0,10,c.dark,c.ink,1.3)+circle(0,-2,10,c.light,c.ink,1.3)+circle(0,-2,4.7,c.paper,c.ink,1.1),x,y,s);
  if(type==='shaft')return g(path('M-13 3V-5Q-13 -10 -8 -10H12Q18 -10 18 -4V4Q18 8 12 8H-8Q-13 8 -13 3Z',c.blue,c.ink,1.3)+path('M-8 -7H11 M-6 5H10','none',c.paper,1.2)+path('M9 -8v15','none',c.mid,1),x,y,s,-12);
  return g(poly([[-11,7],[1,1],[1,-10],[13,-16],[13,-3],[-1,8]],c.dark)+poly([[-11,7],[2,12],[16,5],[13,-3],[-1,8]],c.blue)+poly([[1,-10],[13,-16],[18,-13],[6,-7]],c.light),x,y,s);
 }
 function kit(x,y,w=80,d=42){
  return tray(x,y,w,d)+part('ring',x+18,y-16,.9)+part('shaft',x+45,y-15,.72)+part('angle',x+65,y-23,.68);
 }
 function conveyor(x,y,w=119,d=24){
  let a=block(x+7,y+16,7,5,21,c.dark,c.dark,c.steel)+block(x+w-12,y+16,7,5,21,c.dark,c.dark,c.steel)+block(x,y,w,d,7,c.blue,c.steel,c.dark);
  for(let i=8;i<w-3;i+=10)a+=poly([[x+i,y-7],[x+i+5,y-7],[x+i+5+d*.63,y-7-d*.36],[x+i+d*.63,y-7-d*.36]],c.light,c.mid,.65);
  return a+line([[x,y-6],[x+w,y-6]],c.dark,2);
 }
 function station(x,y,n=0){
  let a=block(x,y,25,18,5,c.light,c.dark,c.steel);
  if(n===0)a+=block(x+6,y-5,13,9,20,c.sand,c.ochre,c.ochre);
  if(n===1)a+=block(x+5,y-5,7,7,22,c.blue,c.dark,c.steel)+block(x+5,y-27,19,7,5,c.light,c.dark,c.steel);
  if(n===2)a+=block(x+4,y-5,18,12,16,c.sageLight,c.sage,c.sageDark);
  return a;
 }
 function panel(x,y,s=1){
  let a=path('M5 26v14m29-14v14M2 40h8m21 0h8','none',c.steel,2);
  a+=poly([[0,26],[45,26],[55,0],[10,0]],c.light,c.ink,1.5)+poly([[3,24],[43,24],[52,2],[12,2]],c.steel,c.mid,1);
  for(let i=1;i<5;i++)a+=line([[3+i*8,24],[12+i*8,2]],'#b6cbd0',.85);
  for(let i=1;i<3;i++)a+=line([[3+i*3,24-i*7.3],[43+i*3,24-i*7.3]],'#b6cbd0',.85);
  return g(a,x,y,s);
 }
 function cabinet(x,y,w=31,h=42){return block(x,y,w,18,h,c.paper,c.light,c.dark)+rect(x+4,y-h+5,w-8,13,c.steel,c.ink,1,1)+rect(x+7,y-h+8,w-14,6,c.sageLight,'none',0,1)+path('M'+(x+6)+' '+(y-14)+'h'+(w-12)+'m-'+(w-12)+' 4h'+(w-12)+'m-'+(w-12)+' 4h'+(w-12),'none',c.muted,.8);}
 function document(w=72,h=83,mode='rows'){
  let a=rect(2,3,w,h,c.shadow,c.mid,1,2)+rect(0,0,w,h,c.paper,c.ink,1.4,2)+path('M8 11H'+(w-8),'none',c.mid,1.2)+rect(8,16,w-16,9,c.light,'none',0,1);
  if(mode==='ledger'||mode==='record'){
   const t=31,b=h-8;
   a+=rect(8,t,w-16,b-t,c.paper,c.mid,.85,0);
   for(let i=1;i<3;i++)a+=line([[8+(w-16)*i/3,t],[8+(w-16)*i/3,b]],c.muted,.75);
   for(let i=1;i<4;i++)a+=line([[8,t+(b-t)*i/4],[w-8,t+(b-t)*i/4]],c.muted,.75);
  }else if(mode==='check'){
   for(let y=33;y<h-8;y+=13)a+=rect(8,y,7,7,c.paper,c.mid,.95,1)+path('M21 '+(y+2)+'H'+(w-9)+' M21 '+(y+6)+'H'+(w-18),'none',c.muted,.85);
  }else{
   for(let y=33,k=0;y<h-9;y+=8,k++)a+=path('M9 '+y+'h'+(w-19-k%3*9),'none',c.muted,.95);
  }return a;
 }
 function partList(w=79,h=83,record=false){
  let a=rect(2,3,w,h,c.shadow,c.mid,1,2)+rect(0,0,w,h,c.paper,c.ink,1.35,2)+rect(7,8,w-14,10,c.light,'none',0,1);
  ['ring','shaft','angle'].forEach((type,i)=>{
   const y=30+19*i;
   a+=part(type,17,y,.45)+path('M30 '+(y-3)+'H'+(w-12)+' M30 '+(y+3)+'H'+(w-22),'none',c.muted,.9);
   if(record)a+=rect(w-15,y-4,7,7,c.paper,c.mid,.9,1);
   if(i<2)a+=path('M8 '+(y+9)+'H'+(w-8),'none',c.edge,.75);
  });return a;
 }
 function clip(w=72,h=83,mode='check'){return rect(-3,1,w+6,h+5,c.sand,c.ink,1.2,2)+document(w,h,mode)+rect(w*.32,-3,w*.36,8,c.dark,c.ink,1.1,2);}
 function loupe(x,y,s=1){return g(circle(0,0,13,'#f8f7ed',c.ink,1.6)+circle(0,0,10.2,'#e3ece6',c.dark,1.1)+path('M9 10 24 24','none',c.ink,6,'stroke-linecap="round"')+path('M10 10 23 23','none',c.terra,3.8,'stroke-linecap="round"')+path('M-6 -5q2 -5 7 -5','none',c.paper,1.6),x,y,s);}
 function pen(x,y,s=1){return g(path('M0 26 6 0 11 2 5 28 1 32Z',c.warm,c.ink,1.1)+path('M1 32 1 26 5 28Z',c.ink,c.ink,.75),x,y,s,17);}
 function calendar(w=55,h=58){
  let a=rect(1,3,w,h,c.shadow,c.mid,1.1,2)+rect(0,0,w,h,c.paper,c.ink,1.35,2)+rect(0,0,w,12,c.blue,c.ink,1.1,2)+path('M12 -3v9m'+(w-24)+' -9v9','none',c.steel,2,'stroke-linecap="round"');
  for(let row=0;row<3;row++)for(let col=0;col<4;col++)a+=rect(7+col*(w-14)/4,18+row*(h-23)/3,(w-18)/4-1,(h-27)/3-1,c.paper,c.muted,.65,.6);
  return a;
 }
 function chart(w=106,h=72,mode='bars'){
  let a=rect(2,4,w,h,c.shadow,c.mid,1.1,2)+rect(0,0,w,h,c.paper,c.ink,1.4,2)+path('M11 13H'+(w-12),'none',c.mid,1.1);
  if(mode==='bars'){
   for(let i=0;i<3;i++){let y=23+i*15;a+=rect(10,y,12,6,c.light,'none',0,1)+rect(27,y,w-38,5,c.ivory,'none',0,1)+rect(27,y,Math.round((w-38)*[.73,.54,.67][i]),5,c.dark,'none',0,1)+path('M'+(27+(w-38)*.60)+' '+(y-2)+'v9','none',c.terra,1.1,'stroke-dasharray="2 2"');}
  }else{
   a+=path('M12 23V'+(h-10)+'H'+(w-9),'none',c.mid,1);
   a+=path('M16 '+(h-18)+'Q'+round(w*.32)+' 19 '+round(w*.5)+' 27T'+(w-13)+' '+(h-20),'none',c.steel,2.1);
   a+=path('M16 '+(h-25)+'Q'+round(w*.33)+' '+(h-14)+' '+round(w*.55)+' '+(h-28)+'T'+(w-13)+' '+(h-25),'none',c.terra,1.65,'stroke-dasharray="3 2"');
  }return a;
 }
 // PROCESS ANALYSIS — times against a reference, choosing an observation
 // point, then recording observed facts. Relative lines are schematic only.
 function process(which){
  if(which===0){
   let a=shadow(73,116,55,5)+floor(17,107,94,30)+conveyor(21,83,91,20)+station(23,75,0)+station(52,75,1)+station(82,75,2);
   return a+g(chart(93,78,'bars'),136,21,.94,-4)+line([[108,57],[130,57]],c.mid,1.3,'3 3');
  }
  if(which===1){
   let a=floor(23,105,152,34)+conveyor(28,85,140,21)+station(33,76,0)+station(80,76,1)+station(130,76,2);
   a+=line([[38,32],[38,23],[158,23],[158,32]],c.mid,1.4,'3 3');
   return a+loupe(176,39,.8)+question(214,60,.85);
  }
  let a=g(chart(78,66,'bars'),18,28,1,-7)+arrow(99,55,124,55,c.mid)+g(document(89,86,'record'),131,18,.96,2);
  return a+pen(220,75,.9)+shadow(176,113,45,5);
 }
 // QUALITY — grasp tolerance, document a recorded difference, distinguish
 // samples needing a second check from the rest without assigning a result.
 function quality(which){
  if(which===0){
   let a=floor(15,94,110,30)+part('shaft',64,79,1.6);
   // Caliper silhouette with sliding jaw. The dial/number field stays blank.
   a+=g(path('M0 5H91v10H26v32H15V15H0Z',c.blue,c.ink,1.6)+path('M4 8h81 M15 15v20m10-20v17','none',c.steel,1.3)+rect(55,1,29,18,c.dark,c.ink,1.2,2)+rect(60,4,19,10,c.sageLight,'none',0,1)+path('M68 19v27H57V19','none',c.ink,2)+path('M46 8v5m6-5v5m-14-5v5m-7-5v5','none',c.mid,.7),24,21,1,-2);
   // A symbolic reference band with delimiters, no marker showing a reading.
   a+=g(rect(0,0,66,42,c.paper,c.mid,1.2,2)+rect(19,13,28,15,c.sageLight,'none',0,1)+path('M7 21h52 M19 9v23m28-23v23 M12 35h42','none',c.mid,1.2),161,45,.95,-3);
   return a;
  }
  if(which===1){
   let a=floor(19,92,91,34)+part('shaft',59,75,1.25)+part('ring',96,83,.92);
   a+=g(rect(0,0,28,17,c.paper,c.ink,1.1,1)+circle(4,4,1.2,c.paper,c.mid,.8)+path('M8 5h15 M8 9h11','none',c.muted,.9),31,42,.95,-6);
   a+=line([[43,54],[54,67]],c.mid,.9)+arrow(111,62,132,62,c.mid)+g(clip(79,86,'record'),143,17,.94,1);
   return a+pen(219,70,.85);
  }
  return floor(19,97,152,31)+tray(22,87,68,31)+tray(121,87,68,31)+part('shaft',47,67,.86)+part('ring',75,72,.72)+part('shaft',144,67,.86)+part('ring',172,72,.72)+g(document(53,56,'check'),92,14,.78,-8)+loupe(175,45,.83)+line([[102,74],[113,74]],c.mid,1.5,'3 3');
 }
 // PRODUCTION PREPARATION — kit against list, demand against availability,
 // then make a readable inspection record for the prepared kit.
 function production(which){
  if(which===0){
   return shadow(51,109,38,5)+g(clip(74,89,'check'),16,16,.91,-4)+floor(99,95,90,33)+kit(101,86,86,34)+arrow(85,57,106,57,c.mid)+part('ring',189,94,.66);
  }
  if(which===1){
   let a=g(partList(78,83),17,23,.9,-3)+carton(116,88,35,25,29,'sand')+carton(164,86,28,23,23,'sage')+part('ring',135,103,.74)+part('shaft',177,103,.78);
   a+=arrow(91,43,122,43,c.mid)+arrow(122,63,92,63,c.terra,'3 2');
   return a+path('M107 110H221','none',c.edge,.9);
  }
  return floor(16,97,109,32)+kit(22,87,97,36)+g(partList(73,86,true),149,16,.92,3)+line([[110,62],[135,62]],c.mid,1.3,'3 3')+pen(219,77,.82);
 }
 // ENERGY MONITORING — the records, not live wiring or energized equipment.
 function energy(which){
  if(which===0){
   let a=floor(14,99,101,28)+panel(15,56,.85)+panel(62,51,.85)+g(chart(100,77,'curves'),130,24,.97,-4);
   a+=circle(116,40,9,c.paper,c.mid,1.2)+path('M116 34v6l4 2','none',c.ink,1.2)+line([[51,43],[109,40]],c.mid,1.05,'3 3');
   return a;
  }
  // Schematic source, demand and data record. No value or measured balance.
  if(which===1){
   let a=panel(16,34,1.24)+cabinet(112,91,32,49)+block(184,87,28,14,24,c.paper,c.sage,c.sageDark)+path('M187 72h20m-20 5h20','none',c.mid,.9);
   a+=arrow(80,62,108,62,c.terra)+arrow(151,62,181,62,c.mid)+g(document(62,49,'ledger'),89,12,.78,0);
   a+=line([[122,55],[122,50]],c.mid,1.1,'2 2');
   return a+path('M13 109H222','none',c.edge,1.05);
  }
  return g(chart(116,86,'curves'),15,24,1.03,-4)+loupe(99,51,1.02)+g(document(70,78,'rows'),158,27,.88,2)+question(155,20,.85)+pen(221,80,.72);
 }
 // LOGISTICS — movement records with dates, compare state records to stock,
 // then plan a secondary count before changing the ledger.
 function logistics(which){
  if(which===0){
   let a=g(calendar(64,61),16,29,1,-4)+g(document(72,79,'ledger'),153,21,.96,3)+carton(90,91,32,27,24,'blue');
   a+=arrow(82,39,133,39,c.mid)+arrow(140,72,91,72,c.terra,'4 3');
   return a;
  }
  if(which===1){
   let a=g(document(70,79,'ledger'),18,24,1,-4)+floor(137,103,67,30)+carton(139,82,28,22,32,'sand')+carton(175,88,27,20,22,'blue')+arrow(92,56,126,56,c.mid)+arrow(126,75,92,75,c.terra,'3 3');
   return a+g(rect(0,0,35,18,c.paper,c.mid,1,2)+path('M8 9h7m6 0h8','none',c.mid,1.7),102,94,.85,-2);
  }
  return floor(12,95,90,31)+carton(17,81,35,24,30,'sage')+carton(59,88,30,22,21,'sand')+loupe(75,55,.94)+curve(103,46,146,43,c.mid)+g(calendar(61,56),154,18,.99,-3)+g(document(53,52,'ledger'),164,69,.80,3);
 }
 // DOCUMENTATION — order instruction steps, formulate observable criteria,
 // review the instruction and hand over a still-open matter.
 function documentation(which){
  if(which===0){
   const tile=(type)=>rect(0,0,50,73,c.paper,c.ink,1.35,2)+rect(6,7,38,10,c.light,'none',0,1)+part(type,25,35,.76)+path('M7 56H42 M7 62H35','none',c.muted,1);
   return shadow(119,109,91,5)+g(tile('ring'),15,27,1,-5)+g(tile('shaft'),92,19,1,1)+g(tile('angle'),166,27,1,4)+arrow(69,50,88,50,c.terra)+arrow(145,50,164,50,c.terra);
  }
  if(which===1){
   let a=floor(19,103,103,31)+part('angle',66,71,1.55)+loupe(88,52,.85)+arrow(116,56,137,56,c.mid)+g(clip(79,87,'check'),149,17,.92,1);
   a+=line([[154,76],[168,76]],c.terra,1.3);
   return a;
  }
  const pages=path('M0 5 38 1 43 2 82 0 85 64 43 68 2 71Z',c.sand,c.ink,1.25)+g(document(39,62),2,3,.99,-2)+g(document(39,62),43,2,.99,0)+path('M43 3V66','none',c.mid,1);
  let a=g(pages,18,29,1.02,-4)+loupe(100,50,.80)+tray(149,102,57,38)+g(document(42,50,'record'),158,51,.88,6);
  return a+curve(117,40,164,39,c.terra)+question(214,35,.80);
 }
 // SHIFT COORDINATION — distinguish sources, send a task paired with a time,
 // identify something still requiring verification (no completion claim).
 function shift(which){
  if(which===0){
   let a=g(document(68,79,'record'),16,23,.93,-3)+g(document(68,79,'record'),144,23,.93,3)+g(document(35,47,'rows'),102,52,.78,-8);
   a+=circle(88,36,9,c.sageLight,c.mid,1.1)+path('M84 36l3 3 6-7','none',c.sageDark,1.8);
   a+=question(143,36,.9)+line([[91,64],[105,64]],c.mid,1.1,'3 3')+line([[129,64],[144,64]],c.mid,1.1,'3 3');
   return a;
  }
  if(which===1){
   let a=g(clip(75,84,'rows'),18,20,.97,-4)+tray(140,106,65,41)+g(document(47,54,'rows'),153,55,.91,4)+g(calendar(54,47),151,10,.89,2)+curve(101,38,148,38,c.terra);
   return a+circle(133,75,10,c.paper,c.ink,1.4)+path('M133 68v7l4 4','none',c.ink,1.3);
  }
  let a=g(clip(92,88,'check'),30,19,1.0,-5)+loupe(119,62,1.06)+g(document(59,73,'record'),164,28,.86,3)+question(172,19,.78);
  return a+line([[140,70],[156,70]],c.mid,1.3,'3 3')+pen(220,88,.69);
 }
 const builders=[process,quality,production,energy,logistics,documentation,shift];
 const body=builders[ids.indexOf(pathId)](index);
 return '<svg class="career-activity-scene" data-career-art="'+pathId+'" data-activity-index="'+index+'" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 130" aria-hidden="true" focusable="false" role="presentation" preserveAspectRatio="xMidYMid meet"><g stroke-linecap="round" stroke-linejoin="round">'+body+'</g></svg>';
}
