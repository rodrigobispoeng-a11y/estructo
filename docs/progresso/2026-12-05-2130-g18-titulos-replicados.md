## 05/12/2026 — G.18 e G.16 títulos de fôrma em todos os pavimentos

Pedido do Eng. Rodrigo de 05/12/2026 (PLANEJAMENTO 13.4 [v0.21]), liberado para implementar no mesmo dia.

- G.18a domínio (`estructo/modelo/titulos_planta.py`): `GrupoTitulosPlanta` no edifício; cada planta tem a sua
  instância, um `DesenhoPlanta` comum com `grupo_titulo` (por isso já entra na seleção, nos grips, nas propriedades,
  no Delete, na folha, no DXF e no PDF). Comandos de domínio com nome estável: `criar_em_todos`, `apagar_em_todos`,
  `desvincular`, `revincular`, `completar_pavimentos`, `criar_automatico`. A propagação entra na mesma diferença do
  comando do usuário pelo `Historico` (`completar_diferenca`): mover ou editar uma vinculada leva as outras (D-1120);
  Delete apaga só aquela e o grupo lembra (D-1121); cópia vira texto solto. Campos {PAVIMENTO}, {pavimento}, {nivel},
  {escala} resolvidos em cada planta. Arquivo de projeto, duplicar edifício (ids e apagados religados; também os
  ocultos dos eixos, que não eram religados) e Dados do edifício (pavimento novo recebe as instâncias).
- G.18b planta: o comando Título abre com «Em todos os pavimentos» marcado (`janelas/titulo_replicado.py`); botão
  direito com «Apagar em todos os pavimentos», «Desvincular deste pavimento»/«Vincular ao grupo» e, no título ou texto
  solto, «Pôr em todos os pavimentos».
- G.18c: a folha, o DXF e o PDF da planta de fôrmas saem da cena da vista: o título resolvido de cada planta vai na
  camada de títulos e some onde foi apagado (teste do DXF).
- G.16: botão «Título automático» (Anotações) no canto superior esquerdo, acima das plantas e das bolhas dos eixos
  (D-1122, conferido com a prancha 003 do escritório).
- Revisor (1ª rodada, reprovado e corrigido): `grupos_titulos` fora da assinatura do modelo (D-16, teste); a
  propagação roda dentro do bloco com rollback e antes da conferência de erros, com o estado de antes para o J.22;
  folha de fôrmas emitida passa a «Atualizar» quando o grupo muda (teste); comandos no catálogo da IA
  (`criar_titulo_em_todos`, `criar_titulo_automatico`, `apagar_titulo_em_todos`, `desvincular_titulo`); a Fundação
  criada por `garantir_fundacao` recebe as instâncias.
- Testes: `tests/test_titulos_planta_g18.py` (14), `tests/test_titulos_planta_tela_g18.py` (4); ajustados
  `test_chamadas_planta` e `test_estilos_anotacao` (o Título pergunta pela janela nova; texto padrão com o campo).
- Capturas: `docs/capturas/G.18b-tipo.png`, `G.18b-cobertura.png`, `G.18b-tipo-apagado.png`.

Pendências: G.17a–c (cotagem automática) no PR seguinte; D-1120 a D-1122 para o Eng. Rodrigo confirmar.
