// ---------------------------------------------------------------- planos de corte (pedido do Eng. Rodrigo, 22/12/2026)
// «criar um plano de corte em qualquer direção, preferencialmente paralelo às faces x, y ou z» e «o plano só aparece ao
// clicar no símbolo de corte na face; o plano se ilumina e o usuário o desloca para a frente ou para trás, ou deleta».
// Com o painel Corte aberto, o toque numa face cria o plano paralelo a ela (a até 10° de X, Y ou Z, no próprio eixo).
// Fica só o símbolo (a tesoura) na face; tocar nele acende o plano, que anda ao longo da normal arrastando o símbolo ou
// o próprio plano. `planos` está em 10-estado-da-vista: {P, N}, N aponta para o lado que sai.
const ALINHAR=10,FOLGA_FACE=.002,COR_PLANO="#F9C22E",RAIO_SIMB=17,TOCAR_FACE="Toque numa face para cortar por ela";
let modoCorte=false,aceso=null,previaCorte=null,puxando=null;
const letraDoPlano=n=>{const k=n.map(Math.abs).findIndex(v=>v>1-1e-9);return k<0?"":"XYZ"[k];};
// <planos>
function alinhar(n,graus){const l=Math.hypot(n[0],n[1],n[2])||1,u=n.map(c=>c/l);let k=0;for(let e=1;e<3;e++)if(Math.abs(u[e])>Math.abs(u[k]))k=e;
 if(Math.abs(u[k])<Math.cos(graus*Math.PI/180)-1e-12)return u;const r=[0,0,0];r[k]=u[k]<0?-1:1;return r;}
// a que distância de P, ao longo de N, passa o raio o + t·d (pontos mais próximos de duas retas); null com o raio na direção de N
function aoLongo(P,N,o,d){const b=N[0]*d[0]+N[1]*d[1]+N[2]*d[2],den=1-b*b;if(den<.03)return null;const w=[P[0]-o[0],P[1]-o[1],P[2]-o[2]];
 return(b*(w[0]*d[0]+w[1]*d[1]+w[2]*d[2])-(w[0]*N[0]+w[1]*N[1]+w[2]*N[2]))/den;}
// o polígono em que o plano corta a caixa lo–hi, em ordem em volta do centro
function poligonoNaCaixa(P,N,lo,hi){const c=i=>[i&1?hi[0]:lo[0],i&2?hi[1]:lo[1],i&4?hi[2]:lo[2]],f=q=>(q[0]-P[0])*N[0]+(q[1]-P[1])*N[1]+(q[2]-P[2])*N[2],out=[];
 for(let i=0;i<8;i++)for(const b of[1,2,4])if(!(i&b)){const A=c(i),B=c(i|b),a=f(A),z=f(B);if((a<0)===(z<0))continue;const t=a/(a-z);out.push(A.map((v,e)=>v+t*(B[e]-v)));}
 if(out.length<3)return[];const m=[0,1,2].map(e=>out.reduce((s,q)=>s+q[e],0)/out.length),
  x=Math.abs(N[2])<.9?[0,0,1]:[1,0,0],u=[N[1]*x[2]-N[2]*x[1],N[2]*x[0]-N[0]*x[2],N[0]*x[1]-N[1]*x[0]],v=[N[1]*u[2]-N[2]*u[1],N[2]*u[0]-N[0]*u[2],N[0]*u[1]-N[1]*u[0]],
  ang=q=>{const w=[q[0]-m[0],q[1]-m[1],q[2]-m[2]];return Math.atan2(w[0]*v[0]+w[1]*v[1]+w[2]*v[2],w[0]*u[0]+w[1]*u[1]+w[2]*u[2]);};
 return out.map(q=>[ang(q),q]).sort((a,b)=>a[0]-b[0]).map(q=>q[1]);}
// </planos>
function contornoDoPlano(p){const f=Math.max(.3,.04*diag);return poligonoNaCaixa(p.P,p.N,min.map(v=>v-f),max.map(v=>v+f));}
// a face sob o cursor: ponto e normal exatos na estrutura; nos IFC, a normal e a distância lidas do desenho (8 e 24 bits)
function faceNoPixel(x,y){const k=idNoPixel(x,y,true);if(k<0)return null;
 if(k<pecas.length){const r=pontoNaPeca(pecas[k],x,y,true);return r&&r.N?{P:r.P,N:virar(r.N,x,y)}:null;}
 if(k<BASE_CO)return null;const r=window.devicePixelRatio||1,ler=m=>{uniformes(m);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.disable(gl.DITHER);
  coordNormais();const px=new Uint8Array(4);gl.readPixels(x*r|0,cv.height-(y*r|0),1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);gl.enable(gl.DITHER);return px;};
 const n=ler(2),z=ler(3),dist=(z[0]/255+z[1]/65025+z[2]/16581375)*4*(diag+cam.dist);if(!dist)return null;const{o,d}=raio(x,y);
 return{P:o.map((c,i)=>c+d[i]*dist),N:virar([0,1,2].map(i=>n[i]/127.5-1),x,y)};}
function virar(N,x,y){const{d}=raio(x,y);return N[0]*d[0]+N[1]*d[1]+N[2]*d[2]>0?N.map(c=>-c):N;}
function planoDaFace(x,y){const f=faceNoPixel(x,y);if(!f)return null;const N=alinhar(f.N,ALINHAR);return{P:f.P.map((c,i)=>c+N[i]*FOLGA_FACE),N};}
function dica(t){const d=$("#dica");if(t)d.textContent=t;d.style.opacity=t?1:0;}
function acender(p){aceso=p;const b=$("#barraplano");b.style.display=p?"flex":"none";$("#v3d").classList.toggle("aceso",!!p);cv.style.cursor=modoMedir?"crosshair":"";if(p){previaCorte=null;dica("");rotularPlano();}desenhar();}
function rotularPlano(){const p=aceso,k=letraDoPlano(p.N),e="XYZ".indexOf(k);
 $("#planotxt").textContent=k?(e===2?`Plano Z · cota ${num(p.P[2])} m`:`Plano ${k} · ${num(p.P[e]-min[e])} m`):`Plano inclinado · ${num(Math.acos(Math.min(1,Math.abs(p.N[2])))/rad,0)}°`;}
function criarPlano(x,y){const p=planoDaFace(x,y);if(!p){desenhar();return;}
 if(planos.length>=MAX_PLANOS){dica(`Até ${MAX_PLANOS} planos de corte. Apague um para criar outro.`);desenhar();return;}
 planos.push(p);acender(p);}
function apagarPlano(p){const i=planos.indexOf(p);if(i<0)return;planos.splice(i,1);if(p.pav)$("#cortepav").value="";if(aceso===p)acender(null);desenhar();}
function simboloEm(x,y,toque){const R=RAIO_SIMB+(toque?8:3);let m=null,dm=R;planos.forEach(p=>{const q=projetar(p.P);if(!q)return;const d=Math.hypot(q[0]-x,q[1]-y);if(d<=dm){dm=d;m=p;}});return m;}
function sobreOPlano(p,x,y){const q=contornoDoPlano(p).map(projetar);if(q.length<3||q.some(c=>!c))return false;let d=false;
 for(let i=0,j=q.length-1;i<q.length;j=i++)if((q[i][1]>y)!==(q[j][1]>y)&&x<(q[j][0]-q[i][0])*(y-q[i][1])/(q[j][1]-q[i][1])+q[i][0])d=!d;return d;}
// arrasto: começa no símbolo (de qualquer plano, que acende) ou em cima do plano aceso
function pegarPlano(x,y,toque){const s=simboloEm(x,y,toque),p=s||(aceso&&sobreOPlano(aceso,x,y)?aceso:null);if(!p)return false;
 const{o,d}=raio(x,y),P=p.P.slice(),ext=[0,1,2,3,4,5,6,7].map(i=>[0,1,2].reduce((a,e)=>a+((i>>e&1?max[e]:min[e])-P[e])*p.N[e],0));
 puxando={p,P,s0:aoLongo(P,p.N,o,d),y,lo:Math.min(0,Math.min(...ext)+.01),hi:Math.max(0,Math.max(...ext)+.01),simbolo:!!s,era:aceso};return true;}
function puxar(x,y){const g=puxando,{o,d}=raio(x,y),N=g.p.N,s1=g.s0===null?null:aoLongo(g.P,N,o,d);
 if(aceso!==g.p)acender(g.p);
 // de frente para o plano não há direção na tela: para cima afasta, para baixo aproxima
 let s=s1===null?(g.y-y)*cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight*Math.sign(N[0]*d[0]+N[1]*d[1]+N[2]*d[2]):s1-g.s0;
 s=Math.max(g.lo,Math.min(g.hi,s));g.p.P=g.P.map((c,i)=>c+N[i]*s);if(g.p.pav){g.p.pav=false;$("#cortepav").value="";}rotularPlano();desenhar();}
// soltou sem arrastar: no símbolo, acende ou apaga a luz; no plano aceso, conclui
function soltarPlano(clique){const g=puxando;puxando=null;if(!clique){desenhar();return;}acender(g.simbolo&&g.era!==g.p?g.p:null);}
function toqueCorte(x,y){if(aceso){acender(null);return true;}if(!modoCorte)return false;criarPlano(x,y);return true;}
// <simbolo>
function tesoura(x,y,r,fundo,traco){ctx.save();ctx.translate(x,y);ctx.beginPath();ctx.arc(0,0,r,0,7);ctx.fillStyle=fundo;ctx.shadowColor="rgba(18,30,46,.35)";ctx.shadowBlur=6;ctx.shadowOffsetY=1;ctx.fill();
 ctx.shadowColor="transparent";const k=r/17;ctx.scale(k,k);ctx.strokeStyle=traco;ctx.lineWidth=2;ctx.lineCap="round";ctx.beginPath();ctx.moveTo(8.5,-6.5);ctx.lineTo(-3.4,2.8);ctx.moveTo(8.5,6.5);ctx.lineTo(-3.4,-2.8);
 ctx.moveTo(-3.2,-4.8);ctx.arc(-5.8,-4.8,2.6,0,7);ctx.moveTo(-3.2,4.8);ctx.arc(-5.8,4.8,2.6,0,7);ctx.stroke();ctx.restore();}
// </simbolo>
function contornoNaTela(p,larg,traco){const q=contornoDoPlano(p).map(projetar);if(q.length<3||q.some(c=>!c))return;ctx.beginPath();q.forEach((c,i)=>i?ctx.lineTo(...c):ctx.moveTo(...c));ctx.closePath();
 ctx.lineWidth=larg;ctx.strokeStyle=COR_PLANO;ctx.setLineDash(traco||[]);ctx.stroke();ctx.setLineDash([]);}
// seta dos dois sentidos da normal, no símbolo do plano aceso
function setaDoPlano(p){const a=projetar(p.P),k=cam.dist*2*Math.tan(CAM.campo/2*rad)/cv.clientHeight,b=projetar(p.P.map((c,i)=>c+p.N[i]*60*k));if(!a||!b)return;
 const dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy);if(l<12)return;const ux=dx/l,uy=dy/l;ctx.fillStyle=COR_PLANO;ctx.strokeStyle="rgba(60,45,0,.55)";ctx.lineWidth=1;
 [1,-1].forEach(s=>{const x=a[0]+s*ux*(RAIO_SIMB+21),y=a[1]+s*uy*(RAIO_SIMB+21),bx=x-s*ux*16,by=y-s*uy*16;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(bx-uy*6,by+ux*6);ctx.lineTo(bx+uy*6,by-ux*6);ctx.closePath();ctx.fill();ctx.stroke();});}
function sobreporPlanos(){if(aceso){contornoNaTela(aceso,2);setaDoPlano(aceso);}else if(previaCorte)contornoNaTela(previaCorte,1.5,[6,4]);
 planos.forEach(p=>{const q=projetar(p.P);if(q)tesoura(q[0],q[1],RAIO_SIMB,"#fff",p===aceso?"#E0A100":"#4A5462");});
 if(previaCorte&&!aceso){const q=projetar(previaCorte.P);if(q)tesoura(q[0],q[1],RAIO_SIMB-3,"#fff","#E0A100");}}
// o plano aceso, em âmbar transparente, atrás do que está na frente dele
const bPl=gl.createBuffer(),bPlN=gl.createBuffer();
function planoNaCena(){if(!aceso)return;const q=contornoDoPlano(aceso);if(q.length<3)return;const v=[];for(let i=1;i+1<q.length;i++)v.push(...q[0],...q[i],...q[i+1]);
 gl.uniform1f(L.corte,0);gl.uniform1f(L.modo,1);gl.uniform3fv(L.cor,[.98,.80,.30]);gl.uniform1f(L.alfa,.2);gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);
 gl.bindBuffer(gl.ARRAY_BUFFER,bPl);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(v),gl.DYNAMIC_DRAW);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,bPlN);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(v.length),gl.DYNAMIC_DRAW);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.drawArrays(gl.TRIANGLES,0,v.length/3);gl.depthMask(true);gl.disable(gl.BLEND);gl.uniform1f(L.modo,0);gl.uniform1f(L.corte,planos.length?1:0);}
$("#pl-inv").onclick=()=>{if(!aceso)return;aceso.N=aceso.N.map(c=>c?-c:0);aceso.pav=false;$("#cortepav").value="";desenhar();};
$("#pl-apagar").onclick=()=>apagarPlano(aceso);$("#pl-ok").onclick=()=>acender(null);
