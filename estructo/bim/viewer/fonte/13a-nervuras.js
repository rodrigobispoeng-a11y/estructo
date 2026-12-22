// ---------------------------------------------------------------- nervuras das barras, só de perto (P.4e3d3d, 10/12/2026)
// As mesmas nervuras da vista 3D (`colisao.nervuras`, D-1640): o tubo liso continua por baixo e, quando a câmera para,
// os trechos de 25 cm cujo passo das nervuras passa de 3 px na tela ganham a casca nervurada (núcleo 1,004 R), do mais
// perto ao mais longe até o orçamento de triângulos; de longe nada muda. Feitas em fatias de ~40 ms, nunca no arrasto.
// <nervuras>
const NERV={passo:.70,altT:.075,altL:.050,topo:.08,flanco:.09,incl:65,meiaL:.18,entalhe:.035,phiEnt:6.3,folga:1.004,
 lados:40,aneis:10,trecho:.25,px:3,orc:1500000,espera:120,fatia:40};
// raio da superfície (m) na abscissa s (m) e no ângulo a da seção (rad): o `colisao.nervuras.raio_nervurado`
function raioNervurado(phi,s,a){const r=phi/2000,p=NERV.passo*phi/1000,cl=x=>Math.min(1,Math.max(0,x));
 let d0=Math.abs(Math.atan2(Math.sin(a),Math.cos(a)));d0=Math.min(d0,Math.PI-d0);
 const metade=Math.sin(a)>=0?1:-1,avanco=r/Math.tan(NERV.incl*Math.PI/180)/p,fase=s/p+metade*avanco*a+(metade<0?.5:0),
  f=fase-Math.floor(fase),crista=cl((NERV.topo+NERV.flanco-Math.abs(f-.5))/NERV.flanco);
 if(phi<NERV.phiEnt-1e-9)return r*NERV.folga-NERV.entalhe*phi/1000*crista;
 const cres=Math.pow(cl((d0-NERV.meiaL)/.5),.7),lon=cl(1-(d0/NERV.meiaL)**2);
 return r*NERV.folga+Math.max(NERV.altL*lon,NERV.altT*crista*cres)*phi/1000;}
const vsub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],vdot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],
 vcruz=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],vun=v=>{const l=Math.hypot(v[0],v[1],v[2])||1;return[v[0]/l,v[1]/l,v[2]/l];};
// eixo pronto para varrer: comprimentos acumulados, direção e referencial n1 de cada segmento (transporte paralelo)
function eixoNervurado(ps,fecha,phi){const q=fecha?ps.concat([ps[0]]):ps,pts=[q[0]],dirs=[],acum=[0];
 for(let i=1;i<q.length;i++){const d=vsub(q[i],pts[pts.length-1]),l=Math.hypot(d[0],d[1],d[2]);if(l<=1e-12)continue;
  pts.push(q[i]);dirs.push([d[0]/l,d[1]/l,d[2]/l]);acum.push(acum[acum.length-1]+l);}
 const n1=[];if(dirs.length){n1.push(vun(vcruz(Math.abs(dirs[0][2])<.9?[0,0,1]:[1,0,0],dirs[0])));
  for(let i=1;i<dirs.length;i++){const t0=dirs[i-1],t1=dirs[i],e=vcruz(t0,t1),s=Math.hypot(...e),v=n1[i-1];let w=v;
   if(s>=1e-12){const c=Math.max(-1,Math.min(1,vdot(t0,t1))),k=e.map(x=>x/s),kv=vcruz(k,v),d=vdot(k,v);w=[0,1,2].map(j=>v[j]*c+kv[j]*s+k[j]*d*(1-c));}
   const d=vdot(w,t1);n1.push(vun([w[0]-t1[0]*d,w[1]-t1[1]*d,w[2]-t1[2]*d]));}}
 return{pts,dirs,acum,n1,phi,fecha,comp:acum[acum.length-1]};}
// ponto, tangente e n1 na abscissa s; no vértice entre dois segmentos, a média dos dois (meia-esquadria)
function amostrar(e,s){const A=e.acum,nd=e.dirs.length;let lo=0,hi=A.length;while(lo<hi){const m=(lo+hi)>>1;if(A[m]<=s)lo=m+1;else hi=m;}
 const i=Math.min(Math.max(lo-1,0),nd-1);let t=e.dirs[i],n1=e.n1[i];const p=[0,1,2].map(j=>e.pts[i][j]+t[j]*(s-A[i]));
 if(i>0&&Math.abs(s-A[i])<=1e-12){t=vun([0,1,2].map(j=>e.dirs[i-1][j]+e.dirs[i][j]));const nm=[0,1,2].map(j=>e.n1[i-1][j]+e.n1[i][j]),d=vdot(nm,t);
  n1=vun([nm[0]-t[0]*d,nm[1]-t[1]*d,nm[2]-t[2]*d]);}
 return[p,t,n1];}
// anéis do trecho [s0, s1]: grade uniforme da barra inteira mais as pontas e os vértices do eixo (como `abscissas`)
function abscissasNerv(e,s0,s1,aneis=NERV.aneis){const ds=NERV.passo*e.phi/1000/aneis,vert=e.acum.filter(a=>a>s0&&a<s1),s=[s0,s1].concat(vert);
 for(let k=Math.ceil(s0/ds-1e-9);k<=Math.floor(s1/ds+1e-9);k++){const x=k*ds;if(x>s0&&x<s1)s.push(x);}
 s.sort((a,b)=>a-b);const u=s.filter((x,i)=>!i||x!==s[i-1]);
 return vert.length?u.filter(x=>vert.includes(x)||x===s0||x===s1||Math.min(...vert.map(v=>Math.abs(x-v)))>ds*.25):u;}
// casca nervurada do trecho: posições, normais (diferenças na grade) e triângulos; tampa só na ponta da barra
function malhaNerv(e,s0,s1,aneis=NERV.aneis){const L=NERV.lados,s=abscissasNerv(e,s0,s1,aneis),m=s.length,G=new Float64Array(m*L*3),am=[];
 for(let i=0;i<m;i++){const[p,t,n1]=amostrar(e,s[i]),n2=vcruz(t,n1);am.push([p,t]);
  for(let j=0;j<L;j++){const a=j*2*Math.PI/L,r=raioNervurado(e.phi,s[i],a),c=Math.cos(a),sn=Math.sin(a),o=(i*L+j)*3;
   for(let q=0;q<3;q++)G[o+q]=p[q]+r*(c*n1[q]+sn*n2[q]);}}
 const tampas=[];if(!e.fecha){if(s0<=1e-12)tampas.push([0,-1]);if(s1>=e.comp-1e-12)tampas.push([m-1,1]);}
 const nv=m*L+tampas.length*(L+1),pos=new Float32Array(nv*3),nor=new Float32Array(nv*3),ind=[],g=(i,j)=>(i*L+((j+L)%L))*3;
 for(let i=0;i<m;i++)for(let j=0;j<L;j++){const a=g(Math.min(i+1,m-1),j),b=g(Math.max(i-1,0),j),c=g(i,j+1),d=g(i,j-1),
   dS=[G[a]-G[b],G[a+1]-G[b+1],G[a+2]-G[b+2]],dA=[G[c]-G[d],G[c+1]-G[d+1],G[c+2]-G[d+2]],n=vun(vcruz(dA,dS)),o=(i*L+j)*3;
  pos[o]=G[o];pos[o+1]=G[o+1];pos[o+2]=G[o+2];nor[o]=n[0];nor[o+1]=n[1];nor[o+2]=n[2];}
 for(let i=0;i<m-1;i++)for(let j=0;j<L;j++){const a=i*L+j,b=i*L+(j+1)%L,c=b+L,d=a+L;ind.push(a,b,c,a,c,d);}
 let o=m*L;tampas.forEach(([i,sinal])=>{const[p,t]=am[i],nx=t.map(x=>x*sinal),c0=o;pos.set(p,o*3);nor.set(nx,o*3);o++;
  for(let j=0;j<L;j++){pos.set(G.subarray((i*L+j)*3,(i*L+j)*3+3),o*3);nor.set(nx,o*3);o++;}
  for(let j=0;j<L;j++){const k=(j+1)%L;if(sinal<0)ind.push(c0,c0+1+k,c0+1+j);else ind.push(c0,c0+1+j,c0+1+k);}});
 return{pos,nor,ind:new Uint32Array(ind)};}
function custoNerv(phi,comp,aneis=NERV.aneis){return 2*NERV.lados*(comp/(NERV.passo*phi/1000/aneis)+1);}
// anéis por passo pelo tamanho na tela: de longe o relevo cabe em 4 anéis; de perto, 10 (o mesmo orçamento cobre ~3× mais trechos)
function aneisNerv(px){return px>=24?NERV.aneis:px>=10?6:4;}
// trechos da barra (25 cm) com a esfera que envolve cada um
function trechosNerv(e){const n=Math.max(1,Math.ceil(e.comp/NERV.trecho-1e-9)),out=[];
 for(let k=0;k<n;k++){const s0=e.comp*k/n,s1=e.comp*(k+1)/n,pts=[s0,s1].concat(e.acum.filter(a=>a>s0&&a<s1)).map(x=>amostrar(e,x)[0]),
   c=[0,1,2].map(j=>pts.reduce((t,p)=>t+p[j],0)/pts.length);
  out.push({k,s0,s1,c,r:Math.max(...pts.map(p=>Math.hypot(...vsub(p,c))))+e.phi/1000});}
 return out;}
// visada: olho, frente, lado, cima, tangente do meio campo, aspecto e altura em px; a esfera (c, r) entra se está no
// campo e se o passo das nervuras, no ponto dela mais perto do olho, passa de NERV.px na tela (o `no_alcance`)
function noAlcance(V,c,r,phi){const d=vsub(c,V.E),z=vdot(d,V.f),x=vdot(d,V.s),y=vdot(d,V.u);if(z+r<=0)return null;
 const meia=Math.max(z,0)*V.tg;if(Math.abs(y)-r>meia||Math.abs(x)-r>meia*V.asp)return null;
 return NERV.passo*phi/1000*V.h/(2*Math.max(z-r,1e-6)*V.tg)>=NERV.px?z:null;}
// escolha: barras visíveis ao alcance, depois os trechos delas, do mais perto ao mais longe até o orçamento
function escolherNerv(V,vis){const lista=[];
 barrasNerv.forEach(b=>{if(!vis.has(b.chave)||b.ps.length<2)return;
  if(!b.esf){const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];b.ps.forEach(p=>{for(let j=0;j<3;j++){lo[j]=Math.min(lo[j],p[j]);hi[j]=Math.max(hi[j],p[j]);}});
   b.esf=[[0,1,2].map(j=>(lo[j]+hi[j])/2),Math.hypot(...vsub(hi,lo))/2+b.phi/1000];}
  if(noAlcance(V,b.esf[0],b.esf[1],b.phi)===null)return;
  if(!b.eixo){b.eixo=eixoNervurado(b.ps,b.fecha,b.phi);b.trechos=b.eixo.dirs.length?trechosNerv(b.eixo):[];}
  b.trechos.forEach(t=>{const z=noAlcance(V,t.c,t.r,b.phi);if(z!==null)lista.push([z,b,t,aneisNerv(NERV.passo*b.phi/1000*V.h/(2*Math.max(z-t.r,1e-6)*V.tg))]);});});
 lista.sort((a,b)=>a[0]-b[0]);let orc=NERV.orc;const out=[];
 for(const[,b,t,n]of lista){const c=custoNerv(b.phi,t.s1-t.s0,n);if(c>orc)break;orc-=c;out.push([b,t,n]);}
 return out;}
// </nervuras>
const malhasNerv=new Map();let nervKey="",nervTimer=0,loteNerv=null;
function visadaNerv(){const o=dirOlho(),{s,u,E}=matriz();return{E,f:o.map(x=>-x),s,u,tg:Math.tan(CAM.campo/2*rad),asp:cv.width/cv.height,h:cv.height};}
// chamada a cada quadro com as armaduras: se a câmera, a janela ou o que está visível mudou, refaz 120 ms depois
function pedirNervuras(vis,sig){if(!barrasNerv.length)return;
 const key=[cam.az,cam.el,cam.dist,cam.alvo.join(),cv.width,cv.height,sig].join("|");if(key===nervKey)return;
 nervKey=key;clearTimeout(nervTimer);nervTimer=setTimeout(()=>construirNervuras(key,vis,sig),NERV.espera);}
function construirNervuras(key,vis,sig){const escolha=escolherNerv(visadaNerv(),vis),em=new Set(escolha.map(([b,t,n])=>b.i+"|"+t.k+"|"+n));
 let feitos=0;for(const k of malhasNerv.keys())if(!em.has(k))feitos+=malhasNerv.get(k).ind.length/3;
 if(feitos>4*NERV.orc)for(const k of[...malhasNerv.keys()])if(!em.has(k))malhasNerv.delete(k);
 let i=0;const passo=()=>{if(key!==nervKey)return;const t0=performance.now();
  for(;i<escolha.length&&performance.now()-t0<NERV.fatia;i++){const[b,t,n]=escolha[i],k=b.i+"|"+t.k+"|"+n;if(!malhasNerv.has(k))malhasNerv.set(k,malhaNerv(b.eixo,t.s0,t.s1,n));}
  enviarNervuras(escolha.slice(0,i),sig);desenhar();if(i<escolha.length)setTimeout(passo,0);};
 passo();}
function enviarNervuras(escolha,sig){let nv=0,ni=0;const ms=escolha.map(([b,t,n])=>{const m=malhasNerv.get(b.i+"|"+t.k+"|"+n);nv+=m.pos.length/3;ni+=m.ind.length;return[b,m];});
 const pos=new Float32Array(nv*3),nor=new Float32Array(nv*3),cor=new Float32Array(nv*3),idc=new Float32Array(nv*3),ind=new Uint32Array(ni);let ov=0,oi=0;
 ms.forEach(([b,m])=>{const n=m.pos.length/3;pos.set(m.pos,ov*3);nor.set(m.nor,ov*3);for(let q=0;q<n;q++){cor.set(b.cor,(ov+q)*3);idc.set(b.idc,(ov+q)*3);}
  for(let q=0;q<m.ind.length;q++)ind[oi+q]=m.ind[q]+ov;ov+=n;oi+=m.ind.length;});
 if(!loteNerv)loteNerv={bp:gl.createBuffer(),bn:gl.createBuffer(),bc:gl.createBuffer(),bi:gl.createBuffer(),ix:gl.createBuffer()};
 [[loteNerv.bp,pos],[loteNerv.bn,nor],[loteNerv.bc,cor],[loteNerv.bi,idc]].forEach(([b,d])=>{gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,d,gl.DYNAMIC_DRAW);});
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,loteNerv.ix);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,ind,gl.DYNAMIC_DRAW);loteNerv.n=ni;loteNerv.sig=sig;}
// desenha a camada (com os atributos de cor por vértice já ligados por `armaduras`); com o visível mudado, espera a nova
function desenharNervuras(pick,sig){const l=loteNerv;if(!l||!l.n||l.sig!==sig)return;
 gl.bindBuffer(gl.ARRAY_BUFFER,l.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,l.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,pick?l.bi:l.bc);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);
 const{s,u}=MAT,o=dirOlho(),l2=vun([0,1,2].map(i=>-.45*s[i]+.75*u[i]+.5*o[i])); // de cima, da esquerda e da frente
 gl.uniform3fv(L.luz2,l2);gl.uniform1f(L.relevo,1);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,l.ix);gl.drawElements(gl.TRIANGLES,l.n,gl.UNSIGNED_INT,0);gl.uniform1f(L.relevo,0);}
