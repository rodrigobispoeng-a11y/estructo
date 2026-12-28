"""AS.6i: capturas em 3D dos encontros que faltavam no piso metálico. Para o «antes», rodar num worktree do commit anterior.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6i.py <pasta de saída>"""
import os
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    import numpy as np
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QSplitter

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import ligacoes_modelo as lm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.widget import Vista3D
    from tests.test_abertura_poligonal_as6e import _com
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _mezanino
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def ret(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def chapas_junto(e, x, y, raio, alto=0.2):
        """As chapas com o meio a até `raio` do ponto, em planta."""
        meio = lambda c: np.mean([c.ponto(*p) for p in c.contorno], axis=0)
        return [c.id for c in e.chapas_metalicas if np.hypot(*(meio(c)[:2] - (x, y))) < raio and abs(meio(c)[2] - COTA) < alto]

    def a_mostra(e, *fora):
        """Os ids do que aparece: tudo menos os pilares e as peças das macros cuja chave casa com `fora`."""
        saem = {i for c in e.conjuntos_metalicos for k, i in (*c.criadas.items(), *c.barras.items()) if any(re.search(x, k) for x in fora)}
        saem |= {p.id for p in e.pilares}
        listas = (e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, *(p.vigas for p in e.pavimentos))
        return {x.id for lista in listas for x in lista} - saem

    grade = r"^PL\d+\.\d+$"

    def do_guarda_corpo(g):
        return [re.escape(k) + "$" for k in g.barras]

    def chave():
        u = "U 200 × 50 × 3,00"
        p, e = _mezanino((0.0, 3.0, 6.0))
        for v in e.pavimentos[1].vigas:
            v.perfil = u
        c = _por(e, cj.PISO, CANTOS)
        g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS, diametro='5/8"')
        postes = [b.inicio for b in e.barras_metalicas if b.id in g.barras.values() and abs(b.fim[2] - b.inicio[2]) > 0.5]
        x, y = min((q[:2] for q in postes if q[0] < 0.1), key=lambda q: abs(q[1] - 1.5))
        return p, e, [i for k, i in g.criadas.items() if "PL" in k and i in chapas_junto(e, x, y, 0.05)], (0.02, 0.0, 1.0), a_mostra(e, *do_guarda_corpo(g))

    def nervura():
        p, e = _mezanino((0.0, 3.0, 6.0))
        c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, fixacao=cj.PARAFUSADO)
        b = bm.BarraMetalica("VS", inicio=(1.5, 0.0, COTA - 0.10), fim=(1.5, 4.0, COTA - 0.10), perfil=PERFIL, funcao="Barra")
        cm.aplicar(e, lm.ajustar_ligacoes(e, cm.Diferenca("Criar", e.id, (cm.Entrada(b.id, "BarraMetalica", "", len(e.barras_metalicas), b),), (), ())))
        c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
        alvo = bm.BarraMetalica("ALVO", inicio=(1.5, 0.9, COTA - 0.10), fim=(1.5, 1.5, COTA - 0.10), perfil=PERFIL, funcao="Barra")
        e.barras_metalicas.append(alvo)                              # só para a câmera chegar perto: não aparece
        return p, e, [alvo.id], (0.75, -0.9, -0.8), a_mostra(e) - {alvo.id}

    def concreto():
        p, e = _mezanino()
        for v in e.pavimentos[1].vigas:
            v.perfil, v.b, v.h = "", 0.20, 0.50
        c = _por(e, cj.PISO, CANTOS, requadro=cj.SEMPRE)
        _com(e, c, ret(1.72, 1.1, 2.4, 2.0))
        c = next(x for x in e.conjuntos_metalicos if x.id == c.id)
        ids = [i for k, i in c.criadas.items() if k.startswith("A1") and i in chapas_junto(e, 1.6, 1.05, 0.2)]
        return p, e, ids, (0.8, 0.7, 0.5), a_mostra(e, grade, r"G", r"RD?\d")
    casos = {"chave": chave, "nervura": nervura, "concreto": concreto}
    for nome, caso in [(k, x) for k, x in casos.items() if k in (sys.argv[2:] or casos)]:
        projeto, ed, ids, de, mostra = caso()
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
        v3.cena.isolar(mostra)
        v3.orientar(de)
        v3.enquadrar(ids)
        QTest.qWait(500)
        for _ in range(60):
            app.processEvents()
        v3.screen().grabWindow(v3.winId()).save(os.path.join(saida, f"AS.6i-{nome}.png"))
        j.hide()
