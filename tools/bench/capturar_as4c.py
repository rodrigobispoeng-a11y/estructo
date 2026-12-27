"""AS.4c: galpão de cobertura em arco com vigas calandradas: a vista de trabalho, a janela «Curvar perfil», o 3D de perto, a verificação e a folha.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4c.py <pasta de saída>"""
import os
import sys

COLUNA, VIGA = "W 310 × 38,7", "W 310 × 38,7"
VAO, H, FLECHA, PASSO, PORTICOS = 12.0, 5.0, 1.8, 5.0, 4


def galpao():
    """Arcos de 12 m com 1,80 m de flecha (raio de 10,9 m) sobre colunas, terças pousadas no arco, contraventamento no primeiro vão e uma marquise de barras curvas."""
    from math import cos, sin

    from estructo.modelo import arcos
    from estructo.modelo import barras_metalicas as bm
    from tests.test_barras_no_portico_met20c2 import _barra
    from tests.test_macros_metalicas_met20d import _galpao
    p, e = _galpao(PORTICOS)
    e.pilares.clear()
    e.pavimentos[1].vigas.clear()
    vigas = []
    for k in range(PORTICOS):
        y = k * PASSO
        for x in (0.0, VAO):
            _barra(e, (x, y, 0.0), (x, y, H), perfil=COLUNA, funcao="Pilar", angulo=1.5707963267948966)
        vigas.append(_barra(e, (0.0, y, H), (VAO, y, H), perfil=VIGA, funcao="Viga de cobertura", flecha=FLECHA, curva_para=bm.ACIMA,
                            carga_permanente=0.6, carga_variavel=1.25))
    arco = arcos.pela_flecha((0.0, 0.0, H), (VAO, 0.0, H), (0.0, 0.0, 1.0), FLECHA)
    for k in range(1, 8):
        x, _y, z = arco.em(arco.comprimento * k / 8)
        for q in range(PORTICOS - 1):
            _barra(e, (x, q * PASSO, z), (x, (q + 1) * PASSO, z), perfil="W 150 × 13,0", articulada_inicio=True, articulada_fim=True,
                   pos_altura=bm.ACIMA, desloc_altura=0.155, angulo=arco.angulo(arco.comprimento * k / 8), funcao="Terça")
    nos = [arco.em(arco.comprimento * k / 8) for k in range(9)]
    for a, b in zip(nos, nos[1:]):                                                   # o X da cobertura no primeiro vão segura as terças
        for (x0, _y, z0), (x1, _w, z1) in ((a, b), (b, a)):
            _barra(e, (x0, 0.0, z0), (x1, PASSO, z1), perfil='L 2.1/2" × 1/4"', funcao="Contraventamento", articulada_inicio=True,
                   articulada_fim=True)
    for k in (1, 3, 5, 7):                                                           # mãos-francesas da terça à mesa de baixo do arco
        x, _y, z = nos[k]
        a = arco.angulo(arco.comprimento * k / 8)
        for q in range(PORTICOS):
            lado = 0.31 if q < PORTICOS - 1 else -0.31
            _barra(e, (x, q * PASSO + lado, z), (x - 0.155 * sin(a), q * PASSO, z - 0.155 * cos(a)), perfil='L 2" × 3/16"', funcao="Mão-francesa",
                   articulada_inicio=True, articulada_fim=True)
    for x in (0.0, VAO):
        for k in range(PORTICOS - 1):
            _barra(e, (x, k * PASSO, H), (x, (k + 1) * PASSO, H), perfil="W 200 × 15,0", articulada_inicio=True, articulada_fim=True)
    for k in range(PORTICOS):                                                        # a marquise desce em curva da coluna
        _barra(e, (VAO, k * PASSO, 3.4), (VAO + 1.8, k * PASSO, 2.9), perfil="W 150 × 13,0", flecha=0.25, curva_para=bm.ACIMA)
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
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, n=60):
        for _ in range(n):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4c-{nome}.png"))
        print(nome)
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_nos_e_barras()
    w.resize(1600, 950)
    foto(w, "1-estrutura")
    viga = next(b for b in ed.barras_metalicas if b.flecha > 1.0)
    w._janela_escolheu([viga.id], [], False)                                        # noqa: SLF001
    curvar = w.abrir_curva()
    foto(curvar, "2-curvar-perfil")
    curvar.close()
    w._janela_escolheu([], [], False)                                               # noqa: SLF001
    w.quadro_3d.camera.escala *= 4
    w.quadro_3d.camera.alvo = (1.5, 0.0, 5.6)
    foto(w, "3-de-perto")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    for x in r.perfis:
        if not x.verificado:
            print("sem verificação:", x.nome, x.perfil, x.motivo)
        elif next(b for b in ed.barras_metalicas if b.id == x.elemento_id).flecha:
            print(x.nome, x.perfil, [(v.nome, round(v.solicitante, 1), round(v.resistente, 1), v.modo) for v in x.verificacoes])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, viga.id))
    foto(janela, "4-verificacao")
    capturar_as4a.folhas(projeto, ed, saida, "AS.4c")
    sys.stdout.flush()
    os._exit(0)
