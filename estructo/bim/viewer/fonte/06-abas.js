// ---------------------------------------------------------------- abas
function aba(q){[["#b3d","#v3d"],["#bpr","#vpr"],["#bre","#vre"],["#bpj","#projeto"]].forEach(([b,s])=>{$(b).classList.toggle("on",b===q);$(s).classList.toggle("on",b===q);});if(q==="#b3d")desenhar();}
$("#b3d").onclick=()=>aba("#b3d");$("#bpr").onclick=()=>{aba("#bpr");abrirAbaPranchas();};$("#bre").onclick=()=>{aba("#bre");abrirAbaRelatorios();};$("#bpj").onclick=()=>aba("#bpj");
if(location.hash==="#pranchas")setTimeout(()=>{aba("#bpr");abrirAbaPranchas();});if(location.hash==="#relatorios"&&D.relatorios.length)setTimeout(()=>{aba("#bre");abrirAbaRelatorios();});if(location.hash==="#projeto")setTimeout(()=>aba("#bpj"));
