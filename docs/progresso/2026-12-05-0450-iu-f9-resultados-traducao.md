## 05/12/2026 — IU.F9 gravar resultados em segundo plano e botões do Qt em português

Interface fluida (pedido do Eng. Rodrigo, 04/12/2026), últimas da fila:

- Análise › Diagramas da viga sem processamento roda o dimensionamento das vigas; no fim, `_gravar_resultados`
  montava as memórias (lajes refeitas por pavimento, diagramas das vigas) na linha da tela: 2,9 s parada no edifício
  do Eng. Rodrigo. Agora `rs.gravar` vai para `em_segundo_plano.executar` («Gravar resultados»), e
  `_processamentos_do_memorial(e, com_salvos=False)` não confere as memórias salvas que a gravação descarta (assinatura
  do edifício, 0,8 s). Maior trava medida pela vigia nesse comando: 0,5 s.
- Troca de tema medida: 0,34 s, quase tudo em `QApplication.setStyleSheet` do Qt; fica como está.
- Pedido de 05/12 (coordenador): a caixa de fechar com alterações mostrava «Save / Discard / Cancel».
  `estructo_ui/traducao_qt.instalar(app)` (chamado no app.py) instala a tradução `qtbase_pt_BR` do PySide6: todos os
  botões padrão (Salvar, Descartar, Cancelar, Sim, Não, Fechar, Aplicar) e os diálogos próprios do Qt em português.
  O PyInstaller já leva as traduções do PySide6. Teste: `tests/test_traducao_qt_05_12.py`.
