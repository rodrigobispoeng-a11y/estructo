## 13/12/2026 — Estabilidade: seção oblíqua não dá erro quando a janela fecha durante o cálculo do visualizador

Thread «Acabar com os fechamentos inesperados do programa» (achado no notebook). Em
`estructo_ui/janelas/secao_obliqua.py`, `atualizar_interacao` cria o `VisualizadorInteracao`, que calcula a cena com
`em_segundo_plano.executar` (laço de eventos próprio). Se o programa fecha nesse instante, a janela e o layout são
apagados e o `addWidget` levantava «QVBoxLayout already deleted». Agora, depois de criar o visualizador, a janela
confere `shiboken6.isValid(self._caixa_direita)`; se o layout sumiu, o visualizador vai para `deleteLater` e nada mais
é feito. Teste novo `test_janela_fechada_durante_o_visualizador_nao_da_erro` em
`tests/test_pilar_secao_obliqua_janela.py` (falha na main, passa com a correção). Não muda desenho.
Pendência (fila de estabilidade): o mesmo risco existe em todo código que usa a janela depois de
`em_segundo_plano.executar`, porque o `_SemEntrada` não barra o fechar pela barra da janela.
