// ---------------------------------------------------------------- desenho
function visivel(p){return!p.oculto&&pavOn[p.pavimento]!==false&&tipoOn[p.tipo]!==false&&(isolado===null||isolado.has(p.g));}
function corDe(p){if(p.pintura)return p.pintura;if(modoCor==="pav")return PALETA[pavsComPeca.indexOf(p.pavimento)%PALETA.length];if(modoCor==="unica")return[.78,.77,.74];return corTipo[p.tipo]||p.cor;}
function alfaDe(p){let a=p.op*opacGlobal;if(p.vidro)a=Math.min(a,.3);if(armOn&&armVidro&&(lotesArm.length||(cabOn&&lotesCab.length)))a=Math.min(a,.22);return a;}
let MAT=null;
function uniformes(modo){MAT=matriz();gl.uniformMatrix4fv(L.m,false,MAT.M);gl.uniform3fv(L.olho,MAT.E);gl.uniform3fv(L.luz,MAT.luz);
 gl.uniform1f(L.corte,planos.length?1:0);gl.uniform1f(L.alcance,4*(diag+cam.dist));
 if(planos.length){const v=new Float32Array(24);for(let i=0;i<6;i++){const p=planos[i];if(p){v[i*4]=-p.N[0];v[i*4+1]=-p.N[1];v[i*4+2]=-p.N[2];v[i*4+3]=p.P[0]*p.N[0]+p.P[1]*p.N[1]+p.P[2]*p.N[2];}else v[i*4+3]=1;}gl.uniform4fv(L.pl,v);}
 gl.uniform1f(L.modo,modo);gl.uniform1f(L.cap,cheia?1:0);gl.uniform3fv(L.secao,AP.corte);gl.uniform3fv(L.hachura,AP.hachura||AP.corte);gl.uniform1f(L.porVertice,0);gl.uniform1f(L.linha,0);gl.uniform1f(L.puxa,0);gl.uniform1f(L.teste,0);gl.disableVertexAttribArray(L.c);}
function ligarFaces(){gl.bindBuffer(gl.ARRAY_BUFFER,bP);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,bN);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);}
function faces(p,c,a){gl.uniform3fv(L.cor,c);gl.uniform3fv(L.blo,p.lo);gl.uniform3fv(L.bhi,p.hi);gl.uniform1f(L.alfa,a);ligarFaces();gl.drawArrays(gl.TRIANGLES,p.t0,p.n);}
// arestas do trecho [l0, l0 + nl) do buffer comum (uma peça ou várias seguidas da mesma cor)
function arestasDe(l0,nl,c,a){if(!nl)return;gl.uniform1f(L.modo,1);gl.uniform3fv(L.cor,c);gl.uniform1f(L.alfa,a);
 gl.bindBuffer(gl.ARRAY_BUFFER,bL);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,bL1);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.enableVertexAttribArray(L.c);gl.bindBuffer(gl.ARRAY_BUFFER,bL2);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);gl.uniform1f(L.linha,1);gl.uniform1f(L.puxa,3e-5);
 gl.drawArrays(gl.LINES,l0,nl);gl.uniform1f(L.puxa,0);gl.uniform1f(L.linha,0);gl.disableVertexAttribArray(L.c);gl.uniform1f(L.modo,0);}
function arestas(p,c,a){arestasDe(p.l0,p.nl,c,a);}
const mesma=(a,b)=>a[0]===b[0]&&a[1]===b[1]&&a[2]===b[2];
// G14V.6: sem plano de corte o teste da seção dá «não é seção» com qualquer caixa da peça (blo, bhi),
// e peças seguidas da mesma cor vão numa chamada só
function semCorte(){return!planos.length;}
const bSil=gl.createBuffer(),bSilN=gl.createBuffer();
function silhueta(p,c,a){if(!p.sil)return;const E=MAT.E,out=[];
 p.sil.forEach(q=>{const f1=q[6]*(E[0]-q[0])+q[7]*(E[1]-q[1])+q[8]*(E[2]-q[2]),f2=q[9]*(E[0]-q[0])+q[10]*(E[1]-q[1])+q[11]*(E[2]-q[2]);if((f1>0)!==(f2>0))out.push(q[0],q[1],q[2],q[3],q[4],q[5]);});
 if(!out.length)return;gl.uniform1f(L.modo,1);gl.uniform3fv(L.cor,c);gl.uniform1f(L.alfa,a);
 gl.bindBuffer(gl.ARRAY_BUFFER,bSil);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(out),gl.DYNAMIC_DRAW);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,bSilN);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(out.length),gl.DYNAMIC_DRAW);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.uniform1f(L.puxa,3e-5);gl.drawArrays(gl.LINES,0,out.length/3);gl.uniform1f(L.puxa,0);gl.uniform1f(L.modo,0);}
function armaduras(pick){if(!armOn)return;gl.enableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,1);gl.uniform1f(L.alfa,1);gl.uniform1f(L.cap,0);if(pick)gl.uniform1f(L.modo,1);
 const vis=new Set(pecas.filter(visivel).map(p=>p.e));
 lotesArm.concat(cabOn?lotesCab:[]).forEach(l=>{if(!vis.has(l.chave))return;gl.bindBuffer(gl.ARRAY_BUFFER,l.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,l.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,pick?l.bi:l.bc);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,l.ix);gl.drawElements(gl.TRIANGLES,l.n,gl.UNSIGNED_INT,0);});
 // nervuras de perto (P.4e3d3d) por cima do tubo liso das barras visíveis
 if(barrasNerv.length){const sig=[...vis].sort().join("\u0001");if(!pick)pedirNervuras(vis,sig);desenharNervuras(pick,sig);}
 gl.disableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,0);
 if(cabOn&&lotesAnc.length)ancoragens(pick,vis);
 gl.uniform1f(L.cap,cheia?1:0);gl.uniform1f(L.modo,pick?1:0);}
function ancoragens(pick,vis){gl.uniform1f(L.inst,1);[L.io,L.idr].forEach(a=>gl.enableVertexAttribArray(a));if(pick){gl.enableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,1);}
 [L.io,L.idr,L.c].forEach(a=>inst.vertexAttribDivisorANGLE(a,1));
 // opacas primeiro; o pocket (transparente, como na vista 3D) depois, sem escrever profundidade
 for(const vidro of pick?[null]:[false,true]){if(vidro){gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);}
  lotesAnc.forEach(l=>{if(!vis.has(l.chave))return;
   gl.bindBuffer(gl.ARRAY_BUFFER,l.bo);gl.vertexAttribPointer(L.io,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,l.bd);gl.vertexAttribPointer(L.idr,2,gl.FLOAT,false,0,0);
   if(pick){gl.bindBuffer(gl.ARRAY_BUFFER,l.bi);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);}
   l.partes.forEach(q=>{if(vidro!==null&&(q.op<.999)!==vidro)return;if(!pick){gl.uniform3fv(L.cor,q.cor);gl.uniform1f(L.alfa,q.op);}
    gl.bindBuffer(gl.ARRAY_BUFFER,q.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,q.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
    inst.drawArraysInstancedANGLE(gl.TRIANGLES,0,q.n,l.n);});});
  if(vidro){gl.disable(gl.BLEND);gl.depthMask(true);}}
 [L.io,L.idr,L.c].forEach(a=>inst.vertexAttribDivisorANGLE(a,0));[L.io,L.idr,L.c].forEach(a=>gl.disableVertexAttribArray(a));
 gl.uniform1f(L.inst,0);gl.uniform1f(L.porVertice,0);gl.uniform1f(L.alfa,1);}
