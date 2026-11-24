## 24/11/2026 — Revisão de otimização, item 6: bitolas disponíveis do escritório em todos os elementos

Item 6 da fila do diagnóstico de 23/11. Ramo próprio, empilhado sobre o item 5.

- O critério `bitolas_disponiveis` (NBR 7480, Central › Armações, P.8a) já valia em pilares e muros. Agora ele
  restringe a faixa de bitolas de todos os elementos que escolhem bitola, pelo ponto único
  `desenho/ferros.bitolas_disponiveis(projeto)` e `ferros.filtrar(faixa, disponiveis)` (a faixa do elemento na ordem
  dele, restrita às disponíveis; nada em comum vira erro do elemento):
  - vigas: a troca por bitolas menores nos vértices (D-412), `ParametrosArmacao.bitolas`, por `parametros_armacao`;
  - sapatas (isolada, associada e alavanca, motor do SapataCalc): `rules.bitolas()` dentro de
    `rules.bitolas_permitidas(...)`, ligado por `calcular_sapata(..., bitolas=)` e pelo processamento;
  - blocos: `ParametrosBlocos.armacao()` com as bitolas do motor restritas, no processamento;
  - estacas (FundaCalc): `armadura_minima(..., bitolas=)`, por `detalhe.dimensionar`/`documento` e
    `estacas_do_modelo`;
  - lajes: `lajes_bitolas`, `lajes_nervurada_bitolas` e `lajes_trelicada_bitolas_adicional`;
  - pilares e muros passam a usar o mesmo ponto único (mesma regra de antes).
- O padrão do critério contém todas as bitolas das faixas: com ele, nenhum resultado muda.
- Testes: `tests/test_bitolas_disponiveis_elementos.py` (regra de conjunto; o padrão não muda nenhuma faixa; sem a
  φ 16 no escritório, vigas, sapatas, blocos e estacas deixam de oferecer 16; estaca Ø 50 de 1500 kN passa de φ 16 a
  outra bitola). Seleção do item (3 432 testes: fundações, vigas, protensão, lajes, pilares, critérios, ferros,
  estacas): todos passam.

Pendências: a janela «Calcular sapata» (`estructo_ui/sapatas/calculo_modelo.py`) ainda chama sem `bitolas` (padrão =
todas); ligar junto com o item 10, que mexe na `janela_principal` (aberta no PR #590). Estribos da passiva da
protensão e as tabelas fixas de `lajes/aberturas` ficam com as faixas do app.
