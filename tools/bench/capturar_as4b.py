"""AS.4b: galpão de pórticos com colunas e vigas I de altura variável: a vista de trabalho, as medidas, o 3D de perto, a verificação e a folha.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4b.py <pasta de saída>"""
import os
import sys

COLUNA, VIGA = "IV 300/600 × 200 × 8 × 12,5", "IV 600/300 × 200 × 6,3 × 9,5"
VAO, H, CUMEEIRA, PASSO, PORTICOS = 18.0, 6.0, 6.9, 5.0, 4


def galpao():
    """Pórticos de 18 m a cada 5 m, com a mesa de fora reta nas colunas e nas vigas; terças, contraventamento da cobertura e das paredes."""
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_barras_no_portico_met20c2 import _barra
    from tests.test_macros_metalicas_met20d import _galpao, _por
    p, e = _galpao(PORTICOS)
    e.pilares.clear()
    e.pavimentos[1].vigas.clear()
    vigas = []
    for k in range(PORTICOS):
        y = k * PASSO
        # o giro de 90° põe a alma no plano do pórtico
        for x, lado in ((0.0, bm.DIREITA), (VAO, bm.ESQUERDA)):
            _barra(e, (x, y, 0.0), (x, y, H), perfil=COLUNA, funcao="Pilar", angulo=1.5707963267948966, pos_plano=lado)
        for x in (0.0, VAO):
            vigas.append(_barra(e, (x, y, H), (VAO / 2, y, CUMEEIRA), perfil=VIGA, funcao="Viga de cobertura", pos_altura="Abaixo", ponta_inicio=-0.6))
    _por(e, cj.TERCAS, base=[vigas[0].id, vigas[1].id], posicao=cj.ESPACAMENTO, espacamento=1.6)
    _por(e, cj.COBERTURA, base=[vigas[0].id, vigas[1].id])
    _por(e, cj.VERTICAL, [(0.0, 0.0, 0.0), (0.0, PASSO, 0.0), (0.0, PASSO, H), (0.0, 0.0, H)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
         quantidade=2, afastamento=VAO)
    for x in (0.0, VAO):
        for k in range(PORTICOS - 1):
            _barra(e, (x, k * PASSO, H), (x, (k + 1) * PASSO, H), perfil="W 200 × 15,0", articulada_inicio=True, articulada_fim=True, pos_altura="Abaixo")
    return p, e


if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench")]
    from types import SimpleNamespace

    import capturar_as4a
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.perfil_variavel import JanelaPerfilVariavel
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, n=60):
        for _ in range(n):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4b-{nome}.png"))
        print(nome)
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_nos_e_barras()
    w.resize(1600, 950)
    w.definir_perfil(VIGA)
    foto(w, "1-estrutura")
    viga = next(b for b in ed.barras_metalicas if b.perfil == VIGA)
    coluna = next(b for b in ed.barras_metalicas if b.perfil == COLUNA)
    w._janela_escolheu([viga.id], [], False)                                        # noqa: SLF001
    foto(w, "2-viga-escolhida")
    w._janela_escolheu([], [], False)                                               # noqa: SLF001
    w.quadro_3d.camera.escala *= 7
    w.quadro_3d.camera.alvo = (0.9, 0.0, 5.6)
    foto(w, "3-joelho")
    w.hide()
    m = JanelaPerfilVariavel(COLUNA, j)
    m.show()
    foto(m, "4-medidas")
    m.close()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    for x in r.perfis:
        if not x.verificado:
            print("sem verificação:", x.nome, x.perfil, x.motivo)
        elif x.perfil in (COLUNA, VIGA):
            print(x.nome, x.perfil, [(v.nome, round(v.solicitante, 1), round(v.resistente, 1), v.modo) for v in x.verificacoes])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, coluna.id))
    foto(janela, "5-verificacao")
    capturar_as4a.folhas(projeto, ed, saida, "AS.4b")
    sys.stdout.flush()
    os._exit(0)
