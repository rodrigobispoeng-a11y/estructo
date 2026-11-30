## 27/11/2026 — varredura do editor estendida ao pilar inclinado, à cortina e à protendida (16h50)

**Item:** fila da frente do editor de armaduras, item 4 (HANDOFF, «Revisão do editor de armaduras»), pedido do
coordenador pela regra 11.

**O que mudou:**
- `tests/test_varredura_editor.py` ganha os detalhes do pilar inclinado (`test_pilar_inclinado._modelo`, D-576), da
  cortina de estacas (`test_cortina_p6h2._caso`: estacas e viga de coroamento, P.6h3) e da viga protendida
  (`test_protensao_w1_processamento._caso`, W.7): 15 documentos.
- Falha achada: no pilar inclinado, «mover vértice» alinhado levou a ponta de uma barra reta a 0,4 cm da outra. O ferro
  ficou com C = 0 cm (o C arredonda ao cm) e a relação de ferros quebrava («comprimento_cm deve ser inteiro positivo»).
  Valia para qualquer detalhe. Agora `validar_ferro` dá o ferro com C calculado abaixo de 1 cm como inválido e o comando
  recusa; teste próprio `test_vertice_levado_a_menos_de_meio_cm_do_outro_recusa` (falha sem a mudança).
- 918 testes do editor, ferros, documentos, fatias, lajes, pilar inclinado, cortina e protensão passaram.

**Pendências:** a varredura pela tela (ferramentas de clique, com pytest-qt) fica na fila.
