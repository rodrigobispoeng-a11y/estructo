## 15/12/2026 — IU.F114: selecionar viga com um clique mais leve

Continuação do IU.F113 (Eng. Rodrigo, 14/12/2026 e 15/12/2026: comandos ≤ 50 ms). Na remedida da OBRA-7 com o IU.F111
e o IU.F112, o que sobrava fora da meta era o clique que seleciona (viga 52–59 ms, pilar até 55 ms).

O clique numa viga pede os vãos dela ~11 vezes (trecho clicado, grips, trecho realçado, painel de propriedades), e
cada conta (`trechos_viga.cortes_dos_vaos` → `impossivel_dimensionar.apoios_da_viga`) montava um polígono do shapely
para cada pilar da planta (~90 no TÉRREO). Agora:

- `apoios_da_viga` tira pela caixa (com folga de 1 µm) a seção do pilar que não chega à caixa do eixo, antes do
  polígono; a resposta é a mesma (essa seção também saía no `intersects`).
- `trechos_viga.memoria()`: dentro de uma seleção (`_selecionar_do_3d`) os vãos de cada viga são contados uma vez
  (chave: edifício, viga e o eixo dela).

Medida (`tools/bench/medir_modelador.py`, nuvem, OBRA-7, SO="selecionar", ramo × F111+F112 alternados, duas rodadas,
1º quadro P50): selecionar viga TÉRREO 91/83 → 47/56 ms, LAZER 73/72 → 55/58 ms; selecionar pilar TÉRREO 82/81 → 40/54
ms, LAZER sem diferença (41–53 ms). Esta máquina oscila muito; na rodada completa de antes o selecionar viga do
TÉRREO dava 59 ms.

Teste: `tests/test_apoios_da_viga_caixas_iu_f114.py` (oráculo: a conta de antes para toda viga dos dois edifícios de
exemplo e vigas sorteadas rente aos pilares; a memória conta uma vez, devolve o mesmo e não serve eixo velho).

Pendências (seção B do HANDOFF): selecionar ainda perto de 50 ms (painel de propriedades e grips do trecho ~20 ms).
