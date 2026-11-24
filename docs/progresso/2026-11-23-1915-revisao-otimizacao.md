## 23/11/2026 — Revisão de otimização e padronização: itens 1 a 3 da fila

Diagnóstico entregue ao Eng. Rodrigo em 23/11 (documento do projeto «Estructo: diagnóstico de otimização e
padronização dos módulos»); ele aprovou fazer os itens 1 a 3.

- Item 1, sapata com motor único: a janela «Calcular sapata» (`estructo_ui/sapatas/calculo_modelo.py`) e, por ela, a
  calculadora passam a chamar `calcular_sapata(..., pelo_motor=True)`, o motor do SapataCalc que o processamento
  global e o detalhe já usavam. `calculo._armadura_do_motor` põe a malha inferior da envoltória em
  `ResultadoSapata.armadura` para os indicadores. No caso do oráculo (N = 1000 kN, 2 × 2 × 0,5 m), o Md continua
  184,9 kN·m, mas a armadura passa de 20 Ø 10 (porte P.6i3d) para 13 Ø 12,5 (SapataCalc, As,mín 15 cm²). Os
  valores esperados de 4 testes de tela foram trocados para o resultado do motor, com autorização do Eng. Rodrigo
  (o cartão citou 3; o quarto, `test_sapata_p6i3d5c::test_calcular_e_abrir_no_editor`, é a mesma troca). O oráculo
  do momento e o porte P.6i3d continuam testados como antes.
- Item 2, validação incremental: `Historico.executar` e o desfazer fora de ordem só reconferem os documentos de
  desenho quando a diferença mexe em documento (`comandos.mexe_em_documento`, `validar(..., documentos=False)`).
  No edifício-modelo de 23/11, alterar uma viga passou de 0,22 s para 0,012 s. A regra de recusa é a mesma. Testes:
  `tests/test_historico_validacao_incremental.py`.
- Item 3: D-570 (protensão) e D-571 (treliçada), fct,m acima de C50 pela NBR 6118:2023, decididas pelo Eng. Rodrigo.
  Teste `tests/test_fctm_acima_c50_d570_d571.py` com oráculo à mão.

Pendências: itens 4 a 11 da fila do diagnóstico. A suíte completa só roda depois do ok do Eng. Rodrigo (PR rascunho).
