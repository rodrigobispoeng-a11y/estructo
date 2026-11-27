## 27/11/2026 — D-575: viga inclinada da escada dimensionada (flexão, cortante, torção, pele)

- `escada_viga_calculo.dimensionar`: a viga da espinha e do balanço pelo motor das vigas (hipóteses na D-575).
- `escada_viga.armar`: principal, porta-estribos e espaçamento dos estribos pelo cálculo; família nova «viga pele»
  (pele e torção nas faces), no 2D (A-A e B-B) e no 3D, sem conflito em 9 casos (também o de 0,1 mm do balanço).
- Testes: `test_escada_viga_d575` (conta à mão); oráculos de quantidade da principal e da negativa do degrau do
  balanço (Ø10) atualizados com a conta, pedido do Eng. Rodrigo de 27/11/2026.
- Pendente: ok do Eng. Rodrigo nas perguntas da D-575.

## 27/11/2026 — D-575: respostas do Eng. Rodrigo

- Estribo sobe de bitola com s < 7 cm; principal com bitola maior (até ø10) e o número só cresce depois; cargas
  padrão confirmadas. No 3D a negativa do degrau do balanço também desvia das pernas inclinadas das barras da viga e
  as laterais ficam abaixo dela; 9 casos sem conflito.
