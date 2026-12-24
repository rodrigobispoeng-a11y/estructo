## 24/12/2026 — SE.6d: topo do tubulão e barras no 3D e no IFC

- **O que mudou:** a armadura do fuste, na janela e no relatório da interação, confere a pressão de contato do pilar no topo e a fretagem.
- **Estribos:** quando os da gaiola não bastam para a fretagem, eles se aproximam no topo, e a prancha mostra as duas faixas de N1.
- **Arranque do pilar:** cresce até o traspasse de tração quando a base do pilar traciona em ELU.
- **3D e IFC:** «Ferros em 3D» monta a gaiola no fuste, com a base alargada na vista; o IFC leva as barras a cada tubulão do detalhe.
- **Correção no detalhe da SE.6c:** o primeiro estribo ficava com 4,1 cm de cobrimento no topo; desceu um diâmetro. As estacas não mudam.
- **Casos dos testes da SE.6b2 e da SE.6c:** o pilar passou de 20 × 20 para 40 × 40, porque 100 tf no de 20 não passam no contato.
- **Revisão independente:** reprovado na 1ª rodada; corrigidos com teste o fuste com tração na cabeça que saía sem armadura, o contato de dois pilares
  próximos com a mesma área e o aviso de seção parcialmente tracionada.
- **Hipóteses:** D-2846.
- **Pendências:** «Enquadrar» da janela 3D corta a peça esbelta em pé (já era assim nas estacas). SE.10b, bacia com tubulões.
- **Capturas:** `docs/capturas/SE.6d-*.png`. Roteiro: `tools/bench/capturar_se6d.py`.
