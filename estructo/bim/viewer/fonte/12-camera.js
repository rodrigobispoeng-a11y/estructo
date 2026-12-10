// ---------------------------------------------------------------- câmera (a axonométrica da janela 3D)
const cam={az:CAM.azimute,el:CAM.elevacao,dist:CAM.distancia*diag,alvo:centro.slice()};
const VISTAS={axon:[CAM.azimute,CAM.elevacao],topo:[-90,89.9],frente:[-90,0],tras:[90,0],esquerda:[180,0],direita:[0,0]};
function irPara(nome){const v=VISTAS[nome];cam.az=v[0];cam.el=v[1];cam.alvo=centro.slice();cam.dist=CAM.distancia*diag;desenhar();}
$$(".vistas button").forEach(b=>b.onclick=()=>irPara(b.dataset.v));$("#t-inicio").onclick=()=>irPara("axon");
function dirOlho(){const a=cam.az*rad,e=cam.el*rad;return[Math.cos(e)*Math.cos(a),Math.cos(e)*Math.sin(a),Math.sin(e)];}
function posOlho(){const o=dirOlho();return cam.alvo.map((c,i)=>c+o[i]*cam.dist);}
function mul(a,b){const r=new Float32Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];r[i*4+j]=s;}return r;}
function matriz(){const o=dirOlho(),E=posOlho(),f=o.map(x=>-x),up=Math.abs(cam.el)>89?[Math.cos(cam.az*rad+Math.PI),Math.sin(cam.az*rad+Math.PI),0]:[0,0,1];
 let s=[f[1]*up[2]-f[2]*up[1],f[2]*up[0]-f[0]*up[2],f[0]*up[1]-f[1]*up[0]];const ls=Math.hypot(...s)||1;s=s.map(x=>x/ls);
 const u=[s[1]*f[2]-s[2]*f[1],s[2]*f[0]-s[0]*f[2],s[0]*f[1]-s[1]*f[0]];
 const V=new Float32Array([s[0],u[0],-f[0],0,s[1],u[1],-f[1],0,s[2],u[2],-f[2],0,-(s[0]*E[0]+s[1]*E[1]+s[2]*E[2]),-(u[0]*E[0]+u[1]*E[1]+u[2]*E[2]),f[0]*E[0]+f[1]*E[1]+f[2]*E[2],1]);
 const asp=cv.width/cv.height,t=1/Math.tan(CAM.campo/2*rad),pe=Math.max(cam.dist*.02,cam.dist-diag*.6),lo=cam.dist+diag*.6;   // planos justos: sem a grade das nervuras vazando pela capa
 const P=new Float32Array([t/asp,0,0,0,0,t,0,0,0,0,(lo+pe)/(pe-lo),-1,0,0,2*lo*pe/(pe-lo),0]);
 const l=AP.luz,luz=[0,1,2].map(i=>l[0]*s[i]+l[1]*u[i]+l[2]*o[i]);return{M:mul(P,V),s,u,E,luz};}
