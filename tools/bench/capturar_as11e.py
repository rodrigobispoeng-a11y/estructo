"""AS.11e: capturas da escada de três lances com dois patamares e do patamar preso no concreto e no pilar de aço, no 3D, no painel da macro e no relatório, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11e.py <pasta de saída>"""
import math
import os
import sys


def mezanino():
    """Um piso de aço de 15 × 5 m a 4,50 m com três escadas: a de três lances em U e L, sobre pilaretes; a em U presa em dois pilares-parede; a em U presa em quatro pilares HP."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests import test_escada_dois_patamares_as11e as t
    from tests.test_macros_metalicas_met20d import _por
    p, e = t._mezanino(altura=4.5)  # noqa: SLF001
    for pilar in e.pilares:
        pilar.x *= 2.5
    for viga in e.pavimentos[1].vigas:
        viga.pontos = [(2.5 * x, y) for x, y in viga.pontos]
    v = t._parametros(giro2=cj.VIRA_A_DIREITA)  # noqa: SLF001
    c = _por(e, cj.ESCADA_LU, t._pontos(v, 1.5), **v)  # noqa: SLF001
    _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in ("1.LD1", "VD", "V2", "VE", "2.LD1")], piso_segura=True)
    _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in ("2.LE1", "b.VD", "b.V2", "b.VE", "3.LE1")], piso_segura=True)
    v = {"subida": cj.PELA_ALTURA, "altura": 4.5, "apoio": cj.NO_EDIFICIO}
    for x, pilar in ((7.3, {"folga": 0.10}), (12.2, {"folga": 0.02, "perfil": "HP 250 × 62,0", "meia": 0.123})):
        t._dos_lados(e, v=v, x=x, **pilar)  # noqa: SLF001
        _por(e, cj.ESCADA_LU, t._pontos(v, x), **v)  # noqa: SLF001
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.relatorio_global import NavegadorRelatorios
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        caminho = os.path.join(saida, f"AS.11e-{nome}.png")
        w.screen().grabWindow(w.winId()).save(caminho)
        return caminho
    projeto, ed = mezanino()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    QTest.qWait(1500)                      # o 3D monta depois da planta
    (v3,) = [v for v in j.findChildren(Vista3D) if v.isVisible()]
    divisor = v3.parentWidget()
    while not isinstance(divisor, QSplitter):
        divisor = divisor.parentWidget()
    v3.definir_modo("edificio")
    divisor.setSizes([60, 1300])
    QTest.qWait(1500)
    v3._concluir_recorte()  # noqa: SLF001
    v3.definir_fundo_escuro(False)
    ids = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.barras_metalicas)}
    ids.update({f"{c.nome}.{k}": i for c in ed.conjuntos_metalicos for k, i in c.criadas.items()})
    vistas = [("3d", None, (-0.7, -1, 0.5)), ("tres-lances", tuple(f"EL1.{k}" for k in ("1.DG1", "b.PT", "3.DG3", "PT")), (0.8, -1, 0.45)),
              ("no-concreto", ("EL2.PT", "EL2.CE1", "EL2.CE4"), (0.25, -1, 0.55)), ("chapa-no-concreto", ("EL2.CE3", "EL2-T1"), (0.7, -1, 0.5)),
              ("chapa-no-aco", ("EL3.CE3", "EL3-T1"), (0.9, -0.8, 0.5)), ("pe", ("EL2.1.PBE", "EL2.1.DG2"), (0.9, 0.7, 0.3))]
    for nome, pecas, de in vistas:
        v3.orientar(de)
        if pecas:
            v3.enquadrar([ids[x] for x in pecas])
        QTest.qWait(700)
        foto(v3 if pecas else j, nome)
    quadros = []
    v3.enquadrar([x.id for x in ed.barras_metalicas])
    for k in range(24):
        a = math.radians(-90 + 15 * k)
        v3.orientar((math.cos(a), math.sin(a), 0.5))
        QTest.qWait(120)
        quadros.append(Image.open(foto(v3, "quadro")).convert("RGB").resize((v3.width() * 2 // 3, v3.height() * 2 // 3)))
    os.remove(os.path.join(saida, "AS.11e-quadro.png"))
    quadros[0].save(os.path.join(saida, "AS.11e-volta.gif"), save_all=True, append_images=quadros[1:], duration=180, loop=0)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica(cj.ESCADA_LU)
    w.resize(1600, 950)
    w.abrir_vista(vt.do_pavimento(ed.pavimentos[1]))
    for nome in ("EL1", "EL2"):
        w._mostrar_macro(por_nome[nome], True)  # noqa: SLF001
        foto(w, f"painel-{nome}")
    w.hide()
    r = verificacao_edificio.verificar(projeto, ed, pdm.portico_resolvido(projeto, ed))
    ctx = SimpleNamespace(projeto=projeto, edificio=ed, resultado=SimpleNamespace(metalicas=r))
    janela = QWidget()
    janela.contexto = ctx
    janela.resize(1300, 1050)
    t = NavegadorRelatorios(janela)
    t.resize(1300, 1050)
    janela.show()
    t.show()
    for nome, qual in (("no-concreto", "EL2-CE1"), ("no-aco", "EL3-CE1")):
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome == qual).elemento_id))
        foto(janela, f"contas-{nome}")
    print([(p.nome, round(float(x.aproveitamento), 3), x.nome) for p in r.perfis for x in p.verificacoes if x.aproveitamento > 1.0], flush=True)
    os._exit(0)
