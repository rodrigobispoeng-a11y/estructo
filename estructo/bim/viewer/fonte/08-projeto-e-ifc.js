// ---------------------------------------------------------------- projeto e IFC
function baixarIFC(){const b=Uint8Array.from(atob(D.ifc.gz),c=>c.charCodeAt(0));
 const salvar=blob=>{const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=D.ifc.nome;document.body.appendChild(a);a.click();a.remove();};
 if(window.DecompressionStream)new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).blob().then(salvar);
 else salvar(new Blob([b],{type:"application/gzip"}));}
if(D.ifc){$("#baixar").style.display="flex";$("#baixar").onclick=baixarIFC;}
(function(){const g=$("#grade");g.innerHTML=`<h1>${esc(D.titulo)}<small>${esc(SUB)}</small></h1>`;
 (D.projeto||[]).forEach(([t,linhas])=>{if(!linhas.length)return;const c=document.createElement("div");c.className="cartao";
  c.innerHTML=`<h3>${esc(t)}</h3><dl>${linhas.map(([r,v])=>`<dt>${esc(r)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;g.appendChild(c);});
 const c=document.createElement("div");c.className="cartao";c.innerHTML=`<h3>Neste arquivo</h3><ul><li>Modelo 3D da estrutura, com os dados de cada elemento.</li>${D.barras?"<li>Armaduras dos detalhes emitidos.</li>":""}${D.cabos?"<li>Cabos das lajes protendidas, com as ancoragens.</li>":""}<li>${D.pranchas_site?"Pranchas do projeto no site, com senha":D.pranchas.length+" prancha(s) do projeto"}.</li>${(D.coordenacao||[]).map(c=>`<li>Modelo da disciplina ${esc(c.disciplina)}: ${esc(c.nome)}.</li>`).join("")}${D.ifc?`<li>Modelo IFC (${num(D.ifc.tamanho/1048576,1)} MB) para abrir em programas BIM.</li>`:""}</ul>${D.ifc?'<div class="botoes"><button class="botao prim" id="baixar2">Baixar IFC</button></div>':""}<p style="color:var(--sub);font-size:13px;margin:12px 0 0">Abre em qualquer navegador, sem instalar nada e sem internet.</p>`;
 g.appendChild(c);if(D.ifc)$("#baixar2").onclick=baixarIFC;})();
