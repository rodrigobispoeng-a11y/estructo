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
 ['corte', 'caixa.hi[2]=(min[2]+max[2])/2;'],
 ['corte-x', 'caixa.lo[0]=min[0]+(max[0]-min[0])*.4;cam.az+=200;'],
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
      res[arq][nome] = await p.evaluate((js) => { const s={az:cam.az,el:cam.el,dist:cam.dist,alvo:cam.alvo.slice(),lo:caixa.lo.slice(),hi:caixa.hi.slice()};
        eval(js); ajustar(); cena(); const u=cv.toDataURL('image/png');
        Object.assign(cam,{az:s.az,el:s.el,dist:s.dist,alvo:s.alvo});caixa.lo=s.lo;caixa.hi=s.hi;sel=-1;opacGlobal=1;modoCor="tipo";arestasOn=true;pecas.forEach(p=>{p.vidro=false;p.oculto=false;});
        return {u};
      }, js).catch(e=>({erro:String(e)}));
    }
    await p.close();
  }
  const out={};for (const [nome] of ESTADOS){out[nome]=[res[A][nome],res[B][nome]];}
  fs.writeFileSync(saida, JSON.stringify(out));
   await b.close();
})();
