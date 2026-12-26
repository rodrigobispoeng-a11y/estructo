// G14V.6: abre o viewer no Chromium sem GPU (SwiftShader) e mede abertura e ms por quadro ao girar.
// node medir.js /caminho/viewer.html [quadros] [prefixo das capturas]
const { chromium } = require('playwright');
(async () => {
  const arq = process.argv[2], N = +(process.argv[3]||40), shot = process.argv[4];
  const b = await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport:{width:1600,height:900}, deviceScaleFactor:1});
  const erros=[]; p.on('console', m=>{ if(m.type()==='error') erros.push(m.text()); }); p.on('pageerror', e=>erros.push(String(e)));
  const t0 = Date.now();
  await p.goto('file://' + arq, {waitUntil:'load', timeout: 300000});
  await p.waitForFunction(() => typeof cena === 'function', null, {timeout:300000}); const tLoad = Date.now() - t0;
  await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  const tPrimeiro = Date.now() - t0;
  await p.waitForFunction(() => typeof CO === 'undefined' || CO.every(c => c.pronto || c.erro || !c.on), null, {timeout: 300000});
  await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  const tTudo = Date.now() - t0;
  if (shot) await p.screenshot({path: shot + '-inicio.png'});
  const r = await p.evaluate((N) => {
    const px = new Uint8Array(4); const tempos = [];
    for (let i = 0; i < N + 3; i++) { cam.az += 3; const t = performance.now(); cena(); gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px); if (i >= 3) tempos.push(performance.now() - t); }
    tempos.sort((a,b)=>a-b); const med = tempos[tempos.length>>1];
    return { ms_mediana: +med.toFixed(1), fps: +(1000/med).toFixed(1), pecas: pecas.length };
  }, N);
  if (shot) { await p.evaluate(()=>{cam.az-= 3*(43); desenhar();}); await p.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))); await p.screenshot({path: shot + '-giro.png'}); }
  console.log(JSON.stringify({arq: arq.split('/').pop(), MB: +(require('fs').statSync(arq).size/1048576).toFixed(2), load_ms: tLoad, primeiro_quadro_ms: tPrimeiro, tudo_ms: tTudo, ...r, erros: erros.slice(0,3)}));
  await b.close();
})();
