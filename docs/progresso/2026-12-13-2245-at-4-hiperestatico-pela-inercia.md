## 13/12/2026 — AT.4: hiperestático das lajes protendidas repartido pela inércia, como o TQS (D-1231)

Thread «Alinhar os padrões de cálculo às escolhas do TQS».

**Rodada no TQS:** EST-LAJE-PROT, editor de lajes protendidas, «Detalhar todas» e depois «Calcular hiperestático»,
GREELSM.GRE lido de volta. Medido:

- A RPU 4, sem viga, dá P·e/22 a cada uma das 22 linhas.
- A RPU 5 tem 67 linhas de laje e a viga 30 × 70 dentro da faixa. As lajes ficam com 0,6456 do P·e, o que bate com a
  repartição por b·h³/12 (0,6458).
- O «≈ 0,636» era essa fração vista por linha.

**O que mudou:**

- `estructo/lajes/hiperestatico.py`: novo `_repartir_pela_inercia` e novo `inercia_da_barra`. O «Calcular
  hiperestático» grava `por_inercia`.
- Critério `lajes_prot_hiper_por_inercia`, padrão 1.
- Corrigido o caso em que a viga de borda dentro de uma RPU larga levava o P·e inteiro e a laje ficava sem nada
  (D-1663).

**Testes:**

- Novo `test_hiperestatico_inercia_d1231.py`, com a fração da RPU 5 e a repartição feita à mão numa grelha de 3
  linhas com uma viga.
- O fixture `padroes_antes_da_d2240` ganhou `lajes_prot_hiper_por_inercia` = 0.
- Os 46 arquivos de teste de RPU e hiperestático passam.

**Pendências:**

- A excentricidade que o TQS usa na viga.
- A RPU estreita sobre viga com linhas de laje dentro da faixa (OBRA-3).
