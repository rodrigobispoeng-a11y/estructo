## 25/12/2026 — PRE.23a1: cálculo da laje π pré-moldada em concreto armado

- `geometria/secao_pi.py` lê a seção duplo T do contorno (mesa, nervuras e distância entre elas) e corta o painel de borda igual dos dois lados.
- `lajes/painel_pi.py` dimensiona o painel: cada nervura é uma viga T com metade dele, nas fases da viga pré-moldada (saque, içamento, montagem sem escora e uso final com a capa), com junta, fissuras, flecha por fases, estribos, pontas, almofada, mesa e telas.
- A versão em concreto armado é viável: com capa de 5 cm, 1,5 kN/m² de permanentes e 3,0 de sobrecarga, o painel de 2,50 × 0,40 m vence 8 m com 2 ø20 por nervura. Aos 10 m pede 50 cm de altura e contraflecha; aos 12 m, 60 cm.
- Hipóteses em D-3340 a D-3343. Oráculo: conta à mão do painel de 8 m em `tests/test_painel_pi_pre23.py`.
- Nenhuma tela nem prancha muda. Pendente: lançamento, relatório e desenhos (PRE.23a2 e a3).
- Revisão independente: achou a costura do painel cortado, a carga sobre o apoio da direita, a faixa cortada na ponta, a taxa mínima da mesa, o estribo com a junta sem armadura e os laços nas camadas de barras. Tudo corrigido, com oráculo para cada caso.
