"""AS.6h: capturas em 3D dos encontros antigos do piso metálico. Para o «antes», rodar num worktree do commit anterior.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as6h.py <pasta de saída>"""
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
    from tests.test_abertura_poligonal_as6e import _piso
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

    def rodape():
        p, e, c = _piso(ret(0.54, 1.635, 2.074, 2.379), diametro='1/2"', requadro=cj.SEMPRE, grade="40 × 5 / 30 × 100", passo_fixacao=0.6)
        g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_ABERTURAS, vao_poste=0.8)
        return p, e, [i for k, i in c.criadas.items() if "G" in k and i in chapas_junto(e, 0.5, 2.0, 0.12)], (-0.5, -0.9, 1.1), a_mostra(e, grade, *do_guarda_corpo(g))

    def montante():
        p, e, c = _piso(ret(1.012, 0.496, 1.682, 1.056), requadro=cj.SEMPRE, diametro='1/2"', parafuso_requadro='3/4"')
        g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS)
        return p, e, [i for k, i in c.criadas.items() if k == "A1L2iCH"], (0.9, 0.9, -0.5), a_mostra(e, grade, r"RD", *do_guarda_corpo(g))

    def viga():
        p, e = _mezanino()
        _por(e, cj.PISO, CANTOS)
        b = bm.BarraMetalica("VS", inicio=(1.5, 2.5, COTA - 0.10), fim=(3.0, 2.5, COTA - 0.10), perfil=PERFIL, funcao="Barra")
        e.barras_metalicas.append(b)
        vigas = {q.pontos[0][0]: q.id for q in e.pavimentos[1].vigas}
        xs = [lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.id, vigas[x]], parametros={"diametro": '1/2"'}) for x in (1.5, 3.0)]
        cm.aplicar(e, lm.ajustar_ligacoes(e, lm.lancar(e, xs)))
        return p, e, chapas_junto(e, 1.53, 2.5, 0.10), (0.9, 0.9, -0.5), a_mostra(e, grade)

    def chapinha():
        p, e, c = _piso(diametro='5/8"')
        perto = chapas_junto(e, 1.525, 0.5, 0.06)
        return p, e, [i for k, i in c.criadas.items() if "G" in k and i in perto], (0.02, 0.0, 1.0), a_mostra(e)

    def canto():
        p, e, c = _piso(ret(1.8, 1.1, 2.7, 2.0), requadro=cj.SEMPRE)
        g = _por(e, cj.GUARDA_CORPO, base=[c.id], onde=cj.SO_BORDAS, diametro='5/8"')
        return p, e, [i for k, i in g.criadas.items() if "PL" in k and i in chapas_junto(e, 0.0, 0.0, 0.25)], (0.02, 0.0, 1.0), a_mostra(e, grade, r"RD", *do_guarda_corpo(g))
    pedidos = sys.argv[2:] or ["rodape", "montante", "viga", "chapinha", "canto"]
    for nome, caso in [(k, x) for k, x in (("rodape", rodape), ("montante", montante), ("viga", viga), ("chapinha", chapinha), ("canto", canto)) if k in pedidos]:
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
        v3.screen().grabWindow(v3.winId()).save(os.path.join(saida, f"AS.6h-{nome}.png"))
        j.hide()
