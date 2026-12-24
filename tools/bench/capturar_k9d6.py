"""K.9d6: as barras das escadas em L, em U e helicoidal em 3D, na janela «Ferros em 3D» do detalhe e no edifício (as barras do IFC sobre a
escada e as vigas de apoio do modelo).

xvfb-run -a -s "-screen 0 1700x1100x24" python tools/bench/capturar_k9d6.py <pasta de saída> [L U Helicoidal Laje Direita]"""
import os
import sys
import time
from dataclasses import replace


def do_edificio(ed, colocadas):
    """As barras do IFC, em coordenadas do edifício (com os nomes das `colocadas` do detalhe, para valerem os
    contatos), e o concreto da escada e das vigas de apoio."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    from estructo.colisao import hospedeiro as hp
    cena = Cena3D()
    cena.carregar(ed)
    solidos = list(cena.exibidos.values())
    nomes = nomes_dos_elementos(ed)
    barras, avisos = barras_do_edificio(ed, solidos, nomes)
    concreto = []
    escada = ed.pavimentos[1].escadas[0]
    mostrados = {escada.id} | {a.elemento_id for a in escada.apoios if a.tipo == "Viga"}
    for s in solidos:
        if s.elemento_id not in mostrados:
            continue
        nome = f"{nomes.get(s.elemento_id, s.tipo)} {len(concreto) + 1}"
        if hasattr(s, "triangulos"):
            concreto.append(hp.MalhaDeVista(nome, tuple(s.vertices), tuple(s.triangulos), tuple(s.arestas)))
        else:
            concreto.append(hp.Prisma(nome, tuple(s.contorno), s.z1 - s.z0, origem=(0.0, 0.0, s.z0)))
    return [replace(c, pontos=b.pontos[:-1] if b.fechada and b.pontos[0] == b.pontos[-1] else b.pontos, so_choque=True)
            for b, c in zip(barras, colocadas, strict=True)], concreto, avisos


if __name__ == "__main__":
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.dirname(os.path.dirname(aqui)), aqui]
    from capturar_k9d5 import edificio
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar as dtl
    from estructo.colisao import colocacao as co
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

    def capturar(nome, *a, **k):
        j = JanelaArmaduras3D(*a, **k)
        j.resize(1600, 1000)
        j.show()
        espera()
        j.cor.setCurrentIndex(j.cor.findData("funcao"))
        j.isometrica()
        j.vista.renderer.ren.GetActiveCamera().Dolly(0.86)       # a peça inteira, longe da borda
        j.vista.renderer.ren.ResetCameraClippingRange()
        espera()
        print(nome, len(a[0]), "barras,", len(j.sessao.itens), "avisos")
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"K9d6-{nome}.png"))
        j.close()
        espera(5)
    for caso in sys.argv[2:] or ("L", "U", "Helicoidal"):
        proj, ed = edificio(caso)
        (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
        c = co.do_documento(doc)
        capturar(f"{caso}-janela", c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos)
        if doc not in ed.documentos:
            ed.documentos.append(doc)
        barras, concreto, avisos = do_edificio(ed, c.barras)
        print(*avisos, sep="\n")
        capturar(f"{caso}-edificio", barras, concreto, titulo="Edifício", contatos=c.contatos)
