"""AS.11c: capturas dos degraus com cantoneiras, de chapa dobrada e de madeira no 3D, no painel da macro e no relatório, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11c.py <pasta de saída>"""
import math
import os
import sys



def tipos_da_as11c() -> dict:
    from estructo.modelo import conjuntos_metalicos as cj
    return {"cantoneiras": {"prender": cj.COM_CANTONEIRAS}, "dobrada": {"degrau": cj.DOBRADO, "prender": cj.SOLDADO}, "madeira": {"degrau": cj.DE_MADEIRA, "prender": cj.COM_CANTONEIRAS}}


def mezanino(tipos: dict | None = None, viga: str = "W 360 × 51,0"):
    """Um piso de aço de 5 m a 3,06 m com as escadas retas lado a lado, uma de cada tipo, a cada 3 m."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    from tests.test_macros_metalicas_met20d import _por
    altura, tipos = 3.06, tipos or tipos_da_as11c()
    comp = 3.0 * len(tipos)
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", altura, altura, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    cantos = ((0.0, 0.0), (comp, 0.0), (comp, 5.0), (0.0, 5.0))
    for k, (x, y) in enumerate(cantos, 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for k in range(4):
        a, b = k, (k + 1) % 4
        pavs[1].vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[cantos[a], cantos[b]], perfil=viga, apoios=[e.pilares[a].id, e.pilares[b].id]))
    for k, v in enumerate(tipos.values()):
        _por(e, cj.ESCADA, [(3.0 * k + 1.5, -4.6, 0.0), (3.0 * k + 1.5, 0.0, altura)], patamares=cj.SEM_PATAMAR, **v)
    return p, e


def capturar(saida: str, item: str, tipos: dict, viga: str = "W 360 × 51,0"):
    """As imagens de cada tipo, por baixo, por cima, no painel e no relatório, e um GIF da volta."""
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
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        caminho = os.path.join(saida, f"{item}-{nome}.png")
        w.screen().grabWindow(w.winId()).save(caminho)
        return caminho
    projeto, ed = mezanino(tipos, viga)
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
    vistas = [("3d", None, (-0.6, -1, 0.6))]
    for k, nome in enumerate(tipos, 1):
        vistas += [(f"{nome}-por-baixo", (f"ES{k}.DG5", f"ES{k}.DG7"), (0.7, 1, -0.6)), (f"{nome}-por-cima", (f"ES{k}.DG5", f"ES{k}.DG7"), (-0.4, -1, 0.7))]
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
    os.remove(os.path.join(saida, f"{item}-quadro.png"))
    quadros[0].save(os.path.join(saida, f"{item}-volta.gif"), save_all=True, append_images=quadros[1:], duration=180, loop=0)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica(cj.ESCADA)
    w.resize(1600, 950)
    w.abrir_vista(vt.do_pavimento(ed.pavimentos[1]))
    for k, nome in enumerate(tipos, 1):
        w._mostrar_macro(por_nome[f"ES{k}"], True)  # noqa: SLF001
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
    for k, nome in enumerate(tipos, 1):
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if p.nome.startswith(f"ES{k}-DG")).elemento_id))
        foto(janela, f"contas-{nome}")
    print([(p.nome, round(float(x.aproveitamento), 2), x.nome) for p in r.perfis for x in p.verificacoes if x.aproveitamento > 1.0], flush=True)
    os._exit(0)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    capturar(sys.argv[1], "AS.11c", tipos_da_as11c())
