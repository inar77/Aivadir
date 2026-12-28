'use strict';
// Editorial figures depict the method, not measurements or equipment state.
// The underlying task/data remain the server's fictional practice material.
const editorialInk='#3e4543',editorialBlue='#b5c6cf',editorialDeep='#65889a',editorialPaper='#f9f7f0',editorialWarm='#ad654c',editorialSand='#e8dfd1';
function editorialTint(markup){
 const colors={'#fc6736':'#b96443','#ec5624':'#b96443','#c34721':'#994c32','#b33e1a':'#994c32','#ffb082':'#e3a485','#bd4827':'#9e593b','#192f45':'#2d4654','#98b4ce':'#aebfca','#516f90':'#6d899a','#cedfeb':'#d6e0e2','#32669a':'#466e86'};
 return markup.replace(/#[0-9a-f]{6}/gi, v=>colors[v.toLowerCase()]||v);
}
function editorialNested(markup,x,y,width,height){
 return editorialTint(markup).replace('<svg ', `<svg x="${x}" y="${y}" width="${width}" height="${height}" preserveAspectRatio="xMidYMid meet" `);
}
function editorialMethodGlyph(skill){
 const stroke=editorialInk,accent=editorialWarm,fill=editorialBlue;
 const motifs={
  diagnosis:`<path d="M7 36V7M7 36H58" fill="none"/><path d="M12 30 25 17 34 24 48 10 57 16" stroke="${stroke}" stroke-width="2.1" fill="none"/><path d="M14 34 26 28 35 13 48 28 57 24" stroke="${accent}" stroke-width="1.7" fill="none" stroke-dasharray="3 3"/><circle cx="34" cy="24" r="5" fill="${editorialPaper}" stroke="${accent}"/>`,
  precision:`<path d="M8 16h48v10H30v16H18V26H8z" fill="${fill}"/><path d="M19 18v5m7-5v5m7-5v5m7-5v5m7-5v5" fill="none"/><path d="M40 11h12v17h-3v14h-7V28h-2Z" fill="${editorialPaper}"/><path d="M42 35H25m0-4-4 4 4 4m13-8 4 4-4 4" stroke="${accent}" fill="none"/>`,
  planning:`<path d="M8 9h48v33H8z" fill="${editorialPaper}"/><path d="M24 9v33m16-33v33M8 20h48M8 31h48" stroke="#90a5ab" fill="none"/><rect x="11" y="12" width="10" height="5" fill="${fill}" /><rect x="27" y="23" width="10" height="5" fill="${accent}"/><rect x="43" y="34" width="10" height="5" fill="${fill}"/><path d="M20 17h3v11h4m10 0h3v10h3" stroke="${stroke}" fill="none"/>`,
  handover:`<rect x="11" y="9" width="41" height="34" fill="${editorialPaper}"/><path d="M21 7h20v7H21z" fill="${fill}"/><path d="M16 20h5v5h-5zM16 29h5v5h-5zM25 22h21M25 31h21" fill="none"/><path d="m16 21 2 2 5-6" stroke="${accent}" fill="none" stroke-width="1.8"/>`,
  systems:`<path d="M7 15h15v23H7zM27 8h13v30H27zM46 15h12v23H46z" fill="${fill}"/><path d="M22 24h5m13 0h6m-2-3 3 3-3 3" fill="none" stroke-width="2"/><path d="M14 18v7m20-14v19m18-12v7" stroke="${accent}" fill="none"/>`
 };
 return `<g stroke="${stroke}" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5">${motifs[skill]||motifs.precision}</g>`;
}
function editorialWorksheet(skill,x,y,s=1){
 return `<g transform="translate(${x} ${y}) scale(${s})" stroke-linejoin="round"><path d="M2 5h76v60H2Z" fill="${editorialSand}" stroke="${editorialInk}" stroke-width="1.3"/><path d="M1 1h74v60H1Z" fill="${editorialPaper}" stroke="${editorialInk}" stroke-width="1.4"/><path d="M6 48h64M6 54h38" stroke="#a8b6b9"/><g transform="translate(6 3)">${editorialMethodGlyph(skill)}</g></g>`;
}
function editorialStageArt(skill,n,taskId){
 const specific=typeof exerciseIllustration==='function'?exerciseIllustration(taskId,n):'';
 if(specific)return specific;
 const advanced=advancedTechnicalArt(skill,n)||advancedOperationsArt(skill,n);
 if(advanced)return advanced;
 const frame=`<svg class="development-step-scene" viewBox="0 0 220 124" aria-hidden="true" focusable="false"><path d="M18 92 108 108 201 78 109 62Z" fill="#e1e6e2" stroke="#a9b5b4" stroke-width="1.1"/>`;
 if(n===1)return frame+`<g transform="translate(55 22) rotate(-8 50 42)">${editorialWorksheet(skill,0,0,1.08)}</g><g stroke="${editorialInk}" stroke-width="1.9" fill="none"><circle cx="145" cy="43" r="18" fill="#f3f5ef" fill-opacity=".72"/><circle cx="145" cy="43" r="13"/><path d="m158 56 24 26" stroke-width="7" stroke="${editorialWarm}" stroke-linecap="round"/></g></svg>`;
 if(n===2)return frame+editorialWorksheet(skill,18,24,.79)+editorialNested(capabilityArt(skill),70,4,137,108)+`<path d="m47 86 15 4 12-4" stroke="${editorialWarm}" stroke-width="2" fill="none"/></svg>`;
 return frame+`<g transform="rotate(-7 63 58)">${editorialWorksheet(skill,24,20,.89)}</g>`+editorialWorksheet(skill,118,36,.9)+`<path d="M85 22c18-14 40-12 54 1m-8-1 9 2-1-8" fill="none" stroke="${editorialWarm}" stroke-width="2.1" stroke-linejoin="round"/></svg>`;
}
function editorialTaskPlate(item){
 const specific=typeof exerciseIllustration==='function'?exerciseIllustration(item.id,0):'';
 if(specific)return specific;
 const skill=item.skill_id;
 const advanced=advancedTechnicalArt(skill,0)||advancedOperationsArt(skill,0);
 if(advanced)return advanced;
 const source=['line','solar','ev','stock'].includes(item.id)?scene(item.id):capabilityArt(skill);
 // Original composition: technical worksheet beside an axonometric model.
 // No numeric scale, live readings, or invented state is encoded in it.
 return `<svg class="editorial-task-plate scene" viewBox="0 0 590 260" role="presentation" aria-hidden="true" focusable="false">
 <path d="M34 238H553" stroke="#e1d8ca" stroke-width="1.3" fill="none"/>
 <g transform="translate(20 180) rotate(-7 80 38)">${editorialWorksheet(skill,12,-36,1.45)}</g>
 ${editorialNested(source,132,-2,426,263)}

 </svg>`;
}
