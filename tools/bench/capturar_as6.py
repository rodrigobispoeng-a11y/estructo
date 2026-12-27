"""AS.6: capturas do piso de grade e de chapa xadrez na planta, no 3D e no relatório.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6.py <pasta de saída>"""
import os
import sys

COTA = 3.4


def plataforma():
    """Um mezanino de 12 × 5 m com vigas a cada 1,00 m: grade à esquerda, com uma abertura e um pilar que sobe, e chapa xadrez à direita."""
    from estructo.modelo import Edificio, Material, Pavimento, Projeto
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import elementos as el
    from estructo.modelo import pre_moldado as pm
    from tests.test_macros_metalicas_met20d import _por
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", COTA, COTA, "Tipo"), Pavimento("Cobertura", 6.4, 3.0, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    for k, (x, y) in enumerate(((x, y) for y in (0.0, 5.0) for x in (0.0, 6.0, 12.0)), 1):
        sobe = k == 5                                          # o do meio do lado de cima segue até a cobertura
        lances = [el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")] + ([el.LancePilar(pavs[2].id, perfil="HP 250 × 62,0")] if sobe else [])
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[2 if sobe else 1].id, lances=lances))
    P = e.pilares
    vigas = pavs[1].vigas
    for a, b in ((0, 1), (1, 2), (3, 4), (4, 5)):
        vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(P[a].x, P[a].y), (P[b].x, P[b].y)], perfil="W 310 × 38,7", apoios=[P[a].id, P[b].id]))
    for x in range(13):
        vigas.append(el.Viga(nome=f"V{len(vigas) + 1}", pontos=[(float(x), 0.0), (float(x), 5.0)], perfil="W 200 × 15,0"))
    canto = lambda x0, y0, x1, y1: [(x0, y0, COTA), (x1, y0, COTA), (x1, y1, COTA), (x0, y1, COTA)]
    _por(e, cj.PISO, [*canto(0.0, 0.0, 6.0, 5.0), *canto(2.0, 1.4, 4.0, 2.6)])
    _por(e, cj.PISO, canto(6.0, 0.0, 12.0, 5.0), piso=cj.DE_XADREZ, largura=1.2, comprimento=3.0)
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from types import SimpleNamespace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter, QWidget

    from estructo.aco import relatorio, verificacao_edificio
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.modelo import conjuntos_metalicos as cj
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
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.6-{nome}.png"))
    projeto, ed = plataforma()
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
    v3.orientar((1, -1, 1))
    QTest.qWait(1500)
    v3.definir_fundo_escuro(False)
    foto(j, "3d")
    ids = {x.nome: x.id for x in (*ed.chapas_metalicas, *ed.parafusos_metalicos)}
    abertura = [i for n, i in ids.items() if n.startswith("PM1.") and "R" in n[4:]]
    pilar = [i for n, i in ids.items() if n.startswith("PM1.PL5.") and "G" in n[4:] and n[-1] in "89"] or [ids["PM1.PL5.1"]]
    for nome, pecas, de in (("abertura", abertura, (1, -1, 1)), ("pilar", pilar, (-1, -1, 1)), ("por-baixo", abertura, (1, -1, -1))):
        v3.orientar(de)
        v3.enquadrar(pecas)
        QTest.qWait(500)
        foto(j, nome)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w = j.abrir_macro_metalica(cj.PISO)
    w.resize(1600, 950)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Mezanino"))
    for nome, macro in (("grade", "PM1"), ("xadrez", "PM2")):
        w._mostrar_macro(por_nome[macro], True)  # noqa: SLF001
        foto(w, nome)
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
    for k, x in enumerate([p for p in r.perfis if p.tipo == "Peça de piso"], 1):
        print(x.nome, x.aproveitamento, x.avisos, x.motivo)
        t.setHtml(relatorio.pagina_do_elemento(ctx, x.elemento_id))
        foto(janela, f"verificacao-{k}")
    sys.stdout.flush()
    os._exit(0)
