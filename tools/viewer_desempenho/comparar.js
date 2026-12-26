// G14V.6: desenha o viewer A e o B nas mesmas 14 situações e grava as capturas (PNG em JSON) para o diff.py.
// node comparar.js A.html B.html saida.json
const { chromium } = require('playwright'); const fs=require('fs');
const ESTADOS = [
 ['inicio', ''],
 ['giro', 'cam.az+=137;cam.el=35;'],
 ['perto', 'cam.az+=60;cam.dist*=.12;'],
 ['dentro', 'cam.dist*=.02;'],
 ['topo', 'irPara("topo");'],
 ['baixo', 'cam.el=-30;cam.az+=20;'],
 ['corte', 'cortar(2,1,(min[2]+max[2])/2);'],
 ['corte-x', 'cortar(0,-1,min[0]+(max[0]-min[0])*.4);cam.az+=200;'],
 ['selecao', 'sel=Math.floor(pecas.length/2);'],
 ['transp', 'opacGlobal=.5;'],
 ['vidro-um', 'pecas.slice(0,40).forEach(p=>p.vidro=true);'],
 ['cor-pav', 'modoCor="pav";'],
 ['sem-arestas', 'arestasOn=false;'],
 ['oculto', 'pecas.filter((p,i)=>i%3==0).forEach(p=>p.oculto=true);'],
];
(async () => {
  const [A,B,saida]=process.argv.slice(2);
  const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const res={};
  for (const arq of [A,B]) {
    const p = await b.newPage({viewport:{width:1200,height:800}, deviceScaleFactor:1});
    await p.goto('file://' + arq, {waitUntil:'load'});
    await p.waitForFunction(() => typeof cena === 'function' && (typeof CO === 'undefined' || CO.every(c => c.pronto || c.erro || !c.on)));
    res[arq]={};
    for (const [nome, js] of ESTADOS) {
      res[arq][nome] = await p.evaluate((js) => { const s={az:cam.az,el:cam.el,dist:cam.dist,alvo:cam.alvo.slice()};
        // corte: plano (22/12/2026) ou, no viewer de antes, a caixa das réguas
        const antigo=typeof planos==='undefined',lim=antigo?[caixa.lo.slice(),caixa.hi.slice()]:null;
        const cortar=(e,s,v)=>{if(antigo){caixa[s>0?'hi':'lo'][e]=v;return;}const P=centro.slice(),N=[0,0,0];P[e]=v;N[e]=s;planos.push({P,N});};
        eval(js); ajustar(); cena(); const u=cv.toDataURL('image/png');
        Object.assign(cam,{az:s.az,el:s.el,dist:s.dist,alvo:s.alvo});if(antigo)[caixa.lo,caixa.hi]=lim;else planos.length=0;sel=-1;opacGlobal=1;modoCor="tipo";arestasOn=true;pecas.forEach(p=>{p.vidro=false;p.oculto=false;});
        return {u};
      }, js).catch(e=>({erro:String(e)}));
    }
    await p.close();
  }
  const out={};for (const [nome] of ESTADOS){out[nome]=[res[A][nome],res[B][nome]];}
  fs.writeFileSync(saida, JSON.stringify(out));
   await b.close();
})();
