'use strict';
// Aivadir editorial exercise plates. All shapes drawn locally as vector paths.
// These are not measurements, answers, actual interfaces or wiring diagrams.
// Unlike the general ability illustrations, these plates show the subject of
// three specific exercises: energy allocation, kit preparation, instructions.
function exerciseIllustration(id,stage=0){
 if(!['ev','bench','guide'].includes(id)||!Number.isInteger(stage)||stage<0||stage>3)return '';
 const c={ink:'#394541',mid:'#64736c',pencil:'#98a49a',white:'#faf8f0',paper:'#f4f0e5',sand:'#e2d7c3',kraft:'#c3ae8b',shadow:'#d3cfc0',blue:'#9eb7c0',blueLight:'#d4e0e0',steel:'#507180',sage:'#aebda8',sageLight:'#e2e8d9',dark:'#526961',terra:'#a65d44',clay:'#d9a88c',charcoal:'#394548'};
 const f=v=>Math.round(v*10)/10;
 const pts=a=>a.map(p=>p.map(f).join(',')).join(' ');
 const path=(d,fill='none',s=c.ink,w=1.35,attrs='')=>`<path d="${d}" fill="${fill}" stroke="${s}" stroke-width="${w}" ${attrs}/>`;
 const poly=(a,fill,s=c.ink,w=1.35)=>`<polygon points="${pts(a)}" fill="${fill}" stroke="${s}" stroke-width="${w}"/>`;
 const line=(a,s=c.mid,w=1,dash='')=>`<polyline points="${pts(a)}" fill="none" stroke="${s}" stroke-width="${w}" ${dash?`stroke-dasharray="${dash}"`:''}/>`;
 const rect=(x,y,w,h,fill=c.white,s=c.ink,sw=1.1,r=0)=>`<rect x="${f(x)}" y="${f(y)}" width="${f(w)}" height="${f(h)}" rx="${r}" fill="${fill}" stroke="${s}" stroke-width="${sw}"/>`;
 const ell=(x,y,rx,ry,fill=c.white,s=c.ink,sw=1.15)=>`<ellipse cx="${f(x)}" cy="${f(y)}" rx="${rx}" ry="${ry}" fill="${fill}" stroke="${s}" stroke-width="${sw}"/>`;
 const g=(a,x=0,y=0,s=1,angle=0)=>`<g transform="translate(${x} ${y}) scale(${s}) rotate(${angle})">${a}</g>`;
 const shadow=(x,y,rx,ry)=>ell(x,y,rx,ry,c.shadow,'none',0);
 const strokeSketch=(list,s=c.pencil,w=.65)=>list.map(d=>path(d,'none',s,w)).join('');
 const arrow=(x,y,X,Y,s=c.terra,dash='')=>{let a=Math.atan2(Y-y,X-x),l=7;return line([[x,y],[X,Y]],s,1.8,dash)+line([[X-l*Math.cos(a-.58),Y-l*Math.sin(a-.58)],[X,Y],[X-l*Math.cos(a+.58),Y-l*Math.sin(a+.58)]],s,1.8);};
 const curve=(x,y,X,Y,cy)=>{const a=Math.atan2(Y-cy,X-(x+X)/2),l=7;return path(`M${x} ${y} Q${(x+X)/2} ${cy} ${X} ${Y}`,'none',c.terra,1.65,'stroke-dasharray="5 4"')+line([[X-l*Math.cos(a-.55),Y-l*Math.sin(a-.55)],[X,Y],[X-l*Math.cos(a+.55),Y-l*Math.sin(a+.55)]],c.terra,1.65);};
 // Deliberately non-numeric planning leaves: ruled schedule slots/blank table
 // only. No actual totals, plotted readings, part quantities or record IDs.
 function paper(w=110,h=91,type='table'){
  let a=path(`M4 5H${w+3}V${h+4}H4Z`,c.shadow,c.mid,.65)+path(`M0 0H${w-10}l10 10v${h-10}H0Z`,c.white,c.ink,1.45)+path(`M${w-10} 0v10h10`,c.sand,c.mid,.9)+path(`M10 10h${w*.43}M10 16h${w*.32}`,'none',c.mid,1.4);
  if(type==='schedule'){
   const left=10,right=w-10,top=26,bottom=h-14,div=(bottom-top)/3,col=(right-left)/4;
   a+=rect(left,top,right-left,bottom-top,c.paper,c.mid,.85);
   for(let i=1;i<4;i++)a+=path(`M${f(left+i*col)} ${top}V${bottom}`,'none',c.pencil,.65);
   for(let i=1;i<3;i++)a+=path(`M${left} ${f(top+i*div)}H${right}`,'none',c.pencil,.65);
   a+=strokeSketch([`M${left+3} ${top+5}h${col*.43}`,`M${right-12} ${bottom+5}h9`],c.mid,.85);
  }else if(type==='notes'){
   a+=strokeSketch([`M9 29q18 -2 31 0t${w-56} 0`,`M9 36q29 1 43 -1`,`M9 48h${w*.53}`,`M9 55h${w*.72}`,`M9 64q14 -2 27 0`,`M9 ${h-12}h${w*.56}`],c.mid,1.15)+path(`M${w-38} 41l8 6 9 -9`,'none',c.terra,1.25);
  }else{
   const bottom=h-13;
   a+=rect(9,24,w-18,bottom-24,c.paper,c.mid,.8)+rect(9,24,w-18,8,c.blueLight,'none',0);
   const lines=3,dy=(bottom-32)/lines;
   for(let i=0;i<lines;i++)a+=path(`M9 ${f(32+i*dy)}H${w-9}`,'none',c.mid,.75);
   a+=path(`M${w*.48} 24V${bottom}M${w*.70} 24V${bottom}`,'none',c.mid,.75)+path(`M10 ${h-7}h${w*.32}`,'none',c.terra,1.25);
  }
  return a;
 }
 function pencil(x,y,s=1,rot=36){return g(poly([[0,0],[4,-3],[8,0],[8,54],[4,62],[0,54]],c.kraft,c.ink,1.05)+poly([[0,2],[4,1],[4,54],[0,54]],c.clay,c.mid,.65)+poly([[0,54],[8,54],[4,62]],c.sand,c.ink,.75)+poly([[2.6,58],[5.4,58],[4,62]],c.ink,'none',0)+path('M4 3v48','none',c.white,.7),x,y,s,rot);}
 function pvRoof(){
  // Building, one roof plane fitted with a module array, secondary wall plane.
  let a=shadow(114,160,108,10)+poly([[6,140],[149,176],[232,128],[93,93]],c.paper,c.pencil,.9);
  const wall=[[22,80],[139,111],[139,159],[22,128]],end=[[139,111],[214,69],[214,116],[139,159]];
  a+=poly(wall,c.sand,c.ink,1.45)+poly(end,c.sageLight,c.ink,1.45)+poly([[22,80],[70,20],[186,51],[139,111]],c.steel,c.ink,1.55)+poly([[70,20],[214,69],[186,51]],c.steel,c.ink,1.3)+poly([[139,111],[186,51],[214,69]],c.blue,c.ink,1.4);
  // PV cell grid projected in roof coordinates (surface, not actual output).
  const p=(u,v)=>[69+116*u-46*v,24+30*u+58*v];
  const q=(u,v,du,dv)=>[p(u,v),p(u+du,v),p(u+du,v+dv),p(u,v+dv)];
  for(let col=0;col<2;col++)for(let row=0;row<2;row++){
   let u=.045+col*.466,v=.046+row*.443;
   a+=poly(q(u,v,.43,.407),c.blueLight,c.ink,.8)+poly(q(u+.012,v+.013,.406,.381),'#466c7a',c.mid,.55);
   for(let j=1;j<5;j++)a+=line([p(u+.012+j*.406/5,v+.013),p(u+.012+j*.406/5,v+.394)],'#abbec0',.55);
   for(let j=1;j<3;j++)a+=line([p(u+.012,v+.013+j*.381/3),p(u+.418,v+.013+j*.381/3)],'#abbec0',.55);
  }
  a+=line([[21,81],[139,112],[215,69]],c.ink,2.1)+line([[22,84],[139,115],[214,73]],c.white,.8)+path('M22 124 139 155 214 112','none',c.mid,1.0);
  // Windows and a door give unmistakably occupied-building context.
  const facade=(x,y,w,h,fill=c.blueLight,odd=false)=>poly([[x,y],[x+w,y+w*.267],[x+w,y+w*.267+h],[x,y+h]],fill,c.ink,.95)+line([[x+w/2,y+w*.134],[x+w/2,y+w*.134+h]],c.mid,.7)+(odd?line([[x,y+h/2],[x+w,y+w*.267+h/2]],c.white,.75):'');
  a+=facade(34,94,34,19,c.blueLight,true)+facade(77,106,38,19,c.blueLight,true)+poly([[170,106],[197,91],[197,125],[170,140]],c.dark,c.ink,1.1)+poly([[174,108],[193,98],[193,111],[174,122]],c.blueLight,c.mid,.8)+line([[175,128],[180,125]],c.white,1.1);
  a+=strokeSketch(Array.from({length:11},(_,i)=>`M${27+i*10} ${f(127+i*2.7)}l5 -3`),c.pencil,.65)+strokeSketch(['M147 147l7 -4m-2 -2 7 -4m40 -24 7 -4','M33 87l9 2 M74 96l18 5','M146 115 207 79'],c.mid,.65);
  return a;
 }
 function evCar(){
  // Generic electric hatchback, a distinct silhouette with inset window,
  // wheel arches, tyre contact and adjacent non-operational charging object.
  let a=shadow(117,84,108,10)+path('M26 50Q11 56 13 68L16 76H40Q48 56 60 59T83 78H164Q172 57 190 58T211 75L229 70L233 51 214 40 170 34 145 14Q135 5 113 8L81 12 55 31 34 39Z',c.blueLight,c.ink,1.65);
  a+=path('M14 64 43 63Q46 51 63 52T83 70L169 68Q178 49 192 51T215 67L231 61V72L211 79 208 74H83L79 80H40L39 75 17 75Z',c.blue,c.ink,1.1);
  a+=path('M55 32 80 13 114 9 145 14 169 34 135 36 83 36Z',c.sageLight,c.ink,1.2)+path('M62 31 83 15 108 12 111 33 83 34Z',c.steel,c.ink,.95)+path('M115 12 144 17 163 33 118 34Z',c.steel,c.ink,.95);
  a+=path('M117 16 132 18 153 29','none',c.white,1.55)+path('M68 29 85 17 97 15','none',c.blueLight,1.15)+path('M110 36 111 65M163 35 159 64M51 40 164 39 205 45','none',c.mid,.95);
  a+=path('M82 43h10m54 0h9','none',c.ink,1.3)+path('M198 42 220 49 217 53 198 47Z',c.white,c.mid,.8)+path('M18 54 28 48 34 50 31 55Z',c.clay,c.ink,.8)+path('M218 58h13M221 62h9','none',c.mid,.75);
  for(const [x,y] of [[61,72],[190,72]]){
   a+=ell(x+1.6,y+1.6,18,18,c.dark,c.ink,1.05)+ell(x,y,16,16,c.charcoal,c.ink,1.3)+ell(x,y,10.6,10.6,c.steel,c.ink,.95)+ell(x,y,7.3,7.3,c.blueLight,c.mid,.8)+ell(x,y,2.3,2.3,c.dark,c.ink,.75);
   for(let j=0;j<5;j++){let t=j*Math.PI*2/5; a+=line([[x+2.6*Math.cos(t),y+2.6*Math.sin(t)],[x+7*Math.cos(t),y+7*Math.sin(t)]],c.mid,.9);}
   a+=path(`M${x-13} ${y-8}q6 -7 13 -7`,'none',c.pencil,.85);
  }
  a+=strokeSketch(['M96 62h42','M88 64l61 -1','M210 59l12 -1','M37 43l18 -6','M175 39l26 7'],c.mid,.65);
  // charging-port indication is pictorial, without terminals, cable layout or
  // a claimed electrical state; it simply distinguishes the electric vehicle.
  a+=rect(32,43,9,7,c.sageLight,c.ink,.9,1);
  return a;
 }
 function chargePost(){return shadow(10,61,15,4)+poly([[2,55],[19,55],[25,51],[8,50]],c.sand,c.ink,.9)+poly([[7,10],[21,10],[21,52],[7,52]],c.blueLight,c.ink,1.2)+poly([[21,10],[25,7],[25,49],[21,52]],c.steel,c.ink,1.05)+poly([[7,10],[11,7],[25,7],[21,10]],c.white,c.mid,.9)+rect(10,16,8,11,c.dark,c.ink,.7,1)+path('M11 20h6','none',c.blueLight,.8)+path('M13 29v15','none',c.mid,.8)+path('M26 17q14 6 9 26q-2 6 -4 3','none',c.ink,1.6);}
 function energyHero(){
  let a=path('M23 207Q170 216 284 205T494 208','none',c.pencil,.7)+g(pvRoof(),25,3,1.12)+path('M253 139 493 139 498 199 268 205Z',c.sand,c.pencil,.8)+line([[266,193],[493,187]],c.white,1.2)+strokeSketch(['M277 199h23m20 0h23m26 -2h29m28 -2h34','M277 144l208 -2'],c.pencil,.65);
  a+=g(chargePost(),249,90,1.12)+g(evCar(),274,94,.88)+g(paper(102,81,'schedule'),147,142,.84,-8)+pencil(218,160,.70,39);
  // A subtle conceptual progression from the building context to the planning
  // page; no invented flow values or asserted electrical connection.
  a+=curve(124,155,183,143,120)+curve(232,153,287,125,105);
  return a;
 }
 // A perspective parts mat, the repeating cavities convey organization, not
 // actual inventory. Each enlarged component is a representative type only.
 function washer(){return ell(0,7,26,13,c.dark,c.ink,1.15)+path('M-26 0v7c0 7 11 13 26 13s26-6 26-13V0',c.blue,c.ink,1.1)+ell(0,0,26,13,c.blueLight,c.ink,1.2)+ell(0,0,12,6,c.steel,c.ink,.9)+ell(0,1.5,9.5,3.8,c.paper,c.mid,.75)+strokeSketch(['M-23 8l4 4m3 -3 4 5m3 -4 4 6m5 -6 3 6m6 -7 2 4m6 -8v4'],c.mid,.65)+path('M-22 -3Q-9 -12 7 -10','none',c.white,1.25);}
 function sleeve(){return path('M-24 -20v40c0 9 11 15 24 15s24-6 24-15v-40',c.blue,c.ink,1.4)+ell(0,-20,24,14,c.blueLight,c.ink,1.35)+ell(0,-20,14,8,c.steel,c.ink,1)+ell(0,-18,11,5,c.paper,c.mid,.75)+path('M-24 14Q0 28 24 14','none',c.mid,.85)+strokeSketch(Array.from({length:7},(_,i)=>`M${-21+i*6} 5v${12+(i%3)*2}`),c.mid,.65)+path('M-19 -9v22M-19 -14Q-9 -21 3 -23','none',c.white,1.15);}
 function axle(){return path('M-8 -42 8 -42 8 36Q0 42 -8 36Z',c.steel,c.ink,1.15)+path('M-12 -26 12 -26 12 27Q0 34 -12 27Z',c.blue,c.ink,1.35)+ell(0,-42,8,4,c.blueLight,c.ink,.9)+ell(0,-26,12,6,c.blueLight,c.ink,1)+path('M-8 -18v40M9 -21v45','none',c.white,1.0)+path('M-10 21Q0 26 10 21','none',c.mid,.9)+strokeSketch(['M-7 29v5','M-4 30v5','M5 30v5'],c.mid,.65);}
 function tray(){
  let a=poly([[0,33],[140,52],[187,16],[47,-3]],c.kraft,c.ink,1.4)+poly([[0,33],[140,52],[140,62],[0,44]],c.sand,c.ink,1.1)+poly([[140,52],[187,16],[187,27],[140,62]],c.mid,c.ink,1.1)+poly([[0,27],[140,46],[187,10],[47,-9]],c.sage,c.ink,1.35)+poly([[8,26],[138,43],[175,13],[47,-4]],c.sageLight,c.mid,.95)+poly([[12,21],[138,38],[172,11],[47,-5]],c.paper,c.mid,.8);
  // Generic separators, no cells corresponding to real per-kit quantities.
  a+=poly([[9,24],[47,-4],[47,2],[16,25]],c.dark,c.mid,.6)+poly([[47,-4],[175,13],[168,19],[47,2]],c.blue,c.mid,.65)+poly([[16,25],[138,42],[138,36],[23,20]],c.sand,c.mid,.65)+poly([[138,42],[175,13],[168,19],[138,36]],c.blue,c.mid,.65)+poly([[82,30],[87,31],[122,5],[117,4]],c.blue,c.mid,.8)+poly([[82,30],[117,4],[117,10],[82,36]],c.dark,c.mid,.65)+path('M17 25 139 41','none',c.white,1.15)+strokeSketch(['M7 39l5 3m10 -1 5 3m12 -1 5 3m13 -1 5 3m14 -1 5 3m15 -1 5 3','M146 51l7 -5m1 4 7 -5m1 4 8 -6'],c.pencil,.65);
  a+=path('M39 13l25 3m27 -1 27 3','none',c.pencil,.75,'stroke-dasharray="4 3"');
  return a;
 }
 function kitHero(){
  let a=shadow(271,205,202,9)+poly([[25,96],[335,190],[494,101],[181,19]],c.sand,c.ink,1.5)+poly([[25,96],[335,190],[335,202],[25,108]],c.kraft,c.ink,1.15)+poly([[335,190],[494,101],[494,112],[335,202]],c.mid,c.ink,1.15)+poly([[42,95],[335,180],[478,101],[183,25]],c.sageLight,c.mid,.9);
  a+=strokeSketch(Array.from({length:13},(_,i)=>`M${35+i*22} ${f(105+i*6.7)}l7 -4`),c.mid,.6)+line([[42,95],[335,180],[478,101]],c.white,1.1);
  a+=g(tray(),180,48,.84)+g(tray(),259,105,.84);
  // Exploded representative parts outside the kit cavities; they are symbols
  // of types, never counted contents of a kit or the exercise's answer.
  a+=g(axle(),113,102,1.15,59)+g(washer(),172,125,.78,-8)+g(sleeve(),137,145,.84)+g(paper(103,96,'table'),32,91,.76,-13)+pencil(97,168,.64,44);
  a+=curve(170,91,224,70,43)+curve(205,144,270,136,113);
  return a;
 }
 function pictogram(kind){
  // Three blank generic UI-like instructional images, not product screenshots.
  let a=rect(1,1,86,57,c.white,c.ink,1.3,2)+rect(6,7,76,8,c.blueLight,c.mid,.65,1)+path('M12 11h30','none',c.mid,.85);
  if(kind===0)a+=rect(12,21,60,8,c.paper,c.mid,.8,1)+rect(12,33,60,8,c.paper,c.mid,.8,1)+path('M15 25h23m-23 12h31','none',c.pencil,1.2)+rect(12,46,16,6,c.sageLight,c.mid,.8,1);
  if(kind===1)a+=rect(12,22,57,14,c.paper,c.mid,.8,1)+rect(15,26,35,3,c.blueLight,'none',0,1)+rect(12,43,25,9,c.clay,c.mid,.8,1)+path('M44 38 38 49 50 51','none',c.ink,1.2);
  if(kind===2)a+=rect(12,22,60,29,c.paper,c.mid,.8)+path('M12 30h60m-60 8h60m-43 -16v29m21 -29v29','none',c.mid,.75)+path('M15 26h8m10 8h13m9 9h11','none',c.pencil,.95);
  return a;
 }
 function booklet(){
  let a=path('M3 9 128 1 134 5 252 3 265 121 139 131 10 130Z',c.shadow,c.mid,.75)+path('M0 0 124 9 138 2 253 0 256 120 138 130 5 121Z',c.kraft,c.ink,1.5)+path('M4 0 123 7 134 10 136 123 9 115Z',c.white,c.ink,1.25)+path('M134 10 248 1 252 113 137 123Z',c.white,c.ink,1.25)+path('M134 11 136 122','none',c.mid,1.0)+path('M7 119 134 126 253 117','none',c.pencil,.7)+path('M12 116 134 123 247 113','none',c.mid,.65);
  a+=path('M18 12l71 5m-71 2 48 3','none',c.ink,1.35)+g(pictogram(0),16,29,.77,3)+g(pictogram(1),32,74,.76,1)+g(pictogram(2),145,30,1.01,-3)+path('M144 17l71 -5m-71 12 43 -3M144 95l75 -6m-74 13 46 -4','none',c.mid,1.1);
  a+=curve(82,60,82,76,64)+curve(100,96,152,74,101)+path('M17 109h45','none',c.terra,1.45);
  return a;
 }
 function loupe(x,y,s=1){return g(path('M11 13 29 33','none',c.ink,6,'stroke-linecap="round"')+path('M13 15 28 32','none',c.terra,3.6,'stroke-linecap="round"')+ell(0,0,15,15,'#f8f7ef',c.ink,1.55)+ell(0,0,11.3,11.3,c.blueLight,c.mid,.9)+path('M-7 -5q2 -5 7 -5','none',c.white,1.3),x,y,s);}
 function guideHero(){
  // From initial notes to an illustrated page sequence. No invented answer or
  // sample ID is highlighted. The exercise's authored explanation is in HTML.
  let a=path('M24 205Q169 207 305 201T489 206','none',c.pencil,.8)+shadow(112,164,88,10)+shadow(336,197,143,12);
  a+=g(paper(106,115,'notes'),40,40,1.08,-11)+g(paper(93,92,'table'),107,57,.83,9)+pencil(126,149,1.1,42);
  a+=curve(174,100,219,92,55)+g(booklet(),221,46,1.02,-4)+loupe(444,170,.94);
  return a;
 }
 function energyStep(n){
  if(n===1)return g(pvRoof(),13,3,.60)+g(evCar(),146,43,.56)+g(chargePost(),143,41,.70)+curve(106,111,200,101,78);
  if(n===2)return g(paper(110,91,'schedule'),36,22,1.06,-6)+g(evCar(),162,72,.48)+pencil(142,71,.77,34)+curve(132,53,191,67,34);
  return g(paper(90,91,'schedule'),35,25,.89,-8)+g(paper(90,91,'schedule'),187,25,.89,6)+g(evCar(),86,86,.49)+curve(114,42,183,42,17);
 }
 function kitStep(n){
  if(n===1)return g(paper(104,95,'table'),20,21,1,-7)+g(axle(),174,56,.82,57)+g(sleeve(),238,59,.66)+g(washer(),215,106,.65)+curve(123,64,165,54,38);
  if(n===2)return g(tray(),46,37,1.02)+g(axle(),57,97,.65,55)+g(sleeve(),130,99,.63)+g(washer(),169,111,.58)+g(paper(81,81,'table'),216,70,.69,-7);
  return g(tray(),21,40,.64)+g(tray(),166,53,.64)+g(paper(80,76,'table'),113,76,.69,-6)+curve(114,37,177,49,26);
 }
 function guideStep(n){
  if(n===1)return g(paper(95,99,'notes'),25,23,.95,-10)+g(pictogram(0),169,31,1.03,-4)+pencil(105,86,.7,35)+curve(115,59,166,62,38);
  if(n===2)return g(booklet(),32,24,.88,-4)+pencil(249,86,.8,32)+loupe(244,111,.60);
  return g(pictogram(0),20,41,.94,-6)+g(pictogram(2),192,27,.93,6)+g(paper(75,77,'notes'),125,70,.65,-4)+curve(108,53,190,53,23);
 }
 const hero=stage===0;
 let art=id==='ev'?(hero?energyHero():energyStep(stage)):id==='bench'?(hero?kitHero():kitStep(stage)):(hero?guideHero():guideStep(stage));
 return `<svg xmlns="http://www.w3.org/2000/svg" class="${hero?'editorial-task-plate scene':'development-step-scene'} exercise-engraving" viewBox="${hero?'0 0 520 230':'0 0 300 145'}" data-exercise-art="${id}" data-exercise-stage="${stage}" role="presentation" aria-hidden="true" focusable="false" preserveAspectRatio="xMidYMid meet"><g stroke-linecap="round" stroke-linejoin="round">${art}</g></svg>`;
}
