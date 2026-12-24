## 24/12/2026 — SE.10: bacia de recalques do edifício inteiro e distorção angular

- Pedido do Eng. Rodrigo: uma bacia só para o edifício, com a distorção entre as fundações. A bacia, que tinha só os blocos sobre estacas, passa a somar
  as sapatas (isoladas, associadas, de divisa e corridas) e o radier. Hipóteses na D-2860.
- Recalque diferencial e distorção angular entre pilares vizinhos de qualquer tipo de fundação, a maior diferença e a inclinação do conjunto.
- Critérios novos: recalque admissível de sapatas e tubulões (25 mm) e diferença entre vizinhos (20 mm). D-2861.
- Central: REC-01 (distorção), REC-02 (diferença), REC-03 (recalque total) e REC-04 (fundação fora da bacia). No processamento global quando o edifício
  só tem sapatas; com blocos, ao processar a janela da interação.
- Janela da interação: abre também em edifício sem blocos; o mapa liga em vermelho os vizinhos que passam do limite. Relatório com a bacia do edifício.
- Contornos das fundações visíveis no mapa também no tema escuro (valia para o radier).
- Exemplo com 3 blocos e 8 sapatas: mapa em 0,6 s. Capturas: `docs/capturas/SE.10-*.png` (`tools/bench/capturar_se10.py`).
- Pendente (SE.10b): tubulões, depois da SE.6b, e a mesma bacia no visualizador de esforços.
- Revisor: reprovado na 1ª rodada. Corrigidos, com teste: no Modelo IV com vento, o radier e a sapata do mesmo par vinham de combinações diferentes com o
  mesmo nome; os avisos do global sumiam da Central num processamento parcial; o bloco fora do cálculo não chegava à Central; a base com parte levantada
  recalcava menos que com o contato só de compressão; a corrida com a parede fora do meio ficava deslocada; e edifício sem combinação característica.
