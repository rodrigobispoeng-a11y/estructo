## 27/11/2026 — varredura automática do editor de armaduras vira teste (16h20)

**Item:** fila da frente do editor de armaduras, item 3 (HANDOFF, «Revisão do editor de armaduras»): a varredura de
comandos sorteados da revisão geral de 27/11 vira teste no repositório.

**O que mudou:**
- `tests/test_varredura_editor.py`: os detalhes que o Detalhar elementos gera nos casos das fatias (viga contínua,
  pilar, bloco com estaca, laje maciça e sapata; 11 documentos), 20 comandos do editor sorteados com semente fixa
  (3 sementes × 40 comandos por documento). Confere a cada comando: só recusa em português, diferença sem efeito
  colateral e sem id repetido, documento válido depois, relação de ferros, gravar e ler, desfazer e refazer; no fim o
  DXF e desfazer tudo. Marcado `lento` (cerca de 25 s): só no CI da main. Uma vez em quatro o ponto sorteado é o próprio
  vértice e o «Mover ponta» às vezes vai ao vértice vizinho, os casos que deram erro do Python na revisão.
- Contra o código de antes da revisão (8cc5090) o teste falha.
- Falha achada por ele na main: juntar ou unir um ferro com ele mesmo devolvia uma diferença que apagava e alterava o
  mesmo objeto (o editor a recusava com «objeto … não existe»). A ferramenta de clique já pulava o ferro escolhido; o
  comando chamado direto (seleção, controle por IA) não. Agora recusa com «escolha dois ferros diferentes»
  (`ferramentas_ferro._dois_ferros_diferentes`), com teste próprio (rápido).

**Pendências:** nenhuma. Os avisos novos da relação de ferros (marca divergente, barra fora do padrão) não contam como
falha: são a resposta certa a uma edição à mão.
