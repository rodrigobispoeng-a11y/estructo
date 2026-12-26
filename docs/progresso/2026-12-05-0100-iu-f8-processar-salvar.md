## 05/12/2026 — IU.F8 Processar e Salvar sem reconferir os documentos

Interface fluida (pedido do Eng. Rodrigo, 04/12/2026). Medido no edifício do Eng. Rodrigo (86 documentos de desenho):

- Análise › Processar (F5) levava 1,0 s, 0,8 s na conferência de todos os documentos dentro de
  `auditoria.consistencia`, logo depois da mesma conferência feita (com memorando) por `atualizar_estado_do_projeto`.
- Salvar chamava `projeto.incompleto()` só para a mensagem da barra de estado, e a cópia de recuperação chamava de
  novo dentro de `arquivo_provisorio.para_dicionario`: duas conferências completas dos documentos a cada gravação.
- `JanelaPrincipal.memo_documentos()` junta num lugar o memorando do IU.F3 (vale enquanto `geracao_documentos` do
  histórico não muda); `consistencia(projeto, memo_documentos)`, `Projeto.incompleto(memo_documentos)` e
  `arquivo_provisorio.salvar(..., memo_documentos=)` recebem o memorando (sem ele, o comportamento é o de antes).
- Resultado: Processar 1,0 → 0,24 s (0,2 s na segunda vez); Salvar 0,7 → 0,57 s e cópia de recuperação 0,65 → 0,4 s
  sem o perfilador (o salvamento automático roda na linha da tela).
- Medidos e deixados como estão: abrir a viga alavanca 0,6 s só na primeira vez (importação do módulo e desenho de
  708 objetos); a miniatura 3D não é refeita a cada edição (só ao salvar); mover pilar 60–100 ms.
- Teste: `test_consistencia_do_processar_usa_o_mesmo_memorando` (mesmo resultado com e sem memorando; com ele, nenhum
  documento é conferido de novo).
- Sem mudança de desenho nem de número: pode mesclar sem o ok visual (regra 10).
