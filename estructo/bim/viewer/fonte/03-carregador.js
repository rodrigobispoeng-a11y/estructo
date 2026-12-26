"use strict";
const D=/*__DADOS__*/null;
// <abrirGeo>
async function gunzip(s,T){const b=Uint8Array.from(atob(s),c=>c.charCodeAt(0));
 const r=await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();return new T(r);}
// índices: diferença do anterior em int32 com os bytes separados por posição (coordenacao.codificar_indices)
function indices(b){const n=b.length>>2,r=new Uint32Array(n);let acc=0;
 for(let k=0;k<n;k++){acc+=(b[k]|(b[n+k]<<8)|(b[2*n+k]<<16)|(b[3*n+k]<<24));r[k]=acc;}return r;}
// G14V.6: a malha das peças vem num bloco só, compactado sem perda (viewer.geometria_compacta): x, y e z de todos os
// vértices em float32 e os índices locais de cada peça; cada peça recebe os seus (_v, _ix, _a) e o viewer só começa
// depois (o resto do script, em #viewer-js, roda como antes, com D já pronto)
async function abrirGeo(D){const g=D.geo;if(!g)return;const[V,bi,ba]=await Promise.all([gunzip(g.v,Float32Array),gunzip(g.i,Uint8Array),gunzip(g.a,Uint8Array)]);
 const ix=indices(bi),ar=indices(ba),NV=V.length/3;let ov=0,oi=0,oa=0;
 D.pecas.forEach(p=>{const v=new Float32Array(p.nv*3);for(let k=0;k<p.nv;k++){v[k*3]=V[ov+k];v[k*3+1]=V[NV+ov+k];v[k*3+2]=V[2*NV+ov+k];}
  p._v=v;p._ix=ix.subarray(oi,oi+p.ni);p._a=ar.subarray(oa,oa+p.na);ov+=p.nv;oi+=p.ni;oa+=p.na;});}
// </abrirGeo>
abrirGeo(D).then(()=>{const s=document.createElement("script");s.textContent=document.getElementById("viewer-js").textContent;document.body.appendChild(s);},
 e=>{console.error(e);document.getElementById("dica").textContent="Este navegador não abriu o modelo 3D. Use um navegador atualizado (Chrome, Edge, Firefox ou Safari).";});
