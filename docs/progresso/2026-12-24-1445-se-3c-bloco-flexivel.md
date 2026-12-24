## 24/12/2026 — SE.3c: bloco sobre estacas flexível

- `estructo/fundacoes/interacao/bloco_flexivel.py`: o bloco retangular em malha de barras, como no programa de referência, condensado no nó do pilar e nas
  cabeças. A `Subestrutura` recebe a malha e o resto da interação não muda: molas, pórtico, esforços por estaca, bacia e relatório.
- Critério «Bloco sobre estacas no pórtico»: rígido (padrão), flexível, ou flexível só se a altura for menor que a do bloco rígido (D-211). Vale por
  escritório, edifício ou bloco. A janela avisa a malha usada e os casos em que o bloco fica rígido.
- Visualizador: a malha do bloco aparece no pórtico com a fundação, com diagramas e deslocamentos.
- Comparação com o TQS (três estacas, mesmas molas): recalques, deslocamentos e giro até 1 %, normal em cada metro das estacas igual à listagem.
- Testes: `tests/test_bloco_flexivel_se3c.py` (viga de três apoios à mão, listagem, limites mole e rígido, equilíbrio) e
  `tests/test_bloco_flexivel_portico_se3c.py` (igual ao pórtico resolvido de uma vez com todas as barras, janela e visualizador).
- Captura: `docs/capturas/SE.3c.png`; roteiro `tools/bench/capturar_se3c.py`.

Pendências: SE.3f (sapata em malha, vigas de rigidez, vários pilares com nós próprios); D-2880 e D-2881.
