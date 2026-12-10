// ---------------------------------------------------------------- medidas: as mesmas da vista 3D (estructo/geometria/medicao3d.py)
// Distância (J.21): vértice → vértice, livre; vértice → face, o pé da perpendicular; face → face, ao longo do eixo global
// mais próximo da normal da outra face (até 30°, D-84); Shift, o ponto clicado. Ponto único, Ângulo e Inclinação.
// Projeção no plano e interseção reta–plano: O'Rourke, Computational Geometry in C, 2ª ed., 7.2.
const UMED=D.medicao||{unidade:"cm",casas:1,fator:100},COR_MED="#EC00B6",PONTOS={"Distância":2,"Ponto único":1,"Ângulo":3,"Inclinação":2};
const AJUDA={"Distância":"Dois toques. Numa face, vale a perpendicular a ela; entre duas faces, a medida ao longo do eixo X, Y ou Z.",
 "Ponto único":"Um toque: as coordenadas X, Y e Z do ponto.","Ângulo":"Três toques: o vértice e um ponto em cada lado.",
 "Inclinação":"Dois toques: a diferença de altura sobre a distância horizontal, em % e em graus."};
const medidas=[];let modoMed="Distância",pts=[],tipo1=null,cursorPt=null;
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
 cruz=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norma=a=>Math.hypot(a[0],a[1],a[2]);
function peNoPlano(p,a,n){const t=dot(sub(p,a),n)/dot(n,n);return[p[0]-t*n[0],p[1]-t*n[1],p[2]-t*n[2]];}
function eixoDaNormal(n){const ln=norma(n);if(ln<1e-12)return null;const c=n.map(Math.abs),k=c[0]>=c[1]&&c[0]>=c[2]?0:(c[1]>=c[2]?1:2);
 return c[k]/ln>=Math.cos(30*rad)-1e-12?k:null;}
function segundoPonto(p1,t1,r,livre){const P=r.P,N=r.N;
 if(livre||!N||norma(N)<1e-12)return{P,como:"livre"};if(r.tipo==="vertice")return{P,como:"vertice"};
 if(t1==="face"){const k=eixoDaNormal(N);if(k!==null&&Math.abs(N[k])>1e-12){const q=p1.slice();q[k]=p1[k]+dot(sub(P,p1),N)/N[k];return{P:q,como:"ortogonal "+"XYZ"[k]};}}
 return{P:peNoPlano(p1,P,N),como:"perpendicular"};}
const fmt=(v,c)=>v.toFixed(c).replace(".",","),comp=m=>fmt(m*UMED.fator,UMED.casas)+" "+UMED.unidade;
function textoDe(m){const p=m.pontos;
 if(m.modo==="Distância"){const d=norma(sub(p[1],p[0]));return comp(d)+(m.como.startsWith("ortogonal")?` (eixo ${m.como.slice(-1)})`:m.como==="perpendicular"?" (perp.)":"");}
 if(m.modo==="Ponto único")return`X ${comp(p[0][0])} | Y ${comp(p[0][1])} | Z ${comp(p[0][2])}`;
 if(m.modo==="Ângulo"){const u=sub(p[1],p[0]),w=sub(p[2],p[0]);return fmt(Math.atan2(norma(cruz(u,w)),dot(u,w))/rad,2)+"°";}
 const h=Math.hypot(p[1][0]-p[0][0],p[1][1]-p[0][1]),dz=p[1][2]-p[0][2];if(h<1e-9)return"vertical";
 return`${fmt(100*dz/h,1)} % (${fmt(Math.atan2(dz,h)/rad,1)}°)`;}
function posTexto(m){const p=m.pontos;return m.modo==="Ponto único"||m.modo==="Ângulo"?p[0]:p[0].map((c,i)=>(c+p[1][i])/2);}
function rotulo(texto,P,cheio,esq){const q=projetar(P);if(!q)return;ctx.font="700 13px Segoe UI,system-ui,sans-serif";
 const w=ctx.measureText(texto).width+16,x=esq?q[0]+12:q[0]-w/2,y=q[1]-12;ctx.beginPath();ctx.roundRect?ctx.roundRect(x,y,w,24,6):ctx.rect(x,y,w,24);
 ctx.fillStyle=cheio?COR_MED:"#fff";ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle=COR_MED;ctx.stroke();
 ctx.fillStyle=cheio?"#fff":COR_MED;ctx.textAlign="left";ctx.textBaseline="middle";ctx.fillText(texto,x+8,y+12.5);}
function sobrepor(){const r=window.devicePixelRatio||1;ctx.setTransform(r,0,0,r,0,0);ctx.clearRect(0,0,ov.width,ov.height);if(!MAT)return;
 const marca=(P,cor)=>{const q=projetar(P);if(!q)return;ctx.beginPath();ctx.arc(q[0],q[1],4.5,0,7);ctx.fillStyle=cor;ctx.fill();ctx.lineWidth=1.5;ctx.strokeStyle="#fff";ctx.stroke();};
 const linha=(A,B,tracejada)=>{const a=projetar(A),b=projetar(B);if(!a||!b)return;ctx.lineWidth=2;ctx.strokeStyle=COR_MED;ctx.setLineDash(tracejada?[6,4]:[]);
  ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();ctx.setLineDash([]);};
 medidas.forEach(m=>{const p=m.pontos;p.forEach(P=>marca(P,COR_MED));
  if(m.modo==="Distância"||m.modo==="Inclinação")linha(p[0],p[1]);
  else if(m.modo==="Ângulo"){linha(p[0],p[1]);linha(p[0],p[2]);const ua=sub(p[1],p[0]),ub=sub(p[2],p[0]),ra=.3*Math.min(norma(ua),norma(ub));
   const a=ua.map(c=>c/norma(ua)),b=ub.map(c=>c/norma(ub));let ant=null;for(let t=0;t<=16;t++){const w=a.map((c,i)=>c*(1-t/16)+b[i]*t/16),lw=Math.max(norma(w),1e-9),Q=p[0].map((c,i)=>c+ra*w[i]/lw);if(ant)linha(ant,Q);ant=Q;}}
  rotulo(textoDe(m),posTexto(m),true,m.modo==="Ponto único");});
 pts.forEach(P=>marca(P,COR_MED));
 if(modoMedir&&cursorPt){marca(cursorPt.P,cursorPt.como==="vertice"?"#FDCB14":"#fff");
  if(pts.length){const ult=pts[pts.length-1];linha(ult,cursorPt.P,true);
   if(pts.length+1===PONTOS[modoMed]){const m={modo:modoMed,pontos:[...pts,cursorPt.P],como:cursorPt.como};rotulo(textoDe(m),posTexto(m),false,false);}}}}
function listarMedidas(){$("#ajudamed").textContent=AJUDA[modoMed];
 $("#medidas").innerHTML=medidas.length?medidas.map((m,i)=>{let extra="";if(m.modo==="Distância"){const d=sub(m.pontos[1],m.pontos[0]);extra=`<br><small>ΔX ${comp(Math.abs(d[0]))} · ΔY ${comp(Math.abs(d[1]))} · ΔZ ${comp(Math.abs(d[2]))}</small>`;}
  return`<div class="medida"><span><small>${m.modo}</small><br><b>${textoDe(m)}</b>${extra}</span><small>#${i+1}</small></div>`;}).join(""):'<p class="ajuda" style="margin:0">Nenhuma medida ainda.</p>';}
$$(".modos button").forEach(b=>b.onclick=()=>{modoMed=b.dataset.m;pts=[];tipo1=null;$$(".modos button").forEach(o=>o.classList.toggle("on",o===b));listarMedidas();desenhar();});
listarMedidas();escreverCaixa();$("#limpamed").onclick=()=>{medidas.length=0;pts=[];tipo1=null;listarMedidas();desenhar();};
function capturar(x,y,livre){const k=idNoPixel(x,y);if(k<0||k>=pecas.length)return null;const r=pontoNaPeca(pecas[k],x,y,livre);if(!r)return null;
 if(modoMed==="Distância"&&pts.length===1){const s2=segundoPonto(pts[0],tipo1,r,livre);return{P:s2.P,como:s2.como};}
 return{P:r.P,como:livre?"livre":r.tipo,tipo:livre?"livre":r.tipo};}
function medirEm(x,y,livre){const c=capturar(x,y,livre);desenhar();if(!c)return;
 if(!pts.length)tipo1=c.tipo;pts.push(c.P);
 if(pts.length===PONTOS[modoMed]){const m={modo:modoMed,pontos:pts.slice(),como:c.como};
  if(!(modoMed==="Ângulo"&&(norma(sub(m.pontos[1],m.pontos[0]))<1e-12||norma(sub(m.pontos[2],m.pontos[0]))<1e-12))){medidas.push(m);listarMedidas();}
  pts=[];tipo1=null;}
 cursorPt=null;desenhar();}
