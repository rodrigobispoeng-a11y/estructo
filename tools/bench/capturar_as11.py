"""AS.11a: capturas da escada em U e da em L no 3D, na planta com o painel da macro e no relatório, com um GIF.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as11.py <pasta de saída>"""
import math
import os
import sys


def mezanino():
    """Um piso de aço a 3,40 m com uma escada em U de um lado e uma em L do outro, as duas com guarda-corpo."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    from tests.test_macros_metalicas_met20d import _por
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 3.4, 3.4, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    cantos = ((0.0, 0.0), (6.0, 0.0), (6.0, 5.0), (0.0, 5.0))
    for k, (x, y) in enumerate(cantos, 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for k in range(4):
        a, b = k, (k + 1) % 4
        pavs[1].vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[cantos[a], cantos[b]], perfil="W 310 × 38,7", apoios=[e.pilares[a].id, e.pilares[b].id]))
    for forma, giro, pe, rumo in ((cj.EM_U, cj.VIRA_A_ESQUERDA, (2.6, -0.5, 0.0), (2.6, -3.5, 0.0)), (cj.EM_L, cj.VIRA_A_DIREITA, (-3.4, 0.4, 0.0), (-3.4, 3.4, 0.0))):
        c = _por(e, cj.ESCADA_LU, [pe, rumo], forma=forma, giro=giro, subida=cj.PELA_ALTURA, altura=3.4)
        fora, dentro = ("LD1", "LE1") if giro == cj.VIRA_A_ESQUERDA else ("LE1", "LD1")
        volta = ["V2", "VE" if giro == cj.VIRA_A_DIREITA else "VD", *(["VE"] if forma == cj.EM_U else [])]
        _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in ("1." + fora, *volta, "2." + fora)], piso_segura=True)
        _por(e, cj.GUARDA_CORPO, base=[c.barras["1." + dentro], c.barras["2." + dentro]])
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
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
        caminho = os.path.join(saida, f"AS.11a-{nome}.png")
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
    for nome, pecas, de in (("3d", None, (-1, -1, 0.8)), ("em-u", ("EL1-V1", "EL1-1.LD1", "EL1-2.LD1"), (1, -1, 0.6)), ("em-l", ("EL2-V1", "EL2-1.LE1", "EL2-2.LE1"), (-1, 0.6, 0.6)),
                            ("patamar-por-baixo", ("EL1-V1", "EL1-V2"), (-1, 1, -0.6)), ("pilarete", ("EL1.PB3", "EL1-P3"), (1, -1, 0.3))):
        v3.orientar(de)
        if pecas:
            v3.enquadrar([ids[x] for x in pecas])
        QTest.qWait(700)
        foto(j, nome)
    quadros = []
    v3.orientar((-1, -1, 0.7))
    v3.enquadrar([x.id for x in ed.barras_metalicas])
    for k in range(24):
        a = math.radians(-45 + 15 * k)
        v3.orientar((math.cos(a), math.sin(a), 0.7))
        QTest.qWait(120)
        quadros.append(Image.open(foto(v3, "quadro")).convert("RGB").resize((v3.width() * 2 // 3, v3.height() * 2 // 3)))
    os.remove(os.path.join(saida, "AS.11a-quadro.png"))
    quadros[0].save(os.path.join(saida, "AS.11a-volta.gif"), save_all=True, append_images=quadros[1:], duration=180, loop=0)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica("Escada em L ou U")
    w.resize(1600, 950)
    w.abrir_vista(vt.do_pavimento(ed.pavimentos[1]))
    foto(w, "comando")
    w._mostrar_macro(por_nome["EL2"], True)  # noqa: SLF001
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
    for nome, serve in (("contas-patamar", lambda p: p.nome == "EL1-PT"), ("contas-pilarete", lambda p: p.nome == "EL1-P1" and p.tipo == "Patamar de escada")):
        t.setHtml(relatorio.pagina_do_elemento(ctx, next(p for p in r.perfis if serve(p)).elemento_id))
        foto(janela, nome)
    print([(p.nome, round(float(x.aproveitamento), 2), x.nome) for p in r.perfis for x in p.verificacoes if x.aproveitamento > 1.0])
    sys.stdout.flush()
    os._exit(0)
