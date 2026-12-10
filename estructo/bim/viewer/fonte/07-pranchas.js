// ---------------------------------------------------------------- pranchas
// G14V.12 (08/12/2026): com D.pranchas_site, as folhas ficam no site e só saem depois do login (o 3D é aberto)
const BASE=location.pathname.replace(/\/+$/,"");
function listar(){$("#lista").innerHTML="";D.pranchas.forEach((p,k)=>{const d=document.createElement("div");d.innerHTML=`<svg class="ic"><use href="#i-folha"/></svg>${esc(p.titulo)}`;d.onclick=()=>abrirPrancha(k);$("#lista").appendChild(d);});}
function mostrarPdf(blob){const f=$("#folha");f.innerHTML="";const e=document.createElement("iframe");e.src=URL.createObjectURL(blob);f.appendChild(e);}
function aviso(t){$("#folha").innerHTML=`<span id="vazio">${esc(t)}</span>`;}
function pedirLogin(){$("#lista").innerHTML="";
 $("#folha").innerHTML=`<form id="entrar"><h3>Pranchas do projeto</h3><p>${D.login_obra?"Digite a senha das pranchas que o escritório enviou.":"Entre com o login e a senha que o escritório enviou."}</p><div ${D.login_obra?'style="display:none"':""}><label for="lg">Login</label><input id="lg" autocomplete="username" autocapitalize="none" value="${esc(D.login_obra||"")}"></div><label for="sn">Senha</label><input id="sn" type="password" autocomplete="current-password" required><button class="botao prim" type="submit">Entrar</button><div class="erro" id="er"></div></form>`;
 $("#entrar").onsubmit=ev=>{ev.preventDefault();$("#er").textContent="";
  fetch(BASE+"/entrar",{method:"POST",headers:{"Content-Type":"application/json"},credentials:"same-origin",body:JSON.stringify({login:$("#lg").value,senha:$("#sn").value})})
  .then(r=>r.json().then(j=>[r.status,j])).then(([st,j])=>{if(st===200){D.pranchas=j.pranchas.map(p=>({titulo:p.titulo,nome:p.nome,pdf:true}));listar();if(D.pranchas.length)abrirPrancha(0);else aviso("Nenhuma prancha publicada.");}
   else $("#er").textContent=(D.login_obra&&st===401)?"Senha incorreta.":(j.erro||"Não foi possível entrar.");}).catch(()=>{$("#er").textContent="Sem conexão com o site.";});};
 setTimeout(()=>(D.login_obra?$("#sn"):$("#lg")).focus());}
function abrirPrancha(k){const p=D.pranchas[k];[...$("#lista").children].forEach((e,i)=>e.classList.toggle("on",i===k));
 if(D.pranchas_site){fetch(BASE+"/pranchas/"+encodeURIComponent(p.nome),{credentials:"same-origin"}).then(r=>{if(r.status===401){pedirLogin();return null;}if(!r.ok){aviso("Prancha não encontrada.");return null;}return r.blob();}).then(b=>{if(b)mostrarPdf(b);}).catch(()=>aviso("Sem conexão com o site."));return;}
 const f=$("#folha");f.innerHTML="";const e=document.createElement(p.pdf?"iframe":"img");
 if(p.pdf){fetch(p.uri).then(r=>r.blob()).then(b=>{e.src=URL.createObjectURL(b);});}else e.src=p.uri;f.appendChild(e);}
let pranchasAbertas=false;
function abrirAbaPranchas(){if(!D.pranchas_site||pranchasAbertas)return;pranchasAbertas=true;
 if(location.protocol==="file:"){aviso("As pranchas ficam no site: abra este modelo pelo link ou pelo QR code das pranchas.");return;}
 $("#lista").innerHTML="";aviso("Carregando as pranchas…");
 fetch(BASE+"/pranchas",{credentials:"same-origin"}).then(r=>r.status===401?(pedirLogin(),null):r.json()).then(j=>{if(!j)return;D.pranchas=j.pranchas.map(p=>({titulo:p.titulo,nome:p.nome,pdf:true}));listar();if(D.pranchas.length)abrirPrancha(0);else aviso("Nenhuma prancha publicada.");}).catch(()=>aviso("Sem conexão com o site."));}
listar();
if(!D.pranchas_site&&D.pranchas.length)abrirPrancha(0);
