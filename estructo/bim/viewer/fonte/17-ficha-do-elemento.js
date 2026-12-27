// ---------------------------------------------------------------- ficha do elemento
const CORES_PINTAR=[[.84,.29,.25],[.96,.6,.16],[.98,.82,.25],[.27,.66,.4],[.24,.5,.85],[.55,.38,.78]];
CORES_PINTAR.forEach(c=>{const b=document.createElement("button");b.className="chip";b.style.background=hex(c);b.title="Pintar este elemento";b.onclick=()=>{mesmoElemento().forEach(p=>p.pintura=c);desenhar();};$("#fcores").appendChild(b);});
{const b=document.createElement("button");b.className="chip orig";b.title="Cor original";b.onclick=()=>{mesmoElemento().forEach(p=>p.pintura=null);desenhar();};$("#fcores").appendChild(b);}
function mesmoElemento(){if(sel<0||sel>=pecas.length)return[];const g=pecas[sel].g;return pecas.filter(p=>p.g===g);}
function modoFicha(ifc){$("#ficha .acoes").classList.toggle("so-enq",ifc);$("#fcores").style.display=ifc?"none":"";}
// comprimento: até 1 m em cm (diâmetro de tubo, espessura), acima em m; volume pequeno em litros
function medida(m){return m<1?String(+(m*100).toFixed(2)).replace(".",",")+" cm":num(m,2)+" m";}
function cota(m){return(m>0?"+":"")+num(m,2)+" m";}
function volume(v){return v<.01?num(v*1000,2)+" L":num(v,3)+" m³";}
// no IFC2x3 das instalações o elemento vem sem nome e como IfcFlowSegment: o tipo (IfcPipeSegmentType «Tubos…») diz o que é
function mostrarFichaCoord(){const f=$("#ficha"),c=selCo.c,el=c.el,j=selCo.j,classe=el.classes[el.c[j]],nome=el.nome[j];
 const tp=el.tipos&&el.t[j]>=0?el.tipos[el.t[j]]:["",""],ctp=tp[1]||"",pt=CLASSES_IFC[ctp.replace(/Type$/,"")]||CLASSES_IFC[classe]||"";
 $("#ftipo").textContent=c.disciplina||"Coordenação";$("#fnome").textContent=nome||tp[0]||pt||"Sem nome";$("#fdesc").textContent=pt?`${pt} · ${classe}`:classe;
 let h=`<h4>Elemento do IFC</h4><dl><dt>Nome</dt><dd>${esc(nome||"—")}</dd><dt>Classe IFC</dt><dd>${esc(classe)}</dd>${tp[0]?`<dt>Tipo</dt><dd>${esc(tp[0])}</dd>`:""}${ctp?`<dt>Classe do tipo</dt><dd>${esc(ctp)}</dd>`:""}<dt>Modelo</dt><dd>${esc(c.nome)}</dd></dl>`;
 // geometria medida na malha (coordenacao.geometria_da_malha) e as medidas que o próprio IFC escreve
 const g=el.geo&&el.geo[j];
 if(g)h+=`<h4>Geometria</h4><dl><dt>Planta</dt><dd>${medida(g[0])} × ${medida(g[1])}</dd><dt>Altura</dt><dd>${medida(g[2])}</dd>${g[3]!==null?`<dt>Volume</dt><dd>${volume(g[3])}</dd>`:""}<dt>Cota da base</dt><dd>${cota(g[4])}</dd><dt>Cota do topo</dt><dd>${cota(g[5])}</dd></dl>`;
 const md=el.med&&el.med[j];
 if(md&&md.length)h+=`<h4>Medidas do IFC</h4><dl>${md.map(([r,t,v])=>`<dt>${esc(r)}</dt><dd>${esc(t==="c"?medida(v):t==="a"?num(v,2)+" m²":t==="v"?volume(v):String(v))}</dd>`).join("")}</dl>`;
 $("#fcorpo").innerHTML=h;
 modoFicha(true);f.style.display="block";}
function mostrarFicha(k,barra){const f=$("#ficha");if(k<0){f.style.display="none";return;}modoFicha(false);
 const p=pecas[k],fi=(D.fichas||{})[p.e]||{nome:p.elemento,tipo:p.tipo,descricao:"",grupos:[]};
 $("#ftipo").textContent=fi.tipo;$("#fnome").textContent=fi.nome||p.elemento;$("#fdesc").textContent=fi.descricao;
 let h="";if(barra&&barra.anc){h+=`<h4>Peça escolhida</h4><dl><dt>Peça</dt><dd>${esc(barra.pos)}</dd></dl>`;}
 else if(barra&&barra.cabo){h+=`<h4>Cabo escolhido</h4><dl><dt>${barra.cabo===1?"Cordoalha":"Peça"}</dt><dd>${esc(barra.pos)}</dd><dt>Aço</dt><dd>CP 190 RB Ø ${String(barra.d).replace(".",",")} mm</dd></dl>`;}
 else if(barra){h+=`<h4>Barra escolhida</h4><dl><dt>Posição</dt><dd>${esc(barra.pos)}</dd><dt>Bitola</dt><dd>Ø ${String(barra.d).replace(".",",")} mm</dd></dl>`;}
 fi.grupos.forEach(([t,linhas])=>{if(linhas.length)h+=`<h4>${esc(t)}</h4><dl>${linhas.map(([r,v])=>`<dt>${esc(r)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;});
 $("#fcorpo").innerHTML=h;$("#a-vid").lastChild.textContent=p.vidro?"Opaco":"Transparente";f.style.display="block";}
$("#fechaficha").onclick=()=>{sel=-1;selCo=null;mostrarFicha(-1);desenhar();};
function atualizarTudo(){$("#tudo").style.display=(isolado!==null||pecas.some(p=>p.oculto))?"inline-flex":"none";}
$("#a-ocu").onclick=()=>{mesmoElemento().forEach(p=>p.oculto=true);sel=-1;mostrarFicha(-1);atualizarTudo();desenhar();};
$("#a-iso").onclick=()=>{if(sel<0)return;isolado=new Set([pecas[sel].g]);enquadrar(mesmoElemento());atualizarTudo();};
$("#a-vid").onclick=()=>{const ps=mesmoElemento(),v=!(ps[0]&&ps[0].vidro);ps.forEach(p=>p.vidro=v);mostrarFicha(sel);desenhar();};
// elemento de IFC: caixa de pelo menos 4 m de lado, para ver em volta dele (uma conexão de tubo tem poucos cm)
$("#a-enq").onclick=()=>{if(selCo){const el=selCo.c.el,j=selCo.j,lo=[...el.lo.slice(j*3,j*3+3)],hi=[...el.hi.slice(j*3,j*3+3)];
 for(let e=0;e<3;e++){const f=Math.max(0,4-(hi[e]-lo[e]))/2;lo[e]-=f;hi[e]+=f;}enquadrar([{lo,hi}]);}else enquadrar(mesmoElemento());};
$("#tudo").onclick=()=>{isolado=null;pecas.forEach(p=>p.oculto=false);atualizarTudo();desenhar();};
function enquadrar(ps){if(!ps.length)return;const lo=[0,1,2].map(e=>Math.min(...ps.map(p=>p.lo[e]))),hi=[0,1,2].map(e=>Math.max(...ps.map(p=>p.hi[e])));
 cam.alvo=[0,1,2].map(e=>(lo[e]+hi[e])/2);cam.dist=Math.max(1.5,CAM.distancia*Math.hypot(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])*1.2);desenhar();}
function escolher(x,y){const k=idNoPixel(x,y,true);let barra=null;sel=k;selCo=null;
 if(k>=BASE_CO){sel=-1;const c=CO.find(o=>k>=o.base&&k<o.base+o.elementos);if(c&&c.el&&k-c.base<c.el.n.length){selCo={c,j:k-c.base};mostrarFichaCoord();}else mostrarFicha(-1);desenhar();return;}
 if(k>=pecas.length&&k<pecas.length+nBar){const i=k-pecas.length;const ch=D.barras.chaves[D.barras.k[i]];barra={pos:D.barras.pos[i],d:D.barras.d[i]};if(D.barras.L&&D.barras.L.i.includes(i))barra={pos:`${barra.pos}, ${D.barras.L.nome}`,anc:1};sel=pecas.findIndex(p=>p.e===ch);}
 else if(k>=pecas.length+nBar&&C){const i=k-pecas.length-nBar,j=i-nCab;
  if(j<0)barra={pos:C.pos[i],d:C.d[i],cabo:C.t[i]};else if(j<C.anc.k.length)barra={pos:C.anc.tipo[j]==="A"?"Ancoragem ativa":"Ancoragem passiva",anc:1};
  const kk=j<0?C.k[i]:C.anc.k[j];sel=kk===undefined?-1:pecas.findIndex(p=>p.e===C.chaves[kk]);}
 mostrarFicha(sel,barra);desenhar();}
