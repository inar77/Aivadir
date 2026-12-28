'use strict';
// Five original editorial illustrations for actual experiment focus groups.
// None contains a row ID, a measurement, answer, field key, or solved trace.
// It is visual context, not a diagram of a specific case or user state.
function experimentGroupArt(focus){
 if(!['diagnosis','precision','systems','planning','handover'].includes(focus))return '';
 const c={ink:'#3b4641',mid:'#69776e',thin:'#9aa79d',paper:'#fbf8ef',warm:'#eee6d7',shadow:'#d8cfbe',blue:'#aac1c7',pale:'#dbe5e3',dark:'#65838b',sage:'#bac8b5',sagePale:'#e2e8dc',terra:'#a65d44',clay:'#d9a68a',charcoal:'#394548'};
 const n=v=>Math.round(v*10)/10;
 const P=a=>a.map(p=>p.map(n).join(',')).join(' ');
 const path=(d,fill='none',s=c.ink,w=1.3,extras='')=>`<path d="${d}" fill="${fill}" stroke="${s}" stroke-width="${w}" ${extras}/>`;
 const poly=(ps,fill,s=c.ink,w=1.2)=>`<polygon points="${P(ps)}" fill="${fill}" stroke="${s}" stroke-width="${w}"/>`;
 const line=(ps,s=c.mid,w=1.1)=>`<polyline points="${P(ps)}" fill="none" stroke="${s}" stroke-width="${w}"/>`;
 const rect=(x,y,w,h,fill=c.paper,s=c.ink,sw=1.15,r=1)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}" stroke="${s}" stroke-width="${sw}"/>`;
 const oval=(x,y,rx,ry,fill=c.paper,s=c.ink,w=1.15)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}" stroke="${s}" stroke-width="${w}"/>`;
 const g=(v,x=0,y=0,s=1,rot=0)=>`<g transform="translate(${x} ${y}) scale(${s}) rotate(${rot})">${v}</g>`;
 const shadow=(x,y,rx,ry)=>oval(x,y,rx,ry,c.shadow,'none',0);
 const curve=(x,y,X,Y,px,py,s=c.terra,dash=false)=>{const a=Math.atan2(Y-py,X-px),l=5;return path(`M${x} ${y}Q${px} ${py} ${X} ${Y}`,'none',s,1.5,dash?'stroke-dasharray="3 3"':'')+line([[X-l*Math.cos(a-.6),Y-l*Math.sin(a-.6)],[X,Y],[X-l*Math.cos(a+.6),Y-l*Math.sin(a+.6)]],s,1.5);};
 function sheet(w,h,mode='text'){
  let a=path(`M3 4H${w+3}V${h+3}H3Z`,c.shadow,c.thin,.65)+path(`M0 0H${w-7}l7 7v${h-7}H0Z`,c.paper,c.ink,1.25)+path(`M${w-7} 0v7h7`,c.warm,c.mid,.8)+path(`M7 9h${w*.43}M7 14h${w*.29}`,'none',c.mid,1.05);
  if(mode==='table'){
   const top=21,bottom=h-9,left=7,right=w-7,dy=(bottom-top)/4;
   a+=rect(left,top,right-left,bottom-top,c.paper,c.mid,.85,0)+rect(left,top,right-left,dy,c.pale,'none',0,0);
   for(let i=1;i<4;i++){const y=top+i*dy;a+=path(`M${left} ${n(y)}H${right}`,'none',c.thin,.75);}
   for(let i=1;i<3;i++){const x=left+(right-left)*i/3;a+=path(`M${n(x)} ${top}V${bottom}`,'none',c.thin,.75);}
  }else if(mode==='schedule'){
   const top=19,bottom=h-10,left=10,right=w-7,dy=(bottom-top)/3,dx=(right-left)/6;
   a+=rect(left,top,right-left,bottom-top,c.paper,c.mid,.85,0);
   for(let i=1;i<6;i++)a+=path(`M${n(left+dx*i)} ${top}V${bottom}`,'none',c.thin,.6);
   for(let i=1;i<3;i++)a+=path(`M${left} ${n(top+dy*i)}H${right}`,'none',c.thin,.65);
   // Pictorial neutral bars; they carry no times and do not encode a solution.
   a+=rect(left+2,top+2,dx*2,dy-4,c.blue,c.mid,.6,1)+rect(left+dx*2,top+dy+2,dx*2.35,dy-4,c.sage,c.mid,.6,1)+rect(left+dx*3.4,top+dy*2+2,dx*2.2,dy-4,c.blue,c.mid,.6,1);
  }else{
   a+=path(`M7 24h${w-14}M7 30h${w*.64}M7 39h${w-16}M7 45h${w*.59}M7 54h${w-12}M7 60h${w*.48}`,'none',c.thin,.9);
  }
  return a;
 }
 function note(w=32,h=22,fill=c.paper){return rect(1,3,w,h,c.shadow,c.thin,.6,1)+rect(0,0,w,h,fill,c.ink,1.15,1)+path(`M5 6h${w*.51}M5 12h${w*.63}M5 17h${w*.37}`,'none',c.mid,.85);}
 function lens(){return path('M10 10 23 25','none',c.ink,5.5,'stroke-linecap="round"')+path('M12 12 22 24','none',c.terra,3.2,'stroke-linecap="round"')+oval(0,0,14,14,c.paper,c.ink,1.5)+oval(0,0,10.8,10.8,c.pale,c.mid,.9)+path('M-7 -4q1 -5 7 -6','none',c.paper,1.5);}
 function pencil(){return path('M2 0 7 0 7 45 4.5 51 2 45Z',c.clay,c.ink,1.1)+path('M2 45h5l-2.5 6Z',c.warm,c.ink,.75)+path('M4 3v39','none',c.paper,.85);}
 function tables(){
  // Source pages and a blank organized worksheet. No row correspondence,
  // normalized unit or count is visually specified.
  let a=shadow(89,96,59,7)+shadow(158,104,46,5)+g(sheet(69,78,'table'),32,19,.88,-9)+g(sheet(71,73,'table'),72,33,.93,6);
  a+=g(note(36,25,c.pale),22,64,.88,-14)+g(note(39,26,c.warm),95,3,.84,7)+curve(125,52,148,48,136,35,c.terra,true)+g(sheet(72,81,'table'),149,22,.86,-4)+g(lens(),120,77,.76);
  a+=path('M16 111h189','none',c.shadow,.75);return a;
 }
 function checking(){
  // A generic grid with ruler brackets, two document versions and a loupe.
  // This group includes boundary tests and field projection, not real gauges.
  let a=shadow(113,102,77,8)+g(sheet(92,78,'table'),60,18,1.01,2)+g(note(40,26,c.pale),30,32,.90,-9)+g(note(40,26,c.sagePale),154,24,.92,6);
  a+=path('M51 18h8m-8 0v75m0 0h8M151 22h7m0 0v73m-7 0h7','none',c.terra,1.6)+path('M55 103h96m-96-3v6m96-6v6','none',c.mid,.95)+g(lens(),161,72,1.06)+g(pencil(),41,68,.65,38);
  return a;
 }
 function stateNode(x,y,fill=c.paper){return rect(x+1.5,y+2,41,21,c.shadow,c.thin,.6,4)+rect(x,y,41,21,fill,c.ink,1.25,4)+path(`M${x+8} ${y+7}h21m-21 6h14`,'none',c.mid,.85);}
 function systems(){
  // Visual metaphor for a state-machine on a notebook, no real states or
  // event sequence, transition condition or terminal outcomes.
  let a=shadow(110,104,89,6)+g(sheet(61,81,'table'),18,24,.82,-8)+poly([[55,15],[176,12],[204,80],[83,101]],c.warm,c.mid,.95)+poly([[51,10],[173,8],[201,76],[80,96]],c.paper,c.ink,1.2);
  a+=stateNode(62,25,c.pale)+stateNode(142,24,c.sagePale)+stateNode(110,64,c.paper);
  a+=curve(105,35,140,34,123,24,c.mid)+curve(159,47,139,62,171,66,c.mid)+curve(108,73,82,49,81,75,c.mid)+path('M91 23Q83 10 75 17','none',c.terra,1.4,'stroke-dasharray="3 3"');
  a+=g(note(38,25,c.warm),164,71,.77,9)+g(pencil(),56,84,.58,72);return a;
 }
 function planning(){
  // Distinct blank work packets linked on a board beside scheduling paper.
  // No concrete dependency data or answer about optimal planning.
  let a=shadow(114,104,88,7)+poly([[12,89],[101,113],[200,83],[110,56]],c.warm,c.mid,.85)+g(sheet(87,82,'schedule'),124,21,.93,5);
  a+=g(note(50,27,c.pale),32,18,.90,-7)+g(note(42,27,c.sagePale),15,56,.82,-7)+g(note(41,26,c.paper),85,61,.87,8)+g(note(40,24,c.warm),80,9,.80,6);
  a+=curve(50,43,37,55,26,48,c.mid)+curve(76,38,100,58,99,44,c.mid)+curve(109,30,126,40,118,30,c.terra,true)+g(pencil(),127,98,.56,48);
  return a;
 }
 function documentation(){
  // Two revisions and a folding comparison leaf; no actual changed field,
  // requirement identifier, pass/fail mark, or merge decision.
  let a=shadow(113,101,83,8)+g(sheet(73,84,'text'),29,18,.96,-9)+g(sheet(73,84,'text'),133,13,.96,8);
  a+=g(sheet(58,69,'table'),83,45,.90,-3)+curve(88,33,125,32,104,17,c.terra,true)+path('M53 63l29 0m-26 5 19 0M155 51l27 3m-26 5 22 2','none',c.dark,1.6)+g(lens(),153,91,.76)+g(pencil(),75,91,.61,45);
  return a;
 }
 const art=({diagnosis:tables,precision:checking,systems,planning,handover:documentation})[focus]();
 return `<svg xmlns="http://www.w3.org/2000/svg" class="experiment-group-engraving" data-experiment-art="${focus}" viewBox="0 0 220 124" aria-hidden="true" focusable="false" role="presentation" preserveAspectRatio="xMidYMid meet"><g stroke-linecap="round" stroke-linejoin="round">${art}</g></svg>`;
}
