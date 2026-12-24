"""K.9d7: as barras das escadas com viga em 3D: na janela das escadas especiais (degrau em balanço e viga central) e, das escadas com viga
do modelo (balanço e espinha de peixe), as do IFC sobre o concreto do edifício.

xvfb-run -a -s "-screen 0 1700x1100x24" python tools/bench/capturar_k9d7.py <pasta de saída> [Balanço] ["Viga central"] [Modelo]"""
import os
import sys
import time
from dataclasses import replace


def edificio_com_viga(tipo: str, lado: str = "Esquerdo"):
    """O edifício de `capturar_k9d5` com uma escada reta de 16 espelhos entre duas vigas: a subida em y = 1,20, de x = 5,00 a 9,20."""
    from estructo.modelo import elementos as el
    from tools.bench.capturar_k9d5 import edificio
    proj, ed = edificio("L")
    ter, sup = ed.pavimentos
    sup.vigas[4].pontos = [(9.2, 0.0), (9.2, 5.0)]
    sup.escadas = [el.Escada("E1", tipo=tipo, pontos=[(5.0, 1.2), (9.2, 1.2)], espessura=0.12, largura=1.2, espelho=0.18, piso=0.28,
                             desnivel_inicio=2.88, desnivel_fim=0.0, viga_b=0.2, viga_h=0.4, lado_viga=lado, cargas=sup.escadas[0].cargas,
                             apoios=[el.ApoioEscada(ter.vigas[3].id, "Viga", "Início"), el.ApoioEscada(sup.vigas[4].id, "Viga", "Fim")])]
    return proj, ed


if __name__ == "__main__":
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.dirname(os.path.dirname(aqui)), aqui]
    from capturar_k9d6 import do_edificio
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar as dtl
    from estructo.bim import posicao_detalhe as pd
    from estructo.colisao import colocacao as co
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def espera(n=30):
        for _ in range(n):
            app.processEvents()
            time.sleep(0.02)

    def capturar(j, nome, perto=1.05, foco=None):
        j.resize(1600, 1000)
        j.show()
        espera()
        j.cor.setCurrentIndex(j.cor.findData("funcao"))
        j.isometrica()
        cam = j.vista.renderer.ren.GetActiveCamera()
        if foco is not None:
            d = [a - b for a, b in zip(cam.GetPosition(), cam.GetFocalPoint())]
            cam.SetFocalPoint(*foco)
            cam.SetPosition(*(f + x for f, x in zip(foco, d)))
        cam.Dolly(perto)
        j.vista.renderer.ren.ResetCameraClippingRange()
        espera()
        print(nome, len(j.sessao.itens), "avisos")
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"K9d7-{nome}.png"))
    quais = sys.argv[2:] or ("Balanço", "Viga central", "Modelo")
    for tipo in quais:
        if tipo == "Modelo":
            continue
        j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
        j.resize(1600, 1000)
        j.show()
        j.escolher_tipo(tipo)
        assert j.dimensionar(), j.erro.text()
        espera()
        nome = tipo.replace(" ", "-")
        j.vista_detalhe.enquadrar()
        espera()
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"K9d7-{nome}-janela.png"))
        v = j.abrir_3d()
        capturar(v, f"{nome}-3d")
        e = j.dados()
        k = e.degraus // 2
        capturar(v, f"{nome}-perto", 4.5, (k * e.piso, -0.2, k * e.espelho))
        v.close()
        j.close()
        espera(5)
    if "Modelo" in quais:
        for tipo in ("Balanço", "Espinha de peixe"):
            proj, ed = edificio_com_viga(tipo)
            (doc,), avisos = dtl.gerar(proj, ed, ("escadas",))
            pd.gravar_posicoes(ed, [doc])
            ed.documentos.append(doc)
            c = co.do_documento(doc)
            barras, concreto, avisos = do_edificio(ed, c.barras)
            j = JanelaArmaduras3D(barras, [replace(h) for h in concreto], titulo="Edifício", contatos=c.contatos)
            capturar(j, f"{tipo.replace(' ', '-')}-edificio")
            j.close()
            espera(5)
