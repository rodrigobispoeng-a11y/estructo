"""AS.4a: tesoura de dupla cantoneira e vigas em caixão de dois dobrados: a vista de trabalho, o 3D de perto, a verificação e a folha.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as4a.py <pasta de saída>"""
import os
import sys

BANZO, ALMA = '2L 3" × 1/4" (8 mm)', '2L 2" × 3/16" (8 mm)'


def galpao():
    """12 × 15 m, pórticos a cada 5 m: banzos e diagonais de dupla cantoneira, terças em Ue e as vigas dos topos em caixão de dois Ue."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo.elementos import sincronizar_perfil
    from tests.test_macros_metalicas_met20d import _galpao, _por, _superiores, _tesoura
    p, e = _galpao()
    t = _tesoura(e, banzo_superior=BANZO, banzo_inferior=BANZO, diagonal=ALMA, montante=ALMA)
    _por(e, cj.TERCAS, base=_superiores(t))
    _por(e, cj.COBERTURA, base=_superiores(t))
    for v in e.pavimentos[1].vigas:
        v.perfil = "2Ue 200 × 75 × 20 × 2,00"
        sincronizar_perfil(v)
    return p, e


def folhas(p, e, saida: str, item: str = "AS.4a") -> None:
    from pathlib import Path

    from capturar_pre11d import png

    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    r = ed.estrutura_metalica(p, e)
    print("\n".join(r.avisos))
    cm.aplicar(e, r.diferenca)
    g = gf.gerar(e, (gf.METALICAS,), None, p.criterios_pranchas)
    e.folhas += g.novas
    cm.aplicar(e, g.diferenca)
    for k, f in enumerate(e.folhas, 1):
        pdf = Path(saida) / "f.pdf"
        saida_folha.exportar_pdf(p, e, f, pdf, p.criterios_pranchas)
        png(pdf, Path(saida) / f"{item}-folha-{k:02d}.png", 100)
        print(k, f.titulo, f.formato)


if __name__ == "__main__":
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path[:0] = [RAIZ, os.path.join(RAIZ, "tools", "bench")]
    from types import SimpleNamespace

    from PySide6.QtWidgets import QApplication, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import barras_de_aco as ba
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.4a-{nome}.png"))
        print(nome)
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_nos_e_barras()
    w.resize(1600, 950)
    w.campos["familia"].definir_valor(ba.familia_de(BANZO))
    w.campos["perfil"].trocar_opcoes([(n, n) for n in ba.da_familia(ba.familia_de(BANZO))], BANZO)
    foto(w, "1-estrutura")
    barra = next(b for b in ed.barras_metalicas if b.perfil == BANZO)
    w._janela_escolheu([barra.id], [], False)                                       # noqa: SLF001
    foto(w, "2-dupla-escolhida")
    w._janela_escolheu([], [], False)                                               # noqa: SLF001
    w.quadro_3d.camera.escala *= 14
    w.quadro_3d.camera.alvo = (6.0, 0.0, 6.85)
    foto(w, "6-no-da-cumeeira")
    w.quadro_3d.enquadrar()
    w.campos["familia"].showPopup()
    foto(j, "3-series")
    w.campos["familia"].hidePopup()
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    for x in r.perfis:
        if not x.verificado:
            print("sem verificação:", x.nome, x.perfil, x.motivo)
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    for nome, ident in (("4-verificacao-dupla", barra.id), ("5-verificacao-caixao", ed.pavimentos[1].vigas[0].id)):
        t.setHtml(relatorio.pagina_do_elemento(ctx, ident))
        foto(janela, nome)
    folhas(projeto, ed, saida)
    sys.stdout.flush()
    os._exit(0)
