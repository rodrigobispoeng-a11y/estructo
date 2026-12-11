// ---------------------------------------------------------------- shaders (luz do Trimble, a mesma da vista 3D)
// inst: placa de ancoragem por instância (modelo em cm locais a, b, u → a vertical, b = u × a, u para dentro, na origem io)
const VS=`attribute vec3 p;attribute vec3 n;attribute vec3 c;attribute vec3 io;attribute vec2 idr;uniform mat4 m;uniform float puxa;uniform float inst;varying vec3 vn;varying vec3 vp;varying vec3 vc;
void main(){vec3 P=p,N=n;if(inst>.5){vec3 U=normalize(vec3(idr,0.)),A=vec3(0.,0.,1.),B=cross(U,A);P=io+(p.x*A+p.y*B+p.z*U)*.01;N=n.x*A+n.y*B+n.z*U;}
vn=N;vp=P;vc=c;gl_Position=m*vec4(P,1.);gl_Position.z-=puxa*gl_Position.w;}`;
const FS=`precision highp float;varying vec3 vn;varying vec3 vp;varying vec3 vc;uniform vec3 cor;uniform float porVertice;uniform vec3 olho;uniform vec3 luz;
uniform vec3 cmin;uniform vec3 cmax;uniform float modo;uniform float cap;uniform vec3 secao;uniform vec3 hachura;uniform float alfa;uniform float linha;uniform float teste;uniform vec3 blo;uniform vec3 bhi;uniform float relevo;uniform vec3 luz2;
void main(){if(any(lessThan(vp,cmin))||any(greaterThan(vp,cmax)))discard;if(linha>.5){vec3 w=olho-vp;if(dot(vn,w)<0.&&dot(vc,w)<0.)discard;}vec3 base=porVertice>.5?vc:cor;
if(modo>.5){gl_FragColor=vec4(base,alfa);return;}vec3 nn=normalize(vn);
if(!gl_FrontFacing){if(cap>.5){float c=1.;
if(teste>.5){vec3 lo=max(blo,cmin),hi=min(bhi,cmax),d=vp-olho;vec3 tlo=(lo-olho)/d,thi=(hi-olho)/d;vec3 tn=min(tlo,thi);
 vec3 dc=vec3(d.x>0.?float(cmin.x>blo.x):float(cmax.x<bhi.x),d.y>0.?float(cmin.y>blo.y):float(cmax.y<bhi.y),d.z>0.?float(cmin.z>blo.z):float(cmax.z<bhi.z));
 c=tn.x>=tn.y&&tn.x>=tn.z?dc.x:(tn.y>=tn.z?dc.y:dc.z);if(c<.5&&teste>1.5)discard;}
if(c>.5){float h=mod(gl_FragCoord.x+gl_FragCoord.y,9.);gl_FragColor=vec4(h<1.6?hachura:secao,1.);return;}}nn=-nn;}
vec3 v=normalize(olho-vp);float g=1.-abs(dot(nn,v));
vec3 col=base*(${AP.ambiente.toFixed(4)}+${AP.difusa.toFixed(4)}*max(dot(nn,luz),0.))+${AP.rasante.toFixed(4)}*pow(g,${AP.potencia.toFixed(2)})*base;
// nervuras (P.4e3d3d): a luz do Trimble vem quase do olho e apaga o relevo; nelas, uma 2ª luz de cima e de lado
// modula o tom (média ≈ 1, o mesmo tom do tubo liso em volta) e dá um brilho curto de aço
if(relevo>.5){float d2=max(dot(nn,luz2),0.);col=col*(.72+.56*d2)+.18*pow(max(dot(reflect(-luz2,nn),v),0.),24.);}
gl_FragColor=vec4(min(col,vec3(1.)),alfa);}`;
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error(gl.getShaderInfoLog(o));return o;}
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);gl.useProgram(pr);
const L={};["p","n","c","io","idr"].forEach(a=>L[a]=gl.getAttribLocation(pr,a));["m","cor","porVertice","olho","luz","cmin","cmax","modo","cap","secao","hachura","alfa","linha","puxa","teste","blo","bhi","inst","relevo","luz2"].forEach(u=>L[u]=gl.getUniformLocation(pr,u));
gl.enableVertexAttribArray(L.p);gl.enableVertexAttribArray(L.n);gl.enable(gl.DEPTH_TEST);
gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1);
