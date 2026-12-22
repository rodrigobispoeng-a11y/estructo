// ---------------------------------------------------------------- estado da vista
const pavOn={},tipoOn={},corTipo={},nomesTipo={VigaAlavanca:"Viga alavanca"},plural={Pilar:"Pilares",Viga:"Vigas",Laje:"Lajes",Sapata:"Sapatas",Bloco:"Blocos",Estaca:"Estacas",Escada:"Escadas",Muro:"Muros",VigaAlavanca:"Vigas alavanca",Enchimento:"Enchimentos"};
let arestasOn=true,opacGlobal=1,modoCor="tipo",armOn=false,cabOn=true,armVidro=true,cheia=true,sel=-1,isolado=null;
const PALETA=[[.85,.42,.36],[.36,.6,.85],[.45,.72,.47],[.93,.72,.3],[.62,.47,.8],[.3,.7,.7],[.86,.5,.66],[.6,.6,.38]];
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
// planos de corte: {P, N, pav}, N para o lado que sai (16a-planos-de-corte); «Ver um pavimento» é um plano horizontal
const MAX_PLANOS=6,planos=[];
const guardado=(P,tol)=>planos.every(q=>(P[0]-q.P[0])*q.N[0]+(P[1]-q.P[1])*q.N[1]+(P[2]-q.P[2])*q.N[2]<=tol);
$("#cortepav").onchange=e=>{const v=e.target.value,i=planos.findIndex(p=>p.pav);if(i>=0)planos.splice(i,1);acender(null);
 if(v!==""){const a=andares[+v],ps=pecas.filter(p=>p.pavimento===a.n&&(p.o||1)===a.o);const zt=Math.max(...ps.filter(p=>p.tipo!=="Pilar").map(p=>p.hi[2]),...ps.map(p=>p.lo[2]));
  if(isFinite(zt)){if(planos.length>=MAX_PLANOS)planos.pop();planos.push({P:[centro[0],centro[1],zt+.01],N:[0,0,1],pav:true});enquadrar(pecas.filter(p=>p.lo[2]<zt&&visivel(p)));}}else irPara("axon");desenhar();};
$("#cheia").onchange=e=>{cheia=e.target.checked;desenhar();};
{const h=c=>"#"+c.map(x=>Math.round(x*255).toString(16).padStart(2,"0")).join("");$("#corsecao").value=h(AP.corte);
 $("#corsecao").oninput=e=>{AP.corte=rgb(e.target.value);AP.hachura=null;desenhar();};}
$("#semcorte").onclick=()=>{planos.length=0;$("#cortepav").value="";acender(null);};
$("#arestas").onchange=e=>{arestasOn=e.target.checked;desenhar();};
$("#opac").oninput=e=>{opacGlobal=e.target.value/100;$("#opacv").textContent=opacGlobal>=1?"opaca":`${100-e.target.value}% transparente`;desenhar();};
$("#modocor").onchange=e=>{modoCor=e.target.value;desenhar();};
$("#armon").onchange=e=>{armOn=e.target.checked;desenhar();};$("#armvidro").onchange=e=>{armVidro=e.target.checked;desenhar();};$("#cabon").onchange=e=>{cabOn=e.target.checked;desenhar();};
// painéis: um de cada vez
let modoMedir=false;
$$("#ferr button[data-p]").forEach(b=>b.onclick=()=>{const p=$("#"+b.dataset.p),abrir=!p.classList.contains("on");
 $$(".painel").forEach(x=>x.classList.remove("on"));$$("#ferr button[data-p]").forEach(x=>x.classList.remove("on"));
 if(abrir){p.classList.add("on");b.classList.add("on");}modoMedir=abrir&&b.dataset.p==="p-medir";modoCorte=abrir&&b.dataset.p==="p-corte";previaCorte=null;dica(modoCorte?TOCAR_FACE:"");cv.style.cursor=modoMedir?"crosshair":"";desenhar();});
