// ---------------------------------------------------------------- estado da vista
const pavOn={},tipoOn={},corTipo={},nomesTipo={VigaAlavanca:"Viga alavanca"},plural={Pilar:"Pilares",Viga:"Vigas",Laje:"Lajes",Sapata:"Sapatas",Bloco:"Blocos",Estaca:"Estacas",Escada:"Escadas",Muro:"Muros",VigaAlavanca:"Vigas alavanca",Enchimento:"Enchimentos"};
let arestasOn=true,opacGlobal=1,modoCor="tipo",armOn=false,cabOn=true,armVidro=true,cheia=true,sel=-1,isolado=null;
const caixa={lo:min.map(x=>x-1),hi:max.map(x=>x+1)},PALETA=[[.85,.42,.36],[.36,.6,.85],[.45,.72,.47],[.93,.72,.3],[.62,.47,.8],[.3,.7,.7],[.86,.5,.66],[.6,.6,.38]];
const pavsComPeca=D.pavimentos.filter(n=>pecas.some(p=>p.pavimento===n));
function hex(c){return"#"+c.map(x=>Math.round(Math.max(0,Math.min(1,x))*255).toString(16).padStart(2,"0")).join("");}
function rgb(h){return[1,3,5].map(i=>parseInt(h.substr(i,2),16)/255);}
function linhaCaixa(alvo,nome,mapa,cor){mapa[nome]=true;const d=document.createElement("div");d.className="linha";
 d.innerHTML=`<label><input type=checkbox checked> ${esc(plural[nome]||nome)}</label>`+(cor?`<input type=color value="${hex(cor)}" title="Cor">`:"");
 d.querySelector("input[type=checkbox]").onchange=e=>{mapa[nome]=e.target.checked;desenhar();};
 if(cor)d.querySelector("input[type=color]").oninput=e=>{corTipo[nome]=rgb(e.target.value);modoCor="tipo";$("#modocor").value="tipo";desenhar();};alvo.appendChild(d);}
[...pavsComPeca].reverse().forEach(n=>linhaCaixa($("#pavs"),n,pavOn));
const tipos=[...new Set(pecas.map(p=>p.tipo))];
tipos.forEach(t=>{corTipo[t]=pecas.find(p=>p.tipo===t).cor.slice();linhaCaixa($("#tipos"),t,tipoOn,corTipo[t]);});
const andares=[];pavsComPeca.forEach(n=>{const os=[...new Set(pecas.filter(p=>p.pavimento===n).map(p=>p.o||1))].sort((a,b)=>a-b);
 os.forEach(o=>andares.push({n,o,rot:os.length>1?`${n} ${o}`:n}));});
andares.forEach((a,i)=>{const o=document.createElement("option");o.value=i;o.textContent=a.rot;$("#cortepav").appendChild(o);});
// caixa de corte: duas réguas por direção
const NOMES_EIXO=[["Leste–oeste","X"],["Norte–sul","Y"],["Altura","Z"]];
NOMES_EIXO.forEach(([nome],e)=>{const d=document.createElement("div");d.className="eixo";
 d.innerHTML=`<div class="rot"><b>${nome}</b><span class="valor" id="ev${e}"></span></div><span>de</span><input type=range min=0 max=1000 value=0 data-e=${e} data-l=0><span>até</span><input type=range min=0 max=1000 value=1000 data-e=${e} data-l=1>`;$("#eixos").appendChild(d);});
function rotularCaixa(){[0,1,2].forEach(e=>{const a=Math.max(caixa.lo[e],min[e]),b=Math.min(caixa.hi[e],max[e]);
 $("#ev"+e).textContent=(caixa.lo[e]<=min[e]&&caixa.hi[e]>=max[e])?"sem corte":(e===2?`cota ${num(a)} a ${num(b)} m`:`${num(a-min[e])} a ${num(b-min[e])} m`);});}
function lerCaixa(){$$("#eixos input").forEach(r=>{const e=+r.dataset.e,f=r.value/1000,v=min[e]+f*(max[e]-min[e]);
 if(r.dataset.l==="0")caixa.lo[e]=f<=0?min[e]-1:v;else caixa.hi[e]=f>=1?max[e]+1:v;});}
function escreverCaixa(){$$("#eixos input").forEach(r=>{const e=+r.dataset.e,v=r.dataset.l==="0"?caixa.lo[e]:caixa.hi[e];
 r.value=Math.round(Math.max(0,Math.min(1,(v-min[e])/((max[e]-min[e])||1)))*1000);});rotularCaixa();}
$$("#eixos input").forEach(r=>r.oninput=()=>{lerCaixa();$("#cortepav").value="";rotularCaixa();desenhar();});
$("#cortepav").onchange=e=>{const v=e.target.value;caixa.lo=min.map(x=>x-1);caixa.hi=max.map(x=>x+1);
 if(v!==""){const a=andares[+v],ps=pecas.filter(p=>p.pavimento===a.n&&(p.o||1)===a.o);const zt=Math.max(...ps.filter(p=>p.tipo!=="Pilar").map(p=>p.hi[2]),...ps.map(p=>p.lo[2]));
  if(isFinite(zt)){caixa.hi[2]=zt+.01;enquadrar(pecas.filter(p=>p.lo[2]<zt&&visivel(p)));}}else irPara("axon");escreverCaixa();desenhar();};
$("#cheia").onchange=e=>{cheia=e.target.checked;desenhar();};
{const h=c=>"#"+c.map(x=>Math.round(x*255).toString(16).padStart(2,"0")).join("");$("#corsecao").value=h(AP.corte);
 $("#corsecao").oninput=e=>{AP.corte=rgb(e.target.value);AP.hachura=null;desenhar();};}
$("#semcorte").onclick=()=>{caixa.lo=min.map(x=>x-1);caixa.hi=max.map(x=>x+1);$("#cortepav").value="";escreverCaixa();desenhar();};
$("#arestas").onchange=e=>{arestasOn=e.target.checked;desenhar();};
$("#opac").oninput=e=>{opacGlobal=e.target.value/100;$("#opacv").textContent=opacGlobal>=1?"opaca":`${100-e.target.value}% transparente`;desenhar();};
$("#modocor").onchange=e=>{modoCor=e.target.value;desenhar();};
$("#armon").onchange=e=>{armOn=e.target.checked;desenhar();};$("#armvidro").onchange=e=>{armVidro=e.target.checked;desenhar();};$("#cabon").onchange=e=>{cabOn=e.target.checked;desenhar();};
// painéis: um de cada vez
let modoMedir=false;
$$("#ferr button[data-p]").forEach(b=>b.onclick=()=>{const p=$("#"+b.dataset.p),abrir=!p.classList.contains("on");
 $$(".painel").forEach(x=>x.classList.remove("on"));$$("#ferr button[data-p]").forEach(x=>x.classList.remove("on"));
 if(abrir){p.classList.add("on");b.classList.add("on");}modoMedir=abrir&&b.dataset.p==="p-medir";cv.style.cursor=modoMedir?"crosshair":"";desenhar();});
