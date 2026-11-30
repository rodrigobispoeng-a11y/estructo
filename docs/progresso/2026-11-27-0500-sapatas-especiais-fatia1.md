## 27/11/2026 — Sapatas especiais, fatia 1: associada de divisa

- Item: P.6j1 (novo, pedido do Eng. Rodrigo de 27/11/2026 via coordenador: tipos especiais de sapata, do cálculo à
  emissão). Os tipos da fila de 20/11 (divisa sem alavanca, associada com negativa, pilares especiais) já estavam no
  #548; a fila foi reaberta com associada de divisa, associada na resultante e corrida.
- O que mudou:
  - domínio: `contorno_local(..., com_divisa=)` (associada encostada na face do pilar da divisa),
    `contorno_na_resultante` (Bowles 9-3) e `campos_na_resultante` (comando `alterar`, desfazer);
    `parametros_da_sapata` reconhece a associada de divisa;
  - lançamento: «Pilar na divisa» na janela da sapata (só na associada), prévia com a linha da divisa;
  - janela de cálculo da sapata: botão «Centrar a base na resultante» (característica de maior N total);
  - detalhe: na associada, a barra representativa em x não passa sob o nome do pilar (texto nunca sobre linha).
- Testes: `tests/test_sapata_associada_divisa.py` (10), mais os de sapata afetados (p6i2, p6i3b, p6i3d5b/c, janela,
  q9g4, divisa sem alavanca). Suíte completa só depois do ok do Rodrigo.
- Pendências: D-620 (hipóteses); fatias 2 (associada na resultante sem divisa, já coberta pelo mesmo botão; falta a
  captura) e 3 (sapata corrida).

## Ajustes pedidos pelo Eng. Rodrigo (27/11/2026, 0h03–0h04 Cuiabá)
- Armadura construtiva na face superior (N4 em y na S1): `aplicacoes.sapata.superior_construtiva` (D-621).
- Dois cortes transversais na associada: B-B no pilar e C-C no meio do vão livre (`sapata_desenho.corte_no_meio`); o
  pilar só em vista leva a linha de interrupção no toco.
- Testes: `tests/test_sapata_superior_construtiva.py` (4); `test_sapata_porta_estribos` ajustado ao pedido (a y
  recebe a construtiva, não o porta-estribos).
