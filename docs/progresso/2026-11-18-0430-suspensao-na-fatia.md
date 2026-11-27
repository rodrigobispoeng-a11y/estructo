## 18/11/2026 — Fatia 2 de vigas: armadura de suspensão ligada ao processamento e ao detalhe

Pedido do Eng. Rodrigo (18/11/2026, 00h19 em Cuiabá): «vamos atacar a armadura de suspensão».

O cálculo já existia (V.6c1 `armacao.suspender`, D-293; dobradas de suspensão V.6c3a, D-294). Nesta entrada:
- `vigas/processamento.py`: passo 5b. `cargas_indiretas` acha, para cada viga apoiada em outra (apoio do tipo viga),
  a reação de cálculo pelo salto do cortante ELU (`reacao_de_calculo`, a maior para cima) e a posição do cruzamento
  ao longo da viga que recebe; `suspender` arma a suspensão; a flecha passa a ser calculada depois disso.
- `aplicacoes/viga_desenho.py`: barras dobradas na elevação (forma real) e rebatidas abaixo dos positivos, com o valor
  de cada trecho (retos, inclinados paralelos ao trecho, reto de baixo) e a chamada «1 N5 ø 16 C=375 / (suspensão V1)»;
  estribos de suspensão numa linha de faixa própria (0,55 acima da dos estribos da cortante), com «(suspensão V1)».
- Corte A da V2: a dobrada entra no arranjo da face de baixo (4 ø 16).

Caso da fatia: Rd da V1 sobre a V2 = 83,8 kN (ELU1); uma barra dobrada φ16 suspende 86,5 kN → 1 N5 ø 16 C=375.

Testes: `tests/test_fatia_viga_suspensao.py` (4), com oráculos por equilíbrio (soma das reações dos pilares da V2) e
cálculo à mão da dobrada e dos estribos.

Pendente: D-293 (zona dos estribos de suspensão pela Figura 18.4 da emenda de 2026) aguarda o Eng. Rodrigo.
