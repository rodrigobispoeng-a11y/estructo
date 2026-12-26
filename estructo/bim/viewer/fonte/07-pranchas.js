// ---------------------------------------------------------------- pranchas e relatórios
// G14V.12 (08/12/2026): com D.pranchas_site, as folhas ficam no site e só saem depois do login (o 3D é aberto).
// G14V.14 (22/12/2026): os relatórios (resumo estrutural e relatório geral) usam o mesmo caminho, na aba deles
const BASE=location.pathname.replace(/\/+$/,"");
D.relatorios=D.relatorios||[];
const PRANCHAS={lista:"#lista",folha:"#folha",itens:()=>D.pranchas,o:"As pranchas",titulo:"Pranchas do projeto",nenhum:"Nenhuma prancha publicada.",espera:"Carregando as pranchas…"};
const RELATORIOS={lista:"#listare",folha:"#folhare",itens:()=>D.relatorios,o:"Os relatórios",titulo:"Relatórios do projeto",nenhum:"Nenhum relatório neste arquivo.",espera:"Carregando os relatórios…",baixar:true};
let entrou=false;
function listar(A){$(A.lista).innerHTML="";A.itens().forEach((p,k)=>{const d=document.createElement("div");d.innerHTML=`<svg class="ic"><use href="#${A.baixar?"i-relatorio":"i-folha"}"/></svg>${esc(p.titulo)}`;d.onclick=()=>abrirPrancha(A,k);$(A.lista).appendChild(d);});}
function mostrarPdf(A,p,blob){const f=$(A.folha),u=URL.createObjectURL(blob);f.innerHTML="";
 if(A.baixar){const b=document.createElement("div");b.className="barrapdf";b.innerHTML=`<b>${esc(p.titulo)}</b><a class="botao" target="_blank" rel="noopener">Abrir em outra aba</a><a class="botao prim"><svg class="ic"><use href="#i-baixar"/></svg>Baixar PDF</a>`;
  const[abre,baixa]=b.querySelectorAll("a");abre.href=baixa.href=u;baixa.download=(p.arquivo||p.titulo)+".pdf";f.appendChild(b);}
 const e=document.createElement("iframe");e.title=p.titulo;e.src=u;f.appendChild(e);}
function aviso(A,t){$(A.folha).innerHTML=`<span id="vazio">${esc(t)}</span>`;}
function publicadas(j){entrou=true;const r=new Set(D.relatorios.map(p=>p.nome));D.pranchas=j.pranchas.filter(p=>!r.has(p.nome)).map(p=>({titulo:p.titulo,nome:p.nome,pdf:true}));}
function abrirPrimeira(A){listar(A);if(A.itens().length)abrirPrancha(A,0);else aviso(A,A.nenhum);}
function pedirLogin(A){$(A.lista).innerHTML="";[PRANCHAS,RELATORIOS].forEach(x=>{if(x!==A)$(x.folha).innerHTML="";});entrou=false;
 $(A.folha).innerHTML=`<form id="entrar"><h3>${A.titulo}</h3><p>${D.login_obra?"Digite a senha que o escritório enviou.":"Entre com o login e a senha que o escritório enviou."}</p><div ${D.login_obra?'style="display:none"':""}><label for="lg">Login</label><input id="lg" autocomplete="username" autocapitalize="none" value="${esc(D.login_obra||"")}"></div><label for="sn">Senha</label><input id="sn" type="password" autocomplete="current-password" required><button class="botao prim" type="submit">Entrar</button><div class="erro" id="er"></div></form>`;
 $("#entrar").onsubmit=ev=>{ev.preventDefault();$("#er").textContent="";
  fetch(BASE+"/entrar",{method:"POST",headers:{"Content-Type":"application/json"},credentials:"same-origin",body:JSON.stringify({login:$("#lg").value,senha:$("#sn").value})})
  .then(r=>r.json().then(j=>[r.status,j])).then(([st,j])=>{if(st===200){publicadas(j);abrirPrimeira(A);}
   else $("#er").textContent=(D.login_obra&&st===401)?"Senha incorreta.":(j.erro||"Não foi possível entrar.");}).catch(()=>{$("#er").textContent="Sem conexão com o site.";});};
 setTimeout(()=>(D.login_obra?$("#sn"):$("#lg")).focus());}
function abrirPrancha(A,k){const p=A.itens()[k];[...$(A.lista).children].forEach((e,i)=>e.classList.toggle("on",i===k));
 if(D.pranchas_site){fetch(BASE+"/pranchas/"+encodeURIComponent(p.nome),{credentials:"same-origin"}).then(r=>{if(r.status===401){pedirLogin(A);return null;}if(!r.ok){aviso(A,"Arquivo não encontrado.");return null;}return r.blob();}).then(b=>{if(b)mostrarPdf(A,p,b);}).catch(()=>aviso(A,"Sem conexão com o site."));return;}
 if(p.pdf){fetch(p.uri).then(r=>r.blob()).then(b=>mostrarPdf(A,p,b));return;}
 const f=$(A.folha);f.innerHTML="";const e=document.createElement("img");e.src=p.uri;f.appendChild(e);}
function abrirDoSite(A){
 if(location.protocol==="file:"){aviso(A,A.o+" ficam no site: abra este modelo pelo link ou pelo QR code das pranchas.");return;}
 if(entrou){if(!$(A.folha).querySelector("iframe"))abrirPrimeira(A);return;}
 if($(A.folha).querySelector("#entrar"))return;
 $(A.lista).innerHTML="";aviso(A,A.espera);
 fetch(BASE+"/pranchas",{credentials:"same-origin"}).then(r=>r.status===401?(pedirLogin(A),null):r.json()).then(j=>{if(j){publicadas(j);abrirPrimeira(A);}}).catch(()=>aviso(A,"Sem conexão com o site."));}
function abrirAbaPranchas(){if(D.pranchas_site)abrirDoSite(PRANCHAS);}
function abrirAbaRelatorios(){if(D.pranchas_site)abrirDoSite(RELATORIOS);else if(!$("#folhare").firstChild)abrirPrimeira(RELATORIOS);}
listar(PRANCHAS);if(D.relatorios.length)$("#bre").style.display="";
if(!D.pranchas_site&&D.pranchas.length)abrirPrancha(PRANCHAS,0);
