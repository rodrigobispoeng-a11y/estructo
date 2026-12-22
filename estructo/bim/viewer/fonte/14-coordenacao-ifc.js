// ---------------------------------------------------------------- G14V.13: IFC da coordenação (09/12/2026)
// Uma camada por IFC: vértices soldados em 16 bits na caixa da camada, triângulos e arestas vivas em gzip (montados no
// Estructo, `estructo/bim/viewer/coordenacao.py`). G14V.13c (10/12/2026): um toque num elemento mostra o nome e a classe
// IFC dele; cada camada reserva `elementos` ids de escolha a partir de BASE_CO (acima de toda peça, barra e cabo).
const COR_AR_IFC=[.25,.27,.30],BASE_CO=1<<23;
let baseCo=BASE_CO;
const CO=(D.coordenacao||[]).map(c=>{const o=Object.assign({},c,{on:c.visivel!==false,corUso:c.cor?rgb(c.cor):null,opac:c.op??1,ar:c.arestas!==false,pronto:false,erro:"",base:baseCo});baseCo+=c.elementos;return o;});
let selCo=null;   // {c: camada, j: elemento} escolhido num IFC da coordenação
// nome em português das classes mais comuns (a classe IFC aparece sempre ao lado)
const CLASSES_IFC={IfcWall:"Parede",IfcWallStandardCase:"Parede",IfcCurtainWall:"Fachada-cortina",IfcSlab:"Laje",IfcBeam:"Viga",IfcColumn:"Pilar",
 IfcFooting:"Fundação",IfcPile:"Estaca",IfcMember:"Peça linear",IfcPlate:"Chapa",IfcDoor:"Porta",IfcWindow:"Janela",IfcStair:"Escada",IfcStairFlight:"Lance de escada",
 IfcRamp:"Rampa",IfcRailing:"Guarda-corpo",IfcRoof:"Cobertura",IfcCovering:"Revestimento",IfcFurnishingElement:"Mobiliário",IfcBuildingElementProxy:"Elemento genérico",
 IfcPipeSegment:"Tubo",IfcPipeFitting:"Conexão de tubo",IfcDuctSegment:"Duto",IfcDuctFitting:"Conexão de duto",IfcValve:"Registro",IfcFlowTerminal:"Terminal",
 IfcSanitaryTerminal:"Louça sanitária",IfcCableCarrierSegment:"Eletrocalha ou eletroduto",IfcCableCarrierFitting:"Conexão de eletroduto",IfcCableSegment:"Cabo",
 IfcLightFixture:"Luminária",IfcOutlet:"Tomada",IfcSwitchingDevice:"Interruptor",IfcElectricDistributionBoard:"Quadro elétrico",IfcFlowSegment:"Trecho de tubulação",
 IfcFlowFitting:"Conexão",IfcFlowController:"Registro ou válvula",IfcDistributionElement:"Elemento de instalação",IfcReinforcingBar:"Barra de armadura",
 IfcWasteTerminal:"Ralo ou caixa sifonada",IfcJunctionBox:"Caixa de passagem",IfcFlowStorageDevice:"Reservatório",IfcTank:"Reservatório",IfcPump:"Bomba",
 IfcFlowMovingDevice:"Bomba ou ventilador",IfcFireSuppressionTerminal:"Hidrante ou sprinkler",IfcAirTerminal:"Difusor ou grelha de ar"};
async function carregarCoord(c){const[d,bi,ba,be]=await Promise.all([gunzip(c.v,Uint16Array),gunzip(c.i,Uint8Array),gunzip(c.a,Uint8Array),c.el?gunzip(c.el,Uint8Array):null]);
 const ix=indices(bi),ar=indices(ba),P=new Float32Array(c.nv*3);
 // vértices: x de todos, y de todos, z de todos, cada um como diferença do anterior módulo 2¹⁶ (coordenacao.codificar_vertices)
 for(let e=0;e<3;e++){let acc=0;const o=e*c.nv;for(let k=0;k<c.nv;k++){acc=(acc+d[o+k])&65535;P[k*3+e]=c.lo[e]+acc*c.passo[e];}}
 const n=ix.length,pos=new Float32Array(n*3),nor=new Float32Array(n*3),cor=new Float32Array(n*3);
 for(let t=0;t<n;t+=3){const a=ix[t]*3,b=ix[t+1]*3,d=ix[t+2]*3;
  const ux=P[b]-P[a],uy=P[b+1]-P[a+1],uz=P[b+2]-P[a+2],wx=P[d]-P[a],wy=P[d+1]-P[a+1],wz=P[d+2]-P[a+2];
  let nx=uy*wz-uz*wy,ny=uz*wx-ux*wz,nz=ux*wy-uy*wx;const l=Math.hypot(nx,ny,nz)||1;nx/=l;ny/=l;nz/=l;
  for(const[j,s]of[[0,a],[1,b],[2,d]]){const o=(t+j)*3;pos[o]=P[s];pos[o+1]=P[s+1];pos[o+2]=P[s+2];nor[o]=nx;nor[o+1]=ny;nor[o+2]=nz;}}
 let o=0;for(const[k,h]of c.cores){const v=rgb(h);for(let t=0;t<k*3;t++,o++)cor.set(v,o*3);}
 const lin=new Float32Array(ar.length*3);for(let k=0;k<ar.length;k++){const s=ar[k]*3;lin[k*3]=P[s];lin[k*3+1]=P[s+1];lin[k*3+2]=P[s+2];}
 // elementos (G14V.13c): 1º triângulo, caixa e cor de escolha de cada um, na ordem dos triângulos (coordenacao.elementos_da_camada)
 let el=null,idc=null;if(be){el=JSON.parse(new TextDecoder().decode(be));const ne=el.n.length;el.t0=new Uint32Array(ne+1);el.lo=new Float32Array(ne*3);el.hi=new Float32Array(ne*3);el.cor=new Float32Array(ne*3);
  idc=new Float32Array(n*3);let t=0;
  for(let j=0;j<ne;j++){el.t0[j]=t;const id=c.base+j+1,r=(id&255)/255,g=((id>>8)&255)/255,b=((id>>16)&255)/255;const lo=[1e18,1e18,1e18],hi=[-1e18,-1e18,-1e18];
   for(let v=t*3;v<(t+el.n[j])*3;v++){idc[v*3]=r;idc[v*3+1]=g;idc[v*3+2]=b;for(let e=0;e<3;e++){const x=pos[v*3+e];if(x<lo[e])lo[e]=x;if(x>hi[e])hi[e]=x;}}
   el.lo.set(lo,j*3);el.hi.set(hi,j*3);el.cor.set(cor.subarray(t*9,t*9+3),j*3);t+=el.n[j];}el.t0[ne]=t;}
 Object.assign(c,{bp:buf(pos),bn:buf(nor),bc:buf(cor),bl:buf(lin),bi:idc?buf(idc):null,el,n,nl:ar.length,pronto:true});}
function coordFaces(c,a){gl.uniform1f(L.cap,0);gl.uniform1f(L.teste,0);gl.uniform1f(L.alfa,a);
 if(c.corUso){gl.uniform1f(L.porVertice,0);gl.uniform3fv(L.cor,c.corUso);}
 else{gl.enableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,1);gl.bindBuffer(gl.ARRAY_BUFFER,c.bc);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);}
 gl.bindBuffer(gl.ARRAY_BUFFER,c.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,c.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.drawArrays(gl.TRIANGLES,0,c.n);gl.disableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,0);gl.uniform1f(L.cap,cheia?1:0);}
function coordArestas(c,a){if(!c.ar||!c.nl)return;gl.uniform1f(L.modo,1);gl.uniform3fv(L.cor,COR_AR_IFC);gl.uniform1f(L.alfa,a);
 gl.bindBuffer(gl.ARRAY_BUFFER,c.bl);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.uniform1f(L.puxa,3e-5);gl.drawArrays(gl.LINES,0,c.nl);gl.uniform1f(L.puxa,0);gl.uniform1f(L.modo,0);}
// opacas junto com a estrutura opaca; transparentes depois das peças transparentes (sem escrever profundidade)
function coordenacao(vidro){CO.forEach(c=>{if(!c.on||!c.pronto||(c.opac<.999)!==vidro)return;coordFaces(c,c.opac);if(arestasOn)coordArestas(c,vidro?Math.min(1,c.opac*1.6):1);});}
// escolha pelo toque: cada elemento com a sua cor de id (só as camadas opacas, ou só as transparentes)
function coordEscolha(vidro){CO.forEach(c=>{if(!c.on||!c.pronto||!c.bi||(c.opac<.999)!==vidro)return;
 gl.enableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,1);gl.uniform1f(L.alfa,1);gl.bindBuffer(gl.ARRAY_BUFFER,c.bi);gl.vertexAttribPointer(L.c,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,c.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,c.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.drawArrays(gl.TRIANGLES,0,c.n);gl.disableVertexAttribArray(L.c);gl.uniform1f(L.porVertice,0);});}
// só os IFC, com a normal ou a distância no lugar da cor (o modo já está nos uniformes): a face tocada pelo plano de corte
function coordNormais(){CO.forEach(c=>{if(!c.on||!c.pronto)return;gl.bindBuffer(gl.ARRAY_BUFFER,c.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ARRAY_BUFFER,c.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);gl.drawArrays(gl.TRIANGLES,0,c.n);});}
// cor da seleção: a da estrutura; num modelo de cor parecida com ela (eletroduto amarelo), azul, para o elemento aparecer
const SEL_AZUL=[.16,.47,.96];
function corSelCoord(c,j){const base=c.corUso||[...c.el.cor.slice(j*3,j*3+3)];
 return Math.hypot(base[0]-SELF[0],base[1]-SELF[1],base[2]-SELF[2])<.5||(base[0]>.6&&base[1]>.6&&base[2]<.5)?SEL_AZUL:SELF;}
// o elemento escolhido de um IFC: os triângulos dele por cima, na cor de seleção da estrutura
function coordSelecionado(){if(!selCo||!selCo.c.on||!selCo.c.pronto)return;const c=selCo.c,el=c.el,j=selCo.j;
 gl.depthFunc(gl.LEQUAL);gl.uniform1f(L.cap,0);gl.uniform1f(L.teste,0);gl.uniform1f(L.alfa,1);gl.uniform1f(L.porVertice,0);gl.uniform3fv(L.cor,corSelCoord(c,j));
 gl.bindBuffer(gl.ARRAY_BUFFER,c.bp);gl.vertexAttribPointer(L.p,3,gl.FLOAT,false,0,0);gl.bindBuffer(gl.ARRAY_BUFFER,c.bn);gl.vertexAttribPointer(L.n,3,gl.FLOAT,false,0,0);
 gl.drawArrays(gl.TRIANGLES,el.t0[j]*3,el.n[j]*3);gl.depthFunc(gl.LESS);gl.uniform1f(L.cap,cheia?1:0);}
function cartaoCoord(c,i){const d=document.createElement("div");
 const transp=Math.round((1-c.opac)*100);
 // compacto e recolhido (pedido do Eng. Rodrigo, 09/12/2026): o cabeçalho com o olho fica sempre; a seta abre os ajustes
 d.innerHTML=`<div class="cab"><button class="olho" title="Mostrar ou esconder este modelo"><svg class="ic"><use href="#${c.on?"i-olho":"i-oculto"}"/></svg></button>
  <div><b title="${esc(c.nome)}">${esc(c.nome)}</b><small>${esc(c.disciplina)} · ${c.elementos} peças</small></div><i class="bola"></i>
  <button class="abrir" title="Mostrar ou recolher os ajustes deste modelo"><svg class="ic"><use href="#i-seta"/></svg></button></div>
  <div class="corpo"><div class="ctl"><span>Transparência</span><input type=range min=0 max=95 value="${transp}" title="Transparência deste modelo">
  <button class="chip orig" title="Cores do próprio IFC"></button><input type=color title="Uma cor para o modelo inteiro"></div>
  <div class="acoes"><button class="botao arestas" title="Mostrar as arestas deste modelo"><svg class="ic"><use href="#i-arestas"/></svg>Arestas</button><button class="botao so" title="Mostrar só este modelo das disciplinas"><svg class="ic"><use href="#i-isolar"/></svg>Só este</button><button class="botao ver" title="Aproximar a vista deste modelo"><svg class="ic"><use href="#i-alvo"/></svg>Aproximar</button></div></div>
  <div class="estado"></div>`;
 let aberto=false;
 const pintar=()=>{d.className="ifc"+(c.on?"":" off")+(aberto?" aberto":"");d.querySelector(".olho use").setAttribute("href",c.on?"#i-olho":"#i-oculto");
  const bola=d.querySelector(".bola");bola.style.background=c.corUso?hex(c.corUso):"conic-gradient(#c3bfb7 0 50%,#fff 0)";
  d.querySelector(".chip.orig").classList.toggle("on",!c.corUso);d.querySelector("input[type=color]").value=c.corUso?hex(c.corUso):"#bbbbbb";
  d.querySelector(".arestas").classList.toggle("on",c.ar);
  d.querySelector(".estado").textContent=c.erro||(c.pronto?"":"Carregando o modelo…");};
 d.querySelector(".olho").onclick=e=>{e.stopPropagation();c.on=!c.on;pintar();desenhar();};
 d.querySelector(".cab").onclick=()=>{aberto=!aberto;pintar();};
 d.querySelector("input[type=range]").oninput=e=>{c.opac=1-e.target.value/100;desenhar();};
 d.querySelector(".chip.orig").onclick=()=>{c.corUso=null;pintar();desenhar();};
 d.querySelector("input[type=color]").oninput=e=>{c.corUso=rgb(e.target.value);pintar();desenhar();};
 d.querySelector(".arestas").onclick=()=>{c.ar=!c.ar;pintar();desenhar();};
 d.querySelector(".so").onclick=()=>{CO.forEach(x=>x.on=x===c);CO.forEach(x=>x.pintar());desenhar();};
 d.querySelector(".ver").onclick=()=>{c.on=true;pintar();enquadrar([{lo:c.lo,hi:c.lo.map((x,e)=>x+c.passo[e]*65535)}]);};
 c.pintar=pintar;pintar();return d;}
if(CO.length){$("#t-coord").style.display="flex";CO.forEach((c,i)=>$("#coordlista").appendChild(cartaoCoord(c,i)));
 $("#coordtodos").onclick=()=>{CO.forEach(c=>{c.on=true;c.pintar();});desenhar();};
 $("#coordnenhum").onclick=()=>{CO.forEach(c=>{c.on=false;c.pintar();});desenhar();};
 CO.forEach(c=>{if(!window.DecompressionStream){c.erro="Este navegador é antigo para abrir o modelo; atualize-o.";c.pintar();return;}
  carregarCoord(c).then(()=>{c.pintar();desenhar();}).catch(()=>{c.erro="Não foi possível abrir o modelo.";c.pintar();});});}
const SELF=AP.face_selecao,SELC=AP.contorno_selecao;
// algum canto da caixa da peça fica do lado que sai
function cortada(p){return planos.some(q=>[0,1,2].reduce((s,e)=>s+((q.N[e]>0?p.hi[e]:p.lo[e])-q.P[e])*q.N[e],0)>0);}
function cena(){uniformes(0);const fd=AP.fundo;gl.clearColor(fd[0],fd[1],fd[2],1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const vis=pecas.filter(visivel),opacos=[],vidros=[];vis.forEach(p=>(alfaDe(p)>=.999?opacos:vidros).push(p));
 gl.disable(gl.BLEND);gl.depthMask(true);
 const selE=sel>=0&&sel<pecas.length?pecas[sel].g:null;
 // face de trás só vira seção onde o corte abriu a peça; no contorno (empate de profundidade) fica com a cor da peça
 gl.uniform1f(L.teste,1);
 const corF=p=>p.g===selE?SELF:corDe(p);
 if(semCorte()){ligarFaces();gl.uniform1f(L.alfa,1);let i=0;
  while(i<opacos.length){const p=opacos[i],c=corF(p);let j=i+1,fim=p.t0+p.n;
   while(j<opacos.length&&opacos[j].t0===fim&&mesma(corF(opacos[j]),c)){fim+=opacos[j].n;j++;}
   gl.uniform3fv(L.cor,c);gl.drawArrays(gl.TRIANGLES,p.t0,fim-p.t0);i=j;}}
 else opacos.forEach(p=>faces(p,corF(p),1));
 gl.uniform1f(L.teste,0);
 // seção cortada cheia: as faces de trás das peças cortadas de novo, puxadas à frente e com LEQUAL, só onde o raio entra
 // na caixa da peça (já cortada) por um plano de corte, nunca pela face da própria peça (sem vazar no contorno): ganham da face
 // de contato da peça vizinha (laje × viga, viga × pilar), que vazava pela seção; as arestas do fundo saem pelo filtro
 // das normais (linha), e as de contorno ficam com a cor delas
 if(cheia&&planos.length){gl.polygonOffset(-1,-2);gl.enable(gl.CULL_FACE);gl.cullFace(gl.FRONT);gl.depthFunc(gl.LEQUAL);
  gl.uniform1f(L.teste,2);opacos.filter(cortada).forEach(p=>faces(p,corDe(p),1));gl.uniform1f(L.teste,0);gl.depthFunc(gl.LESS);gl.disable(gl.CULL_FACE);gl.polygonOffset(1,1);}
 // arestas de peças seguidas da mesma cor numa chamada só; a silhueta da peça curva logo depois das arestas dela, como antes
 if(arestasOn){const ps=opacos.filter(p=>p.g!==selE);let i=0;
  while(i<ps.length){const p=ps[i],c=corDe(p);let j=i,fim=p.l0;
   while(j<ps.length&&ps[j].l0===fim&&mesma(corDe(ps[j]),c)){fim+=ps[j].nl;j++;if(ps[j-1].sil)break;}
   const ca=c.map(x=>x*AP.fator_aresta);arestasDe(p.l0,fim-p.l0,ca,1);silhueta(ps[j-1],ca,1);i=j;}}

 coordenacao(false);
 armaduras(false);
 // transparentes: de trás para a frente, sem escrever profundidade e só as faces da frente
 const E=MAT.E;vidros.sort((a,b)=>Math.hypot(b.c[0]-E[0],b.c[1]-E[1],b.c[2]-E[2])-Math.hypot(a.c[0]-E[0],a.c[1]-E[1],a.c[2]-E[2]));
 gl.enable(gl.BLEND);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);gl.enable(gl.CULL_FACE);gl.cullFace(gl.BACK);
 vidros.forEach(p=>{const a=alfaDe(p);faces(p,p.g===selE?SELF:corDe(p),a);if(arestasOn&&p.g!==selE)arestas(p,corDe(p).map(x=>x*AP.fator_aresta),Math.min(1,a*2.2));});
 coordenacao(true);
 gl.disable(gl.CULL_FACE);gl.depthMask(true);gl.disable(gl.BLEND);
 if(sel>=0&&sel<pecas.length)pecas.filter(p=>p.g===pecas[sel].g&&visivel(p)).forEach(p=>{arestas(p,SELC,1);silhueta(p,SELC,1);});
 coordSelecionado();planoNaCena();}
function ajustar(){const r=window.devicePixelRatio||1,w=cv.clientWidth*r|0,h=cv.clientHeight*r|0;if(cv.width!==w||cv.height!==h){cv.width=ov.width=w;cv.height=ov.height=h;}gl.viewport(0,0,cv.width,cv.height);}
let pend=false;function desenhar(){if(pend)return;pend=true;requestAnimationFrame(()=>{pend=false;if(!$("#v3d").classList.contains("on"))return;ajustar();cena();sobrepor();sobreporPlanos();});}
