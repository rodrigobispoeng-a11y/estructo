"""AS.4f: galpão em arco com terças, contraventamento, correntes, mãos-francesas e oitão das macros, a marquise curva e as ligações nas pontas: a vista
de trabalho, o nó de perto, a verificação da marquise, a folha e a janela do CNC.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4f.py <pasta de saída>"""
import os
import sys

PERFIL = "W 310 × 38,7"
VAO, H, FLECHA, PASSO, PORTICOS = 12.0, 5.0, 1.8, 5.0, 4


def galpao():
    """Os arcos de 12 m da AS.4c, agora com tudo o que se apoia neles lançado pelas macros, e as chapas de topo nas colunas."""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lgm
    from tests.test_barras_no_portico_met20c2 import _barra
    from tests.test_macros_metalicas_met20d import _galpao, _por
    p, e = _galpao(PORTICOS)
    e.pilares.clear()
    e.pavimentos[1].vigas.clear()
    colunas, vigas, marquises = [], [], []
    for k in range(PORTICOS):
        y = k * PASSO
        colunas += [_barra(e, (x, y, 0.0), (x, y, H + 0.25), perfil=PERFIL, funcao="Pilar", angulo=1.5707963267948966) for x in (0.0, VAO)]
        vigas.append(_barra(e, (0.0, y, H), (VAO, y, H), perfil=PERFIL, funcao="Viga de cobertura", flecha=FLECHA, curva_para=bm.ACIMA))
        marquises.append(_barra(e, (VAO, y, 3.2), (VAO + 1.8, y, 3.0), perfil="W 150 × 13,0", flecha=0.15, curva_para=bm.ACIMA, carga_permanente=0.5,
                                carga_variavel=1.25))
    for x in (0.0, VAO):
        for k in range(PORTICOS - 1):
            _barra(e, (x, k * PASSO, H), (x, (k + 1) * PASSO, H), perfil="W 200 × 15,0", articulada_inicio=True, articulada_fim=True)
    base = [vigas[0].id]
    tercas = _por(e, cj.TERCAS, base=base, posicao=cj.ESPACAMENTO, espacamento=1.6)
    _por(e, cj.COBERTURA, base=base, paineis=8, perfil='L 2.1/2" × 1/4"')
    _por(e, cj.CORRENTES, base=[next(iter(tercas.barras.values()))])
    _por(e, cj.MAOS, base=base, cada=1)
    for b in e.barras_metalicas:                                                     # as terças pousam na mesa de cima do arco
        if b.funcao == "Terça":
            b.pos_altura, b.desloc_altura = bm.ACIMA, 0.155
    for lista in (vigas, marquises):
        ligacoes = gl.candidatas(e, lgm.TOPO, [*(b.id for b in lista), *(c.id for c in colunas)], {"espessura": 16.0})
        cm.aplicar(e, lgm.lancar(e, ligacoes))
    return p, e, vigas[1], marquises[1]


if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench")]
    from types import SimpleNamespace

    import capturar_as4a
    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome, n=60):
        for _ in range(n):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4f-{nome}.png"))
        print(nome)
    projeto, ed, viga, marquise = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_nos_e_barras()
    w.resize(1600, 950)
    foto(w, "1-estrutura")
    w.quadro_3d.camera.escala *= 6
    w.quadro_3d.camera.alvo = (VAO, 0.0, 4.4)
    w._janela_escolheu([], [], False)                                                # a câmera mudou por fora: pede o quadro novo
    w.quadro_3d.update()
    foto(w, "2-ligacoes")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    for x in r.perfis:
        if not x.verificado:
            print("sem verificação:", x.nome, x.perfil, x.motivo)
        elif next(b for b in ed.barras_metalicas if b.id == x.elemento_id).flecha:
            print(x.nome, x.perfil, round(x.destravado, 3), [(v.nome, round(v.solicitante, 1), round(v.resistente, 1), v.modo) for v in x.verificacoes])
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    t.setHtml(relatorio.pagina_do_elemento(ctx, marquise.id))
    foto(janela, "3-marquise")
    janela.hide()
    c = JanelaExportarCNC(projeto, ed)
    curva = next(x for x in c.linhas if any("calandrar" in a for a in x.avisos))
    c.faces.mostrar(curva.peca, f"{curva.marca}: {'; '.join(curva.avisos)}.")
    c.show()
    foto(c, "4-cnc")
    c.hide()
    capturar_as4a.folhas(projeto, ed, saida, "AS.4f")
    sys.stdout.flush()
    os._exit(0)
