// ---------------------------------------------------------------- mouse e toque: esquerdo gira, direito/Shift ou dois dedos deslocam, roda ou pinça aproximam
let arr=null,mov=0;const toques=new Map();
cv.oncontextmenu=e=>e.preventDefault();
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);toques.set(e.pointerId,[e.clientX,e.clientY]);arr={x:e.clientX,y:e.clientY,pan:e.button===2||e.button===1||e.shiftKey};mov=0;$("#dica").style.opacity=0;
 const rc=cv.getBoundingClientRect();if(puxando&&toques.size>1){puxando=null;}else if(toques.size===1&&!arr.pan&&!modoMedir)pegarPlano(e.clientX-rc.left,e.clientY-rc.top,e.pointerType==="touch");};
cv.onpointermove=e=>{const rc=cv.getBoundingClientRect();
 if(!arr){const px=e.clientX-rc.left,py=e.clientY-rc.top;if(!modoMedir&&e.pointerType!=="touch"&&(planos.length||modoCorte)){const s=simboloEm(px,py);cv.style.cursor=s||(aceso&&sobreOPlano(aceso,px,py))?"grab":"";
   if(modoCorte&&!aceso){clearTimeout(cv._t);if(s){if(previaCorte){previaCorte=null;desenhar();}}else cv._t=setTimeout(()=>{previaCorte=modoCorte&&!aceso?planoDaFace(px,py):null;desenhar();},40);}}
  if(modoMedir){const x=e.clientX-rc.left,y=e.clientY-rc.top;clearTimeout(cv._t);cv._t=setTimeout(()=>{cursorPt=capturar(x,y,e.shiftKey);desenhar();},40);}return;}
 const ant=toques.get(e.pointerId);toques.set(e.pointerId,[e.clientX,e.clientY]);
 if(toques.size===2&&ant){const ps=[...toques.values()];const d1=Math.hypot(ps[0][0]-ps[1][0],ps[0][1]-ps[1][1]);
  const outro=[...toques.entries()].find(([k])=>k!==e.pointerId)[1];const d0=Math.hypot(ant[0]-outro[0],ant[1]-outro[1]);if(d0>0&&d1>0)cam.dist*=d0/d1;
  const dx=(e.clientX-ant[0])/2,dy=(e.clientY-ant[1])/2,{s,u}=matriz(),k=cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight;for(let i=0;i<3;i++)cam.alvo[i]+=(-dx*s[i]+dy*u[i])*k;mov+=99;desenhar();return;}
 const dx=e.clientX-arr.x,dy=e.clientY-arr.y;arr.x=e.clientX;arr.y=e.clientY;mov+=Math.abs(dx)+Math.abs(dy);
 if(puxando){if(mov>=5)puxar(e.clientX-rc.left,e.clientY-rc.top);return;}
 if(arr.pan){const{s,u}=matriz(),k=cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight;for(let i=0;i<3;i++)cam.alvo[i]+=(-dx*s[i]+dy*u[i])*k;}
 else{cam.az-=dx*.4;cam.el=Math.max(-89.9,Math.min(89.9,cam.el+dy*.4));}desenhar();};
cv.onpointerup=e=>{toques.delete(e.pointerId);const rc=cv.getBoundingClientRect();
 if(puxando){soltarPlano(mov<5);if(!toques.size)arr=null;return;}
 if(arr&&mov<5&&toques.size===0){const x=e.clientX-rc.left,y=e.clientY-rc.top;if(modoMedir)medirEm(x,y,e.shiftKey);else if(!toqueCorte(x,y))escolher(x,y);}if(!toques.size)arr=null;};
cv.onpointercancel=e=>{toques.delete(e.pointerId);puxando=null;if(!toques.size)arr=null;};
cv.onpointerleave=()=>{clearTimeout(cv._t);if(previaCorte){previaCorte=null;desenhar();}};
cv.onwheel=e=>{e.preventDefault();cam.dist*=Math.exp(e.deltaY*.0012);desenhar();};
cv.ondblclick=e=>{if(modoCorte||aceso)return;const rc=cv.getBoundingClientRect();if(idNoPixel(e.clientX-rc.left,e.clientY-rc.top,true)<0)irPara("axon");else desenhar();};
addEventListener("keydown",e=>{if((e.key==="Delete"||e.key==="Backspace")&&aceso&&!/^(INPUT|SELECT)$/.test(document.activeElement.tagName)){e.preventDefault();apagarPlano(aceso);return;}
 if(e.key==="Escape"&&aceso){acender(null);return;}if(e.key==="Escape"){pts=[];tipo1=null;cursorPt=null;sel=-1;selCo=null;mostrarFicha(-1);desenhar();}});
setTimeout(()=>{if(!modoCorte)$("#dica").style.opacity=0;},7000);
addEventListener("resize",desenhar);desenhar();
