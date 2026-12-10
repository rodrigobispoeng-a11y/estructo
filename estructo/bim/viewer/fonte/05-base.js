"use strict";
const $=s=>document.querySelector(s),$$=s=>[...document.querySelectorAll(s)];
const esc=t=>String(t??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const num=(v,c=2)=>v.toLocaleString("pt-BR",{minimumFractionDigits:c,maximumFractionDigits:c});
const SUB=(D.obra&&D.obra!==D.titulo)?D.obra:(D.titulo!==D.edificio?D.edificio:"Estrutura de concreto armado");
$("#tit").textContent=D.titulo;$("#obra").textContent=SUB;
const AP=D.aparencia,CAM=D.camera,rad=Math.PI/180;
