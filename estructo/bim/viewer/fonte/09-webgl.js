// ---------------------------------------------------------------- WebGL
const b64=(s,T)=>{const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new T(u.buffer);};
const cv=$("#c"),gl=cv.getContext("webgl",{antialias:true,preserveDrawingBuffer:true,alpha:false}),ov=$("#sobre"),ctx=ov.getContext("2d");
const uint=gl.getExtension("OES_element_index_uint");
let min=[1e9,1e9,1e9],max=[-1e9,-1e9,-1e9];
function buf(dados){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,dados,gl.STATIC_DRAW);return b;}
// G14V.6: todas as peças nos mesmos buffers (faces: posição e normal por vértice; arestas: os dois pontos e as normais
// das duas faces), cada peça com o seu trecho (t0, n; l0, nl): o desenho junta peças seguidas da mesma
// cor numa chamada só, na mesma ordem de antes (empate de profundidade sai igual)
let NT=0,NL=0;D.pecas.forEach(p=>{NT+=p.ni;NL+=p.na;});
const POS=new Float32Array(NT*3),NOR=new Float32Array(NT*3),LIN=new Float32Array(NL*3),LN1=new Float32Array(NL*3),LN2=new Float32Array(NL*3);
let oT=0,oL=0;
const pecas=D.pecas.map((p,k)=>{const v=p._v,ix=p._ix,n=ix.length,ar=p._a,nv=v.length/3,t0=oT,l0=oL,c=[0,0,0];delete p._v;delete p._ix;delete p._a;
 for(let t=0;t<n;t+=3){const a=ix[t]*3,b=ix[t+1]*3,cc=ix[t+2]*3;
  const ux=v[b]-v[a],uy=v[b+1]-v[a+1],uz=v[b+2]-v[a+2],wx=v[cc]-v[a],wy=v[cc+1]-v[a+1],wz=v[cc+2]-v[a+2];
  let nx=uy*wz-uz*wy,ny=uz*wx-ux*wz,nz=ux*wy-uy*wx;const l=Math.hypot(nx,ny,nz)||1;nx/=l;ny/=l;nz/=l;
  for(let j=0;j<3;j++){const q=ix[t+j]*3,o=(t0+t+j)*3;POS[o]=v[q];POS[o+1]=v[q+1];POS[o+2]=v[q+2];NOR[o]=nx;NOR[o+1]=ny;NOR[o+2]=nz;}}
 const nor=NOR.subarray(t0*3,(t0+n)*3);oT+=n;
 const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
 for(let i=0;i<v.length;i+=3)for(let e=0;e<3;e++){lo[e]=Math.min(lo[e],v[i+e]);hi[e]=Math.max(hi[e],v[i+e]);}
 for(let e=0;e<3;e++){min[e]=Math.min(min[e],lo[e]);max[e]=Math.max(max[e],hi[e]);c[e]=(lo[e]+hi[e])/2;}
 // normais das faces de cada aresta (chave numérica a·nv + b, a < b), na ordem dos triângulos
 const nfa=new Map();for(let t=0;t<n;t+=3)for(let j=0;j<3;j++){const a=ix[t+j],b=ix[t+(j+1)%3],key=a<b?a*nv+b:b*nv+a,nn=nor.subarray(t*3,t*3+3);const l=nfa.get(key);if(l)l.push(nn);else nfa.set(key,[nn]);}
 // parede curva (estaca, pilar circular): candidatas à silhueta, refeita a cada quadro como na vista 3D
 let sil=null;if(p.curva){sil=[];nfa.forEach((ns,key)=>{if(ns.length!==2)return;const d=ns[0][0]*ns[1][0]+ns[0][1]*ns[1][1]+ns[0][2]*ns[1][2];if(d>.99999||d<.5)return;
   const a=Math.floor(key/nv),b=key-a*nv;sil.push([v[a*3],v[a*3+1],v[a*3+2],v[b*3],v[b*3+1],v[b*3+2],ns[0][0],ns[0][1],ns[0][2],ns[1][0],ns[1][1],ns[1][2]]);});}
 // arestas e as normais das duas faces de cada uma (a aresta com as duas de costas, fundo da peça cortada, não se desenha)
 for(let q=0;q<ar.length;q+=2){const a=ar[q],b=ar[q+1],o=(l0+q)*3,ns=nfa.get(a<b?a*nv+b:b*nv+a);
  for(let e=0;e<3;e++){LIN[o+e]=v[a*3+e];LIN[o+3+e]=v[b*3+e];}
  if(!ns||ns.length<2)continue;LN1.set(ns[0],o);LN1.set(ns[0],o+3);LN2.set(ns[1],o);LN2.set(ns[1],o+3);}
 oL+=ar.length;
 return Object.assign({},p,{g:p.e+"#"+(p.o||1),v,ix,lo,hi,c,t0,n,l0,nl:ar.length,k,sil,
  oculto:false,vidro:false,pintura:null,idc:[((k+1)&255)/255,(((k+1)>>8)&255)/255,(((k+1)>>16)&255)/255]});});
const bP=buf(POS),bN=buf(NOR),bL=buf(LIN),bL1=buf(LN1),bL2=buf(LN2);
if(!pecas.length){min=[0,0,0];max=[1,1,1];}
const centro=[0,1,2].map(e=>(min[e]+max[e])/2),diag=Math.max(1,Math.hypot(max[0]-min[0],max[1]-min[1],max[2]-min[2]));
// ---- armaduras: o tubo da vista 3D (`colisao.cena.tubo`, G14V.14): eixo com as dobras em arco (eixoReal), seção
// de B.lados lados, anel de cada vértice na bissetriz das direções e o referencial levado de um anel ao outro pela rotação
// mínima (transporte paralelo, sem torcer); barra aberta com tampa nas pontas, estribo fechado sem emenda
// eixoReal: os pontos que a vista 3D varre (`colisao.cena.eixo_de_exibicao` sobre `barra3d.curva`): cada canto de
// deflexão θ vira o arco de raio r (recuo r·tan(θ/2) de cada lado), amostrado em ceil(θ/passo) partes; r = 0 deixa a
// poligonal. Devolve [pontos, fecha]. Conferido contra o Python em test_viewer_barras_reais.
// <eixoReal>
function eixoReal(c,fecha,r,passo){const m=c.length,nl=fecha?m:m-1,sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],mais=(p,v,t)=>[p[0]+v[0]*t,p[1]+v[1]*t,p[2]+v[2]*t],
  un=v=>{const l=Math.hypot(v[0],v[1],v[2]);return[v[0]/l,v[1]/l,v[2]/l];},dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
 const dirs=[];for(let k=0;k<nl;k++)dirs.push(un(sub(c[(k+1)%m],c[k])));
 const arcos={},rec=dirs.map(()=>[0,0]);
 if(r>0)for(let k=fecha?0:1;k<nl;k++){const u=dirs[(k-1+nl)%nl],v=dirs[k],d=dot(u,v),th=Math.acos(Math.max(-1,Math.min(1,d)));
  if(th<1e-6||th>Math.PI-1e-6)continue;const t=r*Math.tan(th/2),ini=mais(c[k],u,-t),fim=mais(c[k],v,t),w=un(sub(v,u.map(x=>x*d))),
   ctr=mais(ini,w,r),e1=un(sub(ini,ctr)),n=Math.max(1,Math.ceil(th/passo-1e-12)),pts=[ini];
  for(let i=1;i<n;i++){const f=th*i/n,cs=Math.cos(f),sn=Math.sin(f);pts.push([0,1,2].map(j=>ctr[j]+r*(cs*e1[j]+sn*u[j])));}
  pts.push(fim);arcos[k]=pts;rec[(k-1+nl)%nl][1]+=t;rec[k][0]+=t;}
 const out=[],por=p=>{const q=out[out.length-1];if(!q||Math.hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2])>1e-9)out.push(p);};
 for(let k=0;k<nl;k++){if(arcos[k]&&!(fecha&&k===0))arcos[k].forEach(por);
  por(mais(c[k],dirs[k],rec[k][0]));por(mais(c[(k+1)%m],dirs[k],-rec[k][1]));}
 if(fecha&&arcos[0])arcos[0].forEach(por);
 const f=fecha&&out.length>2&&Math.hypot(...sub(out[0],out[out.length-1]))<=1e-9;if(f)out.pop();return[out,fecha&&out.length>2];}
// </eixoReal>
// perfilL: a cantoneira do conector das mesas do painel π (PRE.23f). `q`: as duas pontas da quina de fora e o fim da aba deitada; `s`: a
// seção [ao longo da aba, para baixo]. Sai meio milímetro das faces do concreto, que na tela se misturariam com ela.
// <perfilL>
function perfilL(q,s,v,ind,base){const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],un=a=>{const l=Math.hypot(...a);return a.map(x=>x/l);};
 const e=un(sub(q[1],q[0])),n=un(sub(q[2],q[1])),pt=(o,a)=>[0,1,2].map(j=>o[j]+n[j]*(a[0]-.0005)-(j===2?a[1]-.0005:0)),m=s.length;let k=base;
 for(let i=0;i<m;i++){const a=s[i],b=s[(i+1)%m],l=Math.hypot(b[0]-a[0],b[1]-a[1]),u=[(b[1]-a[1])/l,-(b[0]-a[0])/l],nx=[n[0]*u[0],n[1]*u[0],-u[1]];
  v(pt(q[0],a),nx);v(pt(q[0],b),nx);v(pt(q[1],b),nx);v(pt(q[1],a),nx);ind.push(k,k+1,k+2,k,k+2,k+3);k+=4;}
 [0,1].forEach(p=>{const nx=e.map(x=>p?x:-x);for(let i=0;i<m;i++)v(pt(q[p],s[i]),nx);
  for(let i=1;i<m-1;i++){const a=k+(3+i)%m,b=k+(4+i)%m;if(p)ind.push(k+3,a,b);else ind.push(k+3,b,a);}k+=m;});}
// </perfilL>
function tubos(B,idBase,raioDe,corDe,guardar){const P=b64(B.p,Float32Array),L=B.lados||8,fechadas=new Set(B.f||[]),emL=new Set(B.L?B.L.i:[]),saida=[];let o=0;const por={};
 B.n.forEach((n,i)=>{(por[B.k[i]]=por[B.k[i]]||[]).push([o,n,i]);o+=n*3;});
 const nrm=v=>{const l=Math.hypot(...v);return l>1e-12?v.map(x=>x/l):null;},cruz=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],
  prodEscalar=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],pt=(e,q)=>[P[e+q*3],P[e+q*3+1],P[e+q*3+2]],
  levar=(v,t0,t1)=>{const e=cruz(t0,t1),s=Math.hypot(...e),c=prodEscalar(t0,t1);if(s<1e-12)return v;const k=e.map(x=>x/s),kv=cruz(k,v),d=prodEscalar(k,v);
   return[0,1,2].map(j=>v[j]*c+kv[j]*s+k[j]*d*(1-c));};
 Object.entries(por).forEach(([k,lista])=>{const pos=[],nor=[],cor=[],idc=[],ind=[];
  lista.forEach(([o,n,i])=>{const r=raioDe(i),cc=corDe(i),id=idBase+i,ic=[(id&255)/255,((id>>8)&255)/255,((id>>16)&255)/255];
   if(emL.has(i)){perfilL([0,1,2].map(q=>pt(o,q)),B.L.secao,(p,nx)=>{pos.push(...p);nor.push(...nx);cor.push(...B.L.cor);idc.push(...ic);},ind,pos.length/3);return;}
   let ps=[];for(let q=0;q<n;q++){const c=pt(o,q);if(!ps.length||Math.hypot(c[0]-ps[ps.length-1][0],c[1]-ps[ps.length-1][1],c[2]-ps[ps.length-1][2])>1e-6)ps.push(c);}
   let fecha=fechadas.has(i)&&ps.length>2;if(fecha&&Math.hypot(...[0,1,2].map(e=>ps[0][e]-ps[ps.length-1][e]))<=1e-6)ps.pop();
   if(B.r&&ps.length>1)[ps,fecha]=eixoReal(ps,fecha&&ps.length>2,B.r[i]||0,B.passo);
   if(ps.length<2)return;const m=ps.length;if(m<3)fecha=false;
   if(guardar)guardar(i,ps,fecha,cc,ic);
   const dirs=[];for(let q=0;q<(fecha?m:m-1);q++)dirs.push(nrm([0,1,2].map(e=>ps[(q+1)%m][e]-ps[q][e])));
   const tg=[];for(let q=0;q<m;q++){const a=fecha?dirs[(q-1+m)%m]:dirs[Math.max(q-1,0)],z=fecha?dirs[q]:dirs[Math.min(q,m-2)];tg.push(nrm([a[0]+z[0],a[1]+z[1],a[2]+z[2]])||z);}
   const v=(p,nx)=>{pos.push(...p);nor.push(...nx);cor.push(...cc);idc.push(...ic);};
   let n1=nrm(cruz(Math.abs(tg[0][2])<.9?[0,0,1]:[1,0,0],tg[0]));const base=pos.length/3;
   for(let q=0;q<m;q++){if(q){n1=levar(n1,tg[q-1],tg[q]);const d=prodEscalar(n1,tg[q]);n1=nrm([0,1,2].map(j=>n1[j]-tg[q][j]*d));}
    const n2=cruz(tg[q],n1);
    for(let s=0;s<L;s++){const g=s/L*2*Math.PI,nx=[0,1,2].map(j=>Math.cos(g)*n1[j]+Math.sin(g)*n2[j]);v([0,1,2].map(j=>ps[q][j]+nx[j]*r),nx);}}
   for(let q=0;q<(fecha?m:m-1);q++){const a0=base+q*L,b0=base+((q+1)%m)*L;for(let s=0;s<L;s++){const t=(s+1)%L;ind.push(a0+s,a0+t,b0+t,a0+s,b0+t,b0+s);}}
   if(!fecha)[[0,-1],[m-1,1]].forEach(([q,sinal])=>{const nx=tg[q].map(x=>x*sinal),c0=pos.length/3;v(ps[q],nx);
    for(let s=0;s<L;s++){const pp=pos.slice((base+q*L+s)*3,(base+q*L+s)*3+3);v(pp,nx);}
    for(let s=0;s<L;s++){const t=(s+1)%L;if(sinal<0)ind.push(c0,c0+1+t,c0+1+s);else ind.push(c0,c0+1+s,c0+1+t);}});});
  saida.push({chave:B.chaves[k],bp:buf(new Float32Array(pos)),bn:buf(new Float32Array(nor)),bc:buf(new Float32Array(cor)),bi:buf(new Float32Array(idc)),
   ix:(()=>{const b=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,new Uint32Array(ind),gl.STATIC_DRAW);return b;})(),n:ind.length});});
 return saida;}
const chip=(c,t)=>`<span style="display:inline-flex;align-items:center;gap:6px;margin:4px 12px 0 0;font-size:13.5px"><i style="width:14px;height:14px;border-radius:50%;background:rgb(${c.map(x=>x*255|0)})"></i>${t}</span>`;
const nBar=D.barras?D.barras.n.length:0,nCab=D.cabos?D.cabos.n.length:0;
// nervuras (P.4e3d3d): o eixo de cada barra, a cor e o id da escolha ficam guardados para a camada de perto
const barrasNerv=[],lisas=new Set((D.barras&&D.barras.lisas)||[]);   // a alça de içamento é barra lisa (PRE.23d)
const lotesArm=D.barras&&uint?tubos(D.barras,pecas.length+1,i=>D.barras.d[i]/2000,i=>D.barras.cores[String(D.barras.d[i])]||[.7,.2,.2],
 (i,ps,fecha,cor,idc)=>lisas.has(i)||barrasNerv.push({i,ps,fecha,phi:D.barras.d[i],chave:D.barras.chaves[D.barras.k[i]],cor,idc})):[];
// cabos das lajes protendidas (LP.8): cordoalha com a capa de PEAD, ponta da ativa em aço nu; placas por instância do bloco
const C=D.cabos,lotesCab=C&&uint?tubos(C,pecas.length+1+nBar,i=>(C.t[i]===1?C.capa:C.d[i])/2000,i=>C.cores[C.t[i]===1?"cordoalha":"ponta"]):[];
const inst=gl.getExtension("ANGLE_instanced_arrays"),lotesAnc=[];
if(C&&inst){const O=b64(C.anc.o,Float32Array),mod={};
 Object.entries(C.modelos).forEach(([t,mats])=>{mod[t]=Object.entries(mats).map(([m,g])=>{const v=b64(g.v,Float32Array),ix=b64(g.i,Uint32Array),n=ix.length,pos=new Float32Array(n*3),nor=new Float32Array(n*3);
  for(let q=0;q<n;q+=3){const a=ix[q]*3,b=ix[q+1]*3,c=ix[q+2]*3,ux=v[b]-v[a],uy=v[b+1]-v[a+1],uz=v[b+2]-v[a+2],wx=v[c]-v[a],wy=v[c+1]-v[a+1],wz=v[c+2]-v[a+2];
   let nx=uy*wz-uz*wy,ny=uz*wx-ux*wz,nz=ux*wy-uy*wx;const l=Math.hypot(nx,ny,nz)||1;
   [a,b,c].forEach((s,j)=>{pos.set([v[s],v[s+1],v[s+2]],(q+j)*3);nor.set([nx/l,ny/l,nz/l],(q+j)*3);});}
  return{mat:m,cor:C.cores[m],op:C.op[m]??1,bp:buf(pos),bn:buf(nor),n};});});
 const por={};C.anc.k.forEach((k,j)=>{const t=C.anc.tipo[j],ch=k+"|"+t;(por[ch]=por[ch]||{k,t,o:[],d:[],c:[]});const e=por[ch],id=pecas.length+1+nBar+nCab+j;
  e.o.push(O[j*5],O[j*5+1],O[j*5+2]);e.d.push(O[j*5+3],O[j*5+4]);e.c.push((id&255)/255,((id>>8)&255)/255,((id>>16)&255)/255);});
 Object.values(por).forEach(e=>lotesAnc.push({chave:C.chaves[e.k],partes:mod[e.t]||[],bo:buf(new Float32Array(e.o)),bd:buf(new Float32Array(e.d)),bi:buf(new Float32Array(e.c)),n:e.o.length/3}));}
if(lotesArm.length||lotesCab.length){$("#caixaarm").style.display="block";
 $("#legarm").innerHTML=(D.barras?Object.entries(D.barras.cores).sort((a,b)=>+a[0]-+b[0]).map(([d,c])=>chip(c,`Ø ${String(d).replace(".",",")} mm`)).join(""):"")
  +(D.barras&&D.barras.L?chip(D.barras.L.cor,"Cantoneira dos conectores"):"")
  +(C?chip(C.cores.cordoalha,"Cordoalha engraxada (capa de PEAD)"):"");
 if(C)$("#linhacab").style.display="flex";}
