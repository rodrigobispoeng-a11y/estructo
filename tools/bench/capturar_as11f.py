"""AS.11f: capturas do guarda-corpo na escada de longarina central, de chapa, de grade e de madeira, no 3D, no painel da macro e no relatório, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11f.py <pasta de saída>"""
import math
import os
import sys

TIPOS = (("chapa", 1.5), ("madeira", 4.5), ("grade", 7.5))


def mezanino():
    """O piso de 9 × 5 m da AS.11c com três escadas de longarina central, cada uma com o guarda-corpo dela."""
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench import capturar_as11c
    p, e = capturar_as11c.mezanino()
    for lista in (e.conjuntos_metalicos, e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas):
        lista.clear()
    for (_nome, x), v in zip(TIPOS, ({}, {"degrau": cj.DE_MADEIRA}, {"degrau": cj.DE_GRADE})):
        c = _por(e, cj.ESCADA_CENTRAL, [(x, -4.6, 0.0), (x, 0.0, 3.06)], **v)
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]])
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
        caminho = os.path.join(saida, f"AS.11f-{nome}.png")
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
    pm = {c.nome: sorted((k for k in c.criadas if "PL" in k), key=lambda k: int(k.rpartition("PL")[2])) for c in ed.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO}
    vistas = [("3d", None, (-0.6, -1, 0.6)), *((f"{nome}-por-baixo", (f"{g}.{pm[g][8]}", f"EV{k}.SU9"), (-0.7, -0.5, -0.6)) for k, (nome, g) in enumerate((("chapa", "GC1"), ("madeira", "GC2"), ("grade", "GC3")), 1)),
              ("chapa-por-fora", (f"GC1.{pm['GC1'][8]}",), (-1, -0.5, 0.35)), ("chapa-pe", ("EV1.PB", "EV1.DG2"), (0.9, -0.9, 0.35)), ("chapa-topo", ("EV1.CTE", "EV1.DG16"), (0.9, -0.7, 0.5))]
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
    os.remove(os.path.join(saida, "AS.11f-quadro.png"))
    quadros[0].save(os.path.join(saida, "AS.11f-volta.gif"), save_all=True, append_images=quadros[1:], duration=180, loop=0)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica(cj.GUARDA_CORPO)
    w.resize(1600, 950)
    w.abrir_vista(vt.do_pavimento(ed.pavimentos[1]))
    w._mostrar_macro(por_nome["GC1"], True)  # noqa: SLF001
    foto(w, "painel")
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
    base = next(p.nome for p in r.perfis if p.nome.startswith("GC1-AM"))
    for nome, qual in (("montante", base), ("longarina", "EV1-longarina"), ("pe", "EV1-pé")):
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome == qual).elemento_id))
        foto(janela, f"contas-{nome}")
    print([(p.nome, round(float(x.aproveitamento), 2), x.nome) for p in r.perfis for x in p.verificacoes if x.aproveitamento > 1.0], flush=True)
    os._exit(0)
