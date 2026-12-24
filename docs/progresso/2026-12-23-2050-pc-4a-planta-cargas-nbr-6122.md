## 23/12/2026 — PC.4a: planta de cargas pela NBR 6122

**O que mudou**
- Diálogo «Planta de cargas»: escolha entre «Seleção de casos» (a de antes) e «ABNT NBR 6122», com valores de cálculo ou
  característicos e as plantas ELS pedidas.
- `estructo/fundacoes/planta_cargas_6122.py`: grupos A (sem vento), B (vento não principal) e C (vento principal), com o
  extremo e os cinco esforços concomitantes. `estructo/desenho/planta_cargas_6122_desenho.py`: a tabela, na horizontal ou
  empilhada, com o extremo em pena mais forte; entra na prancha de locação pelo caminho da tabela geral.
- Tabela geral: os momentos do elemento de um pilar só saem no centro da fundação (D-2263) e o ELU2 leva a combinação só
  de permanentes (D-2265).
- `tools/bench/placar_porlid2.py` (placar × PORLID2.XLSX) e `tools/bench/capturar_planta_cargas_6122.py`.

**Conferência com o TQS V26**
- Regras: as reações do próprio TQS (obra-padrão) nas regras do Estructo dão os 330 extremos dele, com a mesma combinação
  e diferença máxima de 0,005.
- Modelo do Estructo com os ψ do TQS, obra-padrão: Fz até 3,3 % (a favor da segurança), Mx até 3,8 % e My até 0,27 tfm.
- Obra de cargas especiais (com sobrecarga reduzida e empuxo): os mesmos três grupos; Fz até 3,7 % nos grupos A e B e até
  16 % (26 tf, com vento) no C; Mx difere até 17,6 tfm. As diferenças vêm das reações do pórtico, não da escolha dos extremos.
- ELS: até 6,5 % em Fz (D-2266, pórtico de serviço).

**Testes:** `tests/test_planta_cargas_6122.py` (oráculos à mão), `tests/test_planta_cargas.py`,
`tests/test_folhas_tabela_cargas_sf5.py`.

**Pendências:** PC.4b (base dos pilares e planilha); ok visual do Eng. Rodrigo.
