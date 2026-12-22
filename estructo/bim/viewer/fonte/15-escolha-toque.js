// ---------------------------------------------------------------- escolha pelo toque e ponto exato (medir)
// comCoord (G14V.13c): os IFC da coordenação entram; o IFC transparente vai primeiro e perde para tudo que está atrás dele
// (a estrutura vista através do vidro continua escolhida). Medir não passa os IFC (o ponto exato é só da estrutura).
function idNoPixel(x,y,comCoord){ajustar();uniformes(1);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.disable(gl.DITHER);gl.disable(gl.BLEND);
 if(comCoord){coordEscolha(true);gl.clear(gl.DEPTH_BUFFER_BIT);}
 pecas.forEach(p=>{if(visivel(p))faces(p,p.idc,1);});
 if(comCoord)coordEscolha(false);
 // concreto transparente com as armaduras: a barra (ou o cabo) vista através dele é a escolhida
 if(armOn&&armVidro)gl.clear(gl.DEPTH_BUFFER_BIT);armaduras(true);
 const r=window.devicePixelRatio||1,px=new Uint8Array(4);gl.readPixels(x*r|0,cv.height-(y*r|0),1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
 const centro=(px[0]|(px[1]<<8)|(px[2]<<16))-1;
 if(!comCoord){gl.enable(gl.DITHER);return centro;}
 // G14V.13c: o canvas tem antialias, e na borda de um elemento a cor de id sai misturada com a do vizinho (um id qualquer,
 // de outro elemento: com os ids dos IFC, acima de 2²³, isso acontecia de verdade). Vale o id que mais se repete num
 // quadrado de 5 × 5 pixels (2 ou mais vezes); a mistura aparece solta, uma vez só
 const R=2,lado=2*R+1,x0=Math.max(0,(x*r|0)-R),y0=Math.max(0,cv.height-(y*r|0)-R),bloco=new Uint8Array(lado*lado*4);
 gl.readPixels(x0,y0,lado,lado,gl.RGBA,gl.UNSIGNED_BYTE,bloco);gl.enable(gl.DITHER);
 const conta=new Map();for(let i=0;i<bloco.length;i+=4){const k=(bloco[i]|(bloco[i+1]<<8)|(bloco[i+2]<<16))-1;if(k>=0)conta.set(k,(conta.get(k)||0)+1);}
 let melhor=-1,n=1;conta.forEach((v,k)=>{if(v>n||(v===n&&k===centro&&melhor>=0)){melhor=k;n=v;}});
 return melhor>=0?melhor:centro;}
function raio(x,y){const{s,u,E}=MAT||matriz(),t=Math.tan(CAM.campo/2*rad),asp=cv.clientWidth/cv.clientHeight;
 const nx=(2*x/cv.clientWidth-1)*t*asp,ny=(1-2*y/cv.clientHeight)*t,f=dirOlho().map(v=>-v);
 const d=[0,1,2].map(i=>f[i]+nx*s[i]+ny*u[i]),l=Math.hypot(...d);return{o:E,d:d.map(v=>v/l)};}
function projetar(P){const M=MAT.M,x=P[0],y=P[1],z=P[2],w=M[3]*x+M[7]*y+M[11]*z+M[15];if(w<=0)return null;
 return[((M[0]*x+M[4]*y+M[8]*z+M[12])/w+1)/2*cv.clientWidth,(1-(M[1]*x+M[5]*y+M[9]*z+M[13])/w)/2*cv.clientHeight];}
function pontoNaPeca(p,x,y,livre){const{o,d}=raio(x,y),v=p.v,ix=p.ix;let melhor=1e18,N=null;
 for(let t=0;t<ix.length;t+=3){const a=ix[t]*3,b=ix[t+1]*3,c=ix[t+2]*3;
  const e1=[v[b]-v[a],v[b+1]-v[a+1],v[b+2]-v[a+2]],e2=[v[c]-v[a],v[c+1]-v[a+1],v[c+2]-v[a+2]];
  const pv=[d[1]*e2[2]-d[2]*e2[1],d[2]*e2[0]-d[0]*e2[2],d[0]*e2[1]-d[1]*e2[0]],det=e1[0]*pv[0]+e1[1]*pv[1]+e1[2]*pv[2];if(Math.abs(det)<1e-12)continue;
  const tv=[o[0]-v[a],o[1]-v[a+1],o[2]-v[a+2]],uu=(tv[0]*pv[0]+tv[1]*pv[1]+tv[2]*pv[2])/det;if(uu<0||uu>1)continue;
  const q=[tv[1]*e1[2]-tv[2]*e1[1],tv[2]*e1[0]-tv[0]*e1[2],tv[0]*e1[1]-tv[1]*e1[0]],vv=(d[0]*q[0]+d[1]*q[1]+d[2]*q[2])/det;if(vv<0||uu+vv>1)continue;
  const dist=(e2[0]*q[0]+e2[1]*q[1]+e2[2]*q[2])/det,P=o.map((c,i)=>c+d[i]*dist);
  if(dist>0&&dist<melhor&&guardado(P,1e-6)){melhor=dist;
   const n=[e1[1]*e2[2]-e1[2]*e2[1],e1[2]*e2[0]-e1[0]*e2[2],e1[0]*e2[1]-e1[1]*e2[0]],ln=Math.hypot(...n)||1;N=n.map(c=>c/ln);}}
 if(melhor>=1e18)return null;let P=o.map((c,i)=>c+d[i]*melhor),canto=false;
 // face de trás vista por um corte: o ponto é o da seção, no plano por onde o raio entrou na parte que fica
 if(planos.length&&N[0]*d[0]+N[1]*d[1]+N[2]*d[2]>0){let te=0,q=null;planos.forEach(pl=>{const g=-(pl.N[0]*d[0]+pl.N[1]*d[1]+pl.N[2]*d[2]);if(g<1e-9)return;
   const t=((o[0]-pl.P[0])*pl.N[0]+(o[1]-pl.P[1])*pl.N[1]+(o[2]-pl.P[2])*pl.N[2])/g;if(t>te&&t<=melhor){te=t;q=pl;}});if(q){P=o.map((c,i)=>c+d[i]*te);N=q.N.slice();}}
 if(livre)return{P,N,canto,tipo:"face"};
 let mp=10;for(let i=0;i<v.length;i+=3){if(planos.length&&!guardado([v[i],v[i+1],v[i+2]],1e-6))continue;const q=projetar([v[i],v[i+1],v[i+2]]);if(!q)continue;const dd=Math.hypot(q[0]-x,q[1]-y);if(dd<mp){mp=dd;P=[v[i],v[i+1],v[i+2]];canto=true;}}
 return{P,N,canto,tipo:canto?"vertice":"face"};}
