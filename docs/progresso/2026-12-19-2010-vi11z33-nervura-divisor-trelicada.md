## 19/12/2026 — VI.11z33: divisor da treliçada lido do NERVURA.DAT; sonda das cargas da treliçada no TQS V25 (D-2361)

- **Item:** obra-padrão × TQS, fila da frente A, item 3 (escala das cargas da treliçada, D-2359 «Fica»; ler os
  divisores da treliçada do NERVURA.DAT).
- **O que mudou:** a importação da obra do TQS (`tqs/criterios_pasta.py`) lê o divisor especial da treliçada das duas
  últimas linhas do NERVURA.DAT para os critérios da ponta da vigota e da faixa de borda; chave «Padrão» fica com o
  do Estructo e aviso. Roteiro novo `tools/bench/cargas_trelicada_gre.py` (variar as cargas do ida.json e ler o .GRE
  por linha da malha).
- **Medido:** ponte no TQS V25 com o pacote Python da própria V25; obra-padrão com cargas ×100 na treliçada: totais =
  1,01·p·A entre faces; vigotas 1,041, bordas ≈ 1,01, travamentos de canto 0,905 (D-2361). Regra não fechada: fica o
  fator único da laje. D-2317: o PRJ-0001.INS da obra-padrão tem «2.0 0.0 2.0 2.0» na posição dos critérios 82–85 do
  VIGAS.XML (espaçamento mínimo e adicional, inferior e superior): adicional de 2 cm só em cima.
- **Testes:** `tests/test_grelha_nervurada_plastifica_d2300.py`, `tests/test_tqs_criterios_pasta.py`.
- **Pendências:** regra da repartição das cargas da treliçada (sonda isolada, D-2361); valor do agregado do CAD/Vigas
  (D-2317).
