## 13/12/2026 — Estabilidade: Esc na janela Renderizar para o render antes de fechar

Thread «Acabar com os fechamentos inesperados do programa» (varredura no notebook). A janela Renderizar
(`estructo_ui/vista3d/renderizar.py`) tem WA_DeleteOnClose; Esc ou reject apagam a janela sem passar pelo
`closeEvent`, que era o único lugar que parava a linha do render. O render seguia solto e, ao fechar o programa com
ele rodando, o Windows encerrava com 0xC0000409 («QThread: Destroyed while thread is still running»). Agora
`done()` e `closeEvent` param a linha (`_parar_trabalho`). Teste novo `test_esc_com_render_em_curso_para_a_linha` em
`tests/test_renderizar_tela.py` (falha na main, passa com a correção). Não muda desenho.
Lição: janela com linha de trabalho (QThread) para a linha em done() e em closeEvent; Esc e reject não passam pelo
closeEvent.
