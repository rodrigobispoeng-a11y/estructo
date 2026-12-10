// ---------------------------------------------------------------- mouse e toque: esquerdo gira, direito/Shift ou dois dedos deslocam, roda ou pinça aproximam
let arr=null,mov=0;const toques=new Map();
cv.oncontextmenu=e=>e.preventDefault();
cv.onpointerdown=e=>{cv.setPointerCapture(e.pointerId);toques.set(e.pointerId,[e.clientX,e.clientY]);arr={x:e.clientX,y:e.clientY,pan:e.button===2||e.button===1||e.shiftKey};mov=0;$("#dica").style.opacity=0;};
cv.onpointermove=e=>{const rc=cv.getBoundingClientRect();
 if(!arr){if(modoMedir){const x=e.clientX-rc.left,y=e.clientY-rc.top;clearTimeout(cv._t);cv._t=setTimeout(()=>{cursorPt=capturar(x,y,e.shiftKey);desenhar();},40);}return;}
 const ant=toques.get(e.pointerId);toques.set(e.pointerId,[e.clientX,e.clientY]);
 if(toques.size===2&&ant){const ps=[...toques.values()];const d1=Math.hypot(ps[0][0]-ps[1][0],ps[0][1]-ps[1][1]);
  const outro=[...toques.entries()].find(([k])=>k!==e.pointerId)[1];const d0=Math.hypot(ant[0]-outro[0],ant[1]-outro[1]);if(d0>0&&d1>0)cam.dist*=d0/d1;
  const dx=(e.clientX-ant[0])/2,dy=(e.clientY-ant[1])/2,{s,u}=matriz(),k=cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight;for(let i=0;i<3;i++)cam.alvo[i]+=(-dx*s[i]+dy*u[i])*k;mov+=99;desenhar();return;}
 const dx=e.clientX-arr.x,dy=e.clientY-arr.y;arr.x=e.clientX;arr.y=e.clientY;mov+=Math.abs(dx)+Math.abs(dy);
 if(arr.pan){const{s,u}=matriz(),k=cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight;for(let i=0;i<3;i++)cam.alvo[i]+=(-dx*s[i]+dy*u[i])*k;}
 else{cam.az-=dx*.4;cam.el=Math.max(-89.9,Math.min(89.9,cam.el+dy*.4));}desenhar();};
cv.onpointerup=e=>{toques.delete(e.pointerId);const rc=cv.getBoundingClientRect();
 if(arr&&mov<5&&toques.size===0){const x=e.clientX-rc.left,y=e.clientY-rc.top;if(modoMedir)medirEm(x,y,e.shiftKey);else escolher(x,y);}if(!toques.size)arr=null;};
cv.onwheel=e=>{e.preventDefault();cam.dist*=Math.exp(e.deltaY*.0012);desenhar();};
cv.ondblclick=e=>{const rc=cv.getBoundingClientRect();if(idNoPixel(e.clientX-rc.left,e.clientY-rc.top,true)<0)irPara("axon");else desenhar();};
addEventListener("keydown",e=>{if(e.key==="Escape"){pts=[];tipo1=null;cursorPt=null;sel=-1;selCo=null;mostrarFicha(-1);desenhar();}});
setTimeout(()=>$("#dica").style.opacity=0,7000);
addEventListener("resize",desenhar);desenhar();
